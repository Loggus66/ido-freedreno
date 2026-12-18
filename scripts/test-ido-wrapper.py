#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise the ido wrapper against real kernel outputs and synthetic Android headers."""
import gzip
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from ido_wrapper import boot_payload, layout, verify_payload, wrap

if not __debug__:
    sys.exit('Run tests without Python optimization')

packer = Path(__file__).with_name('pack-ido-aboot.py')
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'out/kernel')
kernel = out / 'arch/arm64/boot'
image = (kernel / 'Image').read_bytes()
size, = struct.unpack_from('<Q', image, 16)
prefix = 'msm8939-xiaomi-ido-'
trees = sorted((kernel / 'dts/qcom').glob(prefix + '*.dtb'))
assert len(trees) == 6


def reject(reason, func, *args):
    try:
        func(*args)
    except (ValueError, zlib.error) as error:
        assert reason in str(error), error
    else:
        raise AssertionError(f'missed {reason}')


def run(panel, base, *args, error=None):
    command = [sys.executable, packer, '--kernel-out', out, '--panel', panel,
               '--ram-base', hex(base), *args]
    result = subprocess.run(command, capture_output=True, text=True)
    if error:
        assert result.returncode and error in result.stderr, result
    else:
        assert not result.returncode, result


def synthetic(payload, ramdisk=4096):
    header = struct.pack('<8s9I', b'ANDROID!', len(payload), 0x80008000,
                         ramdisk, 0x82000000, 0, 0, 0x80000100, 2048, 0)
    return header.ljust(2048, b'\0') + payload + bytes(-len(payload) % 2048 + ramdisk)


def inspect(payload, dtb, base, padding):
    stream = zlib.decompressobj(31)
    raw = stream.decompress(payload)
    assert stream.eof and stream.unused_data == dtb
    assert raw[padding:] == image and raw[64:padding] == bytes(padding-64)
    load = base + 0x80000
    assert (load + padding) == 0x80200000
    assert (load + padding + size) <= base + 0x1e00000
    assert struct.unpack_from('<QQQ', raw, 8) == (load - 0x80000000, padding + size, 10)
    assert raw[32:64] == bytes(24) + b'ARM\x64' + bytes(4)
    return raw


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    base = 0x80000000
    for dtb in trees:
        panel = dtb.stem[len(prefix):]
        dest = root / panel
        run(panel, base, '--output', dest)
        payload = dest.read_bytes()
        raw = inspect(payload, dtb.read_bytes(), base, 0x180000)
        assert raw == wrap(image, layout(base))
        print(panel, 'OK')
    run(panel, base, '--output', dest, error='File exists')
    assert dest.read_bytes() == payload
    run(panel, base, '--output', root / 'repeat')
    assert (root / 'repeat').read_bytes() == payload
    run(panel, 0x80100000, '--output', root / 'odd')
    odd = inspect((root / 'odd').read_bytes(), dtb.read_bytes(), 0x80100000, 0x80000)

    # Independently assemble the instructions for both possible residues.
    for expected, gap in [(raw, 0x180000), (odd, 0x80000)]:
        obj, code = root / 'test.o', root / 'text'
        subprocess.run(['aarch64-linux-gnu-as', '-o', obj, '-'], text=True, check=True,
                       input=f'.text\nb inner\nnop\n.org {gap}\ninner:\n')
        subprocess.run(['aarch64-linux-gnu-objcopy', '-O', 'binary', '-j', '.text', obj, code],
                       check=True)
        assert code.read_bytes()[:8] == expected[:8]
    print('Both branches match GNU as. Deterministic output, no overwrite.')

    boot = root / 'boot.img'
    boot.write_bytes(synthetic(payload))
    run(panel, base, '--verify-boot', boot)
    run(trees[0].stem[len(prefix):], base, '--verify-boot', boot, error='unexpected data after gzip')
    run(panel, 0x80100000, '--verify-boot', boot, error='gzip differs')
    run(panel, base+1, '--output', root / 'bad', error='MiB-aligned')
    run('unknown', base, '--output', root / 'bad', error='invalid choice')
    assert not (root / 'bad').exists()

    addresses = layout(base)
    reject('before splash', layout, 0x81000000)
    reject('raw arm64', wrap, bytes(64), addresses)
    for position, field, reason in [(8, 0x80000, 'text_offset'), (16, 0x2000000, 'overlaps FDT'),
                                    (16, 0, 'invalid Image size'), (24, 11, 'Image flags')]:
        bad = bytearray(image[:64])
        struct.pack_into('<Q', bad, position, field)
        reject(reason, wrap, bad, addresses)
    reject('unexpected data', verify_payload, payload + dtb.read_bytes(), raw, dtb.read_bytes())
    reject('unexpected data', verify_payload, payload[:-1], raw, dtb.read_bytes())
    compressed = bytearray(payload[:-dtb.stat().st_size])
    compressed[-8] ^= 1
    reject('incorrect data check', verify_payload, compressed, raw, b'')
    reject('gzip differs', verify_payload, gzip.compress(raw[4:]), raw, b'')
    for field in (24, 36, 40):
        bad = bytearray(boot.read_bytes())
        struct.pack_into('<I', bad, field, 1)
        reject('dt_size zero', boot_payload, bad, addresses)
    reject('truncated', boot_payload, boot.read_bytes()[:-1], addresses)
    reject('ramdisk overlaps splash', boot_payload, synthetic(payload, 0x1000800), addresses)
    print('Synthetic v0 boot check and negative cases OK. No target execution.')
