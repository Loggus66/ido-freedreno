#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compare the pinned lk2nd ido descriptor and conditional spin-table path with Linux DTBs."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile

import libfdt

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'work/k16/lk2nd-23.1.tar.gz'
URL = 'https://codeload.github.com/msm8916-mainline/lk2nd/tar.gz/refs/tags/23.1'
DIGEST = '359788ad19f12cc9bd1ac051d2cdc709a883a61c8463efd9710dcb61573e1ead'
DTS = 'lk2nd/device/dts'
BOARD = 'msm8916/msm8939-xiaomi-ido.dts'
PREFIX = 'msm8939-xiaomi-ido-'
PANEL = '/soc@0/display-subsystem@1a00000/dsi@1a98000/panel@0'


def sources(fetch):
    if not ARCHIVE.exists() and fetch:
        data = subprocess.check_output(['curl', '-q', '-fsSL', '--proto', '=https',
                                        '--max-filesize', '6000000', '--max-time', '60', URL])
        if hashlib.sha256(data).hexdigest() != DIGEST:
            sys.exit('Unreviewed lk2nd archive, check provenance')
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        with ARCHIVE.open('xb') as dest:
            dest.write(data)
    if not ARCHIVE.exists():
        sys.exit('Missing lk2nd source archive. Use --fetch once.')
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        sys.exit('Changed lk2nd archive')


def descriptor(archive, tmp):
    # Preprocess only the pinned declarative descriptor and its direct inputs.
    files = [DTS + '/' + name for name in (BOARD, 'skeleton64.dtsi', 'lk2nd.dtsi')]
    files += ['lk2nd/include/dt-bindings/' + name for name in
              ('arm/qcom,ids.h', 'lk2nd/gpio.h', 'lk2nd/key-codes.h', 'lk2nd/sdhc.h')]
    for name in files:
        dest = tmp / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(archive.extractfile('lk2nd-23.1/' + name).read())
    text = subprocess.check_output(['cpp', '-nostdinc', '-I', DTS, '-I', 'lk2nd/include',
                                    '-undef', '-D__DTS__', '-D_DTB_NAME_="msm8939-xiaomi-ido"',
                                    '-x', 'assembler-with-cpp', DTS + '/' + BOARD], cwd=tmp)
    blob = subprocess.check_output(['dtc', '-I', 'dts', '-O', 'dtb', '-'], input=text)
    desc = libfdt.Fdt(blob)
    device = desc.path_offset('/lk2nd')
    assert desc.getprop(device, 'compatible').as_str() == 'xiaomi,ido'
    assert not desc.hasprop(device, 'lk2nd,dtb-files')
    assert desc.getprop(0, 'qcom,msm-id') == struct.pack('>2I', 239, 0x30000)
    assert desc.getprop(0, 'qcom,board-id') == struct.pack('>4I', 0x1000b, 11, 0x2000b, 11)
    return desc


def spin_offset(archive):
    def read(name):
        return archive.extractfile('lk2nd-23.1/' + name).read().decode()

    assert 'msm8939-xiaomi-ido.dtb' in read(DTS + '/msm8916/rules.mk')
    assert 'lk2nd/smp/spin-table' in read('lk2nd/project/base.mk')
    assert 'ABOOT_IGNORE_BOOT_HEADER_ADDRS=1' in read('project/msm8916.mk')
    aboot = read('app/aboot/aboot.c')
    assert 'hdr->kernel_addr &= ~0x1fffff;' in aboot and 'hdr->kernel_addr += kptr->text_offset;' in aboot
    spin = read('lk2nd/smp/spin-table/spin-table.c')
    assert spin.index('parent, "spin-table"') < spin.index('parent, "rmtfs"')
    assert 'memset(smp, 0, sizeof(*smp))' in spin and '(uintptr_t)&smp->release_addr' in spin
    assert spin.index('fdt_setprop_u64(dtb, cpu') < spin.index('if (!cpu_boot(')
    # Decode the offset in the A64 PC-relative LDR from the source byte array.
    body = spin.split('spin_code_a64[] = {')[1].split('};')[0]
    code = bytes(int(x, 16) for x in re.findall(r'0x([0-9a-f]{2}),', body))
    wfe, ldr, cbz, branch = struct.unpack('<4I', code)
    assert (wfe, cbz, branch) == (0xd503205f, 0xb4ffffde, 0xd61f03c0)
    assert ldr & 0xff00001f == 0x5800001e
    offset = 4 + ((ldr >> 5) & 0x7ffff) * 4
    assert offset == 128 + 8
    return offset


def check(dt, path, reason=None, extra=()):
    path.write_bytes(dt.as_bytearray())
    result = subprocess.run([sys.executable, ROOT / 'scripts/check-ido-handoff.py',
                             '--boot-mpidr', '0x100', *extra, path], text=True, capture_output=True)
    if reason:
        assert result.returncode == 1 and reason in result.stderr, result.stderr
    else:
        assert result.returncode == 0, result.stderr


