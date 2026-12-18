# A11 · Where Android 11 loses GPU memory information

**Partial at db66db4.** The current CAF path can report success when
KGSL is missing. Linux 6.1 does not expose enough information in the
two fdinfo printers to replace that path. Both product selections are
unchanged. No acceptance or blob removal follows from this test.

## Android source replay

The [A09 provider analysis](DISPLAY-SPLIT.md) identifies a candidate.
Verify the actual modules and revisions in both builds. The test links
the CAF parser from [DISPLAY-SOURCES](../manifests/DISPLAY-SOURCES.tsv)
at 4e02428 to the getMemory body from [Memtrack.cpp](../manifests/LEGACY-SOURCES.tsv)
at 73214dc. [Nine source pins](../manifests/MEMTRACK-SOURCES.tsv)
cover the interface, service wiring, VTS, policy and the client. The
LineageOS android manifest at 59af7b66b1b48921fe7d2ee357a368f405c6c99f
selects platform/system/memory/libmemtrack via the AOSP remote at
android-11.0.0_r46. Its memtrack.cpp at e3d7988 is cached as
libmemtrack.cpp to distinguish it from the adapter.

[Host test](../tests/ido-memtrack-client.cpp) uses the real two-pass
adapter logic, query loop and sums. A local callback replaces transport
and service discovery. File reads use the [CAF fixture](../tests/ido-memtrack.c).
All byte counts are synthetic. No target ABI, Binder or policy was tested.

| Input | Adapter result | Android 11 client result |
|---|---|---|
| SurfaceFlinger control | Two records per supported type | GL total 8192, GL PSS 4096, GRAPHICS total and PSS 8192 |
| KGSL missing or denied | Count succeeds, fill returns -ENOENT or -EACCES, callback returns SUCCESS with empty vectors | Query succeeds with zero totals even after the nonzero control |
| Missing getMemory pointer | SUCCESS with empty vectors | Query succeeds with zero totals |
| CAF OTHER count returns -EINVAL | SUCCESS with empty vector | Loop proceeds to GL and GRAPHICS |
| Inject TYPE_NOT_SUPPORTED at OTHER or GL | Test control bypasses the adapter for that type | Query returns -1 before GRAPHICS |

The HIDL enum spells the last status TYPE_NOT_SUPPORTED despite the
TYPE_NOT_FOUND comment. The client stops on any non-success status.
Its PSS helpers sum SMAPS_UNACCOUNTED records directly, so they cannot
repair a shared buffer counted in full by multiple producers. Discard
the entire result on error. Later slots of a reused structure may still
hold earlier results. The reviewed VTS source checks flags on returned
records and requires MEMORY_TRACKING_NOT_SUPPORTED for all types or none.
An empty successful vector evades the per-record checks. VTS was not run.

## Linux evidence and counterexample

[Source pins and checks](../scripts/test-ido-memtrack.py) match six files
from the pinned 6.1 archive. The built out/kernel/vmlinux has SHA-256
`d333a4af452bf4dd6dd18d7c93dbf670fa27aa5f5720f5cbbf997d2ea27c9151`.
The host test checks symbols, then compiles the original formatter bodies
with [sample arguments](../tests/ido-fdinfo.c). It never executes vmlinux.

* drivers/gpu/drm/msm/msm_drv.c assigns a sequence number on open.
  msm_fop_show_fdinfo returns early without a GPU. Otherwise msm_gpu.c
  prints driver, client ID, GPU time, cycles and maximum frequency. A
  duplicated descriptor can identify the same client. No GEM byte count
  or allocation purpose is emitted. msm_gem.c creates a handle without
  requiring export. A native object can be absent from every DMA-BUF row.
* fs/proc/fd.c adds the inode. drivers/dma-buf/dma-buf.c assigns a
  DMA-BUF-specific inode and prints size, file reference count minus the
  temporary procfs reference, exporter and optional name. Group identified
  DMA-BUFs by inode within one stable snapshot. Two FDs for one 8192-byte
  buffer sum to 16384. Another process can hold the same object.
* drivers/gpu/drm/drm_prime.c caches the export on the object and holds
  a reference in the PRIME table. Import can retain that reference after
  close of the DMA-BUF FD. The count includes kernel references. It cannot
  serve as the divisor for SHARED_PSS.
* In the second fixture both PIDs have open DRM clients. PID 123 holds
  both buffer FDs. If its client also owns the sole GEM handle, its share
  is 8192 bytes. If PID 456 exported the object and kept the handle,
  PID 123's share is 4096. The printed fields are identical in both
  models. This example assumes the same resident size in both cases.
  Neither formatter determines residency, smaps coverage or which object
  is a graphics surface used by GL.

PROC_FS, DRM_MSM and DMA_SHARED_BUFFER are built in. DMABUF_SYSFS_STATS
is off. Even when enabled, dma-buf-sysfs-stats.c publishes global size
and exporter by inode. Opening another PID's fdinfo goes through
ptrace_may_access with PTRACE_MODE_READ_FSCREDS. The two base policy
files establish the server domain and IPC. Effective access requires
the merged policy and the real service credentials. No additional proc,
debugfs or SELinux permissions were granted.

## Decision and exit criteria

Keep A11 open. A replacement needs object identity across GEM handles,
PRIME and duplicated FDs, a process ownership model, resident bytes and
smaps attribution. Trace the minigbm allocation and export path alongside
Mesa private BOs. Prove an imported surface appears only in GRAPHICS.
Use a backend with explicit unsupported and read-error behavior, and test
the whole client loop with the actual mix of supported types. Changing
only the wrapper to propagate every failure would lose supported types
on the CAF backend. Preserve rollback. See the [integration tests](DEVICE-TEST-PLAN.md).
