#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
build="$root/out/mesa-host"
jobs=${JOBS:-4}
[[ -f $build/meson-private/coredata.dat ]] || { echo "run scripts/build-mesa-host.sh first" >&2; exit 1; }
meson test -C "$build" --no-rebuild --print-errorlogs -j"$jobs" "$@"
