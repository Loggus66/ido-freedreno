# Kernel version adaptation ledger

## Status and scope

The 6.1 reference cross-build is complete. The 5.4+ section is a reviewed adaptation plan only. The package targets **Linux 6.1.0** from the pinned kernel.org archive. No 5.4+ adaptation has been implemented, built, or booted. Production migration remains source-first on downstream 3.10, followed by staged 5.4+ kernel upgrades with hardware testing at each step.

The 6.1 work is a mainline display/GPU reference. Do not flash it as a whole-phone upgrade without the other board/peripheral ports and full integration acceptance.

## Loader placement across versions

[K14](ABOOT.md) found an ARM64 destination of RAM base + 0x80000 in one
stock release. It conflicts with the zero text_offset of this 6.1 Image.
For each candidate 5.4+ tree inspect its own Image header, effective size,
alignment rules, FDT handling and secondary CPU protocol. Recheck the
actual loader chain and addresses before reusing a packaging recipe.
[K15](WRAPPER.md) preserves the 6.1 Image behind an outer header.
Its packer expects zero text_offset and flags 0xa. Do not apply it to
an earlier Image with a different placement contract. No 5.4 build or
second stage was tested.

## Memory and CPU contract across versions

[K16–K18](RAM-SMP.md) trace SMEM version-dependent cell encoding,
the conditional lk2nd 23.1 spin table and the RMTFS conflict. The
dedicated-page model relies on Linux 6.1 drivers/of/fdt.c reservation
ordering, a 4 KiB page and arch/arm64/kernel/smp_spin_table.c. Recheck
each candidate kernel's cell decoding, early reservations, CPU operations,
holding pen and cache maintenance. The stock qcom,arm-cortex-acc method
does not directly map to a Linux 6.1 DT CPU operation. No real release
address or 5.4 implementation is supplied.

[K19–K20 and A05](EARLY-BOOT.md) depend on the 6.1 OF platform name,
UARTDM early console registration and the SDC1 node name and first reg.
For each 5.4+ candidate rederive the sysfs path from that tree and verify
it with actual uevents. Update the ramdisk entry, boot_devices, init and
ueventd paths together. Review earlycon initialization, GPT, FAT default
codepage and charset, F2FS features, dm-crypt, loop, zram compressor
selection and zsmalloc symbols against the destination Kconfig. Rebuild
the kernel and recheck placement and the Android product separately.

## Directly verified 6.1 anchors

- `work/linux/Makefile`: `VERSION = 6`, `PATCHLEVEL = 1`, `SUBLEVEL = 0`.
- `drivers/gpu/drm/msm/adreno/adreno_device.c`: native revision-405/A405 entry using `a420_pm4.fw` and `a420_pfp.fw`; module declarations use `qcom/a420_{pm4,pfp}.fw`.
- `drivers/gpu/drm/msm/disp/mdp5/mdp5_kms.c`, `dsi/dsi.c`, and `adreno/a4xx_gpu.c` are present.
- `drivers/clk/qcom/gcc-msm8939.c`, MSM8939 A53-PLL matching, and MSM8939 RPM power-domain descriptions are present.

## Directly verified 6.1 gaps

- `arch/arm64/boot/dts/qcom/msm8939.dtsi` is absent. `msm8916.dtsi` cannot be substituted unchanged: its `gpu@1c00000` node describes `qcom,adreno-306.0`, not ido's Adreno 405.
- No `*8939*` file or MSM8939 match was found under `drivers/pinctrl/qcom`.
- `drivers/gpu/drm/panel/panel-himax-hx8394.c` is absent. A bounded panel-source search also found no direct R63350 match. These are scoped source observations, not proof that another compatible implementation cannot exist.

## Changes against 6.1

