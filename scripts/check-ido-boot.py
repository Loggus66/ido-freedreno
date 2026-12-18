#!/usr/bin/env python3
"""Check Android 11 first-stage inputs and replay platform links on the host."""
import argparse
import csv
import hashlib
from pathlib import Path
import runpy
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work/k19'
if not __debug__:
    sys.exit('Run tests without Python optimization')


def references(fetch):
    CACHE.mkdir(parents=True, exist_ok=True)
    sources = {}
    with (ROOT / 'manifests/BOOT-SOURCES.tsv').open() as manifest:
        for row in csv.DictReader(manifest, delimiter='\t'):
            path = CACHE / row['file']
            missing = not path.exists()
            if missing and not fetch:
                sys.exit(f'{path} missing. Run with --fetch to cache pinned text files.')
            data = sp.check_output(['curl', '-q', '-fsSL', '--proto', '=https',
                                    '--max-time', '30', '--max-filesize', '300000',
                                    row['url']]) if missing else path.read_bytes()
            if hashlib.sha256(data).hexdigest() != row['sha256']:
                sys.exit(f'SHA-256 mismatch for {path.name}')
            if missing:
                with path.open('xb') as f:
                    f.write(data)
            sources[path.name] = data.decode()
    return sources


def check_sources(src, tmp):
    # Compare the real 3.10 appended DTB and the vendor module with the
    # replacement ramdisk entry. No runtime bootdevice alias exists yet.
    old = runpy.run_path(str(ROOT / 'scripts/ido-panels.py'))
    image = old['IMAGE'].read_bytes()
    assert hashlib.sha256(image).hexdigest() == old['HASH']
    dtb = tmp / 'downstream.dtb'
    dtb.write_bytes(image[7688235:])
    node = '/firmware/android/fstab/system'
    fields = [sp.check_output(['fdtget', '-t', 's', dtb, node, key], text=True).strip()
              for key in ('dev', 'type', 'mnt_flags', 'fsmgr_flags')]
    assert fields == ['/dev/block/platform/soc.0/7824900.sdhci/by-name/system',
                      'ext4', 'ro,barrier=1,discard', 'wait']
    vendor = [line.split() for line in src['fstab.qcom'].splitlines()
              if line.startswith('/dev/block/')]
    assert [row for row in vendor if row[1] == '/system'] == [
        ['/dev/block/bootdevice/by-name/system', '/system', *fields[1:3], 'wait,recoveryonly']]
    assert {row[2] for row in vendor if row[1] == '/firmware'} == {'vfat'}
    assert {row[2] for row in vendor if row[1] == '/data'} == {'ext4', 'f2fs'}
    assert all('encryptable=footer' in row[4] for row in vendor if row[1] == '/data')
    assert any(row[:3] == ['/dev/block/zram0', 'none', 'swap'] for row in vendor)
    for name, markers in {
        'rootdir.mk': ('etc/fstab.qcom', 'LOCAL_MODULE_PATH  := $(TARGET_OUT_VENDOR_ETC)\n'),
        'common.mk': ('etc/init.qcom.rc', 'etc/init.recovery.qcom.rc', ':= ueventd.rc'),
        'envsetup.mk': ('TARGET_COPY_OUT_RAMDISK := ramdisk',),
        'build.Makefile': ('INTERNAL_RAMDISK_FILES := $(filter $(TARGET_RAMDISK_OUT)/%',
                           '$(TARGET_RAMDISK_OUT),$(zip_root)/BOOT/RAMDISK)'),
        'first_stage_init.cpp': ('DoFirstStageMount()', '"/system/bin/init"'),
        'first_stage_mount.cpp': ('if (!ReadFstabFromDt(&fstab))', 'if (ReadDefaultFstab(&fstab))',
                                  '!entry.fs_mgr_flags.first_stage_mount', 'SwitchRoot("/system")'),
        'fs_mgr_fstab.cpp': ('"fstab_suffix", "hardware", "hardware.platform"',
                             '"/odm/etc/fstab.", "/vendor/etc/fstab.", "/fstab."',
                             'fs_mgr_get_boot_config_from_kernel_cmdline("boot_devices", &value)'),
        'block_dev_initializer.cpp': ('GetBootDevices()', 'uevent.partition_name'),
        'ueventd.cpp': ('GetBootDevices()', '"/vendor/ueventd.rc"'),
        'property_service.cpp': ('InitPropertySet("ro.boot." + key.substr(12), value)',),
        'util.cpp': ('prop_name.find(":-")',),
    }.items():
        for marker in markers:
            assert marker in src[name], (name, marker)


def replay(src, tmp):
    # Only extract complete functions from hash-verified text.
    parts = []
    for name, signature in (
        ('fs_mgr_boot_config.cpp', 'std::vector<std::pair<std::string, std::string>> fs_mgr_parse_boot_config('),
        ('fs_mgr_boot_config.cpp', 'bool fs_mgr_get_boot_config_from_kernel('),
        ('devices.cpp', 'bool DeviceHandler::FindPlatformDevice('),
        ('devices.cpp', 'void SanitizePartitionName('),
        ('devices.cpp', 'std::vector<std::string> DeviceHandler::GetBlockDeviceSymlinks('),
    ):
        start = src[name].index(signature)
        end = src[name].index('\n}\n', start) + 3
        parts.append(src[name][start:end])
    (tmp / 'selected.inc').write_text('\n'.join(parts))
    binary = tmp / 'links'
    sp.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I', tmp,
            ROOT / 'scripts/ido-boot-links.cpp', '-o', binary], check=True)
    integration = runpy.run_path(str(ROOT / 'scripts/test-ido-integration.py'))
    integration['prepare_device'](tmp)
    records = integration['make_records'](tmp, 'true')
    fstab, = [f.split(':')[0] for f in records['FILE'] if f.endswith(':ramdisk/fstab.qcom')]
    row, = [s.split() for s in (tmp / fstab).read_text().splitlines() if s.startswith('/')]
    assert row[1:] == ['/system', 'ext4', 'ro,barrier=1,discard', 'wait,first_stage_mount']
    sp.run([binary, tmp, ' '.join(records['CMD']), row[0]], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned files only')
    sources = references(parser.parse_args().fetch)
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as directory:
        check_sources(sources, Path(directory))
        replay(sources, Path(directory))
    print(f'{len(sources)} sources verified. Downstream DT, fstab and host link fixtures OK.')
