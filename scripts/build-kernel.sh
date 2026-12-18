#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
linux="$root/work/linux"
out="$root/out/kernel"
defconfig=${DEFCONFIG:-ido_freedreno_defconfig}
jobs=${JOBS:-4}
cross=${CROSS_COMPILE:-aarch64-linux-gnu-}

[[ -f $linux/Makefile ]] || { echo "run scripts/fetch-sources.sh first" >&2; exit 1; }
[[ -f $linux/arch/arm64/configs/$defconfig ]] || {
  echo "missing $linux/arch/arm64/configs/$defconfig; add it through linux-overlay or use DEFCONFIG=defconfig for a baseline build" >&2
  exit 1
}
command -v "${cross}gcc" >/dev/null || { echo "missing ${cross}gcc; run scripts/install-debian-deps.sh" >&2; exit 1; }

make -C "$linux" O="$out" ARCH=arm64 CROSS_COMPILE="$cross" "$defconfig"
make -C "$linux" O="$out" ARCH=arm64 CROSS_COMPILE="$cross" -j"$jobs" Image.gz dtbs "$@"
printf '%s\n' "kernel and DTB outputs are under $out/arch/arm64/boot"
