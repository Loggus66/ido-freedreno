#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Replay selected stock FDT writes on temporary DTB copies. No firmware execution."""
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile

import libfdt

if not __debug__:
    sys.exit('Run tests without Python optimization')
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'out/kernel')
BOOT = OUT / 'arch/arm64/boot'
REVIEW = runpy.run_path(str(ROOT / 'scripts/check-ido-aboot.py'))
CPUS = (0, 1, 2, 3, 0x100, 0x101, 0x102, 0x103)
# Synthetic records (category, type, start, size). Deliberately skip two.
BANKS = [(14, 1, 0x80000000, 0x40000000), (14, 2, 0x89000000, 0x100000),
         (5, 1, 0x91000000, 0x100000), (14, 1, 0xc0000000, 0x40000000)]


def stock_paths():
    loader = REVIEW['pinned']('emmc_appsboot.mbn',
                              '54a5eea636f6b72b43eda14b1454ce5639b9f9b9394c144fbcd8e12c648862da')
    stock = REVIEW['pinned']('stock-msm8939.dtb',
                             '9eb69a546bb240846d35e01a6c22014b23dcfcc476f9308f286f6d8aa7e852b0')

    def immediate(pos, op):
        return REVIEW['ins'](loader, pos, op).operands[-1].imm

    # Compare the DDR-base selector with the narrower memory export loop.
    assert immediate(0xbb94, 'cmp') == immediate(0x8e44, 'cmp') == 14
    assert immediate(0xbb98, 'cmpne') == 5
    assert immediate(0xbb88, 'cmp') == immediate(0x8e50, 'cmp') == 1
    assert immediate(0xd220, 'movw') == 402
    assert immediate(0xd24c, 'cmp') == 1 and immediate(0xd258, 'cmp') == 0
    assert immediate(0x1e1e8, 'bne') == 0x1e330
    assert immediate(0x32ed8, 'cmp') == ord('@')
    for pos, target in [(0x8e08, 0xd210), (0x8e3c, 0xd314), (0x8e78, 0x1e1a8),
                        (0x1e1dc, 0xd3a0), (0x1e340, 0x332d8), (0x1e360, 0x331ec),
                        (0x1e3b0, 0x331ec), (0x1e318, 0x33c00), (0x1e44c, 0x33c00),
                        (0x1e494, 0x33d14), (0x1e538, 0x33d14), (0x1e244, 0x33d14),
                        (0x1e588, 0x33d14), (0x1e2a0, 0x33d14), (0x1e6f0, 0x33f7c),
                        (0x1e708, 0x332d8), (0x1e718, 0x8de4), (0x1e730, 0x332d8),
                        (0x1e768, 0x33e44), (0x1e7b8, 0x33c00), (0x1e800, 0x33c00),
                        (0x1e858, 0x33c00), (0x1e878, 0x342d8)]:
        assert immediate(pos, 'bl') == target, hex(pos)
    assert not any(key in loader for key in (b'cpu-release-addr', b'spin-table', b'/cpus'))
    tree = libfdt.Fdt(stock)
    for cpu in CPUS:
        node = tree.path_offset(f'/cpus/cpu@{cpu:x}')
        assert tree.getprop(node, 'enable-method').as_str() == 'qcom,arm-cortex-acc'
    pad = immediate(0x1e6ec, 'add')
    assert pad == 1024
    return pad


def replay(blob, version, records, cmdline, pad):
    """Model the observed normal path on our fresh 2+2 tree, not the SMEM reader."""
    assert version in (0, 1)
    dt = libfdt.Fdt(blob)
    dt.resize(dt.totalsize() + pad)
    mem = dt.path_offset('/memory')
    assert dt.get_name(mem) == 'memory@80000000'
    assert dt.getprop(mem, 'reg') == struct.pack('>QQ', 0x80000000, 0)
    assert all(dt.getprop(0, key).as_uint32() == 2 for key in ('#address-cells', '#size-cells'))
    first = True
    for category, kind, start, size in records:
        if category != 14 or kind != 1:
            continue
        cells = (start >> 32, start & 0xffffffff, size >> 32, size & 0xffffffff)
        for word in cells if version == 1 else cells[1::2]:
            if first:
                dt.setprop_u32(mem, 'reg', word)
                first = False
            else:
                libfdt.check_err(libfdt.fdt_appendprop_u32(dt._fdt, mem, 'reg', word))
    chosen = dt.path_offset('/chosen')
    assert not dt.hasprop(chosen, 'bootargs')
    dt.setprop_str(chosen, 'bootargs', cmdline)
    dt.setprop_u32(chosen, 'linux,initrd-start', 0x82000000)
    dt.setprop_u32(chosen, 'linux,initrd-end', 0x82800000)
    dt.setprop_u32(chosen, 'pureason', 0)
    dt.pack()
    return dt


