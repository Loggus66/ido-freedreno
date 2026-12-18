// SPDX-License-Identifier: Apache-2.0
// Link the actual ido sysfs backend. All paths are under a fresh host fixture.
#include "Backlight.h"

#include <cassert>
#include <cerrno>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <unistd.h>

namespace fs = std::filesystem;
using ido::setBacklight;

static int fault;
static int calls;
extern "C" ssize_t __real_write(int fd, const void* data, size_t count);
extern "C" ssize_t __wrap_write(int fd, const void* data, size_t count) {
    ++calls;
    if (fault == EIO) return count - 1;
    if (fault) {
        errno = fault;
        fault = 0;
        return -1;
    }
    return __real_write(fd, data, count);
}

static void put(const fs::path& path, const std::string& value) {
    std::ofstream out(path);
    out << value;
    out.close();
    assert(out);
}

static std::string get(const fs::path& path) {
    std::ifstream in(path);
    assert(in);
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

static void sweep(const char* root, const fs::path& dir, unsigned maximum) {
    const auto target = dir / "brightness";
    const auto limit = dir / "max_brightness";
    fs::create_directories(dir);
    assert(setBacklight(root, 0) == -ENOENT);
    put(limit, std::to_string(maximum) + "\n");
    assert(setBacklight(root, 0) == -ENOENT);
    assert(!fs::exists(target));

    unsigned previous = 0;
    for (unsigned x = 0; x < 256; ++x) {
        put(target, "");
        calls = 0;
        assert(setBacklight(root, 0xff000000u | x * 0x010101u) == 0);
        const unsigned expected = maximum == 255 ? x : (x && x < 26 ? 1 : x * 10 / 255);
        assert(calls == 1 && get(target) == std::to_string(expected) + "\n");
        assert(expected >= previous && expected <= maximum && (!expected == !x));
        previous = expected;
    }
    assert(previous == maximum);
    if (maximum == 255) {
        for (auto [color, expected] : {std::pair{0xff0000u, 76}, {0x00ff00u, 149},
                                       {0x0000ffu, 28}, {0x80000000u, 0}}) {
            put(target, "");
            assert(setBacklight(root, color) == 0);
            assert(get(target) == std::to_string(expected) + "\n");
        }
    }

    put(target, "untouched");
    for (const char* bad : {"", "0\n", "10", "255junk\n", "-1\n", "99999999999\n",
                            "10\n1", "255\n0", maximum == 255 ? "10\n" : "255\n"}) {
        put(limit, bad);
        assert(setBacklight(root, 0) == -EINVAL);
        assert(get(target) == "untouched");
    }
    put(limit, std::to_string(maximum) + "\n");
    for (int error : {EIO, EACCES, ENODEV}) {
        fault = error;
        calls = 0;
        assert(setBacklight(root, 0xffffff) == -error);
        assert(calls == 1 && get(target) == "untouched");
    }
    fault = EINTR;
    calls = 0;
    assert(setBacklight(root, 0) == 0 && calls == 2);
    fs::remove(target);
    fs::create_symlink(limit, target);
    assert(setBacklight(root, 0) == -ELOOP);
    assert(get(limit) == std::to_string(maximum) + "\n");
    fs::remove(target);
    put(target, "untouched");
}

int main(int argc, char** argv) {
    assert(argc == 4);
    const char* root = argv[1];
    const fs::path pwm = std::string(root) + argv[2];
    const fs::path dcs = std::string(root) + argv[3];
    assert(fs::is_empty(root));
    const auto other = fs::path(root) / "devices/platform/unrelated/backlight/test";
    fs::create_directories(other);
    put(other / "max_brightness", "255\n");
    put(other / "brightness", "untouched");
    assert(setBacklight(root, 0) == -ENODEV);
    sweep(root, pwm, 10);
    fs::rename(pwm, pwm.string() + ".offline");
    assert(setBacklight(root, 0) == -ENODEV);
    sweep(root, dcs, 255);
    fs::rename(pwm.string() + ".offline", pwm);
    assert(setBacklight(root, 0) == -EEXIST);
    for (const auto& dir : {other, pwm, dcs}) assert(get(dir / "brightness") == "untouched");
    std::cout << "PWM and DCS: 512 grey levels, color, reprobe, conflict and I/O controls passed\n";
}
