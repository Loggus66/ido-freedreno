#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mini=${MINIGBM:-work/minigbm}
src=inputs/lineageos
tmp=$(mktemp -d work/ido-gralloc.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
flags=(-DIDO_LINEAR -DDRV_MSM -I"$mini" -I"$src/external/libdrm" -I"$src/external/libdrm/include/drm")
for unit in drv helpers helpers_array msm evdi nouveau udl vgem virtio_gpu; do
    cc -std=gnu11 -D_GNU_SOURCE "${flags[@]}" -c "$mini/$unit.c" -o "$tmp/$unit.o"
done
# Android headers normally pull in these standard declarations indirectly.
sanitize=()
if [[ ${IDO_ASAN:-0} == 1 ]]; then
    # Use the host GCC runtime even when Clang's compiler-rt is absent.
    sanitize=(-fsanitize=address -fno-sanitize-link-runtime -Wl,--no-as-needed -lasan)
fi
clang++ "${sanitize[@]}" -std=gnu++14 -include cstddef -include memory -include atomic -include cstring \
    "${flags[@]}" -I"$src/hardware/libhardware/include" -I"$src/system/core/libcutils/include" \
    -I"$src/system/core/libsystem/include" -I"$src/system/core/libsync/include" \
    -I"$src/frameworks/native/libs/nativewindow/include" -I"$src/frameworks/native/libs/nativebase/include" \
    -I"$src/external/mesa3d/include/android_stub" tests/ido-gralloc-{open,lifetime}.cpp \
    "$mini"/cros_gralloc/cros_gralloc_{buffer,driver,helpers}.cc "$tmp"/*.o \
    -Wl,--wrap=open,--wrap=drv_resolve_format,--wrap=drv_bo_create,--wrap=drv_bo_destroy \
    -Wl,--wrap=drmPrimeHandleToFD -ldrm -pthread -o "$tmp/test"
"$tmp/test"
