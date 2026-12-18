#!/usr/bin/env python3
"""Exercise clean R46 patches and the supplied Make fragments, without Android tools."""
from pathlib import Path
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import xml.etree.ElementTree as ET

if not __debug__:
    sys.exit('Run tests without Python optimization')
ROOT = Path(__file__).resolve().parents[1]
PINS = {'minigbm': 'aa65a6a67cd41390d4e8a0f87e20d3191db2994d',
        'drm_hwcomposer': 'e6aedbde1d66fb03c078726fcb8eda55983bdb75'}
COMMON = 'device/cyanogen/msm8916-common'
IDO = 'device/xiaomi/ido'
VENDOR = 'vendor/xiaomi/ido'
DISPLAY = 'vendor/etc/init/hw/init.qcom.display.rc'
LIVE = 'vendor.lineage.livedisplay'
LIGHT = 'android.hardware.light@2.0-service.'
LEGACY_PROPS = ['debug.enable.sglscale=1', 'debug.mdpcomp.idletime=600',
                'persist.hwc.mdpcomp.enable=true', 'persist.hwc.ptor.enable=true']


def patch(tree, group):
    for diff in sorted((ROOT / 'patches' / group).glob('*.patch')):
        with diff.open() as f:
            sp.run(['patch', '-s', '--batch', '--fuzz=0', '-p1'], stdin=f, cwd=tree, check=True)


def check_boot(tree, pkg, files, args, mesa, early):
    controller = '7824900.mmc' if mesa else '7824900.sdhci'
    parent = 'soc@0' if mesa else 'soc.0'
    tty = 'ttyMSM0' if mesa else 'ttyHSL0'
    options = dict(a.split('=', 1) for a in args if '=' in a)
    assert len(options) == sum('=' in a for a in args), args
    assert options['androidboot.hardware'] == 'qcom'
    assert options['androidboot.console'] == tty
    assert options['console'] == tty + (',115200n8' if mesa else ',115200,n8')
    assert args.count('earlycon') == int(mesa and early)
    assert options['androidboot.bootdevice'] == controller
    device = parent + '/' + controller
    assert options.get('androidboot.ido_soc') == (parent if mesa else None)
    assert options.get('androidboot.boot_devices') == (device if mesa else None)
    for module in ('fstab.qcom', 'init.qcom.rc', 'init.recovery.qcom.rc', 'ueventd.qcom.rc'):
        assert pkg.count(module) == 1, module
    first = [f for f in files if f.endswith(':ramdisk/fstab.qcom')]
    assert len(first) == int(mesa)
    directory = '/dev/block/platform/' + device
    if mesa:
        rows = [line.split() for line in (tree / first[0].split(':')[0]).read_text().splitlines()
                if line.strip() and not line.startswith('#')]
        assert rows == [[directory + '/by-name/system', '/system', 'ext4',
                         'ro,barrier=1,discard', 'wait,first_stage_mount']], rows
    # Model the two property expansions in normal and recovery init.
    props = {'ro.boot.' + k[12:]: v for k, v in options.items() if k.startswith('androidboot.')}
    rc = tree / COMMON / 'rootdir/etc'
    for name in ('init.qcom.rc', 'init.recovery.qcom.rc'):
        text = (rc / name).read_text()
        text = re.sub(r'\$\{(ro\.boot\.\w+)(?::-(.*?))?\}',
                      lambda m: props.get(m[1], m[2] or ''), text)
        fs = text.split('\non fs\n', 1)[1].splitlines()
        assert fs[0].split() == ['wait', directory], fs[:2]
        assert fs[1].split() == ['symlink', directory, '/dev/block/bootdevice'], fs[:2]
    rules = [line.split() for line in (rc / 'ueventd.qcom.rc').read_text().splitlines()]
    for partition in ('frp', 'config'):
        assert rules.count([directory + '/by-name/' + partition, '0600', 'system', 'system']) == 1


def make_records(tree, enabled, early=False):
    # Evaluate supplied fragments explicitly. GNU Make ignores unavailable
    # inherit-product functions. Only the missing non-graphics includes are optional.
    makefile = f'''include {IDO}/BoardConfig.mk
include {COMMON}/msm8916.mk
include {IDO}/device.mk
include {VENDOR}/ido-vendor.mk
include {COMMON}/system_prop.mk
include {COMMON}/system_prop_msm8939.mk
include {IDO}/vendor_prop.mk
$(info PKG $(PRODUCT_PACKAGES))
$(info FILE $(PRODUCT_COPY_FILES))
$(info PROP $(PRODUCT_PROPERTY_OVERRIDES) $(PRODUCT_VENDOR_PROPERTIES))
$(info BOARD $(TARGET_KERNEL_CONFIG) $(BOARD_GPU_DRIVERS) $(BOARD_SEPOLICY_DIRS))
$(info USAGE $(TARGET_ADDITIONAL_GRALLOC_10_USAGE_BITS))
$(info CMD $(BOARD_KERNEL_CMDLINE))
$(info DEVICE $(TARGET_BOARD_PLATFORM) $(TARGET_USES_ION) $(TARGET_INIT_VENDOR_LIB))
$(info VINTF $(DEVICE_MANIFEST_FILE))
$(info RECOVERY $(TARGET_RECOVERY_FSTAB))
all: ; @:
'''
    env = dict(os.environ)
    for var in ('IDO_FREEDRENO', 'MAKEFLAGS', 'MAKEOVERRIDES'):
        env.pop(var, None)
    switch = [] if enabled is None else ['IDO_FREEDRENO=' + enabled]
    output = sp.check_output(['make', '-s', '-f', '-', 'TARGET_PRODUCT=lineage_ido',
                              'TARGET_COPY_OUT_VENDOR=vendor', 'TARGET_BOARD_PLATFORM_VARIANT=msm8939',
                              'TARGET_COPY_OUT_RAMDISK=ramdisk', 'IDO_EARLYCON=' + str(early).lower(),
                              *switch], cwd=tree, input=makefile, text=True, env=env)
    return {line.split()[0]: line.split()[1:] for line in output.splitlines() if line.strip()}


