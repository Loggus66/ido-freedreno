#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-bootstrap.sh"

(cd "$BOOTSTRAP_ROOT" && sha256sum -c manifests/INPUTS.sha256 --quiet)
bootstrap_fetch_archive linux
bootstrap_fetch_git drm_hwcomposer
bootstrap_fetch_git minigbm
bootstrap_copy_input external/mesa3d work/mesa3d
bootstrap_copy_input external/libdrm work/libdrm
bootstrap_apply_overlay linux-overlay work/linux

mkdir -p "$BOOTSTRAP_ROOT/work/rea" "$BOOTSTRAP_ROOT/out"
printf '%s\n' \
  "source work area is ready:" \
  "  $BOOTSTRAP_ROOT/work/linux" \
  "  $BOOTSTRAP_ROOT/work/mesa3d" \
  "  $BOOTSTRAP_ROOT/work/libdrm" \
  "  $BOOTSTRAP_ROOT/work/drm_hwcomposer" \
  "  $BOOTSTRAP_ROOT/work/minigbm"
