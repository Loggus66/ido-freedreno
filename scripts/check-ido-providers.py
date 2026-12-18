#!/usr/bin/env python3
"""Check LineageOS 18.1 reference providers without claiming a merged product."""
import argparse
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import xml.etree.ElementTree as ET

from ido_refs import pinned_files

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work/a09'
LIGHT = 'android.hardware.light@2.0-service.aw2013'
CAF = 'hardware/qcom-caf/msm8916/display'
INTERFACES = 'hardware/lineage/interfaces'
IDO_LIGHT = 'android.hardware.light@2.0-service.ido'


def providers(mesa):
    light = {IDO_LIGHT: 'device/xiaomi/ido/freedreno/light'} if mesa else {
        LIGHT: INTERFACES + '/light/2.0-aw2013'}
    return {**light, 'memtrack.msm8916': CAF + '/libmemtrack'}


def check_paths(refs):
    manifest = ET.fromstring(refs['lineage.xml'])
    projects = {p.get('path'): p for p in manifest.findall('project')}
    assert projects[CAF].get('revision') == 'lineage-18.1-caf-msm8916'
    assert projects[INTERFACES].get('name') == 'LineageOS/android_hardware_lineage_interfaces'
    for name in ('ido.dependencies', 'common.dependencies'):
        assert not {p['target_path'] for p in json.loads(refs[name])} & {CAF, INTERFACES}
    assert 'QCOM_BOARD_PLATFORMS += msm8916' in refs['qcom_boards.mk']
    assert 'BR_FAMILY := msm8909 msm8916' in refs['BoardConfigQcom.mk']
    assert 'QCOM_HARDWARE_VARIANT := msm8916' in refs['BoardConfigQcom.mk']
    assert 'DISPLAY,display,hardware/qcom-caf/$(QCOM_HARDWARE_VARIANT)/display' in refs['qcom_target.mk']
    assert 'project-path-for,qcom-display' in refs['caf.mk']
    assert 'display-hals += libmemtrack' in refs['caf.mk']
    assert 'LOCAL_MODULE := memtrack.$(TARGET_BOARD_PLATFORM)' in refs['memtrack.mk']
    assert 'LOCAL_SRC_FILES := memtrack_msm.c kgsl.c' in refs['memtrack.mk']
    assert 'normalize-path-list,$(PRIVATE_DEVICE_MANIFEST_FILE)' in refs['board.mk']
    assert 'section_parser->EndFile()' in refs['parser.cpp']
    assert 'current_file->d_type == DT_REG' in refs['parser.cpp']
    assert 'parser_->ParseConfig(import)' in refs['import_parser.cpp']
    for bit in (10, 13, 21):
        assert f'TARGET_ADDITIONAL_GRALLOC_10_USAGE_BITS += | (1 << {bit})' in refs['BoardConfigQcom.mk']


def backlight(refs):
    assert f'name: "{LIGHT}"' in refs['Android.bp']
    assert 'interface android.hardware.light@2.0::ILight default' in refs[LIGHT + '.rc']
    startup = refs['service.cpp'].split('service->registerAsService();')
    assert len(startup) == 2
    for attr, stream in [('brightness', 'lcdBacklight'), ('max_brightness', 'lcdMaxBacklight')]:
        assert f'"/sys/class/leds/lcd-backlight/{attr}"' in startup[0]
        block = startup[0].split(f'if (!{stream}) {{')[1].split('}')[0]
        assert 'return -errno;' in block
    assert startup[0].count('return -errno;') == 2
    assert 'brightness * mLcdBacklight.second / DEFAULT_MAX_BRIGHTNESS' in refs['Light.cpp']
    assert 'DEFAULT_MAX_BRIGHTNESS = 255;' in refs['Light.cpp']
    assert 'mLcdBacklight' in refs['Light.h']
    overlay = ROOT / 'linux-overlay'
    panels = overlay / 'drivers/gpu/drm/panel'
    assert '.max_brightness = 255,' in (panels / 'panel-xiaomi-ido.c').read_text()
    assert (panels / 'panel-xiaomi-ido-data.h').read_text().count('.dcs_backlight = true') == 1
    pwm = (ROOT / 'work/linux/drivers/video/backlight/pwm_bl.c').read_text()
    assert 'data->max_brightness = num_levels - 1;' in pwm
    nodes = (overlay / 'arch/arm64/boot/dts/qcom').glob('msm8939-xiaomi-ido-*.dts')
    sources = [p.read_text() for p in nodes]
    tables = [s for s in sources if '"pwm-backlight"' in s]
    assert len(sources) == 6 and len(tables) == 5
    for text in tables:
        assert 'num-interpolated-steps' not in text
        levels = re.search(r'brightness-levels = <([^>]+)>;', text)[1].split()
        assert len(levels) == 11 and levels[0] == '0' and levels[-1] == '255'
        assert [x for x in range(256) if x * (len(levels) - 1) // 255 == 0] == list(range(26))
    print('AW2013 requires both LED LCD files before registration. PWM indices 0..10, DCS 0..255.')


def module_paths(data, mesa):
    for name, expected in providers(mesa).items():
        paths = data.get(name, {}).get('path')
        if paths != [expected]:
            raise ValueError(f'{name} expected {[expected]}, found {paths}. Review the actual provider.')


def test_module_paths(mesa):
    selected = providers(mesa)
    good = {key: {'path': [value]} for key, value in selected.items()}
    module_paths(good, mesa)
    for name in selected:
        for paths in ([], ['other'], [selected[name], 'other']):
            try:
                module_paths({**good, name: {'path': paths}}, mesa)
            except ValueError:
                continue
            raise AssertionError((name, paths))


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run tests without Python optimization')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--module-info', type=Path, help='compare source paths in a separate full build')
    parser.add_argument('--stack', choices=['rollback', 'mesa'], help='required with --module-info')
    args = parser.parse_args()
    if bool(args.module_info) != bool(args.stack):
        parser.error('specify --stack and --module-info together')
    files = pinned_files(CACHE, ROOT / 'manifests/DISPLAY-SOURCES.tsv', args.fetch)
    sources = {key: data.decode() for key, data in files.items()}
    for mesa in (False, True):
        test_module_paths(mesa)
    check_paths(sources)
    backlight(sources)
    legacy = runpy.run_path(str(ROOT / 'scripts/check-ido-legacy.py'))
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        legacy['memtrack'](Path(tmp), CACHE, ['-DIDO_CAF_8916'])
    print(len(files), 'pinned references, CAF msm8916 fixture passed.')
    if args.module_info:
        try:
            module_paths(json.loads(args.module_info.read_text()), args.stack == 'mesa')
        except ValueError as error:
            sys.exit(str(error))
        print('Module source paths match. Verify revisions and installed files separately.')
    else:
        print('Actual product providers unknown without module-info.json.')
