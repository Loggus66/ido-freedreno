#!/usr/bin/env python3
"""Check the real backlight backend, six DTBs and the opt-in Android 11 rules."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import runpy
import subprocess as sp
import sys
import tempfile
import xml.etree.ElementTree as ET

from ido_refs import pinned_files

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = runpy.run_path(str(ROOT / 'scripts/test-ido-integration.py'))
DEVICE = INTEGRATION['IDO'] + '/freedreno'
COMMON = INTEGRATION['COMMON']
SERVICE = INTEGRATION['LIGHT'] + 'ido'


def paths():
    # Model OF bus IDs, DSI virtual channel and the backlight class directory.
    drivers = ROOT / 'work/linux/drivers'
    assert 'of_device_make_bus_id' in (drivers / 'of/platform.c').read_text()
    assert 'class_dir_create_and_add' in (drivers / 'base/core.c').read_text()
    assert 'of_platform_populate(dev->of_node, NULL, NULL, dev)' in (
        drivers / 'gpu/drm/msm/msm_mdss.c').read_text()
    assert 'host->dev = &msm_host->pdev->dev;' in (drivers / 'gpu/drm/msm/dsi/dsi_host.c').read_text()
    assert 'dev_set_name(&dsi->dev, "%s.%d"' in (drivers / 'gpu/drm/drm_mipi_dsi.c').read_text()
    assert 'devm_backlight_device_register(dev, dev_name(dev), dev,' in (
        drivers / 'gpu/drm/panel/panel-xiaomi-ido.c').read_text()
    assert 'backlight_device_register(dev_name(&pdev->dev), &pdev->dev' in (
        drivers / 'video/backlight/pwm_bl.c').read_text()
    core = (drivers / 'video/backlight/backlight.c').read_text()
    assert 'new_bd->dev.parent = parent;' in core and 'return rc ? rc : count;' in core

    base = ROOT / 'out/kernel/arch/arm64/boot/dts/qcom'
    result = Counter()
    for dtb in base.glob('msm8939-xiaomi-ido-*.dtb'):
        def reg(node):
            return sp.check_output(['fdtget', '-t', 'x', dtb, node, 'reg'], text=True).split()[0]

        mdss = '/soc@0/display-subsystem@1a00000'
        dsi = mdss + '/dsi@1a98000'
        panel = dsi + '/panel@0'
        nodes = sp.check_output(['fdtget', '-l', dtb, '/'], text=True).split()
        props = sp.check_output(['fdtget', '-p', dtb, panel], text=True).split()
        assert ('backlight' in props) == ('backlight' in nodes)
        if 'backlight' in props:
            assert 'reg' not in sp.check_output(['fdtget', '-p', dtb, '/backlight'], text=True).split()
            name = 'backlight'
            parent = '/devices/platform/' + name
        else:
            assert reg(panel) == '0'
            host = reg(dsi) + '.dsi'
            name = host + '.' + reg(panel)
            parent = f'/devices/platform/soc@0/{reg(mdss)}.display-subsystem/{host}/{name}'
        result[parent + '/backlight/' + name] += 1
    assert sorted(result.values()) == [1, 5], result
    return [path for path, _ in result.most_common()]


def check_ueventd(tree, providers, refs):
    # Evaluate the patched Android.mk and its actual concatenation recipe.
    # Model CLEAR_VARS and capture the ETC source before BUILD_PREBUILT.
    common = COMMON + '/rootdir'
    source = common + '/etc/ueventd.qcom.rc'
    extra = DEVICE + '/light/ueventd.backlight.rc'
    assert 'ifdef LOCAL_PREBUILT_MODULE_FILE' in refs['prebuilt_internal.mk']
    assert '$(transform-prebuilt-to-target)' in refs['misc_prebuilt_internal.mk']
    assert 'define local-intermediates-dir' in refs['definitions.mk']
    assert 'is_sysfs && args.size() != 5' in refs['ueventd_parser.cpp']
    (tree / 'clear.mk').write_text('LOCAL_SRC_FILES :=\nLOCAL_PREBUILT_MODULE_FILE :=\n')
    (tree / 'capture.mk').write_text('''ifeq ($(LOCAL_MODULE),ueventd.qcom.rc)
vendor_rc := $(if $(LOCAL_PREBUILT_MODULE_FILE),$(LOCAL_PREBUILT_MODULE_FILE),$(LOCAL_PATH)/$(LOCAL_SRC_FILES))
destination := $(LOCAL_MODULE_PATH)/$(LOCAL_MODULE_STEM)
endif
''')
    make = f'''my-dir := {common}
local-intermediates-dir = obj/$(LOCAL_MODULE_CLASS)/$(LOCAL_MODULE)_intermediates
CLEAR_VARS := clear.mk
BUILD_PREBUILT := capture.mk
TARGET_OUT_VENDOR := vendor
include {common}/Android.mk
all: $(vendor_rc)
\t@echo $(destination) $(vendor_rc)
'''
    for mode in ('false', 'true'):
        dest, selected = sp.check_output(
            ['make', '-s', '-f', '-', 'all', 'IDO_FREEDRENO=' + mode],
            cwd=tree, input=make, text=True, env=dict(os.environ, MAKEFLAGS='')).split()
        assert dest == 'vendor/ueventd.rc'
        actual = (tree / selected).read_bytes()
        expected = (tree / source).read_bytes()
        if mode == 'true':
            expected += (tree / extra).read_bytes()
        assert actual == expected
        rules = [line.split() for line in actual.decode().splitlines() if 'brightness' in line.partition('#')[0]]
        assert rules == ([['/sys' + path, 'brightness', '0660', 'root', 'system']
                          for path in providers] if mode == 'true' else []), rules


def check_policy(tree, providers, refs):
    policy = tree / DEVICE / 'sepolicy'
    assert 'sysfs_type' in refs['file.te'] and 'allow domain sysfs:dir search;' in refs['domain.te']
    assert 'allow ueventd sysfs_type:' in refs['ueventd.te']
    assert 'hal_attribute_hwservice(hal_light, hal_light_hwservice)' in refs['hal_light.te']
    assert 'typeattribute $1 halserverdomain;' in refs['te_macros']
    assert 'hal_server_domain(hal_light_default, hal_light)' in refs['hal_light_default.te']
    assert '/class/leds ' in refs['genfs_contexts']
    contexts = (policy / 'file_contexts').read_text() + '\n' + refs['file_contexts']
    for prefix in ('/vendor', '/system/vendor'):
        exe = prefix + '/bin/hw/' + SERVICE
        entries = [l.split() for l in contexts.splitlines() if l.startswith('/')]
        assert [x[-1] for x in entries if re.fullmatch(x[0], exe)] == ['u:object_r:vendor_ido_light_exec:s0']
    te = (policy / 'vendor_ido_light.te').read_text()
    assert 'hal_server_domain(vendor_ido_light, hal_light)' in te
    labels = (policy / 'genfs_contexts').read_text().splitlines()
    assert len(labels) == 4
    for attr, label, access in [('brightness', 'vendor_ido_brightness', 'write'),
                                ('max_brightness', 'vendor_ido_backlight_max', 'read')]:
        assert f'allow vendor_ido_light {label}:file {{ open {access} }};' in te
        for path in providers:
            assert f'genfscon sysfs {path}/{attr} u:object_r:{label}:s0' in labels


def check_service(tree, refs):
    base = tree / DEVICE / 'light'
    assert 'setLight(Type type, LightState state)' in refs['ILight.hal']
    assert 'hidl_vec(const std::initializer_list<T>' in refs['HidlSupport.h']
    assert 'void configureRpcThreadpool' in refs['HidlTransportSupport.h']
    service = (base / 'service.cpp').read_text()
    for symbol in re.findall(r'(?:Status|Type|Flash|Brightness)::([A-Z_]+)', service):
        assert re.search(rf'^\s*{symbol},', refs['types.hal'], re.M), symbol
    assert 'callback(hidl_vec<Type>{Type::BACKLIGHT});' in service
    assert 'type != Type::BACKLIGHT' in service and 'return Status::UNKNOWN;' in service
    bp = (base / 'Android.bp').read_text()
    assert f'name: "{SERVICE}"' in bp and f'init_rc: ["{SERVICE}.rc"]' in bp
    rc = (base / (SERVICE + '.rc')).read_text()
    assert f'/vendor/bin/hw/{SERVICE}\n' in rc and 'user system' in rc and 'group system' in rc
    assert 'interface android.hardware.light@2.0::ILight default' in rc
    manifest = ET.parse(tree / COMMON / 'manifest.xml')
    hal, = [h for h in manifest.findall('hal') if h.findtext('name') == 'android.hardware.light']
    assert hal.findtext('version') == '2.0' and hal.findtext('interface/name') == 'ILight'
    assert hal.findtext('interface/instance') == 'default'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    files = pinned_files(ROOT / 'work/a10', ROOT / 'manifests/LIGHT-SOURCES.tsv', args.fetch)
    refs = {name: data.decode() for name, data in files.items()}
    providers = paths()
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        tree = Path(tmp)
        INTEGRATION['prepare_device'](tree)
        check_ueventd(tree, providers, refs)
        check_policy(tree, providers, refs)
        check_service(tree, refs)
        print(len(files), 'references, six DTBs, two ueventd builds and static HAL/policy checks passed')
        (tree / 'android-base').mkdir()
        (tree / 'android-base/unique_fd.h').write_bytes(files['unique_fd.h'])
        (tree / 'sys').mkdir()
        light = tree / DEVICE / 'light'
        flags = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all'] if args.sanitize else []
        compiler = 'g++' if args.sanitize else 'clang++'
        sp.run([compiler, '-std=c++17', '-Wall', '-Wextra', '-Werror', *flags, '-I', tree, '-I', light,
                '-Wl,--wrap=write', light / 'Backlight.cpp', ROOT / 'tests/ido-backlight.cpp',
                '-o', tree / 'test'], check=True, cwd=tree)
        sp.run([tree / 'test', tree / 'sys', *providers], check=True, cwd=tree)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run tests without Python optimization')
    main()
