// Exercise the source callbacks in-process. No Binder, service lookup or HAL ABI test.
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <vector>
#include <hardware/memtrack.h>

extern "C" {
extern memtrack_module_t HAL_MODULE_INFO_SYM;
void set_kgsl_error(int);
int kgsl_opens(void);
}

// Value types for the extracted functions, with enums from Android 11 types.hal.
#include "enums.inc"
static_assert(static_cast<int>(MemtrackType::NUM_TYPES) == MEMTRACK_NUM_TYPES);
static_assert(static_cast<int>(MemtrackType::GL) == MEMTRACK_TYPE_GL);
static_assert(static_cast<int>(MemtrackType::GRAPHICS) == MEMTRACK_TYPE_GRAPHICS);
static_assert(static_cast<int>(MemtrackFlag::SMAPS_UNACCOUNTED) == MEMTRACK_FLAG_SMAPS_UNACCOUNTED);

struct MemtrackRecord {
    uint64_t sizeInBytes;
    uint32_t flags;
};
template<typename T> using hidl_vec = std::vector<T>;
template<typename T> struct Return {
    bool isOk() const { return true; }
};
using Void = Return<void>;
using getMemory_cb = std::function<void(MemtrackStatus, hidl_vec<MemtrackRecord>)>;
struct Memtrack {
    const memtrack_module_t *mModule;
    Return<void> getMemory(int32_t, MemtrackType, getMemory_cb);
};
#include "adapter.inc"

namespace android {
template<typename T> using sp = T*;
}

// Observe the adapter result, then optionally inject a defined HIDL failure
// to check how the real client handles that status.
struct IMemtrack {
    Memtrack adapter{&HAL_MODULE_INFO_SYM};
    std::vector<MemtrackType> calls;
    MemtrackType fail = MemtrackType::NUM_TYPES;

    Return<void> getMemory(int32_t pid, MemtrackType type, getMemory_cb cb) {
        calls.push_back(type);
        if (type == fail) {
            cb(MemtrackStatus::TYPE_NOT_SUPPORTED, {});
            return Void();
        }
        int callbacks = 0;
        auto ret = adapter.getMemory(pid, type, [&](auto status, auto records) {
            ++callbacks;
            assert(status == MemtrackStatus::SUCCESS);
            cb(status, records);
        });
        assert(callbacks == 1);
        return ret;
    }
};
static IMemtrack service;
static IMemtrack *get_instance() { return &service; }
#include "client.inc"

int main() {
    auto &module = HAL_MODULE_INFO_SYM;
    assert(module.init(&module) == 0);
    memtrack_proc p{};
    for (int error : {0, ENOENT, EACCES}) {
        for (auto type : {MEMTRACK_TYPE_GL, MEMTRACK_TYPE_GRAPHICS}) {
            set_kgsl_error(error);
            size_t count = 0;
            memtrack_record rows[2];
            assert(module.getMemory(&module, 123, type, nullptr, &count) == 0);
            assert(count == 2 && kgsl_opens() == 0);
            assert(module.getMemory(&module, 123, type, rows, &count) == -error);
        }
        set_kgsl_error(error);
        service.calls.clear();
        assert(memtrack_proc_get(&p, 123) == 0);
        assert(service.calls.size() == MEMTRACK_NUM_TYPES && kgsl_opens() == 2);
        for (int i = 0; i < MEMTRACK_NUM_TYPES; ++i) {
            assert(static_cast<int>(service.calls[i]) == i);
            bool supported = i == MEMTRACK_TYPE_GL || i == MEMTRACK_TYPE_GRAPHICS;
            assert(p.types[i].records.size() == (supported && !error ? 2 : 0));
        }
        assert(memtrack_proc_gl_total(&p) == (error ? 0 : 8192));
        assert(memtrack_proc_gl_pss(&p) == (error ? 0 : 4096));
        assert(memtrack_proc_graphics_total(&p) == (error ? 0 : 8192));
        assert(memtrack_proc_graphics_pss(&p) == (error ? 0 : 8192));
    }
    puts("CAF control and ENOENT/EACCES: Android returns success even for empty GL/GRAPHICS");

    size_t count = 0;
    assert(module.getMemory(&module, 123, MEMTRACK_TYPE_OTHER, nullptr, &count) == -EINVAL);
    set_kgsl_error(0);
    auto no_callback = module;
    no_callback.getMemory = nullptr;
    service.adapter.mModule = &no_callback;
    assert(memtrack_proc_get(&p, 123) == 0 && kgsl_opens() == 0);
    for (const auto &type : p.types) assert(type.records.empty());
    service.adapter.mModule = &module;
    service.calls.clear();
    service.fail = MemtrackType::OTHER;
    assert(memtrack_proc_get(&p, 123) == -1);
    assert(service.calls.size() == 1 && service.calls[0] == MemtrackType::OTHER);
    assert(kgsl_opens() == 0);
    service.fail = MemtrackType::GL;
    service.calls.clear();
    assert(memtrack_proc_get(&p, 123) == -1);
    assert(service.calls.size() == 2 && kgsl_opens() == 0);
    puts("Injected TYPE_NOT_SUPPORTED: client aborts at OTHER or GL before GRAPHICS");
}
