# Environment, REA, and analysis tools

## Host and resource assumptions

The external agent's host is **Kubuntu 26.04 LTS on x86_64**; the automated tool archives target Linux x86_64. Debian 13 was the preparation host on which package-name resolution was checked. Package availability and builds on Kubuntu 26.04 remain to be verified there.

The **Linux 6.1** download is source code for this package's mainline display/GPU development target. It is cross-compiled as AArch64 under `work/linux`; it is not a host-kernel requirement, and neither installation nor a host reboot into 6.1 is needed. Kubuntu can keep running its own supported kernel. The version pins a reproducible mainline API, device-tree binding, and patch baseline; it does not claim that the phone already runs 6.1 or that the next production flash should jump directly to it. Production integration remains source-first on 3.10 followed by staged 5.4+ migrations, with explicit adaptation of this work.

Reserve about 10 GiB for the repository, extracted Linux/kernel outputs, Mesa host build, REA, Ghidra/JDK, and temporary files. Start with `JOBS=4`; reduce to 2 if a compiler or agent is SIGKILLed. Do not run Ghidra at the same time as a large kernel or Mesa build.

Network budget:

| Download | Pinned bytes |
|---|---:|
| Linux 6.1 tarball | 134,728,520 |
| Node.js 22.23.4 | 31,029,996 |
| Temurin JDK 25.0.5.1+2 | 141,362,230 |
| Ghidra 12.2 | 569,712,708 |
| **Total of these four** | **876,833,454** |

REA, Rizin, `drm_hwcomposer`, `minigbm`, and operating-system packages are additional. The target is approximately 1 GB of network traffic, not a strict promise independent of distro package choices. Unpacked sizes are larger; REA alone declares about 208 MiB unpacked.

## 1. Verify inputs before installation

```bash
./scripts/check-inputs.sh
```

This verifies every pristine input, the graphics inventory, required display sources, and the large-download budget arithmetic. Stop on a mismatch rather than analyzing changed bytes while citing the original hashes.

## 2. Install build dependencies

On Debian/Ubuntu:

```bash
./scripts/install-debian-deps.sh
```

The script uses root directly or `sudo`; it does not silently escalate on a non-Debian host. It installs native/cross compilers, AArch64 and ARM binutils, `dtc`, Meson/Ninja, libdrm/Mesa dependencies, Python ELF/pwntools support, `binwalk`, and ordinary archive/build utilities. On another distribution, read the package list in the script and install equivalents.

For the supplied Mesa X11/Wayland build the explicit dependencies include
`libxcb-shm0-dev` and `libwayland-egl-backend-dev`. Verify with
`pkg-config --modversion xcb-shm wayland-egl-backend`. The package installer
modifies the host. Skip it on provisioned systems. Local tools and REA
registration are optional for the build and offline checks below.

Useful direct commands include:

```bash
aarch64-linux-gnu-readelf -h -d -W inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/egl/libGLESv2_adreno.so
arm-linux-gnueabi-readelf -h -d -W inputs/vendor/xiaomi/ido/proprietary/vendor/lib/egl/libGLESv2_adreno.so
aarch64-linux-gnu-objdump -d inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/egl/libGLESv2_adreno.so
arm-linux-gnueabi-objdump -d -M force-thumb inputs/vendor/xiaomi/ido/proprietary/vendor/lib/egl/libGLESv2_adreno.so
binwalk inputs/images/ido-Image.gz-dtb
```

`readelf -Ws`, `nm -D`, and `objdump -T` answer different symbol questions; use the one appropriate to the claim. Static inspection never proves runtime behavior.

## 3. Install pinned local tools

```bash
./scripts/install-tools.sh --all
source scripts/env.sh
```

Everything is installed beneath `.tools/`; no system Node or Java installation is replaced. Staged alternatives are:

```bash
./scripts/install-tools.sh --rea       # Node.js and REA only
./scripts/install-tools.sh --ghidra    # Temurin JDK and Ghidra
./scripts/install-tools.sh --rizin     # build pinned Rizin from source
./scripts/install-tools.sh --node      # only the pinned Node.js runtime
```

The download helper verifies SHA-256 and byte size before extraction. Existing valid tool installations are reused. A directory with no matching bootstrap marker is never overwritten implicitly.

### Node.js and REA

