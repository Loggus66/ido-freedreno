# Kernel version adaptation ledger

## Status and scope

This is the initial baseline/gap inventory, not a completed backport. The package targets **Linux 6.1.0** from the pinned kernel.org archive. No 5.4+ adaptation has been implemented, built, or booted. Production migration remains source-first on downstream 3.10, followed by staged 5.4+ kernel upgrades with hardware testing at each step.

The 6.1 work is a mainline display/GPU reference. Do not flash it as a whole-phone upgrade without the other board/peripheral ports and full integration acceptance.

## Directly verified 6.1 anchors

- `work/linux/Makefile`: `VERSION = 6`, `PATCHLEVEL = 1`, `SUBLEVEL = 0`.
- `drivers/gpu/drm/msm/adreno/adreno_device.c`: native revision-405/A405 entry using `a420_pm4.fw` and `a420_pfp.fw`; module declarations use `qcom/a420_{pm4,pfp}.fw`.
- `drivers/gpu/drm/msm/disp/mdp5/mdp5_kms.c`, `dsi/dsi.c`, and `adreno/a4xx_gpu.c` are present.
- `drivers/clk/qcom/gcc-msm8939.c`, MSM8939 A53-PLL matching, and MSM8939 RPM power-domain descriptions are present.

## Directly verified 6.1 gaps

- `arch/arm64/boot/dts/qcom/msm8939.dtsi` is absent. `msm8916.dtsi` cannot be substituted unchanged: its `gpu@1c00000` node describes `qcom,adreno-306.0`, not ido's Adreno 405.
- No `*8939*` file or MSM8939 match was found under `drivers/pinctrl/qcom`.
- `drivers/gpu/drm/panel/panel-himax-hx8394.c` is absent. A bounded panel-source search also found no direct R63350 match. These are scoped source observations, not proof that another compatible implementation cannot exist.

Any imported implementation must record its exact upstream release/commit and be reviewed against 6.1 rather than described as native 6.1 support.

## Required 6.1 implementation records

For every new or changed kernel file, record:

- Origin and whether it is new ido code, a later-mainline import, or a downstream behavioral port.
- Required headers, Kconfig symbols, device-tree bindings, clocks, resets, regulators, power domains, IOMMU, and firmware.
- API or binding differences from the source release and the reason for each adaptation.
- Clean patch application, build, DTC/binding, checkpatch, and warning results.
- Physical behavior left for the device integrator; a source or build match is not hardware acceptance.

## 5.4+ adaptation procedure

After the 6.1 result is verified:

1. Select one exact destination release/commit. Do not apply the 6.1 series to an unspecified "5.4+" tree.
2. Classify each patch as directly applicable, requiring an API/binding adaptation, already present, or inappropriate for that baseline. Record the disposition of every patch.
3. Compare the destination's native MSM8916/MSM8939, MSM DRM, MDP5, DSI, panel, clock, pinctrl, regulator, IOMMU, DMA-BUF/fence, and firmware interfaces. Do not infer compatibility from identical file names.
4. Preserve explicit provenance when importing code from either later or earlier mainline. Avoid a second full kernel download when specific authoritative files/commits are sufficient.
5. Apply to a clean destination tree and run focused builds, DTB/DTC/binding checks, checkpatch, and all affected Mesa/gralloc/hwcomposer checks again.
6. Keep 6.1 and destination-version results in separate evidence sections. Do not transfer pass claims across versions.
7. Let the device integrator perform a coherent full-image build and physical regression tests before enabling the migrated stack or removing the rollback.

A patch map without destination-version execution must be labeled **reviewed adaptation plan**, not a completed 5.4+ backport.
