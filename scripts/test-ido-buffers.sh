#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mini=${MINIGBM:-work/minigbm}
out=$(mktemp -d work/ido-buffers.XXXXXXXX)
trap 'rm -rf -- "$out"' EXIT
flags=(-DIDO_LINEAR -I"$mini" -Iinputs/lineageos/external/libdrm -Iinputs/lineageos/external/libdrm/include/drm)
c++ -std=c++14 -Wall -Werror "${flags[@]}" -I"$mini/cros_gralloc" \
    -Iinputs/lineageos/system/core/libcutils/include tests/ido-handle.cpp -o "$out/handle"
"$out/handle"
cc -std=gnu11 -D_GNU_SOURCE -DDRV_MSM "${flags[@]}" -ffunction-sections -fdata-sections \
    tests/ido-msm.c "$mini"/{helpers,helpers_array,drv}.c -Wl,--gc-sections -ldrm -pthread -o "$out/msm"
"$out/msm"
echo 'ido layout and handle checks passed'