def display_config(tree, records, mesa):
    baseline = ROOT / 'inputs/lineageos' / COMMON
    lights = [p for p in records['PKG'] if p.startswith(('android.hardware.light@', 'android.hardware.lights-'))]
    assert lights == [LIGHT + ('ido' if mesa else 'aw2013')], lights
    assert (IDO + '/freedreno/sepolicy' in records['BOARD']) == mesa
    packages = [p for p in records['PKG'] if p.startswith(LIVE)]
    assert packages == ([] if mesa else [LIVE + '@2.0-service-sysfs']), packages
    for prop in LEGACY_PROPS:
        prefix = prop.split('=')[0] + '='
        actual = [p for p in records['PROP'] if p.startswith(prefix)]
        assert actual == ([] if mesa else [prop]), (prop, actual)

    # Compare every HAL including instances and transport, ignoring fragment order.
    def hals(paths, skip_live=False):
        result = []
        for path in paths:
            root = ET.parse(path).getroot()
            assert root.tag == 'manifest' and root.get('type') == 'device'
            result.extend(ET.canonicalize(ET.tostring(h), strip_text=True)
                          for h in root.findall('hal')
                          if not (skip_live and h.findtext('name') == LIVE))
        return sorted(result)

    assert hals(tree / p for p in records['VINTF']) == hals([baseline / 'manifest.xml'], mesa)

    init = 'rootdir/etc/init.qcom.rc'
    original = (baseline / init).read_text()
    shared = (tree / COMMON / init).read_text()
    imports = [line for line in shared.splitlines() if line.startswith('import ')]
    assert imports == ['import /' + DISPLAY] + [line for line in original.splitlines()
                                               if line.startswith('import ')]
    src, = [f.split(':')[0] for f in records['FILE'] if f.split(':')[1] == DISPLAY]
    fragment = (tree / src).read_text()
    legacy = ('/sys/class/graphics/fb0/', '/sys/class/leds/lcd-backlight/trigger',
              'service ppd ', 'mm-pp-daemon')
    assert not any(token in shared for token in legacy + ('/dev/dri',))
    if mesa:
        assert fragment.strip() == 'on boot && property:ro.hardware.egl=mesa\n    restorecon_recursive /dev/dri'
    else:
        assert '/dev/dri' not in fragment

    def commands(rc, section):
        active = False
        for line in rc.splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            if not line[0].isspace():
                active = line == section or (section.startswith('service') and
                                             line.startswith(section + ' '))
                if active and section.startswith('service'):
                    yield line
            elif active:
                yield line.strip()

    for section in ('on early-init', 'on boot', 'service ppd'):
        expected = list(commands(original, section))
        if mesa:
            expected = [] if section == 'service ppd' else [
                cmd for cmd in expected if not any(token in cmd for token in legacy)]
        assert list(commands(shared, section)) + list(commands(fragment, section)) == expected, section
    return fragment


