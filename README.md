# ido Freedreno bootstrap

Standalone work package for developing a Freedreno/Mesa and mainline MSM DRM/KMS display stack for Xiaomi Redmi 3 `ido` (MSM8939, Adreno 405), intended for a clean agent with **no phone access and no full Android checkout**.

The package contains source references, the actual retained graphics binaries and A420 firmware, a built downstream kernel/DTB payload, reproducible tool/source downloads, and implementation instructions. It does **not** contain a finished Freedreno port or runtime evidence.

## Resume work

[Карта проекта на 18.12.2026](evidence/IDO-MAP.svg) показывает зависимости
и условия проверки. Текущие статусы хранятся в [чек-листе](evidence/CHECKLIST.md).

Run `python3 scripts/resume.py` for the [checklist](evidence/CHECKLIST.md)
and [current checkpoint](evidence/NEXT.md). Use `--json` for automation.
Read [the decision log](evidence/JOURNAL.md). Historical build results refer
to the source revision named in each record.

## Reference branch

See [status](evidence/STATUS.md), [offline reproduction](evidence/BUILD-RESULTS.md),
[board and buffer findings](evidence/INVENTORY.md), [kernel adaptation](evidence/KERNEL-ADAPTATION.md)
and [device integration](evidence/DEVICE-TEST-PLAN.md). The reference builds
six panel-specific DTBs. Identify the actual panel before packaging one.
Android keeps the downstream selection by default.
The optional [ido aboot wrapper](evidence/WRAPPER.md) aligns the inner
6.1 Image for the reviewed loader path. Its packaging checks run offline.
Actual loader, RAM, secondary CPU and panel evidence is still required.

## Start here

Read `AGENTS.md`. It is the governing workflow, including safety boundaries, patch layout, and required deliverables. Then read `docs/INPUTS.md`, `docs/ENVIRONMENT.md`, `docs/PORTING-PLAN.md`, and `docs/ACCEPTANCE.md`.

Quick start on the external agent's Kubuntu 26.04 LTS x86_64 host (or a compatible Debian/Ubuntu installation). The host does not need to run Linux 6.1: that version is the pinned **target kernel source** downloaded for cross-compilation to the phone's AArch64 architecture.

```bash
./scripts/check-inputs.sh
./scripts/install-debian-deps.sh
./scripts/install-tools.sh --all
source scripts/env.sh
rea doctor --json
rea setup                         # review changes and restart the selected client
./scripts/fetch-sources.sh
```

On a provisioned build host skip both installers and REA setup for the
offline checks. Follow the patch order in the build record after fetching
sources. Fetching alone copies only the kernel overlay.

REA registration is optional for source-only work; `docs/ENVIRONMENT.md` provides CLI and provider-specific instructions. Do not run `rea setup` for a plugin-managed installation or repeatedly without a changed need.

Linux 6.1 is this package's mainline reference target. It does not replace the production plan of finishing source replacements on downstream 3.10 and then moving through staged 5.4+ kernels. The final handoff must identify version-dependent work for 5.4+; no direct flash or unmodified cross-version patch application is implied.

For the owner's initial baseline commit, repository-scoped write access, and the agent's commit/push procedure, read `docs/GIT-HANDOFF.md`. The recommended delivery is a `freedreno-6.1` result branch for owner review, not a direct push to `master`.

## Repository map

- `inputs/lineageos/external/mesa3d/` — complete supplied Mesa source, including Freedreno A4xx, MSM DRM, Android makefiles, and host Meson tests.
- `inputs/lineageos/external/libdrm/` — DRM userspace reference.
- `inputs/lineageos/hardware/` and `frameworks/native/` — current gralloc/hwcomposer and Android graphics ABI references, not a standalone Android build.
- `inputs/lineageos/device/` — ido/MSM8916 product, VINTF, init, property, and SELinux inputs.
- `inputs/lineageos/kernel/xiaomi/msm8916/` — focused downstream 3.10 DTS, KGSL, MDSS/DSI, clock, regulator, and UAPI references. This is deliberately a partial, non-buildable kernel snapshot.
- `inputs/vendor/xiaomi/ido/proprietary/` — 32/64-bit Adreno userspace, related C2D/OpenCL/RenderScript libraries, and A420 firmware for static comparison.
- `inputs/images/ido-Image.gz-dtb` — built downstream kernel with appended DTB. No `boot.img` was available.
- `manifests/` — source commits, relevant working-tree deltas, download pins, binary identities/dependencies, and full input checksums.
- `scripts/` — verification, dependency/tool installation, source fetching, and host/cross build entry points.
- `linux-overlay/`, `android-overlay/`, `patches/` — writable deliverable locations; keep pristine evidence under `inputs/`.
- `work/`, `out/`, `.cache/`, `.tools/` — ignored downloaded/extracted sources, tools, and build outputs.

## Downloads and disk

The four pinned large archives (Linux 6.1, Node.js, Temurin JDK 25, and Ghidra 12.2) total **876,833,454 bytes** (about 836 MiB). REA, Rizin, two small AOSP Git repositories, and distro packages are additional, keeping the intended network footprint around 1 GB rather than an exact hard cap. Unpacked sources, toolchains, and build outputs need substantially more disk; approximately 10 GiB free is a sensible starting reservation.

Do not commit downloaded or generated content. See `manifests/DOWNLOADS.json` for exact URLs, sizes, hashes, tags, and commits.

## Verification boundary

Available here: input integrity, static ELF/DTS analysis, REA/Ghidra/Rizin inspection, Linux 6.1 ARM64 cross-builds, DTB builds, Mesa host builds, and host-safe tests.

Unavailable here: a full Android image build, bootloader behavior, physical panel selection, KMS display, GPU rendering, camera/video interoperability, suspend/resume, and recovery. Those remain explicitly assigned to the full-tree/device integrator in `docs/ACCEPTANCE.md` and the final `evidence/DEVICE-TEST-PLAN.md`.
