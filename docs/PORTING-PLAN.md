# Freedreno and mainline display implementation plan

The objective is a coherent MSM DRM/KMS + Freedreno stack, not a compatibility shim over KGSL. Keep the existing downstream 3.10 configuration as a separate rollback in the final integration. Each stage below has an offline checkpoint; physical acceptance is deliberately deferred.

## Stage 0 — Freeze evidence and establish baselines

1. Run `scripts/check-inputs.sh` and record the result in `evidence/BUILD-RESULTS.md`.
2. Inventory the supplied binary dependencies from `manifests/GRAPHICS-BLOBS.tsv`. Add undefined/exported symbol inspection only for consumers relevant to EGL/GLES, allocation, fences, and display.
3. Fetch the pinned sources. Do not modify `inputs/`.
4. Build the unmodified mainline ARM64 `defconfig` to validate the cross toolchain:
   `DEFCONFIG=defconfig JOBS=4 ./scripts/build-kernel.sh`.
5. Build/test the supplied Mesa host source before editing it:
   `JOBS=4 ./scripts/build-mesa-host.sh && JOBS=4 ./scripts/test-mesa-host.sh`.
6. Record all pre-existing failures separately from regressions. A baseline build is not an ido support claim.

## Stage 1 — Recover the board/display contract

Create `evidence/INVENTORY.md` before writing kernel code. Cover:

- Exact SoC identity and why `msm8939-qrd-ido.dts` must take precedence over generic MSM8916 assumptions.
- Mainline MSM8939/MSM8916 DTSI compatibility and differences in CPU clusters, clocks, GPU, SMMU, and power domains.
- Every downstream panel, resolution, DSI lane/rate/timing mode, reset GPIO, backlight, supply, initialization command, and power-delay requirement.
- TPS65132 positive/negative bias, PMIC supplies, pin states, and the relationship between panel and backlight power.
- How downstream bootloader/kernel code selects a DTB and panel. Use the supplied source and `ido-Image.gz-dtb`; do not infer the active panel from the user's non-Pro SKU.
- Continuous-splash versus full-reset bring-up. Do not claim simple-framebuffer/handoff support without proving the bootloader's framebuffer format, address, clocks, and panel state.
- KGSL firmware and memory expectations only where they answer an A420 question. Freedreno's runtime kernel interface is MSM DRM, not KGSL.
- Current Android buffer contracts: additional usage bit `0x02000000`, private handle/ION assumptions, hardware overlays, and camera/video format expectations.

Use direct source and disassembly evidence. When the physical panel or bootloader state cannot be established, preserve alternatives and write the exact integrator test rather than guessing.

## Stage 2 — Mainline kernel, DRM/KMS, and panel support

Start from `work/linux` (Linux 6.1) and its actual Kconfig/bindings. Bootstrap inspection confirmed MSM8916, MSM DRM/MDP5/DSI, and native A4xx/Adreno 405 support, but **no `msm8939.dtsi` and no HX8394 panel driver**. Those are required porting/backport tasks, not existing board support. Pinning 6.1 makes the API, firmware names, patch base, and independent build results reproducible; it is not a requirement for the development host's kernel and does not prohibit a later, separately verified rebase. Relevant upstream areas normally include:

- `arch/arm64/boot/dts/qcom/msm89*.dts*`
- `drivers/gpu/drm/msm/`, including MDP5, DSI, and Adreno support
- `drivers/gpu/drm/panel/`
- `drivers/clk/qcom/`, `drivers/pinctrl/qcom/`, `drivers/iommu/`, `drivers/regulator/`, and `drivers/power/`
- `Documentation/devicetree/bindings/display/` and `Documentation/devicetree/bindings/gpu/`

Implement through `linux-overlay/` for new files and `patches/linux/` for changes to existing mainline files.

Required work:

1. Supply the missing mainline MSM8939 hierarchy and add an ido DTS/DTSI based on it. GCC, A53-PLL, and RPM power-domain building blocks are present in 6.1, but the SoC DTSI and MSM8939 pinctrl driver are absent. If importing later-mainline `msm8939.dtsi`, pinctrl, or related support, record the exact source release/commit and adapt it to 6.1 rather than presenting it as native 6.1 code. Include the minimum boot dependencies needed by the eventual device test—UART, storage, required PMIC/regulators, and interrupts—as well as display/GPU nodes.
2. Describe MDP5, DSI host/PHY, Adreno 405, clocks, power domains, SMMU/IOMMU, and firmware using 6.1 bindings. The supplied 6.1 MSM8916 GPU node is Adreno 306, not a valid ido A405 description; recover or backport the correct MSM8939/A405 node instead of editing only its compatible string.
3. Preserve `a420_pfp.fw` and `a420_pm4.fw`. Linux 6.1's `adreno_device.c` identifies these names for revision 405 and declares `qcom/a420_*.fw` as module firmware paths. Record the exact runtime `request_firmware` path and Android firmware search path; do not change firmware bytes to solve a driver error.
4. Use mainline DRM panel drivers where correct. The 6.1 tree lacks the HX8394 candidate and a direct R63350 match, so required support must be ported or implemented with provenance rather than assumed present. Port downstream initialization sequences/timings only after comparing them with existing drivers. A `simple-panel` description is valid only when the panel truly needs no custom initialization or power sequencing beyond what it describes.
5. Preserve every downstream panel choice or document an evidence-based selection mechanism. Keep unsupported variants explicitly disabled with a reason, never silently replaced by another panel's timings.
6. Add a focused `ido_freedreno_defconfig`. Select the actual Linux 6.1 options for MSM DRM, MDP5, DSI, panels, firmware loading, DMA-BUF/fences, required RTC/PMIC/storage/UART support, and Android boot needs. Verify names in Kconfig instead of copying this plan as configuration.
7. Start with a conservative full modeset/reset path unless continuous-splash handoff is proven. Document expected boot flicker separately from a panel failure.

