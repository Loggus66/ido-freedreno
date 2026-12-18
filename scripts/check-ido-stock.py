#!/usr/bin/env python3
"""Verify selected byte ranges of the ido MIUI recovery ZIP. Never run its contents."""
import argparse
import base64
import hashlib
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work/k10'
URL = ('https://cdnorg.d.miui.com/V9.6.1.0.LAIMIFD/'
       'miui_HM3Global_V9.6.1.0.LAIMIFD_1554942108_5.1.zip')
TOTAL = 1005131406
TAIL = 1005065870
# Inclusive HTTP bounds. Pin the compressed ranges before parsing or inflating.
PARTS = {
    'cdnorg.d.miui.com.tail': (TAIL, TOTAL - 1, '151cacf8150d0a78a4e6babdbcb57cf57c898c94665be204f167f49dbfdb777f'),
    'metadata.part': (50, 234, 'c22e8e0ea1cae6a632778d00dfd13ee4e0eff7a4bac65239bc59bcabc1a44507'),
    'script.part': (240339, 241021, 'e31796b7248aeddce99d3efa1effd4a6cd2f0a4d9a55dead6ff219bd9bac6816'),
    'loader.part': (40084961, 40295800, '6d082adfbe959c2b3876ed39e93a676243a5d140ebe92595d83930cb4dbf33de'),
    'boot.part': (306491, 9200956, 'aff722a4bfd82d2ba6a8c7fb4d4e4a72e32fe3356282ece4ae4792df4a727b80'),
}


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def parts(fetch):
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, (start, end, digest) in PARTS.items():
        dest = CACHE / name
        if not dest.exists() and fetch:
            data = subprocess.check_output([
                'curl', '-q', '--proto', '=https', '-fsSL', '--max-time', '120',
                '--max-filesize', str(end - start + 1), '--range', f'{start}-{end}', URL])
            require(hashlib.sha256(data).hexdigest() == digest, f'unexpected response for {name}')
            with dest.open('xb') as out:
                out.write(data)
        require(dest.exists(), f'{name} missing. Use --fetch to retrieve the pinned ranges.')
        require(hashlib.sha256(dest.read_bytes()).hexdigest() == digest, f'changed {dest}')


def verify_digest(data, prefix, payload):
    # Legacy Android JAR signing uses SHA-1. Independent SHA-256 pins are above.
    digest = base64.b64encode(hashlib.sha1(payload).digest())
    require(prefix + digest + b'\r\n' in data, f'JAR digest mismatch for {prefix!r}')


def verify_manifest(archive):
    manifest = archive.read('META-INF/MANIFEST.MF')
    sf = archive.read('META-INF/CERT.SF')
    with tempfile.TemporaryDirectory(dir=CACHE) as directory:
        tmp = Path(directory)
        (tmp / 'CERT.SF').write_bytes(sf)
        subprocess.run(['openssl', 'cms', '-verify', '-binary', '-inform', 'DER', '-noverify',
                        '-content', tmp / 'CERT.SF', '-signer', tmp / 'signer.pem'],
                       input=archive.read('META-INF/CERT.RSA'), stdout=subprocess.DEVNULL, check=True)

        def der(pem):
            return subprocess.check_output(['openssl', 'x509', '-outform', 'DER'], input=pem)

        signer = der((tmp / 'signer.pem').read_bytes())
        require(signer == der(archive.read('META-INF/com/android/otacert')), 'signer differs from otacert')
        print('Package signer SHA256 (no external trust check)', hashlib.sha256(signer).hexdigest())
    verify_digest(sf, b'SHA1-Digest-Manifest: ', manifest)
    return manifest


def entry(archive, manifest, part, name):
    info = archive.getinfo(name)
    # zipfile treats the tail as a standalone ZIP and rebases offsets by -TAIL.
    require(info.header_offset + TAIL == PARTS[part][0], 'central directory offset mismatch')
    data = (CACHE / part).read_bytes()
    magic, _, _, method, _, _, _, _, _, n, extra = struct.unpack_from('<4s5H3I2H', data)
    require(magic == b'PK\x03\x04' and method == info.compress_type == 8, 'bad ZIP header')
    require(data[30:30+n] == name.encode(), 'bad ZIP member name')
    content = zlib.decompress(data[30+n+extra:][:info.compress_size], -15)
    require(len(content) == info.file_size and zlib.crc32(content) == info.CRC, 'bad ZIP CRC or size')
    verify_digest(manifest, b'Name: ' + name.encode() + b'\r\nSHA1-Digest: ', content)
    print(name, len(content), hashlib.sha256(content).hexdigest())
    return content


