# K19, K20 and A05 · UART, eMMC and Android first-stage mount

Host checkpoint at 7bf8e27, 535510e and 15d821f. [Commands and build
identifiers](BUILD-RESULTS.md). [Physical gates](DEVICE-TEST-PLAN.md).
K10, D01 and the complete Android build remain open.

## Inputs and boundaries

- [Pinned text files](../manifests/BOOT-SOURCES.tsv) include each URL and
  SHA-256. The cache under work/k19 is disposable. The checker verifies
  bytes before extracting any host test code. The system/core, ido and
  msm8916-common commits match [the supplied snapshot](../manifests/SOURCES.tsv).
  The two android_build files are a LineageOS 18.1 branch reference with
  fixed digests. A branch update may break a fresh download. Review any
  drift against the integrator's checkout before changing the pins.
- The appended tree at byte 7688235 of inputs/images/ido-Image.gz-dtb,
  SHA-256 `dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893`,
  contains the older /firmware/android/fstab/system entry. The supplied
  kernel/xiaomi/msm8916/arch/arm/boot/dts/qcom/msm8939-v3.0.dtsi under
  inputs/lineageos also describes it. The stock MIUI loader in
  [K14](ABOOT.md) is a separate artifact.
- The [ido vendor fstab](https://github.com/Loggus66/android_device_xiaomi_ido/blob/963df5b700aeaa83a1d62b033d853ab3c80bf8d7/rootdir/etc/fstab.qcom)
  cached at work/k19/fstab.qcom has SHA-256
  `037c84e9b3401a6882ad99c156182801ab933959740f6d2c9c275d027ea0aa2d`.
  It was missing from the bootstrap subset. Its /system entry uses
  /dev/block/bootdevice/by-name/system and wait,recoveryonly.

## K19 · UART

**Observed.** The supplied 3.10 DTB describes serial@78b0000 at
0x078b0000, length 0x200. All six 6.1 DTBs enable the same window,
UARTDM v1.4 with the generic qcom,msm-uartdm fallback, BLSP UART2 on
GPIO4/5, serial0 and stdout-path serial0:115200n8. The kernel links
the MSM console and early UARTDM handler. The 6.1 source paths are
drivers/of/fdt.c around 1028, drivers/tty/serial/earlycon.c around 221
and drivers/tty/serial/msm_serial.c around 1640, 1742 and 1799.

**Decision.** Use console=ttyMSM0,115200n8 and androidboot.console=ttyMSM0.
The experiment adds bare earlycon only with IDO_EARLYCON=true. This
selects the chosen stdout path. The early handler installs a writer and
the transmit loop polls TX_READY with no timeout. Enabling it with an
uninitialized UART can stall progress. The old ttyHSL0 and downstream
command line remain selected when IDO_FREEDRENO is off.

**Unknown.** Verify pin routing, electrical levels, clocks, firmware
configuration and the final /chosen before enabling early output. Record
the first bytes and transition to the regular console. No UART was used.

## K20 · Controller path and filesystem support

**Observed.** Each DTB has an enabled non-removable 8-bit mmc0 with
SDC1 pins and PM8916 L8/L5 supplies. /soc@0 has no reg and an identity
translation covering the first HC resource at 0x07824900. The second
resource starts at 0x07824000. Linux 6.1 drivers/of/platform.c,
of_device_make_bus_id(), uses the basename of the parent and the first
translated address plus the child node name. drivers/mmc/core/host.c
uses the alias for host numbering. block/partitions/core.c reports
PARTNAME when the partition metadata supplies it.

**Inference.** Expect soc@0/7824900.mmc below /devices/platform/.
The alias alone cannot establish a partition number or GPT label. Check
the actual sysfs parent and uevents before depending on this path.

| Consumer | Source requirement and 6.1 action | Remaining check |
|---|---|---|
| /system | ext4, GPT and MMC block built in | Verify system-as-root layout, signing and mount flags |
| /firmware | modem volume uses VFAT. Added VFAT, CP437 and ISO-8859-1 | Confirm actual GPT and labels. A420 stays under /vendor/firmware |
| /data and /cache | Existing F2FS and ext4 paths retained. No vendor fstab edits | Check filesystem features, crypto footer and key handling with backups |
| swap | fstab requests 1 GiB on zram0. Init writes lz4. Enabled zram, LZ4, explicit swap and built-in loop for Android images | Check zram and actual memory budget. Old zswap writes remain unresolved |

The vendor fstab still contains formattable flags. Do not trial-mount
userdata via init or recovery on an unprotected device. It maps config
to /frp. The later [Android audit](ANDROID-LEGACY.md) found that
work/a06/system.prop:13, selected via TARGET_SYSTEM_PROP, names the
legacy soc.0/7824900.sdhci/by-name/config for ro.frp.pst. The reviewed
ido/vendor_prop.mk:21 names bootdevice/by-name/frp. Its inclusion in
the final product is unconfirmed. Verify the merged property at runtime.
Check both names and ownership
against the real GPT without writing either. Legacy SD and USB paths
remain outside this focused eMMC test.

## A05 · Android 11

1. [ReadFirstStageFstab](https://github.com/LineageOS/android_system_core/blob/92420679ffbd50b79d76525085b21278f8497037/init/first_stage_mount.cpp#L159-L172)
   reads the DT first. All six raw 6.1 DTBs lack that Android subtree.
   File fallback filters for first_stage_mount. The vendor recoveryonly
   row cannot replace the downstream DT entry.
2. [GetFstabPath](https://github.com/LineageOS/android_system_core/blob/92420679ffbd50b79d76525085b21278f8497037/fs_mgr/fs_mgr_fstab.cpp#L409-L424)
   checks suffix, hardware and platform, searching ODM, vendor and root.
   The experiment copies one read-only ext4 /system entry to ramdisk/fstab.qcom
   for androidboot.hardware=qcom. The source retains ro,barrier=1,discard
   and wait, adding first_stage_mount. It uses the platform link directly.
   The later /dev/block/bootdevice alias does not exist at this point.
   Verify no higher-priority DT or file wins and that normal boot uses
   the intended ramdisk root. Check force_normal_boot and recovery layouts
   separately. Do not weaken the product's verified boot requirements.
3. [GetBootDevices](https://github.com/LineageOS/android_system_core/blob/92420679ffbd50b79d76525085b21278f8497037/fs_mgr/fs_mgr_fstab.cpp#L848-L865)
   handles androidboot.boot_devices. Both block_dev_initializer.cpp
   and ueventd.cpp use it. [DeviceHandler](https://github.com/LineageOS/android_system_core/blob/92420679ffbd50b79d76525085b21278f8497037/init/devices.cpp#L315-L376)
   finds the nearest platform ancestor, strips the prefix and compares
   the entire remainder. With PARTNAME=system the platform link is
   independent of boot device membership. The extra global by-name link
   needs the full match.
4. After SwitchRoot and /system/bin/init, property_service.cpp maps
   androidboot.* to ro.boot.*. The shared normal and recovery rc files
   use `${ro.boot.ido_soc:-soc.0}/${ro.boot.bootdevice}` under
   /dev/block/platform. In the experiment this yields soc@0/7824900.mmc.
   Rollback retains soc.0/7824900.sdhci. The original vendor and recovery
   fstab sources remain in place. The patch mirrors 0600 system system
   for frp and config. Review final SELinux contexts and ueventd precedence.

**Test boundary.** scripts/check-ido-boot.py checks source markers,
the downstream binary DT and the vendor fstab. It compiles five selected
functions from devices.cpp and fs_mgr_boot_config.cpp on the host.
scripts/ido-boot-links.cpp supplies filesystem helpers, a single boot
device, a synthetic sysfs tree and one partition event. The full path
produced both links, a short boot set lost the global link and a missing
PARTNAME produced no system link. This checks returned strings only.
GNU Make tests evaluate selected fragments and model property expansion.
No real uevents, device nodes, Android build, init, SELinux, mounting,
data access or signing were exercised.
