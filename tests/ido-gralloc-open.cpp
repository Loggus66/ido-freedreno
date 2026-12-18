// Exercise the real gralloc0 entry points, without opening any device.
#include "cros_gralloc/gralloc0/gralloc0.cc"
#include <cstdio>
#include <cstdlib>

// None of these operations belongs on a cached open or a rejected name.
extern "C" int __wrap_open(const char *, int, ...) { std::abort(); }
extern "C" int native_handle_close(const native_handle_t *) { std::abort(); }
extern "C" int sync_wait(int, int) { std::abort(); }

int main()
{
    auto &module = HAL_MODULE_INFO_SYM;
    auto *hw = &module.base.common;
    framebuffer_device_t *fb = nullptr;
    if (framebuffer_open(hw, &fb) != -EINVAL || fb)
        return 1;

    // Model an allocator that was opened earlier in the same process.
    module.alloc = std::make_unique<alloc_device_t>();
    module.initialized = true;
    alloc_device_t *alloc = nullptr;
    if (gralloc_open(hw, &alloc) || alloc != module.alloc.get())
        return 2;
    int err = framebuffer_open(hw, &fb);
    if (err != -EINVAL || fb) {
        std::fprintf(stderr, "cached fb0 returned %d, allocator alias=%d\n", err,
                     static_cast<void *>(fb) == static_cast<void *>(alloc));
        return 3;
    }

    // registerBuffer can initialize the mapper before the first gpu0 open.
    module.alloc.reset();
    if (framebuffer_open(hw, &fb) != -EINVAL || fb)
        return 4;
    if (gralloc_open(hw, &alloc) || !alloc || alloc != module.alloc.get() ||
        alloc->common.module != hw || !alloc->alloc || !alloc->free)
        return 5;
    std::puts("gralloc0 rejects fb0 before and after initialization, gpu0 OK");
}
