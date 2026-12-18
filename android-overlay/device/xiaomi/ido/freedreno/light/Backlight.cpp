// SPDX-License-Identifier: Apache-2.0
#include "Backlight.h"

#include <errno.h>
#include <fcntl.h>
#include <string>
#include <unistd.h>
#include <utility>

#include <android-base/unique_fd.h>

namespace ido {
namespace {
using android::base::unique_fd;

struct Provider {
    const char* path;
    unsigned maximum;
};

// Linux 6.1 device parents and class names for the six ido DTBs.
// Do not choose an arbitrary backlight by enumeration order or resolution.
constexpr Provider providers[] = {
    {"/devices/platform/backlight/backlight/backlight", 10},
    {"/devices/platform/soc@0/1a00000.display-subsystem/1a98000.dsi/1a98000.dsi.0/backlight/1a98000.dsi.0", 255},
};

unsigned level(uint32_t color, unsigned maximum) {
    // HIDL light 2.0 luminance. Ignore alpha and reserve zero for off.
    const unsigned y = (77 * ((color >> 16) & 255) + 150 * ((color >> 8) & 255) +
                        29 * (color & 255)) >> 8;
    const unsigned scaled = y * maximum / 255;
    return y && !scaled ? 1 : scaled;
}

int checkMaximum(int dir, unsigned maximum) {
    unique_fd fd(TEMP_FAILURE_RETRY(openat(dir, "max_brightness", O_RDONLY | O_CLOEXEC | O_NOFOLLOW)));
    if (fd.get() < 0) return -errno;

    // The pinned backlight core emits one decimal integer and a newline.
    // Require the complete value including EOF, with no trailing garbage.
    const std::string expected = std::to_string(maximum) + "\n";
    char buf[8];
    size_t used = 0;
    for (;;) {
        const ssize_t n = TEMP_FAILURE_RETRY(read(fd.get(), buf + used, sizeof(buf) - used));
        if (n < 0) return -errno;
        if (n == 0) break;
        used += n;
        if (used > expected.size()) return -EINVAL;
    }
    return expected.compare(0, expected.size(), buf, used) == 0 ? 0 : -EINVAL;
}
}  // namespace

int setBacklight(const char* sysfs, uint32_t argb) {
    // Resolve again after deferred probe or rebind. Keep the same directory
    // descriptor for both attributes so a reprobe cannot mix providers.
    unique_fd selected;
    unsigned maximum = 0;
    for (const Provider& provider : providers) {
        const std::string path = std::string(sysfs) + provider.path;
        unique_fd dir(TEMP_FAILURE_RETRY(open(path.c_str(), O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW)));
        if (dir.get() < 0) {
            if (errno == ENOENT) continue;
            return -errno;
        }
        if (selected.get() >= 0) return -EEXIST;
        selected = std::move(dir);
        maximum = provider.maximum;
    }
    if (selected.get() < 0) return -ENODEV;
    const int status = checkMaximum(selected.get(), maximum);
    if (status) return status;

    const std::string value = std::to_string(level(argb, maximum)) + "\n";
    unique_fd fd(TEMP_FAILURE_RETRY(openat(selected.get(), "brightness", O_WRONLY | O_CLOEXEC | O_NOFOLLOW)));
    if (fd.get() < 0) return -errno;
    // Each sysfs write is a complete command. Never send a short write's suffix.
    const ssize_t written = TEMP_FAILURE_RETRY(write(fd.get(), value.data(), value.size()));
    if (written < 0) return -errno;
    return static_cast<size_t>(written) == value.size() ? 0 : -EIO;
}
}  // namespace ido
