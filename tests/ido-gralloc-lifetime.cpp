// Feed synthetic BO metadata to R46 allocation and track real host FD ownership.
#include "cros_gralloc/cros_gralloc_driver.h"
#include "drv_priv.h"
#include <cassert>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>
#include <xf86drm.h>

static driver source{};
static bo buffer{};
static int backing_fd, exported_fd, exports, destroyed, closed, deleted;
static bool fail_second_plane;

extern "C" uint32_t __wrap_drv_resolve_format(driver *, uint32_t format, uint64_t)
{
    return format;
}

extern "C" bo *__wrap_drv_bo_create(driver *, uint32_t width, uint32_t height,
                                     uint32_t format, uint64_t)
{
    buffer = {};
    buffer.drv = &source;
    buffer.meta.width = width;
    buffer.meta.height = height;
    buffer.meta.format = format;
    buffer.meta.num_planes = fail_second_plane ? 2 : 1;
    buffer.meta.strides[0] = 3072;
    buffer.meta.sizes[0] = buffer.meta.total_size = height * buffer.meta.strides[0];
    buffer.handles[0].u32 = buffer.handles[1].u32 = 7;
    return &buffer;
}

extern "C" void __wrap_drv_bo_destroy(bo *obj)
{
    assert(obj == &buffer);
    ++destroyed;
}

extern "C" int __wrap_drmPrimeHandleToFD(int fd, uint32_t handle, uint32_t flags, int *out)
{
    assert(fd == source.fd && handle == 7 && (flags & DRM_CLOEXEC));
    if (++exports > 1) {
        assert(fail_second_plane);
        return -EIO;
    }
    exported_fd = fcntl(backing_fd, F_DUPFD_CLOEXEC, 3);
    assert(exported_fd >= 0);
    *out = exported_fd;
    return 0;
}

extern "C" int native_handle_close(const native_handle_t *h)
{
    assert(h->numFds == 1 && h->data[0] == exported_fd && !closed);
    ++closed;
    return close(exported_fd);
}

extern "C" int native_handle_delete(native_handle_t *h)
{
    assert(closed == 1 && !deleted);
    ++deleted;
    free(h);
    return 0;
}

void check_gralloc_lifetime()
{
    int ends[2];
    assert(pipe(ends) == 0);
    backing_fd = ends[0];
    cros_gralloc_driver allocator;
    cros_gralloc_buffer_descriptor desc{};
    desc.width = 720;
    desc.height = 1280;
    desc.drm_format = DRM_FORMAT_ABGR8888;
    desc.name = "ido allocation";
    buffer_handle_t handle = nullptr;
    assert(allocator.allocate(&desc, &handle) == 0);
    auto h = ido_handle(handle);
    assert(ido_scanout(h) && h->fds[0] == exported_fd && h->pixel_stride == 768);
    assert(allocator.retain(handle) == 0);
    assert(allocator.release(handle) == 0 && !destroyed && !closed && !deleted);
    assert(fcntl(exported_fd, F_GETFD) == FD_CLOEXEC);
    assert(allocator.release(handle) == 0);
    assert(destroyed == 1 && closed == 1 && deleted == 1);
    assert(fcntl(exported_fd, F_GETFD) == -1 && errno == EBADF);

    fail_second_plane = true;
    exports = 0;
    handle = nullptr;
    desc.drm_format = DRM_FORMAT_NV12;
    assert(allocator.allocate(&desc, &handle) == -EIO && handle == nullptr);
    assert(exports == 3);  // first export, failed second plane and its read-only retry
    assert(destroyed == 2 && closed == 1 && deleted == 1);
    assert(fcntl(exported_fd, F_GETFD) == -1 && errno == EBADF);
    assert(close(ends[0]) == 0 && close(ends[1]) == 0);
    puts("gralloc releases the owned handle once and unwinds a partial FD export");
}
