#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
source_tree="$root/work/mesa3d"
build="$root/out/mesa-host"
jobs=${JOBS:-4}

[[ -f $source_tree/meson.build ]] || { echo "run scripts/fetch-sources.sh first" >&2; exit 1; }
for command in meson ninja python3 pkg-config; do
  command -v "$command" >/dev/null || { echo "missing Mesa build dependency: $command" >&2; exit 1; }
done

if [[ -f $build/meson-private/coredata.dat ]]; then
  meson setup --reconfigure "$build" "$source_tree"
else
  meson setup "$build" "$source_tree" \
    --buildtype debugoptimized \
    -Dgallium-drivers=freedreno \
    -Dvulkan-drivers= \
    -Dplatforms=x11,wayland \
    -Dgles1=enabled \
    -Dgles2=enabled \
    -Dgbm=enabled \
    -Dglx=dri \
    -Dglvnd=true \
    -Dbuild-tests=true \
    -Dtools=freedreno,drm-shim
fi
ninja -C "$build" -j"$jobs" "$@"
printf '%s\n' "Mesa host build completed in $build; run scripts/test-mesa-host.sh for host-only tests"
