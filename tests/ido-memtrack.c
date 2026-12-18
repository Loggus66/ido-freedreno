// Run both pinned Qualcomm memtrack parsers against in-memory records.
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <hardware/memtrack.h>

extern memtrack_module_t HAL_MODULE_INFO_SYM;
static int missing;
static int opens;

FILE *__wrap_fopen(const char *path, const char *mode)
{
#ifdef IDO_CAF_8916
    static char name[] = "/system/bin/surfaceflinger";
    if (!strcmp(path, "/proc/123/cmdline"))
        return fmemopen(name, sizeof(name), "r");
    static char rows[] =
        "1000 1000 4096 1 ----pY gpumem arraybuffer 1\n"
        "2000 2000 4096 2 ------ gpumem arraybuffer 1\n"
        "3000 3000 8192 3 ------ ion egl_surface 1\n"
        "4000 4000 4096 4 ------ ion egl_image 1\n";
#else
    static char rows[] =
        "1000 1000 8192 1 -----pY gpumem arraybuffer 1 4096 0 0\n"
        "2000 2000 8192 2 ------- ion egl_surface 1 0 1 0\n";
#endif
    assert(!strcmp(path, "/d/kgsl/proc/123/mem") && !strcmp(mode, "r"));
    opens++;
    if (missing) {
        errno = missing;
        return NULL;
    }
    return fmemopen(rows, sizeof(rows) - 1, "r");
}

#ifdef IDO_MEMTRACK_CLIENT
void set_kgsl_error(int error)
{
    missing = error;
    opens = 0;
}

int kgsl_opens(void)
{
    return opens;
}
#else
int main(void)
{
    memtrack_module_t *module = &HAL_MODULE_INFO_SYM;
    assert(module->init(module) == 0);
    int types[] = {MEMTRACK_TYPE_GL, MEMTRACK_TYPE_GRAPHICS};
    for (int i = 0; i < 2; ++i) {
        size_t count = 0;
        struct memtrack_record records[2];
        opens = 0;
        missing = ENOENT;
        assert(module->getMemory(module, 123, types[i], NULL, &count) == 0);
        assert(count == 2 && opens == 0);
        assert(module->getMemory(module, 123, types[i], records, &count) == -ENOENT);
        assert(opens == 1);
        missing = 0;
        assert(module->getMemory(module, 123, types[i], records, &count) == 0);
        assert(opens == 2 && count == 2);
        assert(records[0].size_in_bytes == (i ? 0 : 4096));
        assert(records[1].size_in_bytes == (i ? 8192 : 4096));
    }
    puts("Qualcomm memtrack GL and GRAPHICS: missing KGSL returned -ENOENT, parser controls OK");
}
#endif
