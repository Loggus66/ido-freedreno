#!/usr/bin/env python3
"""Exercise R46 importer source with host calls in place of libdrm and Android services."""
import os
from pathlib import Path
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HWC = Path(os.environ.get('DRM_HWC', ROOT / 'work/drm_hwcomposer')).resolve()
MINI = Path(os.environ.get('MINIGBM', ROOT / 'work/minigbm')).resolve()
SRC = ROOT / 'inputs/lineageos'


def section(path, first, after):
    source = (HWC / path).read_text()
    start = source.index(first)
    return source[start:source.index(after, start)]


def replay(tmp):
    # Keep the actual importer headers. Exclude planner, service lookup and mapper.
    (tmp / 'drmdevice.h').write_text('''#pragma once
namespace android { class DrmDevice { public: int fd() const { return -1; } }; }
''')
    (tmp / 'platform.h').write_text('''#pragma once
#include <hardware/gralloc.h>
#include "drmhwcgralloc.h"
namespace android {
''' + section('include/platform.h', 'class Importer {', 'class Planner {') +
        section('include/drmhwcomposer.h', 'class DrmHwcBuffer {', 'class DrmHwcNativeHandle {') + '}\n')
    # Compile platformdrmgeneric.cpp as a separate unit. Its unused
    # service initialization is discarded at link time.
    (tmp / 'cutils').mkdir()
    (tmp / 'cutils/properties.h').symlink_to(SRC / 'external/mesa3d/include/android_stub/cutils/properties.h')
    (tmp / 'log').mkdir()
    (tmp / 'log/log.h').write_text('#define ALOGE(...) ((void)0)\n#define ALOGI(...) ((void)0)\n')
    (tmp / 'methods.inc').write_text(
        section('platform/platformminigbm.cpp', 'int DrmMinigbmImporter::ConvertBoInfo(',
                'std::unique_ptr<Planner>') +
        section('utils/hwcutils.cpp', 'const hwc_drm_bo *DrmHwcBuffer::operator->()',
                'int DrmHwcNativeHandle::CopyBufferHandle('))
    includes = [tmp, HWC / 'platform', HWC / 'include', MINI / 'cros_gralloc',
                SRC / 'external/libdrm', SRC / 'external/libdrm/include',
                SRC / 'external/libdrm/include/drm', SRC / 'external/libdrm/android',
                SRC / 'hardware/libhardware/include', SRC / 'system/core/libcutils/include',
                SRC / 'system/core/libsystem/include', SRC / 'external/mesa3d/include/android_stub']
    sp.run(['clang++', '-std=gnu++14', '-Wall', '-Werror', '-DIDO_LINEAR', '-pthread',
            '-include', 'cstring', '-include', 'cerrno', '-ffunction-sections', '-Wl,--gc-sections',
            HWC / 'platform/platformdrmgeneric.cpp',
            *['-I' + str(path) for path in includes], ROOT / 'tests/ido-importer.cpp',
            '-Wl,--wrap=pthread_mutex_lock', '-o', 'importer'], cwd=tmp, check=True)
    sp.run([tmp / 'importer'], cwd=tmp, check=True, timeout=15)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as directory:
        replay(Path(directory))
