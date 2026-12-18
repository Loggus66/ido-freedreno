// Exercise R46 ownership, including the gap between PRIME lookup and AddFB.
#include <atomic>
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <thread>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <gralloc_handle.h>
#include "cros_gralloc_handle.h"
#include "platformminigbm.h"

#define ALOGE(...) ((void)0)
namespace android {
#include "methods.inc"
}
using namespace android;

static int first, alias;
static bool fail_prime, fail_add, fail_rm, fail_close;
static std::atomic<int> imports, adds, removes, closes;
static std::atomic<bool> live, race, looked_up, blocked, finished;
static thread_local bool probing;

// When the releaser reaches the ownership lock, let the paused lookup
// continue. Without that lock, release runs to completion before lookup
// returns. No timing assumptions about how quickly either thread runs.
extern "C" int __real_pthread_mutex_lock(pthread_mutex_t *);
extern "C" int __wrap_pthread_mutex_lock(pthread_mutex_t *mutex)
{
    if (probing) {
        probing = false;
        int ret = pthread_mutex_trylock(mutex);
        if (!ret)
            return 0;
        assert(ret == EBUSY);
        blocked = true;
    }
    return __real_pthread_mutex_lock(mutex);
}

extern "C" int drmPrimeFDToHandle(int fd, int prime, uint32_t *handle)
{
    assert(fd == -1 && (prime == first || prime == alias));
    ++imports;
    if (fail_prime)
        return -EBADF;
    if (race) {
        assert(live);
        looked_up = true;
        while (!blocked && !finished)
            std::this_thread::yield();
    } else {
        live = true;
    }
    *handle = 7;  // same per-file handle for dup'd FDs
    return 0;
}

extern "C" int drmModeAddFB2(int fd, uint32_t w, uint32_t h, uint32_t format,
                              const uint32_t *handles, const uint32_t *pitches,
                              const uint32_t *offsets, uint32_t *id, uint32_t flags)
{
    assert(fd == -1 && w == 720 && h == 1280 && format == DRM_FORMAT_ABGR8888);
    assert(handles[0] == 7 && !handles[1] && pitches[0] == 3072 && !offsets[0] && !flags);
    if (!live) {
        std::fputs("GEM closed after PRIME lookup but before AddFB\n", stderr);
        return -ENOENT;
    }
    if (fail_add)
        return -EINVAL;
    *id = ++adds;
    return 0;
}

extern "C" int drmModeAddFB2WithModifiers(int, uint32_t, uint32_t, uint32_t,
                                           const uint32_t *, const uint32_t *, const uint32_t *,
                                           const uint64_t *, uint32_t *, uint32_t)
{
    std::abort();
}

extern "C" int drmModeRmFB(int fd, uint32_t id)
{
    assert(fd == -1 && live && id && id <= static_cast<unsigned>(adds));
    ++removes;
    probing = race;
    return fail_rm ? -EIO : 0;
}

extern "C" int drmIoctl(int fd, unsigned long op, void *arg)
{
    assert(fd == -1 && op == DRM_IOCTL_GEM_CLOSE);
    assert(static_cast<drm_gem_close *>(arg)->handle == 7);
    assert(live.exchange(false));
    ++closes;
    return fail_close ? -EIO : 0;
}

int main()
{
    int ends[2];
    assert(pipe(ends) == 0);
    first = ends[0];
    alias = dup(first);
    assert(alias >= 0);
    alignas(native_handle_t) cros_gralloc_handle h{};
    h.base.version = sizeof(native_handle_t);
    h.base.numFds = h.num_planes = 1;
    h.base.numInts = (sizeof(h) - sizeof(h.base)) / sizeof(int) - 1;
    h.magic = 0xABCDDCBA;
    h.width = 720;
    h.height = 1280;
    h.format = DRM_FORMAT_ABGR8888;
    h.droid_format = HAL_PIXEL_FORMAT_RGBA_8888;
    h.pixel_stride = 768;
    h.strides[0] = 3072;
    h.sizes[0] = h.total_size = h.strides[0] * h.height;
    h.fds[0] = first;
    buffer_handle_t handle = reinterpret_cast<buffer_handle_t>(&h);
    DrmDevice device;
    DrmMinigbmImporter importer(&device);
    assert(!importer.CanImportBuffer(handle));
    h.usage = GRALLOC_USAGE_HW_FB;
    assert(importer.CanImportBuffer(handle));

    DrmHwcBuffer old, next;
    assert(old.ImportBuffer(handle, &importer) == 0);
    h.fds[0] = alias;
    race = true;
    std::thread release([&] {
        while (!looked_up)
            std::this_thread::yield();
        old.Clear();
        finished = true;
    });
    int ret = next.ImportBuffer(handle, &importer);
    release.join();
    assert(ret == 0 && blocked && !closes && live);
    race = false;
    next.Clear();
    assert(closes == 1 && removes == 2 && !live);
    puts("Concurrent last release cannot invalidate a PRIME lookup before AddFB");

    // Conversion or PRIME failure must leave the previous FB usable.
    assert(next.ImportBuffer(handle, &importer) == 0);
    uint32_t previous = next->fb_id;
    int count = imports;
    h.fds[0] = -1;
    assert(!importer.CanImportBuffer(handle));
    assert(next.ImportBuffer(handle, &importer) == -EINVAL && imports == count);
    h.fds[0] = first;
    fail_prime = true;
    assert(next.ImportBuffer(handle, &importer) == -EBADF);
    fail_prime = false;
    fail_add = true;
    assert(next.ImportBuffer(handle, &importer) == -EINVAL);
    assert(next->fb_id == previous && live && closes == 1 && removes == 2);
    fail_add = false;
    assert(next.ImportBuffer(handle, &importer) == 0);
    assert(next->fb_id != previous && live && closes == 1 && removes == 3);
    next.Clear();
    next.Clear();
    assert(!live && closes == 2 && removes == 4);

    // Failure on the only reference must unwind without removing an FB.
    hwc_drm_bo_t bo{};
    fail_add = true;
    assert(importer.ImportBuffer(handle, &bo) == -EINVAL);
    assert(!bo.fb_id && !bo.gem_handles[0] && closes == 3 && removes == 4);
    fail_add = false;

    // Check release errors and prohibit a second attempt on consumed IDs.
    for (int i = 0; i < 2; ++i) {
        assert(importer.ImportBuffer(handle, &bo) == 0);
        fail_rm = i == 0;
        fail_close = i == 1;
        assert(importer.ReleaseBuffer(&bo) == -EIO);
        assert(!bo.fb_id && !bo.gem_handles[0]);
        assert(importer.ReleaseBuffer(&bo) == 0);
        assert(closes == 4 + i && removes == 5 + i);
    }
    assert(adds == removes);
    assert(close(first) == 0 && close(alias) == 0 && close(ends[1]) == 0);
    puts("PRIME, AddFB, RmFB and GEM_CLOSE error paths preserve borrowed FDs");
}
