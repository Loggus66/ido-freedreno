# Supplied inputs and why they matter

All paths below are repository-relative. `inputs/` is pristine evidence: do not edit it. `manifests/INPUTS.sha256` covers every supplied file; `scripts/check-inputs.sh` verifies it.

## Mesa and DRM userspace

### `inputs/lineageos/external/mesa3d/`

Complete Git-index snapshot of the Android Mesa tree at commit `4bc5ec21cffcb1686f1414950df63a087edff36d`.

Use it for:

- Freedreno A4xx rendering: `src/gallium/drivers/freedreno/a4xx/`.
- Shader/compiler infrastructure: `src/freedreno/`, `src/gallium/drivers/freedreno/`, and the NIR/compiler sources.
- MSM DRM backend: `src/freedreno/drm/msm_*.c`.
- Android build integration: `Android.mk`, `Android.common.mk`, and the Freedreno makefiles. `Android.mk` explicitly recognizes `BOARD_GPU_DRIVERS=freedreno` and builds `libGLES_mesa` when configured.
- Host builds and tests: `meson.build`, `meson_options.txt`, `src/freedreno/drm-shim/`, and unit/compiler tests.

The presence of A4xx source and A420 test assets is a useful starting point, not evidence that ido's kernel, panel, or Android integration works. Do not enable Mesa's `freedreno-kgsl` option as a substitute for the mainline MSM DRM path.

### `inputs/lineageos/external/libdrm/`

The matching Android libdrm source at commit `9d5089ee87931edcf5ba01949e0a11cf1a52b471`. Use its UAPI wrappers, atomic/KMS helpers, and tests when integrating Mesa, gralloc, and `drm_hwcomposer`.

## Android display and graphics references

### `inputs/lineageos/hardware/qcom/display/msm8909/`

The complete current MSM8909 display source used by ido, especially gralloc, hwcomposer, copybit, qdutils, qservice, and display configuration. Use it to recover:

- Current `gralloc.msm8916` and `hwcomposer.msm8916` behavior.
- Qualcomm usage bits, private handle layouts, pixel formats, ION allocation, and synchronization expectations.
- Camera/video/display buffer interactions that a DRM-aware allocator must preserve or deliberately migrate.
- Which components are tied to MDSS/framebuffer and must not be mixed into an MSM DRM/KMS implementation.

The parent `hardware/qcom/display` makefiles are included for module-selection context.

### Other Android ABI references

- `hardware/libhardware/include/hardware/`: gralloc, hwcomposer, framebuffer, and legacy HAL declarations.
- `hardware/interfaces/graphics/`: graphics allocator/mapper/composer HIDL versions and service declarations.
- `frameworks/native/include/`, `libs/{nativebase,nativewindow,ui,gui}/`, and `opengl/`: `ANativeWindow`, buffer/fence, EGL/GLES wrapper, and framework ABI context. Selected Binder, media-plugin, and SurfaceFlinger layer-proto headers are also included so the public-header symlinks resolve during source analysis; they do not expand the project into unrelated Binder/media work.
- `system/core/{libsync,libgrallocusage}/` and selected headers: sync-fence and gralloc-usage contracts. The `libcutils`, `libutils`, and `libsystem` header targets preserve the corresponding public-header symlinks.

These directories are references for producing minimal patches. They are not a complete or independently buildable Android source tree. Do not claim an Android image build from them.

## Device and product configuration

### `inputs/lineageos/device/xiaomi/ido/`

Contains `BoardConfig.mk`, `device.mk`, `vendor_prop.mk`, `proprietary-files.txt`, and overlay resources. Important facts include the downstream kernel source/defconfig, boot offsets, current graphics packages, and no existing `BOARD_GPU_DRIVERS=freedreno` selection.

### `inputs/lineageos/device/cyanogen/msm8916-common/`

Contains the common board/product configuration, VINTF manifest, init scripts, properties, and SELinux policy. In particular:

- `BoardConfigCommon.mk` selects `msm8916`, `qcom-adreno405`, the current boot parameters, and `TARGET_ADDITIONAL_GRALLOC_10_USAGE_BITS := 0x02000000`.
- `msm8916.mk` currently packages `gralloc.msm8916`, `hwcomposer.msm8916`, and graphics allocator/mapper/composer services.
- Init/ueventd and SELinux files are needed to plan firmware loading and `/dev/dri/*` access rather than inventing new privileges blindly.

`manifests/SNAPSHOT-CHANGES.patch` records relevant working-tree differences from the listed source commits. It lets the integrator distinguish exact snapshot contents from pristine upstream commits.

## Downstream kernel reference

`inputs/lineageos/kernel/xiaomi/msm8916/` is a focused snapshot of kernel 3.10.108, not a complete kernel checkout. Do not run a kernel build in this directory.

### Hardware description

- `arch/arm/boot/dts/qcom/msm8939-qrd-ido.dts` identifies `qcom,msm8939-qrd-ido`, `qcom,msm8939`, and board IDs.
- That DTS includes six panel descriptions: NT35596 1080p variants, R63350 Tianma 1080p, HX8394F BOE 720p, NT35521S EBBG 720p, and ILI9881C Tianma 720p.
- `lineage-xiaomi-ido.dtsi`, `msm8939-qrd-ido.dtsi`, included SoC/panel DTSI files, and TPS65132 bias-supply declarations provide the actual electrical/display evidence.

The files do not, by themselves, prove which panel a particular physical unit has. Recover the downstream selection mechanism and retain every supported variant until a deliberate integration decision is documented.

### Driver behavior

