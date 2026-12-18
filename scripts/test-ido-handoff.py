#!/usr/bin/env python3
"""Exercise the handoff checker on temporary DTB copies only, without booting."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

checker = Path(__file__).with_name('check-ido-handoff.py')
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'out/kernel')
dtbs = sorted((out / 'arch/arm64/boot/dts/qcom').glob('msm8939-xiaomi-ido-*.dtb'))
if len(dtbs) != 6:
    sys.exit('Expected six ido DTBs')


def check(files, reason=None, layout=False, extra=()):
    mode = ['--layout-only'] if layout else []
    result = subprocess.run([sys.executable, checker, *mode, *extra, *files], capture_output=True, text=True)
    if result.returncode != int(bool(reason)) or (reason and result.stderr.count(reason) != len(files)):
        sys.exit(f'unexpected result for {reason}: {result.stdout} {result.stderr}')


check(dtbs, layout=True)
check(dtbs, 'empty RAM or size placeholder')
with tempfile.TemporaryDirectory() as tmp:
    mock = Path(tmp) / 'synthetic.dtb'
    source = subprocess.check_output(['dtc', '-q', '-I', 'dtb', '-O', 'dts', dtbs[0]], text=True)
    source = source.replace('/dts-v1/;', '/dts-v1/;\n/memreserve/ 0x81000000 0x1000;'
                            '\n/memreserve/ 0x81200000 0x1000;', 1)
    subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', mock, '-'],
                   input=source, text=True, check=True)

    def put(node, prop, *cells):
        subprocess.run(['fdtput', '-t', 'x', mock, node, prop, *cells], check=True)

    put('/memory@80000000', 'reg', '0', '80000000', '0', '80000000')
    check([mock], 'cpu@101 missing cpu-release-addr')
    for cpu in ('0', '1', '2', '3', '101', '102', '103'):
        put('/cpus/cpu@' + cpu, 'cpu-release-addr', '0', '81000000')
    check([mock])

    # Read the stock Make literals in include order. They are hypotheses for
    # regression tests, not evidence of where a loader actually places data.
    devices = checker.resolve().parents[1] / 'inputs/lineageos/device'
    config = (devices / 'cyanogen/msm8916-common/BoardConfigCommon.mk').read_text()
    config += '\n' + (devices / 'xiaomi/ido/BoardConfig.mk').read_text()

    def value(key):
        return int(re.findall(rf'^{key}\s*:=\s*(0x[0-9a-fA-F]+)', config, re.M)[-1], 0)

    base = value('BOARD_KERNEL_BASE')
    tags = base + value('BOARD_KERNEL_TAGS_OFFSET')
    ramdisk = base + value('BOARD_RAMDISK_OFFSET')

    def placement(reason=None, kernel=base, fdt=0x81e00000, image='Image.gz'):
        check([mock], reason, extra=['--image', out / 'arch/arm64/boot' / image,
                                     '--kernel-address', hex(kernel), '--fdt-address', hex(fdt)])

    placement('missing or malformed linux,initrd-start')
    put('/chosen', 'linux,initrd-start', '0', f'{ramdisk:x}')
    put('/chosen', 'linux,initrd-end', '0', '83000000')
    placement()
    placement(image='Image')
    placement('FDT overlaps Image', fdt=tags)
    placement('FDT overlaps Image', fdt=base + (out / 'arch/arm64/boot/Image').stat().st_size)
    placement('Image base is not 2 MiB aligned', kernel=base + 0x80000)

    def wrapped(reason=None, load=base + 0x80000, entry=base + 0x200000,
                fdt=base + 0x1e00000, tree=mock):
        check([tree], reason, extra=['--image', out / 'arch/arm64/boot/Image',
                                     '--wrapper-address', hex(load), '--kernel-address', hex(entry),
                                     '--fdt-address', hex(fdt)])

    wrapped()
    wrapped('wrapper branch misses Image', entry=base + 0x400000)
    wrapped('Image base is not 2 MiB aligned', entry=base + 0x80000)
    wrapped('MiB-aligned ido RAM base', load=base + 0x80004)
    wrapped('unexpected stock FDT address', fdt=base + 0x1c00000)
    put('/chosen', 'linux,initrd-start', '0', '82100000')
    wrapped('unexpected stock ramdisk address')
    wrapped(load=base + 0x180000, fdt=base + 0x1f00000)
    put('/chosen', 'linux,initrd-start', '0', f'{ramdisk:x}')

    # A carveout entirely below the aligned Image still conflicts with the wrapper.
    dts = subprocess.check_output(['dtc', '-q', '-I', 'dtb', '-O', 'dts', mock], text=True)

    def reserved_copy(address, size):
        tree = Path(tmp) / 'reserved.dtb'
        extra = f'/memreserve/ {address:#x} {size:#x};'
        source = dts.replace('/dts-v1/;', '/dts-v1/;\n' + extra, 1)
        subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', tree, '-'],
                       input=source, text=True, check=True)
        return tree

    for address, size in [(0x80100000, 0x1000), (0x80080000, 0x180000)]:
        wrapped('wrapper overlaps /memreserve/', tree=reserved_copy(address, size))
    placement('Image overlaps a release slot', kernel=0x81000000)
    placement('Image overlaps /memreserve/', kernel=0x81200000)
    placement('bad FDT size or alignment', fdt=0x81e00001)
    placement('FDT overlaps a release slot', fdt=0x81000000)
    placement('initrd overlaps FDT', fdt=ramdisk)
    placement('FDT empty or outside RAM', fdt=0x100000000)
    placement('FDT mapping shares a 2 MiB block', fdt=0x8dd00000)
    put('/chosen', 'linux,initrd-end', '0', '83000001')
    placement('initrd in firmware carveout')
    put('/chosen', 'linux,initrd-end', '0', f'{ramdisk:x}')
    placement('initrd empty or outside RAM')
    for address, reason in [('81000001', 'bad release address'), ('81001000', 'outside /memreserve/'),
                            ('7ffffff8', 'outside RAM')]:
        put('/cpus/cpu@2', 'cpu-release-addr', '0', address)
        check([mock], reason)
    put('/reserved-memory/reserved@83000000', 'reg', '0', '83000000', '0', '1000000')
    check([mock], 'changed fixed reservations', layout=True)
print('Six static maps OK. Six raw handoffs rejected. Synthetic slot, wrapper and payload tests OK.')
