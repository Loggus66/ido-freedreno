// Host harness for five selected LineageOS 18.1 functions. No device I/O.
#include <algorithm>
#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <set>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using std::string;

#define LOG(level) std::clog << "\n"
#define FS_MGR_CHECK(condition) assert(condition)

static string Dirname(const string& path) {
    return fs::path(path).parent_path().string();
}

static bool Realpath(const string& path, string* result) {
    std::error_code error;
    *result = fs::canonical(path, error).string();
    return !error;
}

static bool StartsWith(const string& value, const string& prefix) {
    return value.compare(0, prefix.size(), prefix) == 0;
}

struct Uevent {
    string path, partition_name, device_name;
};

struct DeviceHandler {
    string sysfs_mount_point_;
    std::set<string> boot_devices_;
    bool FindPlatformDevice(string, string*) const;
    std::vector<string> GetBlockDeviceSymlinks(const Uevent&) const;

    // Fail if a fixture takes a non-platform path.
    bool FindPciDevicePrefix(const string&, string*) const { std::abort(); }
    bool FindVbdDevicePrefix(const string&, string*) const { std::abort(); }
    bool FindDmDevice(const string&, string*, string*) const { std::abort(); }
};

#include "selected.inc"

int main(int argc, char** argv) {
    assert(argc == 4);
    const string root = fs::canonical(argv[1]).string();
    const string cmdline = argv[2];
    const string platform = "/devices/platform/soc@0/7824900.mmc";
    const string partition = platform + "/mmc_host/mmc0/mmc0:0001/block/mmcblk0/mmcblk0p1";
    fs::create_directories(root + "/bus/platform");
    fs::create_directories(root + partition);
    fs::create_directory_symlink(root + "/bus/platform", root + platform + "/subsystem");

    string value;
    assert(fs_mgr_get_boot_config_from_kernel(cmdline, "boot_devices", &value));
    assert(value == "soc@0/7824900.mmc");
    // GetBootDevices splits on comma. This board supplies one controller.
    DeviceHandler handler{root, {value}};
    const Uevent event{partition, "system", "mmcblk0p1"};
    const string device = "/dev/block/platform/" + value + "/mmcblk0p1";
    auto links = handler.GetBlockDeviceSymlinks(event);
    assert((links == std::vector<string>{argv[3], "/dev/block/by-name/system", device}));

    assert(fs_mgr_get_boot_config_from_kernel(cmdline, "bootdevice", &value));
    handler.boot_devices_ = {value};
    links = handler.GetBlockDeviceSymlinks(event);
    assert((links == std::vector<string>{argv[3], device}));
    handler.boot_devices_ = {"soc@0/7824900.mmc"};
    links = handler.GetBlockDeviceSymlinks({partition, "", "mmcblk0p1"});
    assert((links == std::vector<string>{"/dev/block/by-name/mmcblk0p1", device}));
    std::clog << "\n";
}
