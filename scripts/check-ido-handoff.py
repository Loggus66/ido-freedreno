#!/usr/bin/env python3
"""Check static ido carveouts and the ARM64 spin-table DT handoff offline."""
import argparse
import gzip
from pathlib import Path
import struct
import subprocess
import sys
import zlib

from ido_wrapper import LOAD_OFFSET, layout

# Exclusive ends. See evidence/STAGE1.md for source and limits.
FIXED = [(0x83000000, 0x85000000), (0x86000000, 0x8dd00000), (0xdfe00000, 0xe0000000)]
CPUS = {cluster + core for cluster in (0, 0x100) for core in range(4)}
MIB = 1 << 20


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def merge(ranges):
    merged = []
    for lo, hi in sorted(ranges):
        require(lo < hi <= 1 << 64, f'invalid range {lo:#x}..{hi:#x}')
        if merged:
            end = merged[-1][1]
            require(lo >= end, f'overlap at {lo:#x}')
            if lo == end:
                lo = merged.pop()[0]
        merged.append((lo, hi))
    return merged


def u64(cells):
    require(len(cells) == 2, 'expected a 64-bit address or size')
    return cells[0] << 32 | cells[1]


def memreserve(blob):
    # Linux Documentation/arm64/booting.rst requires a /memreserve/ region.
    magic, total, tree, strings, pos = struct.unpack_from('>5I', blob)
    require(magic == 0xd00dfeed and total <= len(blob) and 40 <= pos < total and pos % 8 == 0,
            'invalid DTB header')
    while pos + 16 <= min(tree, strings, total):
        start, size = struct.unpack_from('>QQ', blob, pos)
        if not (start or size):
            return
        yield start, start + size
        pos += 16
    raise ValueError('unterminated reservation block')


def image_span(path, address):
    # Check the final decompressed placement, not the staging address in boot.img.
    with path.open('rb') as raw:
        compressed = raw.read(2) == b'\x1f\x8b'
    with (gzip.open if compressed else open)(path, 'rb') as image:
        header = image.read(64)
        require(len(header) == 64 and header[56:60] == b'ARM\x64', 'bad arm64 Image header')
        offset, size, flags = struct.unpack_from('<QQQ', header, 8)
        require(size >= 64 and not flags & 1, 'expected a modern little-endian Image')
        require(address >= offset and (address - offset) % (2 * MIB) == 0,
                'Image base is not 2 MiB aligned after subtracting text_offset')
        # Consume the gzip trailer as well. Use the larger extent if file padding
        # goes beyond image_size. A shorter file is normal when BSS is present.
        length = len(header)
        while chunk := image.read(MIB):
            length += len(chunk)
    return address, address + max(length, size)