- `drivers/gpu/msm/`: downstream KGSL ioctl, memory, ringbuffer, firmware, and power-management behavior. Use it to answer specific A420/KGSL questions, not as the kernel API for Freedreno.
- `drivers/video/msm/mdss/`: downstream MDP/MDSS, DSI, panel power/reset/timing, and continuous-splash behavior.
- `drivers/{soc,clk,pinctrl,iommu,regulator,leds}/`: SoC clock, pin, SMMU, regulator, bias, and backlight references for mainline conversion.
- `include/uapi/linux/`, `include/soc/`, and `include/dt-bindings/`: downstream constants and ABI declarations needed to interpret those drivers and DTS files.

Mainline already contains many generic MSM8916/MSM8939 drivers after `scripts/fetch-sources.sh`. Compare against those implementations and their bindings; do not port downstream interfaces merely because they exist here.

## Retained graphics binaries and firmware

`inputs/vendor/xiaomi/ido/proprietary/` contains 55 files: 26 ARM ELF libraries, 27 AArch64 ELF libraries, and two firmware files. `manifests/GRAPHICS-BLOBS.tsv` records sizes, hashes, ELF identity, and direct `DT_NEEDED` dependencies.

Use each group for a bounded purpose:

- `vendor/lib{,64}/egl/`: compare Android EGL/GLES loading, exported entry points, and dependencies. These are retained implementation references, not libraries to rename as Mesa outputs.
- `libgsl.so`: inspect KGSL userspace/kernel interaction and allocation/fence behavior when a specific compatibility question arises. Freedreno uses MSM DRM instead.
- `libllvm-glnext.so`, `libllvm-qcom.so`, and `libsc-a3xx.so`: shader/compiler reference only. Do not attempt whole-program decompilation without a concrete function or behavior to compare.
- `libC2D2.so`, `libc2d30-a4xx.so`, `libCB.so`, and `libscale.so`: separate 2D/composition/scaling APIs. Their presence does not make them Freedreno outputs.
- `libRSDriver_adreno.so`, `librs_adreno*.so`, and `libOpenCL.so`: separate compute APIs requiring independent disposition and testing.
- `vendor/firmware/a420_{pfp,pm4}.fw`: required A420 microcode. Preserve these bytes and verify mainline firmware naming/search paths. Do not execute them as host binaries.

The extraction pins are SHA-1, not MD5. The supplied 32-bit libraries, firmware, and 64-bit `libscale.so` match those pins. The other 25 supplied 64-bit libraries do not, and `libq3dtools_esx.so` has no extraction pin. The totals are 29 matches, 25 mismatches, and one unpinned file. This is an observed snapshot distinction, not permission to replace the current files with older ones. The actual supplied SHA-256 values are authoritative for this analysis package.

## Built downstream image

`inputs/images/ido-Image.gz-dtb` is the 7,906,609-byte built downstream kernel with appended DTB, SHA-256 `dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893`.

Use it with `binwalk`, `dtc`, and read-only extraction to compare the packaged kernel/DTB against source. No `boot.img` was present in the original build output, so no complete Android boot image or bootloader is supplied. Boot-image repacking and physical bootloader testing remain integration work.

## Downloaded inputs

`manifests/DOWNLOADS.json` pins:

- Linux 6.1 from kernel.org, including mainline MSM DRM/MDP5/DSI, MSM8916, Adreno 405, and DT bindings. The missing MSM8939 hierarchy is explicit porting work, not a native 6.1 feature.
- `drm_hwcomposer` and `minigbm` at Android 11 `android-11.0.0_r46` commits.
- Local x86_64 Node.js, REA 7.1.0, Temurin JDK 25, Ghidra 12.2, and Rizin 0.9.1.

Downloaded content belongs in ignored `work/`, `.cache/`, or `.tools/`, never in the pristine input snapshot.

### Verified anchors and gaps in the pinned Linux 6.1 source

The Linux archive was downloaded with hash/size verification and extracted. Direct inspection established:

- `work/linux/Makefile` identifies the base as 6.1.0. `arch/arm64/boot/dts/qcom/msm8916.dtsi` exists, but its `gpu@1c00000` node is for `qcom,adreno-306.0`; do not reuse that description as ido's Adreno 405 node.
- `arch/arm64/boot/dts/qcom/msm8939.dtsi` is **absent** in 6.1. Native building blocks do include `drivers/clk/qcom/gcc-msm8939.c`, MSM8939 A53-PLL and RPM power-domain support. No `*8939*` pinctrl driver or MSM8939 match was found under `drivers/pinctrl/qcom`. Supply the correct SoC hierarchy and missing drivers through reviewed new-source/backport patches, using later mainline only with explicit provenance and checking 6.1 APIs and bindings. These absences are not evidence that the SoC or GPU cannot be supported.
- `work/linux/drivers/gpu/drm/msm/adreno/adreno_device.c` explicitly identifies revision 405 as `A405` and uses `a420_pm4.fw`/`a420_pfp.fw`; its module firmware declarations use the `qcom/` directory prefix. The catalog is in `adreno_device.c` in this release, not the later `a4xx_catalog.c` path.
- Candidate panel references present in 6.1 include `panel-asus-z00t-tm5p5-n35596.c`, `panel-ilitek-ili9881c.c`, and `panel-sony-tulip-truly-nt35521.c`. `panel-himax-hx8394.c` is absent. Similar controller names do not prove compatibility with ido's exact panel variants or initialization sequences.
- A bounded 6.1 panel-source search found no direct R63350 match. That is a scoped observation, not proof that no compatible generic or differently named driver exists; investigate and preserve the downstream R63350 path explicitly.
