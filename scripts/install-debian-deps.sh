#!/usr/bin/env bash
set -euo pipefail

if ! command -v apt-get >/dev/null; then
  echo "this installer supports Debian/Ubuntu; install the equivalent packages listed in docs/ENVIRONMENT.md" >&2
  exit 1
fi

run_apt() {
  if [[ $(id -u) -eq 0 ]]; then
    DEBIAN_FRONTEND=noninteractive apt-get "$@"
  else
    if ! command -v sudo >/dev/null; then
      echo "root privileges are required for distro packages; rerun as root or install them manually" >&2
      exit 1
    fi
    sudo env DEBIAN_FRONTEND=noninteractive apt-get "$@"
  fi
}

run_apt update
run_apt install --no-install-recommends -y \
  bc bison binwalk build-essential ca-certificates clang cmake curl device-tree-compiler \
  dwarves flex gcc-aarch64-linux-gnu gcc-arm-linux-gnueabi gettext git kmod \
  libdrm-dev libelf-dev libexpat1-dev libglvnd-dev liblz4-dev libpciaccess-dev \
  libssl-dev libunwind-dev libwayland-dev libwayland-egl-backend-dev libx11-dev libx11-xcb-dev libxcb-dri2-0-dev \
  libxcb-dri3-dev libxcb-glx0-dev libxcb-present-dev libxcb-randr0-dev \
  libxcb-shm0-dev libxcb-sync-dev libxcb-xfixes0-dev libxcb1-dev libxdamage-dev libxext-dev \
  libxfixes-dev libxrandr-dev libxshmfence-dev libxxf86vm-dev libzstd-dev \
  llvm meson ninja-build pkg-config python3 python3-mako python3-packaging \
  python3-pip python3-pwntools python3-pyelftools python3-venv python3-yaml \
  rsync unzip wayland-protocols xz-utils zlib1g-dev

printf '%s\n' "distro dependencies installed; tool archives remain under .tools and are installed by scripts/install-tools.sh"