def check_payloads(args, blob, cells, ram, fixed, reserved, slots):
    def initrd_addr(key):
        value = cells('/chosen', 'linux,initrd-' + key)
        require(len(value) in (1, 2), 'missing or malformed linux,initrd-' + key)
        return value[0] if len(value) == 1 else u64(value)

    image = image_span(args.image, args.kernel_address)
    total, = struct.unpack_from('>I', blob, 4)
    require(total <= 2 * MIB and args.fdt_address % 8 == 0, 'bad FDT size or alignment')
    fdt = (args.fdt_address, args.fdt_address + total)
    # arm64 may map the FDT using 2 MiB blocks. Avoid sharing these blocks
    # with our no-map ranges even if the blob itself would fit in the gap.
    block_start = fdt[0] & -(2 * MIB)
    block_end = (fdt[1] + 2 * MIB - 1) & -(2 * MIB)
    require(all(block_end <= a or b <= block_start for a, b in fixed),
            'FDT mapping shares a 2 MiB block with a firmware carveout')
    initrd = (initrd_addr('start'), initrd_addr('end'))
    payloads = {}
    if args.wrapper_address is not None:
        # Account for the bytes executed before the inner Linux Image.
        # A plain Image at the aboot address must still fail image_span().
        expected = layout(args.wrapper_address - LOAD_OFFSET)
        require(image[0] == expected.entry, 'wrapper branch misses Image')
        require(fdt[0] == expected.fdt, 'unexpected stock FDT address')
        require(initrd[0] == expected.ramdisk, 'unexpected stock ramdisk address')
        payloads['wrapper'] = (expected.load, expected.entry)
    payloads.update(Image=image, FDT=fdt, initrd=initrd)
    checked = {}
    for label, (lo, hi) in payloads.items():
        require(lo < hi and any(a <= lo and hi <= b for a, b in ram),
                f'{label} empty or outside RAM')
        for other, (a, b) in checked.items():
            require(hi <= a or b <= lo, f'{label} overlaps {other}')
        require(all(hi <= a or b <= lo for a, b in fixed), f'{label} in firmware carveout')
        require(all(hi <= addr or addr + 8 <= lo for addr in slots),
                f'{label} overlaps a release slot')
        for a, b in reserved:
            # A loader may explicitly reserve the FDT or initrd itself.
            if label in ('FDT', 'initrd') and (lo, hi) == (a, b):
                continue
            require(hi <= a or b <= lo, f'{label} overlaps /memreserve/, review ownership')
        checked[label] = (lo, hi)
    window = min(image[0], initrd[0]) & ~((1 << 30) - 1)
    require(max(image[1], initrd[1]) <= window + (32 << 30), 'Image and initrd exceed 32 GiB window')
    return ' '.join(f'{name}=[{lo:#x},{hi:#x})' for name, (lo, hi) in payloads.items())