def evaluate(tree, enabled, early=False):
    records = make_records(tree, enabled, early)
    assert records['RECOVERY'] == [IDO + '/rootdir/etc/fstab.qcom']
    pkg, files, prop, board = (records[k] for k in ('PKG', 'FILE', 'PROP', 'BOARD'))
    for service in ('allocator@2.0-service', 'allocator@2.0-impl', 'mapper@2.0-impl',
                    'composer@2.1-service'):
        assert pkg.count('android.hardware.graphics.' + service) == 1, service
    old = {'gralloc.msm8916', 'hwcomposer.msm8916', 'copybit.msm8916'}
    new = {'libGLES_mesa:32', 'libGLES_mesa:64', 'gallium_dri:32', 'gallium_dri:64',
           'gralloc.ido:32', 'gralloc.ido:64', 'hwcomposer.ido'}
    mesa = enabled == 'true'
    display_config(tree, records, mesa)
    assert records['USAGE'] == (['0'] if mesa else ['0x02000000'])
    check_boot(tree, pkg, files, records['CMD'], mesa, early)
    for name in (new if mesa else old):
        assert pkg.count(name) == 1, name
    assert (old if mesa else new).isdisjoint(pkg)
    props = {'ro.hardware.egl=mesa', 'ro.hardware.gralloc=ido', 'ro.hardware.hwcomposer=ido'}
    if mesa:
        assert props <= set(prop)
        assert {'ido_freedreno_defconfig', 'freedreno', IDO + '/freedreno/sepolicy'} <= set(board)
    else:
        assert props.isdisjoint(prop)
        assert 'ido_defconfig' in board
    assert {p for p in prop if p.startswith('ro.opengles.version=')} == {
        'ro.opengles.version=' + ('196608' if mesa else '196610')}
    egl = [f for f in files if '/egl/' in f]
    assert len(egl) == (0 if mesa else 27), len(egl)
    for fw in ('a420_pfp.fw', 'a420_pm4.fw'):
        assert sum(f.endswith('/' + fw) for f in files) == (2 if mesa else 1)
    for lib in ('libC2D2.so', 'libOpenCL.so', 'libRSDriver_adreno.so'):
        assert sum(f.endswith('/' + lib) for f in files) == 2, lib
    print('IDO_FREEDRENO=' + enabled, 'earlycon requested', early, 'OK, proprietary EGL copies', len(egl))
    return {f for f in files if '/egl/' not in f and 'opengles.aep' not in f
            and not f.endswith(':' + DISPLAY) and '/firmware/qcom/a420_' not in f and not f.endswith(':ramdisk/fstab.qcom')}


def test(tree):
    for name, pin in PINS.items():
        dest = tree / 'external' / name
        dest.mkdir(parents=True)
        archive = sp.check_output(['git', 'archive', pin], cwd=ROOT / 'work' / name)
        sp.run(['tar', '-xf', '-'], input=archive, cwd=dest, check=True)
        patch(dest, name)
    env = dict(os.environ, MINIGBM=str(tree / 'external/minigbm'),
               DRM_HWC=str(tree / 'external/drm_hwcomposer'))
    for test_script in ('test-ido-buffers.sh', 'test-ido-gralloc.sh'):
        sp.run(['bash', 'scripts/' + test_script], cwd=ROOT, check=True, env=env)
    sp.run([sys.executable, 'scripts/test-ido-importer.py'], cwd=ROOT, check=True, env=env)
    prepare_device(tree)
    check_product(tree)


def prepare_device(tree):
    for name in (COMMON, IDO, VENDOR):
        src = ROOT / 'inputs' / ('lineageos' if name != VENDOR else '') / name
        shutil.copytree(src, tree / name, ignore=shutil.ignore_patterns('proprietary'))
    patch(tree, 'aosp')
    shutil.copytree(ROOT / 'android-overlay/device', tree / 'device', dirs_exist_ok=True)
    for source, missing in [(COMMON + '/BoardConfigCommon.mk', 'device/qcom/sepolicy-legacy/sepolicy.mk'),
                            (IDO + '/BoardConfig.mk', VENDOR + '/BoardConfigVendor.mk'),
                            (IDO + '/device.mk', IDO + '/camera/tuning_modules.mk')]:
        path = tree / source
        if not (tree / missing).exists():
            path.write_text(path.read_text().replace('include ' + missing, '-include ' + missing))


def check_mismatches(tree):
    mesa = make_records(tree, 'true')
    old = make_records(tree, 'false')
    for key, values in [('PKG', mesa['PKG'] + [LIVE + '@2.0-service-sysfs']),
                        ('PKG', mesa['PKG'] + [LIGHT + 'aw2013']),
                        ('PKG', [p for p in mesa['PKG'] if p != LIGHT + 'ido']),
                        ('VINTF', old['VINTF']), ('PROP', old['PROP']),
                        ('FILE', old['FILE']), ('FILE', mesa['FILE'] + old['FILE'])]:
        broken = dict(mesa, **{key: values})
        try:
            display_config(tree, broken, True)
        except (AssertionError, ValueError):
            continue
        raise AssertionError('accepted mismatched legacy ' + key)
    print('Rejected seven inconsistent display configurations')


def check_product(tree):
    manifest = ET.parse(tree / COMMON / 'manifest.xml')
    for name, version in [('allocator', '2.0'), ('mapper', '2.0'), ('composer', '2.1')]:
        hal, = [h for h in manifest.findall('hal')
                if h.findtext('name') == 'android.hardware.graphics.' + name]
        assert hal.findtext('version') == version and hal.findtext('interface/instance') == 'default'
        if name == 'mapper':
            assert hal.find('transport').get('arch') == '32+64'
    for early in (False, True):
        assert make_records(tree, None, early) == make_records(tree, 'false', early)
        assert evaluate(tree, 'false', early) == evaluate(tree, 'true', early)
    check_mismatches(tree)
    print('Clean patch application, default rollback, selected init, VINTF, properties and package selection OK')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        test(Path(tmp))