REA 7.1.0 requires Node `^22.23.4`, `^24.22.1`, or `>=26.12.1`; unsupported Node 23/25 and earlier 22/24 releases are not interchangeable. The script installs Node 22.23.4 and `rea-agents@7.1.0` from the official npm registry. `manifests/DOWNLOADS.json` also records the package integrity value.

If a compatible system Node already exists, a manual local installation is also valid:

```bash
npm install --prefix .tools/rea --no-audit --no-fund --save-exact rea-agents@7.1.0
export PATH="$PWD/.tools/rea/node_modules/.bin:$PATH"
```

### Ghidra and Java

REA 7.1.0 accepts Ghidra 12.x starting at **12.2**, not 12.1. Ghidra 12.2 declares JDK 25 or newer and requires a full 64-bit JDK, including `javac`. The script pins Temurin 25.0.5.1+2 and exports:

```bash
export JAVA_HOME="$PWD/.tools/jdk"
export GHIDRA_INSTALL_DIR="$PWD/.tools/ghidra"
```

The official Ghidra archive supplies a native decompiler for Linux x64. On Linux ARM64, use native Node/JDK builds and compile Ghidra's native components according to its release instructions; do not reuse the x86_64 archives or place an x86 decompiler in an ARM directory.

Ghidra 12.2 has documented switch-analysis limitations, including an AArch64 byte-offset switch case that can lose jump-table flow and truncate a function body. Treat surprising pseudocode or missing callees as a hypothesis and verify with assembly/objdump. Source-level C declarations and recovered data types remain analyst interpretations until instruction evidence supports them.

### Rizin and other free utilities

The recommended installation builds Rizin `v0.9.1` from commit `c3a90e9226d977f58f4e9c75f78fa6b07afe13c7` and `scripts/env.sh` sets `REA_RIZIN_COMMAND`. This produces a native binary without relying on a distro Rizin package. GNU binutils, pwntools/pyelftools, and binwalk cover the other relevant free REA routes. Cutter is unnecessary for this headless task and is deliberately excluded from the download budget.

The Debian/Ubuntu dependency installer deliberately does not add an unverified third-party repository or install an unpinned `rizin` package. Use `./scripts/install-tools.sh --rizin` on Kubuntu 26.04.

#### Optional RizinOrg OBS binary package on Debian 13

The preparation host's `/etc/apt/sources.list.d/home:RizinOrg.list` points to the RizinOrg openSUSE Build Service (OBS) project. Its Debian 13 repository currently supplies `rizin 0.8.2-1`; `/usr/bin/rizin` was run to confirm that package version. This is **not** the pinned 0.9.1 configuration validated above.

For Debian 13 only, the repository can be added with a repository-specific signing key and HTTPS:

```bash
sudo install -d -m 0755 /usr/share/keyrings
curl --fail --location --silent --show-error \
  https://download.opensuse.org/repositories/home:/RizinOrg/Debian_13/Release.key \
  | sudo tee /usr/share/keyrings/home_RizinOrg.asc >/dev/null
echo 'deb [signed-by=/usr/share/keyrings/home_RizinOrg.asc] https://download.opensuse.org/repositories/home:/RizinOrg/Debian_13/ /' \
  | sudo tee /etc/apt/sources.list.d/home:RizinOrg.list
sudo apt update
sudo apt install rizin
```

The fetched public key identifies `home:RizinOrg OBS Project <home:RizinOrg@build.opensuse.org>` with fingerprint `D40A 4741 F581 F612 2C23 24E4 B8E4 03CB 8BC7 DC50` and expiry 2028-04-04. Verify the key and repository before installing packages. To intentionally use this system package with REA, set `REA_RIZIN_COMMAND="$(command -v rizin)"`, run `rizin -v`, and record the different version in evidence; do not carry over 0.9.1 test claims.

The OBS project index currently has targets through `xUbuntu_25.10`, but **no `xUbuntu_26.04` target**; its `xUbuntu_26.04/Release` URL returns HTTP 404. Do not install Debian 13 or older-Ubuntu binaries on Kubuntu 26.04. Until an exact `xUbuntu_26.04` repository exists and has been reviewed, the pinned source build is the supported installation route. If that target appears later, substitute it in both OBS URLs only after checking its `Release`, key, package version, and dependencies.

## 4. Register REA or use the CLI