Offline checks:

- `JOBS=4 ./scripts/build-kernel.sh` builds `Image.gz` and DTBs.
- Inspect compiler warnings in changed code; use focused `W=1` builds where practical.
- Run `dtc` on generated DTBs and relevant DT binding checks when their host dependencies are available.
- Run `scripts/checkpatch.pl` from the mainline tree on each mainline patch and explain intentional exceptions.
- Inspect final DT nodes/properties, not just successful DTS preprocessing.

A successful build does not prove DSI link training, panel compatibility, GPU firmware execution, or KMS display.

## Stage 3 — Mesa/Freedreno userspace

Work in `work/mesa3d`; deliver changes under `patches/mesa/`.

1. Confirm the supplied A4xx driver supports the formats/features needed by the initial linear-buffer path. Keep optional performance features out of the first bring-up unless their kernel/DT support is established.
2. Use MSM DRM (`src/freedreno/drm/msm_*.c`). Do not select KGSL for this project and do not add a fake transport for missing `/dev/dri` nodes.
3. Build only the required host feature set first, using `scripts/build-mesa-host.sh`. Add tests for any changed compiler/layout behavior and run `scripts/test-mesa-host.sh`.
4. For Android, prepare patches that select `BOARD_GPU_DRIVERS := freedreno`, add `external/mesa3d` to `PRODUCT_SOONG_NAMESPACES`, and package `libGLES_mesa` for the required architectures. Determine the actual loader conflicts and output names from the supplied Android source before removing Adreno EGL/GLES packages in the later integration.
5. Preserve a bootable rollback configuration. Do not leave both implementations claiming the same EGL/gralloc/composer interface.

Host shader/unit tests are useful but do not validate Android EGL loading, native-window integration, physical rendering, or power management.

## Stage 4 — DRM-aware gralloc and hwcomposer

Use the pinned `work/drm_hwcomposer` and `work/minigbm` sources, the supplied Qualcomm display implementation, and Android ABI references.

1. Decide whether the pinned `drm_hwcomposer`/`minigbm` generation fits Android 11's allocator/mapper/composer interfaces. Backport only necessary fixes with provenance; do not import an unreviewed current upstream stack.
2. Map Qualcomm allocation usage, private formats, and camera/video requirements to DRM equivalents. The current `0x02000000` additional usage bit needs a documented consumer and disposition, not silent removal.
3. Define the initial format/layout policy. A linear-only first port is acceptable if every producer/consumer can use it; do not advertise UBWC or another compressed layout without end-to-end support. Document performance tradeoffs separately from functional requirements.
4. Handle DMA-BUF file descriptors, CPU mapping, strides, offsets, pixel formats, acquire/release fences, and legacy `ANativeWindow` behavior explicitly. ION-era private-handle assumptions must not leak unchanged into a DRM allocator.
5. Plan atomic KMS behavior, hardware planes, VBlank/page flips, and fallback composition. Do not present framebuffer `mdss` hwcomposer calls as DRM atomic operations.
6. Prepare Android service/VINTF/init/SELinux changes for the selected allocator/mapper/composer generation and `/dev/dri/card*`/render-node access. Keep permissions as narrow as the existing architecture permits.
7. Keep display post-processing, C2D, OpenCL, and RenderScript as separate audits. They must not silently become dependencies of the first Freedreno boot.

Without the full Android tree, validate what is possible through source-level/host checks and produce exact module names for the integrator. Do not claim an Android link or image build from an incomplete overlay.

## Stage 5 — Integration patch set and handoff

Produce ordered, tested patches for:

1. Linux 6.1 mainline and ido overlay.
2. Mesa.
3. `drm_hwcomposer` and `minigbm`.
4. AOSP/device configuration and any new Android overlay files.

For each patch, record its baseline, purpose, dependencies, application command, and checks. Add `evidence/KERNEL-ADAPTATION.md` mapping the changes needed for 5.4+: imported later-mainline files and their provenance, 6.1-specific APIs and bindings, clock/regulator/IOMMU/DRM differences, and the builds/tests required on the destination kernel. This is an adaptation handoff, not a claim that 5.4+ backports were built or booted unless that was actually done.

Include a final file inventory identifying:

- Source replacements that should be packaged.
- Proprietary EGL/GLES files that become removal candidates only after runtime acceptance.
- Firmware that must remain installed.
- C2D/OpenCL/RenderScript and other retained components not covered by the port.
- Compatibility code that should be removed after all consumers reach the native DRM interfaces.

Write `evidence/STATUS.md`, `BUILD-RESULTS.md`, and `DEVICE-TEST-PLAN.md`. Use `completed`, `partial`, `blocked`, and `untested` precisely. The integrator must be able to apply the patch set without asking this agent questions.

## Deliberate non-goals for this package

- Backporting MSM DRM into Linux 3.10.
- Replacing every Adreno-adjacent library or firmware blob.
- Full camera, modem, DSP, audio, location, or Widevine replacement.
- Claiming VoLTE, video acceleration, OpenCL, RenderScript, or Vulkan support from a Freedreno EGL/GLES bring-up.
- Full Android OTA assembly or physical acceptance without the full source tree and phone.