def save(name, data):
    dest = CACHE / name
    if dest.exists():
        require(dest.read_bytes() == data, f'refusing to overwrite {dest}')
    else:
        with dest.open('xb') as out:
            out.write(data)
    return dest


def compare_panels(loader, boot):
    require(boot[:8] == b'ANDROID!', 'bad boot header')
    size, addr, rdsize, rdaddr, second, _, tags, page, dt_size = struct.unpack_from('<9I', boot, 8)
    print(f'Header only: kernel={addr:#x} ramdisk={rdaddr:#x} tags={tags:#x} page={page}')
    offset = page + sum((n + page - 1) // page * page for n in (size, rdsize, second))
    table = boot[offset:offset + dt_size]
    magic, version, count = struct.unpack_from('<4sII', table)
    require((magic, version, count) == (b'QCDT', 3, 30), 'unexpected QCDT')
    rows = list(struct.iter_unpack('<10I', table[12:12 + 40 * count]))
    ids = {(soc, board, 11, 0x30000) for soc in (239, 241, 263) for board in (0x1000b, 0x2000b)}
    matches = [r for r in rows if r[:4] in ids]
    require(len(matches) == len(ids) and {r[:4] for r in matches} == ids, 'unexpected board keys')
    (start, span), = {r[-2:] for r in matches}
    magic, length = struct.unpack_from('>II', table, start)
    require(magic == 0xd00dfeed and length <= span <= len(table) - start, 'bad FDT')
    blob = table[start:start + length]
    dtb = save('stock-msm8939.dtb', blob)
    print(f'QCDT at {offset:#x}, {len(matches)}/{count} matching rows, FDT +{start:#x}',
          hashlib.sha256(blob).hexdigest())
    panel = runpy.run_path(str(ROOT / 'scripts/ido-panels.py'))
    for profile in panel['panels']():
        name = profile['node']
        pos = loader.find(name.encode() + b'\x00')
        print(name, f'aboot file offset {pos:#x}' if pos >= 0 else 'literal absent')
        for phase in ('on', 'off'):
            result = subprocess.check_output(['fdtget', '-t', 'bx', dtb, panel['MDP'] + '/' + name,
                                              panel['PREFIX'] + phase + '-command'], text=True)
            actual = list(panel['commands'](bytes(int(x, 16) for x in result.split())))
            if actual != profile[phase]:
                require(len(actual) == len(profile[phase]), 'packet count changed')
                for i, (stock, ref) in enumerate(zip(actual, profile[phase])):
                    if stock != ref:
                        print(' ', phase, i, 'stock', stock, 'input', ref)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing ranges only (9.17 MB)')
    parts(parser.parse_args().fetch)
    with zipfile.ZipFile(CACHE / 'cdnorg.d.miui.com.tail') as archive:
        manifest = verify_manifest(archive)
        meta = entry(archive, manifest, 'metadata.part', 'META-INF/com/android/metadata')
        require(b'pre-device=ido' in meta.splitlines() and b'V9.6.1.0.LAIMIFD' in meta, 'wrong release')
        script = entry(archive, manifest, 'script.part', 'META-INF/com/google/android/updater-script')
        for part in ('aboot', 'abootbak'):
            line = f'package_extract_file("firmware-update/emmc_appsboot.mbn", "/dev/block/bootdevice/by-name/{part}");'
            require(line.encode() in script.splitlines(), 'missing partition mapping')
        loader = entry(archive, manifest, 'loader.part', 'firmware-update/emmc_appsboot.mbn')
        boot = entry(archive, manifest, 'boot.part', 'boot.img')
    save('emmc_appsboot.mbn', loader)
    save('boot.img', boot)
    compare_panels(loader, boot)


if __name__ == '__main__':
    main()