Package installation does not register an MCP server. After `source scripts/env.sh`:

```bash
rea --version
rea doctor --json
rea setup
```

Select the agent you actually use, review the paths/backups/skill changes, approve only that plan, and restart the named client. Then run:

```bash
rea doctor --provider ghidra --json
rea providers --json
```

Do not run `rea setup` when REA is owned by a Claude Code/Codex/Cursor plugin; use that plugin's registration and recovery model. For another MCP-capable client, consult `rea mcp add --help` and the official manual-registration guide. Diagnose client registration, executable `PATH`, and provider availability separately.

If registration is impossible in the current agent, use one-off CLI commands and continue working:

```bash
REA_OBJDUMP_COMMAND=aarch64-linux-gnu-objdump \
  rea inspect-with-objdump \
  "$PWD/inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/egl/libGLESv2_adreno.so" \
  disassemble --json

rea execute-rizin-command \
  "$PWD/inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/egl/libGLESv2_adreno.so" \
  iI --json
```

The CLI does not establish MCP registration. For a sequence of related native questions, MCP is preferable: `open_binary` with the absolute artifact path, focused dependency/symbol/function inspections, then `close_binary` when finished. If automatic provider selection is ambiguous, inspect `binary_session` and choose an advertised provider rather than repeatedly retrying the same call.

## 5. Fetch only the required source projects

```bash
./scripts/fetch-sources.sh
```

This verifies pristine inputs and produces:

- `work/linux`: Linux 6.1 plus `linux-overlay/`.
- `work/mesa3d`: writable copy of supplied Mesa.
- `work/libdrm`: writable copy of supplied libdrm.
- `work/drm_hwcomposer` and `work/minigbm`: pinned Android 11 R46 checkouts.

No full Android manifest or source checkout is needed or permitted. Do not commit these work trees.

## Build and test entry points

```bash
# Toolchain baseline only; this does not establish ido support.
DEFCONFIG=defconfig JOBS=4 ./scripts/build-kernel.sh

# Fresh work copies only, after recording unmodified baselines.
for f in patches/linux/*.patch; do patch --batch --fuzz=0 -p1 -d work/linux <"$f"; done
patch --batch --fuzz=0 -p1 -d work/mesa3d <patches/mesa/0001-modern-host.patch
python3 scripts/ido-panels.py --check
JOBS=4 ./scripts/build-kernel.sh
python3 scripts/test-ido-kernel.py

# Mesa/Freedreno host build and host-safe tests:
JOBS=4 ./scripts/build-mesa-host.sh
JOBS=4 ./scripts/test-mesa-host.sh
python3 scripts/check-graphics-elf.py
python3 scripts/test-ido-integration.py
```

The Mesa configuration enables Freedreno, GBM, EGL/GLES, X11/Wayland host support, unit tests, and Freedreno/DRM-shim tools. These tests exercise host/build/compiler behavior only. They do not execute the retained ARM Android libraries or prove physical Adreno operation.

## Troubleshooting

- **Java rejected:** verify `java -version`, `javac -version`, `JAVA_HOME`, and Ghidra's `application.java.min/max`; a JRE is insufficient.
- **REA provider missing:** use `rea doctor --provider ghidra --json` and fix the named path/provider. Do not reinstall Node or unrelated engines automatically.
- **Wrong Node version:** use `scripts/env.sh` or the pinned local Node; do not edit the package's engine requirement.
- **OOM/SIGKILL:** stop concurrent builds/analysis, set `JOBS=2`, and resume the same build.
- **Download mismatch:** do not extract it. Keep the partial/archive for diagnosis, verify the pin against the official source, and only then change both documentation and hash deliberately.
- **Ghidra timeout or odd control flow:** do not repeat an identical cold import endlessly. Use the REA recovery guidance, increase its provider startup budget when justified, and corroborate the specific function with objdump.

Official tool references used for these instructions:

- [REA installation](https://github.com/morluto/rea/blob/main/docs/getting-started/installation.md)
- [REA reverse-engineering integrations](https://github.com/morluto/rea/blob/main/docs/reverse-engineering-tools.md)
- [Ghidra release](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build)
- [Rizin](https://github.com/rizinorg/rizin)
- [RizinOrg OBS binary packages](https://download.opensuse.org/repositories/home:/RizinOrg/)
