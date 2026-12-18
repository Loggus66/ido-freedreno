#!/usr/bin/env python3
"""Exercise clean R46 patches and the supplied Make fragments, without Android tools."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PINS = {'minigbm': 'aa65a6a67cd41390d4e8a0f87e20d3191db2994d',
        'drm_hwcomposer': 'e6aedbde1d66fb03c078726fcb8eda55983bdb75'}
COMMON = 'device/cyanogen/msm8916-common'
IDO = 'device/xiaomi/ido'
VENDOR = 'vendor/xiaomi/ido'


def patch(tree, group):
    for diff in sorted((ROOT / 'patches' / group).glob('*.patch')):
        with diff.open() as f:
            sp.run(['patch', '-s', '--batch', '--fuzz=0', '-p1'], stdin=f, cwd=tree, check=True)


def evaluate(tree, enabled):
    # Evaluate supplied fragments explicitly. GNU Make ignores unavailable
    # inherit-product functions. Only the missing non-graphics includes are optional.
    makefile = f'''include {IDO}/BoardConfig.mk
include {COMMON}/msm8916.mk
include {IDO}/device.mk
include {VENDOR}/ido-vendor.mk
include {COMMON}/system_prop_msm8939.mk
include {IDO}/vendor_prop.mk
$(info PKG $(PRODUCT_PACKAGES))
$(info FILE $(PRODUCT_COPY_FILES))
$(info PROP $(PRODUCT_PROPERTY_OVERRIDES) $(PRODUCT_VENDOR_PROPERTIES))
$(info BOARD $(TARGET_KERNEL_CONFIG) $(BOARD_GPU_DRIVERS) $(BOARD_SEPOLICY_DIRS) $(TARGET_ADDITIONAL_GRALLOC_10_USAGE_BITS))
all: ; @:
'''
    output = sp.check_output(['make', '-s', '-f', '-', 'TARGET_PRODUCT=lineage_ido',
                              'TARGET_COPY_OUT_VENDOR=vendor', 'TARGET_BOARD_PLATFORM_VARIANT=msm8939',
                              'IDO_FREEDRENO=' + enabled], cwd=tree, input=makefile, text=True)
    records = {line.split()[0]: line.split()[1:] for line in output.splitlines() if line.strip()}
    pkg, files, prop, board = (records[k] for k in ('PKG', 'FILE', 'PROP', 'BOARD'))
    for service in ('allocator@2.0-service', 'allocator@2.0-impl', 'mapper@2.0-impl',
                    'composer@2.1-service'):
        assert pkg.count('android.hardware.graphics.' + service) == 1, service
    old = {'gralloc.msm8916', 'hwcomposer.msm8916', 'copybit.msm8916'}
    new = {'libGLES_mesa:32', 'libGLES_mesa:64', 'gallium_dri:32', 'gallium_dri:64',
           'gralloc.ido:32', 'gralloc.ido:64', 'hwcomposer.ido'}
    mesa = enabled == 'true'
    for name in (new if mesa else old):
        assert pkg.count(name) == 1, name
    assert (old if mesa else new).isdisjoint(pkg)
    props = {'ro.hardware.egl=mesa', 'ro.hardware.gralloc=ido', 'ro.hardware.hwcomposer=ido'}
    if mesa:
        assert props <= set(prop)
        assert {'ido_freedreno_defconfig', 'freedreno', IDO + '/freedreno/sepolicy'} <= set(board)
        assert '0x02000000' not in board
    else:
        assert props.isdisjoint(prop)
        assert {'ido_defconfig', '0x02000000'} <= set(board)
    assert {p for p in prop if p.startswith('ro.opengles.version=')} == {
        'ro.opengles.version=' + ('196608' if mesa else '196610')}
    egl = [f for f in files if '/egl/' in f]
    assert len(egl) == (0 if mesa else 27), len(egl)
    for fw in ('a420_pfp.fw', 'a420_pm4.fw'):
        assert sum(f.endswith('/' + fw) for f in files) == (2 if mesa else 1)
    for lib in ('libC2D2.so', 'libOpenCL.so', 'libRSDriver_adreno.so'):
        assert sum(f.endswith('/' + lib) for f in files) == 2, lib
    print('IDO_FREEDRENO=' + enabled, 'OK, proprietary EGL copies', len(egl))
    return {f for f in files if '/egl/' not in f and 'opengles.aep' not in f
            and '/firmware/qcom/a420_' not in f}


def test(tree):
    for name, pin in PINS.items():
        dest = tree / 'external' / name
        dest.mkdir(parents=True)
        archive = sp.check_output(['git', 'archive', pin], cwd=ROOT / 'work' / name)
        sp.run(['tar', '-xf', '-'], input=archive, cwd=dest, check=True)
        patch(dest, name)
    sp.run(['./scripts/test-ido-buffers.sh'], cwd=ROOT, check=True,
           env=dict(os.environ, MINIGBM=str(tree / 'external/minigbm')))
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
    manifest = ET.parse(tree / COMMON / 'manifest.xml')
    for name, version in [('allocator', '2.0'), ('mapper', '2.0'), ('composer', '2.1')]:
        hal, = [h for h in manifest.findall('hal')
                if h.findtext('name') == 'android.hardware.graphics.' + name]
        assert hal.findtext('version') == version and hal.findtext('interface/instance') == 'default'
        if name == 'mapper':
            assert hal.find('transport').get('arch') == '32+64'
    assert evaluate(tree, 'false') == evaluate(tree, 'true')
    print('Clean patch application, common VINTF and package selection OK')


with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
    test(Path(tmp))
