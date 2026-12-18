# SPDX-License-Identifier: GPL-2.0-only
"""Placement for the reviewed ido V9.6.1.0.LAIMIFD ARM64 path (evidence/ABOOT.md)."""
from dataclasses import dataclass
import struct
import zlib

MIB = 1 << 20
ALIGN = 2 * MIB
LOAD_OFFSET = 0x80000
SPLASH = 0x83000000
PAGE = 2048
PARTITION = 32 * MIB
MAGIC = b'ARM\x64'


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Layout:
    load: int
    entry: int
    fdt: int
    ramdisk: int

    @property
    def prefix(self):
        return self.entry - self.load


def layout(base):
    require(base >= 0x80000000 and base % MIB == 0, 'expected a MiB-aligned ido RAM base')
    load = base + LOAD_OFFSET
    entry = (load + ALIGN - 1) & -ALIGN
    fdt = base + 0x1e00000
    ramdisk = base + 0x2000000
    require(ramdisk < SPLASH, 'no room for ramdisk before splash')
    return Layout(load, entry, fdt, ramdisk)


def wrap(image, addresses):
    require(len(image) >= 64 and image[56:60] == MAGIC, 'expected a raw arm64 Image')
    offset, size, flags = struct.unpack_from('<QQQ', image, 8)
    require(offset == 0 and flags == 0xa, 'expected zero text_offset and ido 6.1 Image flags')
    require(64 <= len(image) <= size, 'invalid Image size or appended data')
    require(addresses.entry + size <= addresses.fdt, 'effective Image overlaps FDT')
    # A64 B imm26, relative to this instruction in units of four bytes.
    # No link register write, stack, memory copy or change to x0..x3.
    prefix = addresses.prefix
    require(64 <= prefix < ALIGN and prefix % 4 == 0, 'invalid branch distance')
    branch = 0x14000000 | (prefix >> 2)
    header = struct.pack('<IIQQQ24x4s4x', branch, 0xd503201f, addresses.load % ALIGN,
                         prefix + size, flags, MAGIC)
    return header.ljust(prefix, b'\0') + image


def verify_payload(payload, expected, dtb):
    stream = zlib.decompressobj(31)
    decoded = stream.decompress(payload, len(expected) + 1)
    require(stream.eof and decoded == expected, 'gzip differs from expected uncompressed image')
    require(stream.unused_data == dtb, 'unexpected data after gzip, check DTB selection')


def boot_payload(boot, addresses):
    """Only legacy ANDROID! v0 with appended DTB and the ido board page size."""
    require(PAGE <= len(boot) <= PARTITION and boot[:8] == b'ANDROID!', 'bad boot header or size')
    kernel, _, ramdisk, _, second, _, _, page, dt = struct.unpack_from('<9I', boot, 8)
    require(page == PAGE and not second and not dt, 'expected page 2048, no second and dt_size zero')
    require(kernel and ramdisk, 'missing kernel or ramdisk')

    def padded(n):
        return (n + PAGE - 1) & -PAGE

    require(PAGE + padded(kernel) + padded(ramdisk) <= len(boot), 'truncated boot payloads')
    require(addresses.ramdisk + padded(ramdisk) <= SPLASH, 'ramdisk overlaps splash')
    return boot[PAGE:PAGE+kernel]