def check(path, args):
    def read(*params):
        return subprocess.check_output(['fdtget', *params], text=True).strip().split()

    def get(node, key, kind='u'):
        return read('-t', kind, '-d', '', path, node, key)

    def cells(node, key):
        return list(map(int, get(node, key)))

    def active(node):
        return get(node, 'status', 's') in ([], ['ok'], ['okay'])

    def ranges(node):
        reg = cells(node, 'reg')
        require(reg and len(reg) % 4 == 0, 'bad reg on ' + node)
        for i in range(0, len(reg), 4):
            addr = u64(reg[i:i+2])
            yield addr, addr + u64(reg[i+2:i+4])

    require(get('/', 'compatible', 's') == ['xiaomi,ido', 'qcom,msm8939'], 'wrong board')
    require('ranges' in read('-p', path, '/reserved-memory') and not cells('/reserved-memory', 'ranges'),
            'expected identity mapping of reserved-memory')
    for node in ('/', '/reserved-memory'):
        for prop in ('#address-cells', '#size-cells'):
            require(cells(node, prop) == [2], 'unexpected cell count on ' + node)
    fixed = []
    spin = None
    for name in read('-l', path, '/reserved-memory'):
        node = '/reserved-memory/' + name
        if args.lk2nd_spin_base is not None and name.split('@')[0] == 'spin-table':
            # Optional, independently approved page only. lk2nd looks up the
            # node by name even if disabled. Reject duplicates and other owners.
            base = args.lk2nd_spin_base
            require(spin is None and name == f'spin-table@{base:x}' and active(node),
                    'unexpected dedicated spin-table node')
            require(0 < base < 1 << 32 and base % 4096 == 0, 'bad spin-table page alignment')
            spin = (base, base + 4096)
            require(list(ranges(node)) == [spin], 'wrong dedicated spin-table range')
            # Linux 6.1 reserves the header ranges first. A duplicate no-map
            # reservation can fail with -EBUSY in drivers/of/fdt.c.
            require(set(read('-p', path, node)) <= {'reg', 'status', 'phandle', 'linux,phandle'},
                    'review dedicated spin-table properties')
            continue
        if active(node):
            require('no-map' in read('-p', path, node), 'review mapped reservation ' + name)
            fixed.extend(ranges(node))
    require(merge(fixed) == FIXED, 'changed fixed reservations, review the memory map')
    if args.layout_only:
        return 'fixed carveouts only'

    issues = []
    ram = []
    for name in read('-l', path, '/'):
        node = '/' + name
        if get(node, 'device_type', 's') == ['memory'] and active(node):
            ram.extend(ranges(node))
    if not ram or any(lo == hi for lo, hi in ram):
        issues.append('empty RAM or size placeholder')
    ram = merge([(lo, hi) for lo, hi in ram if lo != hi])
    blob = path.read_bytes()
    reserved = list(memreserve(blob))
    merge(reserved)  # Check for overlaps without collapsing adjacent reservations.
    if args.lk2nd_spin_base is not None:
        require(spin is not None, 'missing dedicated spin-table node')
        lo, hi = spin
        require(spin in reserved, 'missing exact spin-table /memreserve/')
        require(any(a <= lo and hi <= b for a, b in ram), 'spin-table page outside RAM')
        require(all(hi <= a or b <= lo for a, b in fixed), 'spin-table page in firmware carveout')
    slots = set()
    seen = set()
    for name in read('-l', path, '/cpus'):
        node = '/cpus/' + name
        if get(node, 'device_type', 's') != ['cpu'] or not active(node):
            continue
        cpu, = cells(node, 'reg')
        require(cpu not in seen and cpu in CPUS, 'unexpected CPU ' + name)
        seen.add(cpu)
        if cpu == args.boot_mpidr and spin is None:
            continue
        require(get(node, 'enable-method', 's') == ['spin-table'], 'review enable-method ' + name)
        release = cells(node, 'cpu-release-addr')
        if not release:
            issues.append(name + ' missing cpu-release-addr')
            continue
        addr = u64(release)
        require(addr and addr % 8 == 0, 'bad release address on ' + name)
        if spin is not None:
            require(addr == spin[0] + 0x88, 'wrong lk2nd 23.1 shared slot on ' + name)
        slots.add(addr)
        for label, regions in [('RAM', ram), ('/memreserve/', reserved)]:
            require(any(a <= addr and addr + 8 <= b for a, b in regions), name + ' outside ' + label)
        require(all(addr + 8 <= a or b <= addr for a, b in fixed), name + ' in firmware carveout')
    require(seen == CPUS and args.boot_mpidr in seen, 'unexpected MPIDRs')
    require(not issues, ', '.join(issues))
    if args.image:
        return 'static placement only ' + check_payloads(args, blob, cells, ram, fixed, reserved, slots)
    return 'DT only, payload placement unchecked. Verify memory, spin code and zeroed slots separately'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dtb', type=Path, nargs='+')
    parser.add_argument('--boot-mpidr', type=lambda s: int(s, 0), default=0x100)
    parser.add_argument('--layout-only', action='store_true', help='check fixed carveouts before loader fixups')
    parser.add_argument('--image', type=Path, help='standalone arm64 Image or Image.gz for Android placement checks')
    parser.add_argument('--kernel-address', type=lambda s: int(s, 0), help='final decompressed Image address')
    parser.add_argument('--wrapper-address', type=lambda s: int(s, 0),
                        help='stock aboot wrapper start, with --kernel-address at the inner Image')
    parser.add_argument('--lk2nd-spin-base', type=lambda s: int(s, 0),
                        help='check a dedicated lk2nd 23.1 spin-table page at this observed address')
    parser.add_argument('--fdt-address', type=lambda s: int(s, 0), help='physical FDT address passed in x0')
    args = parser.parse_args()
    placement = [v is not None for v in (args.image, args.kernel_address, args.fdt_address)]
    specific = args.wrapper_address is not None or args.lk2nd_spin_base is not None
    if (any(placement) or specific) and (not all(placement) or args.layout_only):
        parser.error('use --image, --kernel-address and --fdt-address together without --layout-only')
    failed = False
    for path in args.dtb:
        try:
            print(path.name, 'OK', check(path, args))
        except (ValueError, OSError, EOFError, zlib.error, struct.error, subprocess.CalledProcessError) as error:
            print(path.name, 'STOP', error, file=sys.stderr)
            failed = True
    sys.exit(int(failed))
