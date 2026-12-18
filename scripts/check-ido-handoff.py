#!/usr/bin/env python3
"""Check static ido carveouts and the ARM64 spin-table DT handoff offline."""
import argparse
from pathlib import Path
import struct
import subprocess
import sys

# Exclusive ends. See evidence/STAGE1.md for source and limits.
FIXED = [(0x83000000, 0x85000000), (0x86000000, 0x8dd00000), (0xdfe00000, 0xe0000000)]
CPUS = {cluster + core for cluster in (0, 0x100) for core in range(4)}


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
    for node in ('/', '/reserved-memory'):
        for prop in ('#address-cells', '#size-cells'):
            require(cells(node, prop) == [2], 'unexpected cell count on ' + node)
    fixed = []
    for name in read('-l', path, '/reserved-memory'):
        node = '/reserved-memory/' + name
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
    reserved = merge(memreserve(path.read_bytes()))
    seen = set()
    for name in read('-l', path, '/cpus'):
        node = '/cpus/' + name
        if get(node, 'device_type', 's') != ['cpu'] or not active(node):
            continue
        cpu, = cells(node, 'reg')
        require(cpu not in seen and cpu in CPUS, 'unexpected CPU ' + name)
        seen.add(cpu)
        if cpu == args.boot_mpidr:
            continue
        require(get(node, 'enable-method', 's') == ['spin-table'], 'review enable-method ' + name)
        release = cells(node, 'cpu-release-addr')
        if not release:
            issues.append(name + ' missing cpu-release-addr')
            continue
        addr = u64(release)
        require(addr and addr % 8 == 0, 'bad release address on ' + name)
        for label, regions in [('RAM', ram), ('/memreserve/', reserved)]:
            require(any(a <= addr and addr + 8 <= b for a, b in regions), name + ' outside ' + label)
        require(all(addr + 8 <= a or b <= addr for a, b in fixed), name + ' in firmware carveout')
    require(seen == CPUS and args.boot_mpidr in seen, 'unexpected MPIDRs')
    require(not issues, ', '.join(issues))
    return 'static DT checks only, verify actual memory, spin code and zeroed slots separately'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dtb', type=Path, nargs='+')
    parser.add_argument('--boot-mpidr', type=lambda s: int(s, 0), default=0x100)
    parser.add_argument('--layout-only', action='store_true', help='check fixed carveouts before loader fixups')
    args = parser.parse_args()
    failed = False
    for path in args.dtb:
        try:
            print(path.name, 'OK', check(path, args))
        except (ValueError, OSError, struct.error, subprocess.CalledProcessError) as error:
            print(path.name, 'STOP', error, file=sys.stderr)
            failed = True
    sys.exit(int(failed))