def check(dt, path, reason=None):
    path.write_bytes(dt.as_bytearray())
    result = subprocess.run([sys.executable, ROOT / 'scripts/check-ido-handoff.py',
                             '--image', BOOT / 'Image', '--wrapper-address', '0x80080000',
                             '--kernel-address', '0x80200000', '--fdt-address', '0x81e00000',
                             '--boot-mpidr', '0x100', path], text=True, capture_output=True)
    if reason is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode == 1 and reason in result.stderr, result.stderr
    return result.stderr


def positive_control(dt):
    # Synthetic reserved page only. Never transfer this address to a source DT.
    dt.resize(dt.totalsize() + 1024)
    libfdt.check_err(libfdt.fdt_add_mem_rsv(dt._fdt, 0x81000000, 4096))
    for cpu in CPUS:
        if cpu != 0x100:
            dt.setprop_u64(dt.path_offset(f'/cpus/cpu@{cpu:x}'), 'cpu-release-addr', 0x81000088)
    dt.pack()


def main():
    pad = stock_paths()
    files = sorted((BOOT / 'dts/qcom').glob('msm8939-xiaomi-ido-*.dtb'))
    assert len(files) == 6
    integration = runpy.run_path(str(ROOT / 'scripts/test-ido-integration.py'))
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tree:
        integration['prepare_device'](Path(tree))
        cmdline, diagnostic = [' '.join(integration['make_records'](Path(tree), 'true', early)['CMD'])
                               for early in (False, True)]
        assert diagnostic == cmdline + ' earlycon'
    expected = struct.pack('>4Q', 0x80000000, 0x40000000, 0xc0000000, 0x40000000)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'modeled.dtb'
        for file in files:
            blob = file.read_bytes()
            dt = replay(blob, 1, BANKS, cmdline, pad)
            assert dt.getprop(dt.path_offset('/memory'), 'reg') == expected
            assert dt.num_mem_rsv() == 0
            errors = check(dt, path, 'missing cpu-release-addr')
            assert errors.count('missing cpu-release-addr') == 7 and 'RAM' not in errors
            print(file.name, 'v1 growth', dt.totalsize()-len(blob), 'bytes, 7 missing slots')
            early = replay(blob, 1, BANKS, diagnostic, pad)
            assert early.getprop(early.path_offset('/chosen'), 'bootargs').as_str() == diagnostic
            assert early.getprop(early.path_offset('/chosen'), 'stdout-path').as_str() == 'serial0:115200n8'
            print('  earlycon growth', early.totalsize()-len(blob), 'bytes')
            positive_control(dt)
            check(dt, path)
        check(replay(blob, 0, BANKS[:1], cmdline, pad), path, 'bad reg on /memory')
        # Two v0 banks happen to fill a 2+2 tuple. Length alone cannot detect
        # the bogus 64-bit address. Isolate that case from the missing slots.
        legacy = replay(blob, 0, BANKS, cmdline, pad)
        assert legacy.getprop(legacy.path_offset('/memory'), 'reg') == struct.pack(
            '>4I', 0x80000000, 0x40000000, 0xc0000000, 0x40000000)
        positive_control(legacy)
        check(legacy, path, 'invalid range')
        check(replay(blob, 1, BANKS[1:3], cmdline, pad), path, 'empty RAM or size placeholder')
        try:
            replay(blob, 1, BANKS, 'x' * pad, pad)
        except libfdt.FdtException as exc:
            assert exc.err == -libfdt.NOSPACE
        else:
            raise AssertionError('oversized bootargs unexpectedly fit')
    print('Synthetic v1 controls passed. Both v0 layouts, no usable bank and over-budget writes rejected.')


if __name__ == '__main__':
    main()
