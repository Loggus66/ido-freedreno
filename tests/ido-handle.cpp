// SPDX-License-Identifier: MIT
#include <cassert>
#include "cros_gralloc_handle.h"

int main()
{
    alignas(native_handle_t) cros_gralloc_handle h{};
    const void *storage = &h;
    auto valid = [&]() { return ido_scanout(ido_handle(static_cast<buffer_handle_t>(storage))); };
    assert(!valid() && !ido_handle(nullptr));
    h.base.version = sizeof(native_handle_t);
    h.base.numFds = 1;
    h.base.numInts = (sizeof(h) - sizeof(h.base)) / sizeof(int) - 1;
    h.num_planes = 1;
    h.width = 720;
    h.height = 1280;
    h.pixel_stride = 768;
    h.strides[0] = 3072;
    h.sizes[0] = h.total_size = h.strides[0] * h.height;
    h.magic = 0xABCDDCBA;
    h.format = DRM_FORMAT_ABGR8888;
    h.fds[0] = 0; // A valid descriptor number. No hardware I/O.
    assert(valid());
    auto good = h;
    h.base.numInts--;
    assert(!valid());
    h = good;
    h.format_modifier = DRM_FORMAT_MOD_QCOM_COMPRESSED;
    assert(!valid());
    h = good;
    h.fds[0] = -1;
    assert(!valid());
    h = good;
    h.usage = 0x02000000;
    assert(!valid());
    h.usage = 0x4000;
    assert(!valid());
    h = good;
    h.format = DRM_FORMAT_NV12;
    assert(!valid());
    h = good;
    h.num_planes = 2;
    assert(!valid());
    h = good;
    h.strides[0]--;
    assert(!valid());
    h = good;
    h.total_size--;
    assert(!valid());
    h = good;
    h.pixel_stride = UINT32_MAX;
    assert(!valid());
    h = good;
    h.format = DRM_FORMAT_RGB565;
    h.strides[0] = h.pixel_stride * 2;
    assert(valid());
}
