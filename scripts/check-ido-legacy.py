#!/usr/bin/env python3
"""Inventory surviving Android display dependencies. A matched risk stays open."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import runpy
import subprocess as sp
import sys
import tempfile
import xml.etree.ElementTree as ET

from ido_refs import pinned_files

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work/a06'
SRC = ROOT / 'inputs/lineageos'
BLOBS = ROOT / 'inputs/vendor/xiaomi/ido/proprietary'
LIVE = 'vendor.lineage.livedisplay@2.0-service-sysfs'
LIGHT = 'android.hardware.light@2.0-service.aw2013'
if not __debug__:
    sys.exit('Run tests without Python optimization')


def memtrack(tmp):
    backend = SRC / 'hardware/qcom/display/msm8909/libmemtrack'
    output = tmp / 'memtrack'
    sp.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-Wl,--wrap=fopen',
            '-I', SRC / 'hardware/libhardware/include', '-I', SRC / 'system/core/libcutils/include',
            '-I', SRC / 'system/core/libsystem/include', ROOT / 'tests/ido-memtrack.c',
            backend / 'kgsl.c', backend / 'memtrack_msm.c', '-o', output], check=True)
    sp.run([output], check=True)


def check_rc(tmp, common, refs):
    etc = tmp / common / 'rootdir/etc'
    rc = (etc / 'init.qcom.rc').read_text()
    assert '/sys/class/leds/lcd-backlight/trigger' in rc
    assert 'on boot && property:ro.hardware.egl=mesa\n    restorecon_recursive /dev/dri' in rc
    nodes = re.findall(r'(?m)^    (chmod 0664|chown system graphics) /sys/class/graphics/fb0/(\w+)$', rc)
    assert sorted(nodes) == sorted((cmd, key) for cmd in ('chmod 0664', 'chown system graphics')
                                   for key in ('dyn_pu', 'dynamic_fps', 'idle_time', 'mode', 'modes'))
    assert 'import /vendor/etc/init/hw/init.${ro.hardware}.rc' in refs['init.rc']
    for name in ('ppd', 'perfd'):
        block = re.search(rf'(?m)^service {name} .+\n(?:[ \t].*\n)+', rc)[0]
        assert '    disabled\n' in block
        if name == 'ppd':
            assert '/system/vendor/bin/mm-pp-daemon' in block and 'socket pps stream' in block
    scripts = [p.read_text() for p in etc.iterdir() if p.suffix in ('.rc', '.sh')]
    scripts += [s for n, s in refs.items() if n.endswith(('.rc', '.sh'))]
    for script in scripts:
        assert not re.search(r'(?m)^\s*(?:(?:start|restart|enable)|setprop ctl\.(?:start|restart))\s+ppd\b',
                             script)
    post = refs['init.qcom.post_boot.sh']
    assert 'target=`getprop ro.board.platform`' in post
    branches = [part.split(')', 1)[0].strip() for part in post.split('case "$target" in')[1:]
                if '/sys/class/graphics/fb0/' in part]
    assert branches == ['"msm8952"', '"sdm660"'], branches
    vendor = (etc / 'ueventd.qcom.rc').read_text()
    assert len(re.findall(r'(?m)^/dev/kgsl\S*\s+0666', vendor)) == 4
    for path, mode in [('/dev/dri/card0', '0660'), ('/dev/dri/renderD128', '0666')]:
        assert re.search(rf'(?m)^{path}\s+{mode}\s+', vendor)
    policy = tmp / common / 'sepolicy'
    assert (policy / 'untrusted_app_29.te').read_text().count(' sysfs_kgsl:') == 4
    assert '/sys/devices/virtual/graphics/fb0/idle_time' in (policy / 'file_contexts').read_text()
    assert '/dev/dri/*' in refs['ueventd.rc']
    print('Shared rc: 10 fb0 actions, LED trigger, 4 KGSL rules, disabled ppd, no direct ppd start found')


def products(tmp, refs, vendor_paths):
    make = runpy.run_path(str(ROOT / 'scripts/test-ido-integration.py'))
    make['prepare_device'](tmp)
    common = make['COMMON']
    check_rc(tmp, common, refs)
    for choice in ('false', 'true'):
        result = make['make_records'](tmp, choice)
        packages = result['PKG']
        assert result['DEVICE'] == ['msm8916', 'true', common + '/manifest.xml', 'libinit_ido']
        for name in ('memtrack.msm8916', 'android.hardware.memtrack@1.0-impl',
                     'android.hardware.memtrack@1.0-service', LIVE, LIGHT, 'libqcompostprocbundle'):
            assert packages.count(name) == 1, name
        assert 'vendor.lineage.livedisplay@2.0-service-legacymm' not in packages
        assert {'debug.enable.sglscale=1', 'debug.mdpcomp.idletime=600',
                'persist.hwc.mdpcomp.enable=true', 'persist.hwc.ptor.enable=true'} <= set(result['PROP'])
        for path in vendor_paths:
            pair = 'vendor/xiaomi/ido/proprietary/' + path + ':' + path
            assert result['FILE'].count(pair) == 1, pair
        print('IDO_FREEDRENO=' + choice, len(vendor_paths), 'shared vendor copies, memtrack, LiveDisplay, ION')
    manifest = ET.parse(tmp / common / 'manifest.xml')
    for api, iface in [('android.hardware.memtrack', 'IMemtrack'),
                       ('vendor.lineage.livedisplay', 'IDisplayColorCalibration')]:
        hal, = [h for h in manifest.findall('hal') if h.findtext('name') == api]
        assert hal.findtext('interface/name') == iface and hal.findtext('interface/instance') == 'default'
    assert LIVE in refs['Android.bp'] and 'class hal' in refs[LIVE + '.rc']
    assert 'DisplayColorCalibration::isSupported()' in refs['service.cpp']
    assert '/sys/class/graphics/fb0/rgb' in refs['DisplayColorCalibration.cpp']
    assert 'access(kFileRgb, R_OK | W_OK)' in refs['DisplayColorCalibration.cpp']
    assert 'device/xiaomi/ido/full_ido.mk' in refs['lineage_ido.mk']
    assert 'device/xiaomi/ido/device.mk' in refs['full_ido.mk']
    assert 'vendor.lineage.livedisplay' not in refs['compatibility_matrix.xml']
    assert 'property_override("ro.config.avoid_gfx_accel", "true")' in refs['init_ido.cpp']
    assert LIGHT not in refs['light.bp']
    assert 'hw_get_module(MEMTRACK_HARDWARE_MODULE_ID' in refs['Memtrack.cpp']
    assert 'MemtrackStatus::SUCCESS, records' in refs['Memtrack.cpp']


def arm64_calls(path, start, end, markers):
    dump = sp.check_output(['aarch64-linux-gnu-objdump', '-d', f'--start-address={start}',
                            f'--stop-address={end}', path], text=True)
    instructions = ' '.join(dump.split())
    for marker in markers:
        assert marker in instructions, marker


def graphics():
    sp.run([sys.executable, ROOT / 'scripts/check-graphics-elf.py'], check=True)
    with (ROOT / 'manifests/GRAPHICS-BLOBS.tsv').open() as manifest:
        entries = {row['path']: row['dt_needed'].split(',') for row in csv.DictReader(manifest, delimiter='\t')
                   if '/egl/' not in row['path'] and row['path'].endswith('.so')}
    for abi in ('lib', 'lib64'):
        prefix = f'vendor/{abi}/'
        direct = {p.split('/')[-1] for p, needs in entries.items()
                  if p.startswith(prefix) and 'libgsl.so' in needs}
        assert direct == {'libC2D2.so', 'libCB.so', 'libadreno_utils.so', 'libc2d30-a4xx.so',
                          'libllvm-glnext.so', 'librs_adreno.so', 'libsc-a3xx.so'} | (
                              {'libOpenCL.so'} if abi == 'lib' else set())
        assert 'librs_adreno.so' in entries[prefix + 'libRSDriver_adreno.so']
        assert b'/dev/kgsl-3d0' in (BLOBS / prefix / 'libgsl.so').read_bytes()
        assert b'/sys/class/kgsl/kgsl-3d0/gpuclk' in (BLOBS / prefix / 'libCB.so').read_bytes()
        scale = (BLOBS / prefix / 'libscale.so').read_bytes()
        assert b'/sys/class/graphics/fb0/mdp/caps' in scale and b'debug.enable.sglscale' in scale
        print(abi, len(direct), 'retained libraries directly need libgsl')
    # File offsets below are for the hash-checked ELF64 inputs only.
    gsl = BLOBS / 'vendor/lib64/libgsl.so'
    assert gsl.read_bytes()[0x104380:].startswith(b'/dev/kgsl-3d0\0')
    arm64_calls(gsl, 0x7fc58, 0x7fd04, ['adrp x22, 104000', 'add x22, x22, #0x380',
                                       'mov x0, x22', '7fc8c: 97fe1fbb bl 7b78 <open@plt>'])
    cl = BLOBS / 'vendor/lib64/libOpenCL.so'
    assert cl.read_bytes()[0x11a10:].startswith(b'libgsl.so\0')
    assert cl.read_bytes()[0x11a60:].startswith(b'libCB.so\0')
    arm64_calls(cl, 0xe020, 0xe0f4, ['adrp x3, 12000', 'add x0, x3, #0xa10',
                                     'e02c: 97ffea95 bl 8a80 <dlopen@plt>',
                                     'adrp x10, 12000', 'add x0, x10, #0xa60',
                                     'e0f0: 97ffea64 bl 8a80 <dlopen@plt>'])
    return set(entries)


def vendor(files, manifest):
    declared = (SRC / 'device/xiaomi/ido/proprietary-files.txt').read_text()
    paths = set()
    with manifest.open() as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    for row in rows:
        if '/proprietary/vendor/' not in row['url']:
            continue
        path = CACHE / row['file']
        data = files[path.name]
        assert data.startswith(b'\x7fELF')
        dest = row['url'].split('/proprietary/')[1]
        basename = dest.split('/')[-1]
        paths.add(dest)
        if dest + '|' in declared:
            assert dest + '|' + hashlib.sha1(data).hexdigest() in declared
        info = sp.check_output(['readelf', '-h', '-d', '-W', path], text=True)
        machine = 'ARM' if '/lib/' in dest else 'AArch64' if '/lib64/' in dest else None
        if machine:
            assert re.search(r'Machine:\s+' + machine + r'\s', info), dest
        needs = set(re.findall(r'\(NEEDED\).*?\[(.*?)\]', info))
        if basename == 'mm-pp-daemon':
            assert {'libmm-qdcm-diag.so', 'libmm-dspp-utils.so', 'libdisp-aba.so'} <= needs
            assert b'/sys/class/graphics/fb0/dyn_pu' in data
        elif basename in ('libmm-qdcm-diag.so', 'libmm-dspp-utils.so', 'libmm-abl.so', 'libmm-qdcm.so'):
            assert 'libqservice.so' in needs and b'graphics/fb0/' in data
        elif basename == 'libmm-disp-apis.so':
            assert 'libmm-abl.so' in needs
        elif basename == 'libmmcamera2_c2d_module.so':
            assert b'libC2D2.so' in data and b'/dev/ion' in data
        elif basename == 'perfd':
            assert b'/sys/class/graphics/fb0/mdp/power/runtime_status' in data
    assert len(paths) == 15
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='cache missing pinned files only')
    manifest = ROOT / 'manifests/LEGACY-SOURCES.tsv'
    files = pinned_files(CACHE, manifest, parser.parse_args().fetch)
    paths = graphics() | vendor(files, manifest)
    text = {n: b.decode() for n, b in files.items() if not b.startswith(b'\x7fELF')}
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        memtrack(Path(tmp))
        products(Path(tmp), text, paths)
    print(len(files), 'references verified. Known dependencies reproduced, no runtime acceptance.')


if __name__ == '__main__':
    main()
