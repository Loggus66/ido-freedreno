# ido RAM and secondary CPU handoff · K16–K18

**K10 remains blocked.** On the reviewed stock path, the loader can
supply RAM banks without supplying any secondary CPU release addresses.
The [K15 wrapper](WRAPPER.md) aligns the kernel and preserves the FDT
pointer. It neither starts CPUs nor changes RAM reservations. lk2nd
23.1 has an ido descriptor and conditional SMP support. Its default
fallback on our six trees conflicts with the existing modem reservation.

## Inputs and repeatable checks

- [K12 provenance](STOCK-BOOT.md), MIUI Global V9.6.1.0.LAIMIFD.
  `work/k10/emmc_appsboot.mbn` SHA-256
  `54a5eea636f6b72b43eda14b1454ce5639b9f9b9394c144fbcd8e12c648862da`.
  `work/k10/stock-msm8939.dtb` SHA-256
  `9eb69a546bb240846d35e01a6c22014b23dcfcc476f9308f286f6d8aa7e852b0`.
- [lk2nd 23.1 source archive](https://codeload.github.com/msm8916-mainline/lk2nd/tar.gz/refs/tags/23.1)
  at `work/k16/lk2nd-23.1.tar.gz`, 5,447,424 bytes, SHA-256
  `359788ad19f12cc9bd1ac051d2cdc709a883a61c8463efd9710dcb61573e1ead`.
  The Git archive header identifies
  [e9c8b21735c13dd7ace808b1e35451638f0a0c6d](https://github.com/msm8916-mainline/lk2nd/tree/e9c8b21735c13dd7ace808b1e35451638f0a0c6d).
  The checker reads the pinned archive, preprocesses the descriptor
  and builds just that DTB in a temporary directory. No bootloader
  image was built, installed or executed.
- [Linux 6.1 build](STAGE1.md), K15 hash in [WRAPPER](WRAPPER.md), updated Image in [K19](BUILD-RESULTS.md).
  The tests use Capstone, cpp, dtc, fdtget and the existing local
  pylibfdt 1.7.2.post2. From the repository root run the following.
  Add `--fetch` to the stock and lk2nd checks only to populate missing caches.

```bash
export PYTHONPATH="$PWD/.tools/dt-schema"
python3 scripts/check-ido-stock.py
python3 scripts/test-ido-fixups.py
python3 scripts/check-ido-lk2nd.py
python3 scripts/test-ido-handoff.py
```

All generated handoff trees are temporary. Static instruction checks
and host libfdt models exercise selected paths. They cannot establish
the actual SMEM table, scratch memory, firmware calls or final FDT.

## K16 · stock aboot

Offsets are hexadecimal file offsets in the [K13 A32 view](ABOOT.md).
The following path is for an ordinary successful load with a fresh
memory-node state. It excludes other firmware versions and entry paths.

1. d210 reads SMEM item 402, checking version at +8. d24c–d274 chooses
   0x818 bytes for v1 or 0x718 for v0, then checks the two magic words.
   d0c0 copies v1 or expands v0 into records with 64-bit start and size.
   d360 reads the count at +0x10. d314 copies a 64-byte record at
   +0x18 + 64 × index. d3a0 returns the original version.
2. bb78–bbc8 selects the first type 1 record with category 14 or 5 for
   the load base. The export path 1e718 → 8de4 → 8e78 instead requires
   category 14 **and** type 1 and walks the whole table. The accesses
   are at record offsets 0x24 and 0x2c. Compare the SDRAM and SYS_MEMORY
   names in lk2nd platform/msm_shared/smem.h and target/msm8916/meminfo.c.
   The releases use different DDR selectors. The second stock category
   is a numeric observation. Do not copy lk2nd enum meanings onto it.
3. 1e6ec–1e6f0 opens the FDT with 0x400 extra bytes. 1e708 looks up
   /memory. 332d8 → 32e18 accepts a unit suffix at 32ed8. Host libfdt
   resolved /memory to /memory@80000000 on all six trees. 1e1a8 calls
   d3a0. The v1 branch at 1e330 reads root #address-cells and #size-cells.
   With 2+2 cells the first address high word replaces reg at 1e44c.
   1e494 appends the low word. Later addresses use 1e538 and 1e244.
   Size words are appended at 1e588 and 1e2a0. Words are big-endian.
   The v0 branch at 1e1ec defaults to one cell each even on our 2+2 root.
4. 1e730 looks up /chosen. 1e768 appends bootargs, 1e7b8 and 1e800
   write one-cell initrd bounds, 1e858 writes pureason and 1e878 packs
   the FDT. 27fe8–28080 hands off toward 1a764. The boot call uses
   service 1, command 0xf or the 0x0200010f form. No secondary release
   setup was identified in these edits. Neither the absence of strings
   nor static inspection establishes what subsequent firmware does.

**Host observations.** With two artificial v1 banks, two excluded
records and only the experimental BoardConfig command line, each
packed tree grew 282 bytes at 65414a9. After 535510e the model uses
the evaluated Make arguments and grows by 350 bytes, or 362 with
IDO_EARLYCON=true. The real expanded command line may be
larger. The synthetic v1 checks failed for seven missing release
properties with an assumed boot MPIDR of 0x100. A synthetic reserved
control passed on each variant. With v0, one bank gave a malformed
tuple. Two banks gave the right byte count but decoded as an invalid
64-bit range. No usable bank and an oversized command line also failed.
These fixtures do not identify the phone's RAM version or capacity.

**Linux side.** The stock FDT uses qcom,arm-cortex-acc on all eight
CPUs. Linux 6.1 arch/arm64/kernel/cpu_ops.c lists spin-table and PSCI
for DT. Our eight CPU nodes request spin-table. smp_spin_table.c reads
each secondary's 64-bit address, writes the little-endian physical
secondary_holding_pen address, cleans the cache and issues SEV. The
holding pen then selects the requested MPIDR. See also head.S and
Documentation/arm64/booting.rst lines 389–402. A property alone
cannot start a powered-off CPU.

## K17 · conditional lk2nd 23.1 path

- [Device list](https://github.com/msm8916-mainline/lk2nd/blob/23.1/Documentation/devices.md)
  and lk2nd/device/dts/msm8916/rules.mk include ido. The
  [ido descriptor](https://github.com/msm8916-mainline/lk2nd/blob/23.1/lk2nd/device/dts/msm8916/msm8939-xiaomi-ido.dts)
  compiled to MSM 239 revision 0x30000 and both existing board pairs.
  Our DTBs also list 241 and 263. This descriptor alone does not establish
  matching on the other IDs. Its lk2nd,dtb-files line is commented out.
  For the extlinux path see lk2nd/boot/extlinux.c and verify an explicit
  FDT instead of relying on automatic directory selection.
- The six downstream panel names match its mapping. The replacement
  logic in lk2nd/device/panel.c searches for xiaomi,ido-panel, absent
  from our profile-specific DTBs. It cannot be relied on to switch
  variants. Keep the D01 physical identification gate.
- Project base.mk includes the msm8916 project with
  ABOOT_IGNORE_BOOT_HEADER_ADDRS. For the Android path in app/aboot/aboot.c
  update_ker_tags_rdisk_addr aligns the forced ARM64 destination down
  to 2 MiB and adds text_offset for a modern nonzero image_size.
  With an assumed base of 0x80000000 this gives 0x80000000 for the plain
  Image. Check actual RAM bounds before considering that path. Do not
  automatically stack K15 on lk2nd. The SMEM logic and the available
  FDT growth budget also differ from stock.
- lk2nd/project/base.mk and lk2nd/smp/rules.mk select the Cortex-A
  helpers for msm8916. platform/msm_shared/dev_tree.c marks a tree
  with /soc/qcom,ion as downstream. All six mainline DTBs lack that
  marker. [spin-table.c](https://github.com/msm8916-mainline/lk2nd/blob/23.1/lk2nd/smp/spin-table/spin-table.c)
  skips downstream and lk2nd boots. ARM64 requires the newer SCM
  convention. Detected PSCI normally skips the table. Do not force
  the feature. Resolve the real firmware protocol first.
- lk2nd/smp/clock-msm8916.c handles the second cluster. Each of the
  48 CPU instances across six DTBs has the expected ACC, SAW and APCS
  register references. cpu-boot.c programs a cold boot entry through
  SCM. The current MPIDR is skipped for physical bring-up. The update
  writes cpu-release-addr before attempting cpu_boot. Even complete
  properties cannot prove all cores came online.
- map_reserved_table prefers a spin-table child of /reserved-memory.
  All six DTBs lack one. The fallback selects rmtfs@86700000, size
  0xe0000, no-map. The 128-byte code area and eight-byte magic precede
  a shared 64-bit slot. The A64 LDR at +4 independently resolves +0x88.
  If that path succeeds, it polls **0x86700088**. The source zeroes
  the table and sets up WFE, LDR, CBZ and BR. Failures can leave SMP
  disabled while the boot proceeds. No header reservation for this
  table was found in the reviewed handler.
- A model of these writes failed the K10 /memreserve/ check. Adding
  just a synthetic reservation still failed inside a fixed carveout.
  Upstream treats RMTFS as temporary storage before modem startup.
  The project preserves this region even with CONFIG_QCOM_RMTFS_MEM
  disabled. Its ownership across modem startup and CPU hotplug is
  unverified. Keep the fallback blocked.

## K18 · dedicated page, validation only

The opt-in `--lk2nd-spin-base` accepts a narrowly defined integration
candidate. One independently approved 4 KiB page must fit below 4 GiB
within measured RAM, outside every fixed range, kernel, FDT, initrd and
other reservation. It needs a named /reserved-memory/spin-table@... node
with a matching reg and identical header /memreserve/. Linux 6.1
drivers/of/fdt.c processes the header first. A duplicate no-map request
can return -EBUSY, so this candidate uses ordinary reserved RAM with no
other owner. The 4 KiB rule is a project test choice for this build.
The upstream object itself needs 128-byte alignment and 256 bytes.

All eight CPU nodes must point to the same page + 0x88 for the reviewed
handler. The checker uses the original fixed ranges and requires full
payload placement. It rejects the extra mapped node by default. All six
temporary dedicated-page fixtures passed. Wrong base, missing reservation,
no-map, a divergent slot and conflicts with RMTFS or any payload failed.

**No physical page has been selected.** The real DTBs remain unchanged.
Before assigning one, capture the loader's SMEM version and records,
exact SOC/board, SCM/PSCI capabilities, dynamic allocations, decompressor
scratch, modem ownership and final FDT. Verify the zeroed slot, spin code,
cache maintenance, CPU state and MPIDRs independently. Follow the
[measured handoff procedure](DEVICE-TEST-PLAN.md). No force option,
bootloader replacement or phone-side test is part of this audit.
