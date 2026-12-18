#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Pack a single ido prebuilt or check its placement in an Android v0 boot image."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import zlib

from ido_wrapper import PARTITION, boot_payload, layout, require, verify_payload, wrap

ROOT = Path(__file__).resolve().parents[1]
DTS = ROOT / 'linux-overlay/arch/arm64/boot/dts/qcom'
PREFIX = 'msm8939-xiaomi-ido-'
PANEL = '/soc@0/display-subsystem@1a00000/dsi@1a98000/panel@0'


def read_dtb(path, panel, addresses):
    def get(node, prop, kind='s'):
        return subprocess.check_output(['fdtget', '-t', kind, path, node, prop], text=True).split()

    data = path.read_bytes()
    require(40 <= len(data) <= addresses.ramdisk - addresses.fdt and
            struct.unpack_from('>II', data) == (0xd00dfeed, len(data)), 'invalid single DTB')
    require(get('/', 'compatible') == ['xiaomi,ido', 'qcom,msm8939'] and
            get(PANEL, 'compatible') == ['xiaomi,ido-' + panel], 'wrong board or panel')
    require(get('/', 'qcom,board-id', 'x') == '1000b b 2000b b'.split() and
            get('/', 'qcom,msm-id', 'x') == 'ef 30000 f1 30000 107 30000'.split(),
            'unexpected ido board keys')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernel-out', type=Path, default=ROOT / 'out/kernel')
    parser.add_argument('--ram-base', type=lambda v: int(v, 0), required=True,
                        help='SMEM RAM base for the reviewed loader, not kernel_addr')
    parser.add_argument('--panel', required=True,
                        choices=sorted(f.stem[len(PREFIX):] for f in DTS.glob(PREFIX + '*.dts')))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output', type=Path, help='new prebuilt path, never overwritten')
    mode.add_argument('--verify-boot', type=Path, help='check an existing Android boot.img')
    args = parser.parse_args()
    addresses = layout(args.ram_base)
    kernel = args.kernel_out / 'arch/arm64/boot'
    dtb = read_dtb(kernel / 'dts/qcom' / (PREFIX + args.panel + '.dtb'), args.panel, addresses)
    image = (kernel / 'Image').read_bytes()
    wrapped = wrap(image, addresses)
    # Rule out stale, truncated or already concatenated input from a staging directory.
    verify_payload((kernel / 'Image.gz').read_bytes(), image, b'')
    if args.output:
        payload = gzip.compress(wrapped, compresslevel=9, mtime=0) + dtb
    else:
        require(args.verify_boot.stat().st_size <= PARTITION, 'boot.img exceeds partition')
        payload = boot_payload(args.verify_boot.read_bytes(), addresses)
    verify_payload(payload, wrapped, dtb)
    if args.output:
        with args.output.open('xb') as dest:
            dest.write(payload)
    print(f'panel={args.panel} base={args.ram_base:#x} wrapper={addresses.load:#x} '
          f'prefix={addresses.prefix:#x} Image={addresses.entry:#x} '
          f'FDT={addresses.fdt:#x} ramdisk={addresses.ramdisk:#x}')
    for name, data in [('Image', image), ('DTB', dtb), ('kernel payload', payload)]:
        print(hashlib.sha256(data).hexdigest(), len(data), name)
    print('Static packaging only. Check actual loader, board, memory and CPU handoff separately.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zlib.error, subprocess.CalledProcessError) as error:
        sys.exit(f'STOP: {error}')