- The complete imported SoC file is
  [upstream msm8939.dtsi at Linux v6.12](https://raw.githubusercontent.com/torvalds/linux/v6.12/arch/arm64/boot/dts/qcom/msm8939.dtsi),
  SHA-256 59c1c45614ffae3976e70d921f9d0fa93b598c0337522410cee633e05e3b0971
  before adaptation, same path under linux-overlay. It uses
  qcom,msm8916-pinctrl. The native pinctrl driver supplies this match.
  Confirm each TLMM function against the board, especially GPIO25/97/98.
- Restored the 6.1 SMD RPM edge and qcom,ipc signaling via APCS offset 8
  using the 6.1 msm8916.dtsi pattern. RPM and RPMCC match msm8936, power
  domains use msm8939. The 6.1 RPMCC table lacks the later XO source.
  Use the 19.2 MHz board reference for GCC/PLLs, and explicit bus/bus_a
  RPM clocks for BIMC, PCNOC, SNOC and SNOC-MM as required by icc-rpm.c.
  Check votes, idle gating, GPU OPP voltages and MDP bandwidth live.
- Use qcom,msm8916-dsi-ctrl with fallback qcom,mdss-dsi-ctrl and phy-names dsi. The driver parses phys
  directly. The 6.1 msm8916_dsi_cfg in drm/msm/dsi/dsi_cfg.c expects
  mdp_core, iface, bus and vdda/vddio in addition to the link clocks.
  Before 0004 the generic dsi-controller-main.yaml expected a byte_intf clock,
  different order, four lanes and per-controller OPP/power properties.
  Patch 0004 adds a legacy branch. Verify the actual host revision.
  Do not invent a clock or a fourth lane for NT35521S. Check DSI0 PLL,
  LP11, PHY timing arithmetic, porch power-stop flags and full reset.
- 6.1 tsens-v0_1.c calibrate_8939() reads one calib array through word
  22. Use QFPROM offset 0xa0 (base0), 0x5c bytes, placing word 12 at
  the upstream mode field 0xd0. The supplied msm8939-v3.0.dtsi overrides
  nine sensors with ten (IDs 0–3 and 5–10), matching data_8939. Added
  polling-delay and enabled TSENS/devfreq thermal. A4xx lacks gpu_busy,
  so this does not register GPU cooling. See [limits](STAGE1.md). Sensor 10 has no
  dedicated zone here. Calibration, trips, cooling and RPM limits require
  validation before load. CPU frequency scaling is off. SAW support and
  CPU power domains remain unresolved. Keep stock protection until proven.
- New msm8939-xiaomi-ido.dtsi, six generated DTS variants, panel driver,
  command header and xiaomi,ido.yaml use the [inventory](INVENTORY.md)
  and scripts/ido-panels.py. Existing 6.1 panel matches do not establish
  the six vendor command sets. The new driver uses DRM panel callbacks,
  ordered regulator enables, reset and typed DSI packets. It serializes
  DCS brightness with power transitions. Verify TPS65132 VIN, current
  limits (0003 requests phone mode), rail waveforms and PMIC PWM routing
  first. A blank interval during reset is expected. No splash framebuffer
  is assumed.
- New ido_freedreno_defconfig builds the focused path in-kernel. Linux
  0001 registers the panel and DTBs, 0002 adds the board compatible.
  See [diagnostics and commands](BUILD-RESULTS.md). GPIO/PMIC, CPU,
  secure IOMMU IDs, firmware ownership, RAM map, UART, storage and boot
  fixups are still device gates. The port assumes a spin-table-capable
  second stage with valid cpu-release-addr and memory fixups. USB gadget,
  full Android kernel requirements and unrelated phone drivers are outside
  this configuration. No assumption of ADB on the reference kernel.

- Patch 0006 adapts upstream CPR schema commit 389de9c5a677. Two
  ChipIdea USB schemas from v6.12 were also adapted. [K09](STAGE1.md)
  records URLs, source hashes and changes. This only changes validation.
  The downstream CPR regulator at 0xb018000 still has no verified 6.1
  equivalent for this board. Keep CPU DVFS off pending an electrical review.

## Reviewed adaptation map for a selected 5.4+ tree

| Source unit | Required review and rebuild |
|---|---|
| Linux 0001 and defconfig | Rebase on target Kconfig and Makefiles. Compare olddefconfig, binder devices/binderfs, DMA-BUF heaps, sync_file, command line, firmware and boot image rules. Check actual vmlinux symbols. |
| Linux 0002, SoC and board | Rework binding paths and phandle indices against target headers. Check GCC, A53 PLL/APCS, RPM SMD, RPMPD, interconnect and pinctrl matches. Backport missing providers and their binding headers as reviewable units. Recalculate carveouts, CPU release, TSENS calibration and thermal domains. |
| MDP5, DSI and A405 | Check the revision table, 28 nm PHY operations, PLL parents, IOMMU context banks and secure initialization. Review OPP votes, GEM_INFO UAPI, PRIME, format/modifier advertisement, atomic IN_FENCE_FD and OUT_FENCE_PTR and request_firmware search order. |
| Linux 0003 | Recheck TPS65132 descriptor layout, devm_regulator_get_enable and fwnode GPIO helpers on the target. Preserve deferred probe and unwind, two fixed rails, phone mode, pull-downs and ENN-before-ENP delay. Verify I2C timing electrically. |
| Linux 0004–0005 and YAML overlays | Review each target schema or text binding. Preserve legacy DSI clocks and real lane count. Audit PMIC child nodes, SAW, SMD, SNOC and qcom_iommu matches in code. The schemas alone cannot add provider support. |
| A405 and TSENS limits | Audit gpu_busy, devfreq cooling registration, OPP selection, trip handling, calibration and emergency poweroff semantics before any target load. |
| Linux 0006 and USB YAML | Compare target cpufreq, OPP and CPR drivers before adjusting schema conditions. Retain the QCS404 negative tests. Reconcile text versus YAML bindings, ChipIdea driver flags and ULPI phandles. Recheck the target arm64 Image header and loader addresses on each rebuild. |
| Panel | Compare drm_panel_init signature, get_modes connector parameter, panel registration return value, MIPI DSI remove/shutdown callbacks, dev_err_probe, backlight helper and bridge prepare order. Preserve packets, reset timing and discharge order through API changes. Validate PWM and TPS65132 enable GPIO semantics. |
| Backlight | Re-derive OF and DSI device names, class parent paths, sysfs format, PWM state caching, LPG rounding and suspend behavior. Recheck the [A10 policy and K21 arithmetic](BACKLIGHT.md) against that tree. Verify the driver actually exists on the chosen version. Never reuse 6.1 path or period assumptions untested. |
| Userspace | Retest the Mesa DRM transport, gralloc export/import across ABIs, client composition and release fences. Repeat policy, firmware and VINTF checks for each kernel. |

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

## GPU memory accounting across versions

[A11](MEMTRACK.md) checks MSM and DMA-BUF fdinfo on 6.1. On a candidate
5.4+ tree recheck the driver file operations, enabled procfs fields,
DMA-BUF inode uniqueness, PRIME cache lifetime, page accounting and
access checks. Preserve the unsupported cases in the client tests.
The 6.1 formatters alone cannot recover per-process shares. No fdinfo
extension or 5.4 backport was implemented.