def dedicated(dt, path, image, offset, base, *, negatives=False, conflict=None):
    # This address is an artificial test input, never a choice for the board.
    props = ['--image', image, '--kernel-address', '0x80000000', '--fdt-address', '0x81e00000']
    args = [*props, '--lk2nd-spin-base', hex(base)]
    dt.resize(dt.totalsize() + 2048)
    chosen = dt.path_offset('/chosen')
    dt.setprop_u32(chosen, 'linux,initrd-start', 0x82000000)
    dt.setprop_u32(chosen, 'linux,initrd-end', 0x82800000)
    for cpu in (0, 1, 2, 3, 0x100, 0x101, 0x102, 0x103):
        dt.setprop_u64(dt.path_offset(f'/cpus/cpu@{cpu:x}'), 'cpu-release-addr', base + offset)
    node = dt.add_subnode(dt.path_offset('/reserved-memory'), f'spin-table@{base:x}')
    dt.setprop(node, 'reg', struct.pack('>QQ', base, 4096))
    if negatives:
        check(dt, path, 'missing exact spin-table /memreserve/', args)
    libfdt.check_err(libfdt.fdt_add_mem_rsv(dt._fdt, base, 4096))
    if conflict:
        check(dt, path, conflict, args)
        return
    check(dt, path, extra=args)
    if negatives:
        check(dt, path, 'review mapped reservation', props)
        check(dt, path, 'unexpected dedicated spin-table node', [*props, '--lk2nd-spin-base', '0x81100000'])
        dt.setprop(node, 'no-map', b'')
        check(dt, path, 'review dedicated spin-table properties', args)
        dt.delprop(node, 'no-map')
        dt.setprop_u64(dt.path_offset('/cpus/cpu@1'), 'cpu-release-addr', base + offset + 8)
        check(dt, path, 'wrong lk2nd 23.1 shared slot', args)


def compare(file, desc, offset, tmp, negatives):
    dt = libfdt.Fdt(file.read_bytes())
    assert dt.getprop(0, 'qcom,board-id') == desc.getprop(0, 'qcom,board-id')
    assert dt.getprop(0, 'qcom,msm-id') == struct.pack('>6I', 239, 0x30000, 241, 0x30000, 263, 0x30000)
    assert dt.path_offset('/soc/qcom,ion', quiet=(libfdt.NOTFOUND,)) == -libfdt.NOTFOUND
    name = file.stem[len(PREFIX):]
    old, driver = desc.getprop(desc.path_offset('/lk2nd/panel'), 'compatible').as_stringlist()
    assert (old, driver) == ('xiaomi,ido-panel', 'lk2nd,panel')
    assert libfdt.fdt_node_offset_by_compatible(dt._fdt, -1, old) == -libfdt.NOTFOUND
    assert dt.getprop(dt.path_offset(PANEL), 'compatible').as_str() == 'xiaomi,ido-' + name
    node = desc.path_offset('/lk2nd/panel/qcom,mdss_dsi_' + name.replace('-', '_') + '_video')
    assert desc.getprop(node, 'compatible').as_str()
    assert dt.path_offset('/reserved-memory/spin-table', quiet=(libfdt.NOTFOUND,)) == -libfdt.NOTFOUND
    rmtfs = dt.path_offset('/reserved-memory/rmtfs')
    assert dt.hasprop(rmtfs, 'no-map') and dt.num_mem_rsv() == 0
    start, size = struct.unpack('>QQ', dt.getprop(rmtfs, 'reg'))
    assert (start, size) == (0x86700000, 0xe0000)
    slot = start + offset
    # Model only the shared property, never write spin code or access physical RAM.
    dt.resize(dt.totalsize() + 1024)
    dt.setprop(dt.path_offset('/memory'), 'reg', struct.pack('>QQ', 0x80000000, 0x80000000))
    for mpidr in (0, 1, 2, 3, 0x100, 0x101, 0x102, 0x103):
        cpu = dt.path_offset(f'/cpus/cpu@{mpidr:x}')
        assert dt.getprop(cpu, 'reg').as_uint32() == mpidr
        assert dt.getprop(cpu, 'enable-method').as_str() == 'spin-table'
        assert not dt.hasprop(cpu, 'cpu-release-addr')
        cluster = 0x0b000000 if mpidr & 0x100 else 0x0b100000
        acc = cluster + 0x88000 + (mpidr & 3) * 0x10000
        for key, addr in [('qcom,acc', acc), ('qcom,saw', acc+0x1000), ('clocks', cluster+0x11000)]:
            target = dt.node_offset_by_phandle(dt.getprop(cpu, key).as_uint32())
            assert dt.getprop(target, 'reg') == struct.pack('>II', addr, 0x1000)
        dt.setprop_u64(cpu, 'cpu-release-addr', slot)
    path = tmp / 'mock.dtb'
    check(dt, path, 'outside /memreserve/')
    image = file.parents[2] / 'Image'
    dedicated(libfdt.Fdt(dt.as_bytearray()), path, image, offset, 0x81000000, negatives=negatives)
    if negatives:
        for base, reason in [(start, 'spin-table page in firmware carveout'),
                             (0x80200000, 'Image overlaps a release slot'),
                             (0x81e00000, 'FDT overlaps a release slot'),
                             (0x82000000, 'initrd overlaps a release slot')]:
            dedicated(libfdt.Fdt(dt.as_bytearray()), path, image, offset, base, conflict=reason)
    # Adding a reservation alone cannot transfer ownership of modem memory.
    libfdt.check_err(libfdt.fdt_add_mem_rsv(dt._fdt, start, 256))
    check(dt, path, 'in firmware carveout')
    print(name, f'8 CPUs checked. RMTFS slot {slot:#x} rejected twice. Synthetic page OK.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='fetch pinned 5.45 MB source archive if absent')
    parser.add_argument('--kernel-out', type=Path, default=ROOT / 'out/kernel')
    args = parser.parse_args()
    sources(args.fetch)
    trees = sorted((args.kernel_out / 'arch/arm64/boot/dts/qcom').glob(PREFIX + '*.dtb'))
    assert len(trees) == 6
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        with tarfile.open(ARCHIVE) as archive:
            desc = descriptor(archive, tmp)
            offset = spin_offset(archive)
        for file in trees:
            compare(file, desc, offset, tmp, negatives=file == trees[0])
    print('lk2nd 23.1 source and synthetic DT checks only. K10 remains blocked.')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run tests without Python optimization')
    main()
