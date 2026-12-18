// Feed values to the two unmodified 6.1 formatters. No kernel or device calls.
#include <stdio.h>

struct drm_printer { FILE *stream; };
struct driver { const char *name; };
struct device { struct driver *driver; };
struct msm_gpu { struct device *dev; unsigned int fast_rate; };
struct msm_file_private { unsigned int seqno; unsigned long long elapsed_ns, cycles; };
struct seq_file { FILE *stream; };
struct file { void *private_data; long refs; };
struct dma_buf {
    size_t size;
    struct file *file;
    const char *exp_name, *name;
    int name_lock;
};
#define drm_printf(p, ...) fprintf((p)->stream, __VA_ARGS__)
#define seq_printf(m, ...) fprintf((m)->stream, __VA_ARGS__)
#define file_count(f) ((f)->refs)
#define spin_lock(lock) ((void)(lock))
#define spin_unlock(lock) ((void)(lock))
#include "fdinfo.inc"

int main(void)
{
    struct drm_printer p = {stdout};
    struct driver driver = {"msm"};
    struct device dev = {&driver};
    struct msm_gpu gpu = {&dev, 400000000};
    struct msm_file_private ctx = {7, 1000, 100};
    struct seq_file m = {stdout};
    // Two FDs, export cache, PRIME table and the temporary procfs reference.
    struct file file = {.refs = 5};
    struct dma_buf buf = {.size = 8192, .file = &file, .exp_name = "drm"};
    file.private_data = &buf;

    msm_gpu_show_fdinfo(&gpu, &ctx, &p);
    putchar('\n');
    dma_buf_show_fdinfo(&m, &file);
    putchar('\n');
    buf.name = "optional label";
    dma_buf_show_fdinfo(&m, &file);
}
