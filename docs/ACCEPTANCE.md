# Verification and acceptance boundaries

The external agent can deliver a well-tested source/bootstrap package, but cannot complete Android image or physical hardware acceptance. Keep these categories separate in every status report.

## Offline checkpoints the external agent may claim

Only after actually running and recording them:

- Pristine input hashes and download hashes/sizes.
- Static ELF architecture, dependency, symbol, and targeted disassembly/decompilation findings.
- Mainline Linux 6.1 ARM64 `Image.gz` and ido DTB cross-builds.
- DTS/DTC and applicable binding/checkpatch checks.
- Mesa/Freedreno host build and host-safe unit/compiler/DRM-shim tests.
- Clean application of every delivered patch to its stated baseline.
- Source/package inventory with no duplicate implementation accidentally introduced by the patch generator.

These establish build and static-analysis quality, not physical functionality.

## Full-tree integration required first

The device-owning integrator must:

1. Apply the ordered overlays/patches to the matching full LineageOS 18.1 checkout and Linux 6.1 source, including any relevant working-tree changes documented in `manifests/SNAPSHOT-CHANGES.patch`. For a 5.4+ integration, first perform and review the recorded version adaptation, establish that baseline, and rerun the affected checks; do not assume a successful 6.1 patch application or build transfers to another kernel version.
2. Build the requested focused modules and then one complete signed ido OTA using the project's bounded build policy. The external package does not contain enough AOSP source to perform this step.
3. Inspect the built images/ZIP before flashing:
   - Exactly one selected EGL/GLES implementation, gralloc, and composer service.
   - No stale `gralloc.msm8916`/`hwcomposer.msm8916` or Adreno EGL package overriding Mesa.
   - Correct 32/64-bit outputs and SONAMEs.
   - Both A420 firmware files in the kernel-visible firmware search path.
   - Matching VINTF, init, ueventd, and SELinux entries.
   - No unintended removal of C2D, OpenCL, RenderScript, camera, video, or unrelated vendor files.
4. Keep the prior known-good downstream OTA and a tested rollback path. Do not flash intermediate incoherent stacks.

## Physical acceptance matrix

Run on the actual ido after the coherent OTA is installed. Capture kernel and all Android log buffers around each failure; a successful ADB connection alone is not display acceptance.

### Boot and DRM/KMS

- Cold boot with a working display, readable console/boot animation, and no repeated GPU/DSI/MDP5 probe deferral.
- Verify `/dev/dri` nodes and `dmesg` for MSM DRM, DSI, panel, Adreno firmware, SMMU, and deferred-probe messages.
- Check `/sys/kernel/debug/devices_deferred`, relevant clock/regulator states, and firmware-loading errors when something does not probe.
- Confirm which panel compatible/DTB the bootloader selected; record it. One physical unit validates only that panel variant.

Useful initial commands for the integrator include:

```bash
adb shell 'ls -l /dev/dri; getprop | grep -E "egl|gralloc|gpu|hwc|composer"'
adb shell 'dumpsys SurfaceFlinger'
adb shell 'dmesg | grep -i -E "drm|msm|mdp|dsi|panel|adreno|kgsl|smmu|firmware|deferred"'
adb shell 'cat /sys/kernel/debug/devices_deferred'
adb logcat -b all -d -v threadtime
```

Permission or debugfs differences should be diagnosed rather than bypassed with broad `chmod 777` or disabled SELinux.

### Android graphics

- Launcher, settings, overdraw visualization, screen rotation, brightness/backlight, and ordinary 2D application rendering.
- EGL/GLES initialization and a real 3D application; record the renderer reported by SurfaceFlinger/framework diagnostics.
- Suspend/resume, screen off/on, repeated reboots, and low-memory/restart behavior.
- Video playback and camera preview/JPEG/video only after basic display is stable. These tests are needed to expose buffer-format/fence/ION-to-DMA-BUF regressions; their success must not be inferred from 2D or host Mesa tests.
- Recovery boot and rollback to the known-good downstream image.

### Variant and feature limits

- Repeat on other panel/SKU variants when hardware is available; otherwise leave them untested.
- Do not mark C2D, OpenCL, RenderScript, hardware video acceleration, or Vulkan accepted from EGL/GLES results. They require separate implementation and tests.
- Record performance limitations separately from functional failures. A linear-buffer first port may be slower but must still satisfy correct format/fence behavior.

## Completion rule

The external task is complete when its source patches, offline checks, evidence, and device-test handoff are delivered with all unknowns explicit. The **Freedreno migration** is not complete until the full image passes the applicable physical matrix and the final retained-blob removal is made atomically with that acceptance.
