# Integration and physical acceptance for ido

For the owner of the full LineageOS 18.1 checkout and the phone. No steps
involving a phone or full Android build were performed here. Preserve a
verified signed downstream OTA, matching recovery, data backup, partition
map and boot logs. Rehearse restoring that OTA first. Production work stays
on 3.10 until staged 5.4+ migration gates are met. The following 6.1
branch is a separate engineering reference.

## 1. Identify the unit on the working system

```bash
adb shell 'getprop ro.product.device; getprop ro.boot.bootdevice; cat /proc/cmdline'
adb shell 'cat /sys/class/graphics/fb0/{msm_fb_panel_info,modes} 2>/dev/null'
adb shell 'ls -l /dev/block/bootdevice/by-name; cat /proc/iomem'
adb shell 'dmesg | grep -iE "mdss|panel|dsi|splash|tps65132|kgsl|reserved"'
adb exec-out cat /sys/firmware/fdt >ido-live.dtb
dtc -I dtb -O dts ido-live.dtb >ido-live.dts
grep -E 'mdss_mdp.panel|pref-prim-pan|panel-name|msm-id|board-id|reserved-memory' ido-live.dts
```

If the FDT is unavailable, obtain a permitted live /proc/device-tree
snapshot and use dtc -I fs. Compare the selected controller name with
`python3 scripts/ido-panels.py`, LK output, stock driver logs and physical
panel identification. The preferred phandle alone cannot resolve the SKU.
Stop on disagreement or an OTM1285A result. That stock profile is
absent from the supplied downstream tree and the six 6.1 variants.
Record the exact variant, board ID, memory map,
firmware carveouts and actual reset/rail/PWM waveforms. The reference
bootloader must fix memory and spin-table release addresses. Confirm
UART routing and recovery access without Android. Resolve bias limits,
TLMM/clock and thermal diagnostics in KERNEL-ADAPTATION.md before load.
Do not use the test kernel as a general phone kernel.

### K10, K11, K15 and D02 before attempting a reference boot

Identify the installed loader version and compare the SHA-256 of its
exact firmware file with [K12](STOCK-BOOT.md). A different loader needs
a fresh review. For the [K14 path](ABOOT.md) stop before direct boot.
The kernel offset 0x80000 conflicts with this Image. Review the
[K15 wrapper](WRAPPER.md) for this loader. Confirm the SMEM RAM base
independently. Record the physical wrapper entry and the inner Image
entry after the branch. For every path the physical Image start minus
text_offset must be divisible by 0x200000. Select one proven DTB.

Apply the [K16–K18 review](RAM-SMP.md) before trusting these fixups.
Record SMEM version and exported banks independently. Compare each
64-bit start and size against the final /memory reg. Confirm the
expanded bootargs and check for truncation. For lk2nd identify the
exact SoC and board match, SCM interface and PSCI response. Stop if
the loader would use RMTFS. A reviewed dedicated page must remain free
through decompression, SMP initialization, modem startup and hotplug.

Capture the exact Linux 6.1 FDT after final bootloader fixups through
the reviewed loader debug/export facility. Record boot MPIDR independently
from the loader trace. Neither the downstream live tree nor a decompiled
and recompiled tree proves this handoff. Run from the package root.

```bash
case "${IDO_PACKAGING:?set aboot-wrapper or reviewed-plain}" in
  aboot-wrapper) extra=(--wrapper-address "${WRAPPER_PA:?measured outer entry}") ;;
  reviewed-plain) extra=() ;;
  *) exit 1 ;;
esac
# Only for the independently reviewed 23.1 path with a dedicated page.
if [[ ${IDO_CPU_PATH:?choose lk2nd-23.1 or other-reviewed} == lk2nd-23.1 ]]; then
  extra+=(--lk2nd-spin-base "${SPIN_PA:?measured dedicated page start}")
elif [[ $IDO_CPU_PATH != other-reviewed ]]; then
  exit 1
fi
python3 scripts/check-ido-handoff.py \
  "${extra[@]}" \
  --boot-mpidr "${BOOT_MPIDR:?use measured MPIDR}" \
  --image "${ARM64_IMAGE:?standalone Image or Image.gz from this build}" \
  --kernel-address "${IMAGE_PA:?measured entry of the inner Linux Image}" \
  --fdt-address "${FDT_PA:?physical x0 at kernel entry}" \
  "${FINAL_FDT:?use loader export}"
```

Use the standalone Linux build excluding the wrapper and appended DTB.
For K15 verify WRAPPER_PA equals the measured SMEM base plus 0x80000.
Pass decimal or 0x-prefixed numbers. Verify Image and
ramdisk hashes, initrd start and exclusive end in /chosen against the
loader log, including any decompressor scratch and staging areas. Never
substitute BoardConfig tags, compressed load address or file size for
the observed addresses and effective Image size. In this build a kernel
at 0x80000000 and FDT at 0x80000100 would collide. The 0x100 default for
the boot MPIDR is a separate assumption. Stop on any error or missing trace.
Verify RAM sizes against the real SKU, dynamic allocations, splash, TZ,
modem, kernel, initrd and DTB placement. Check the reserved spin code,
zeroed and aligned 64-bit release slots and little-endian wait protocol
in the loader. Shared slots require a verified secondary holding pen.
Changed maps or CPU methods require a fresh review. For lk2nd 23.1
verify the slot at page offset 0x88 for all eight CPUs, the spin code
at page start and each core reaching the correct holding pen. Require
loader evidence and per-CPU boot logs. The presence of properties alone
cannot prove CPU bring-up. Keep K10 open if evidence is unavailable.

Review [engineering limits](STAGE1.md) with instrumentation before load.
Measure GPIO97/98, reset, bias polarity and delay, PWM and DSI clocks.
Check TSENS against independent readings, RPM and ICC votes and actual
GPU clock. Establish independent current and temperature cutoff. The
provisional 80 °C shutdown and 5 s emergency fallback can lose data.
Use disposable storage. Keep the 220 MHz GPU ceiling until reviewed.

## 2. Prepare a separate integration tree

Run [the offline recipe](BUILD-RESULTS.md) first. Set P to the absolute
path of this package, A to an existing matching full checkout. Use a
clean engineering branch in each participating Android project. Verify
the pins with git rev-parse HEAD and compare the actual touched files.
The AOSP patch baseline includes local changes in the snapshot.

| Project | Baseline |
|---|---|
| device/xiaomi/ido | 963df5b700aeaa83a1d62b033d853ab3c80bf8d7 plus snapshot |
| device/cyanogen/msm8916-common | 0cdbcb929c9f8dbc8e0c583e13e2bf731f37ca9b |
| vendor/xiaomi/ido | 140d91179242bf16689513df96d7ce98ae6f46f3 plus snapshot |
| external/mesa3d | 4bc5ec21cffcb1686f1414950df63a087edff36d |
| external/libdrm | 9d5089ee87931edcf5ba01949e0a11cf1a52b471 |
| external/minigbm | aa65a6a67cd41390d4e8a0f87e20d3191db2994d |
| external/drm_hwcomposer | e6aedbde1d66fb03c078726fcb8eda55983bdb75 |

```bash
cd "$A"
# Only for pristine device/vendor commits. Skip if the files already match.
patch --dry-run --batch --fuzz=0 -p1 <"$P/manifests/SNAPSHOT-CHANGES.patch"
patch --batch --fuzz=0 -p1 <"$P/manifests/SNAPSHOT-CHANGES.patch"
```

Do not repeat a partial snapshot application. Reconcile any differences
before proceeding. Run the following in Bash with the same variables.

```bash
set -e
cd "$A"
for file in $(sed -n 's|^--- a/||p' "$P/patches/aosp/0001-ido-graphics.patch"); do
    case "$file" in
      vendor/*) cmp "$file" "$P/inputs/$file" ;;
      *) cmp "$file" "$P/inputs/lineageos/$file" ;;
    esac
done
patch --batch --fuzz=0 -p1 -d external/mesa3d <"$P/patches/mesa/0001-modern-host.patch"
patch --batch --fuzz=0 -p1 -d external/minigbm <"$P/patches/minigbm/0001-ido-linear.patch"
patch --batch --fuzz=0 -p1 -d external/drm_hwcomposer <"$P/patches/drm_hwcomposer/0001-ido-linear.patch"
cp -a "$P/android-overlay/device/." device/
patch --batch --fuzz=0 -p1 <"$P/patches/aosp/0001-ido-graphics.patch"
```

For the 6.1 experiment use a clean Linux 6.1.0 tree at
kernel/xiaomi/ido-mainline. Apply the same overlay and ordered patches
there if the build consumes kernel sources or headers. Keep the 3.10
tree intact. Verify which kernel the Lineage build actually embeds.
Use only the single proven panel suffix in PANEL, excluding the prefix
msm8939-xiaomi-ido- and extension. Both paths assume a single appended
DTB. Set IDO_PACKAGING explicitly in each shell. Use aboot-wrapper only
with the K15 review and measured RAM_BASE. Reserve reviewed-plain for a
loader already known to place this Image correctly. If a DT table or
different header is required, stop and review the packaging first.

```bash
cd "$A"
K="$P/out/kernel/arch/arm64/boot"
D="$K/dts/qcom/msm8939-xiaomi-ido-${PANEL:?prove the panel first}.dtb"
test -f "$D"
fdtget "$D" /soc@0/display-subsystem@1a00000/dsi@1a98000/panel@0 compatible
mkdir -p device/xiaomi/ido/prebuilt
PREBUILT=device/xiaomi/ido/prebuilt/ido-6.1-Image.gz-dtb
case "${IDO_PACKAGING:?select reviewed path}" in
  aboot-wrapper)
    python3 "$P/scripts/pack-ido-aboot.py" --panel "$PANEL" \
      --ram-base "${RAM_BASE:?require SMEM evidence}" --output "$PREBUILT" || exit 1 ;;
  reviewed-plain)
    (set -C; cat "$K/Image.gz" "$D" >"$PREBUILT") || exit 1 ;;
  *) exit 1 ;;
esac
sha256sum "$D" "$PREBUILT"
```

Review [K19–K20 and A05](EARLY-BOOT.md) first. Check the original GPT
labels, filesystem features and encryption footer against the verified
backup. Do not allow formattable fallback on an unverified data volume.
Confirm the expected system-as-root layout and verification requirements.
Check the header, Android kernel requirements, USB gadget/debug access
and product-specific drivers first. The focused
defconfig omits USB gadget and CPU frequency scaling. Review inherited
KGSL/fb0 and postprocessing services, sepolicy, vendor_board settings and
other package sources absent from this snapshot. Resolve stale init writes
and accidental blob dependencies in the full tree. Do not mask missing
libraries using ALLOW_MISSING_DEPENDENCIES.

## 3. Build and inspect before installation

Use a fresh shell and isolated output directory per selection. The example
assumes lineage_ido-userdebug. Export the flag before lunch and check it
survives product evaluation and Soong environment filtering.
Leave IDO_EARLYCON unset unless the UART routing, voltage, clocks and
initialization by earlier firmware have been verified. In that case
export IDO_EARLYCON=true before lunch in a separate diagnostic build.
An unready UART can stall early output. Check both the built command
line and the final /chosen/bootargs after any loader changes.

```bash
cd "$A"
export OUT_DIR="$A/out-ido-freedreno" IDO_FREEDRENO=true
source build/envsetup.sh
lunch lineage_ido-userdebug
get_build_var BOARD_GPU_DRIVERS
get_build_var TARGET_PREBUILT_KERNEL
get_build_var BOARD_KERNEL_CMDLINE
get_build_var TARGET_RECOVERY_FSTAB
m -j4 android.hardware.light@2.0-service.ido libGLES_mesa gallium_dri gralloc.ido hwcomposer.ido \
  android.hardware.graphics.allocator@2.0-impl android.hardware.graphics.allocator@2.0-service \
  android.hardware.graphics.mapper@2.0-impl android.hardware.graphics.composer@2.1-service
m -j4 droid target-files-package otatools
O=$(get_build_var PRODUCT_OUT)
test "$(stat -c %s "$O/boot.img")" -le 33554432
unpack_bootimg --boot_img "$O/boot.img" --out "$OUT_DIR/ido-boot-check"
cmp "$OUT_DIR/ido-boot-check/kernel" device/xiaomi/ido/prebuilt/ido-6.1-Image.gz-dtb
case "${IDO_PACKAGING:?use the same packaging path as above}" in
  aboot-wrapper)
    python3 "$P/scripts/pack-ido-aboot.py" --panel "${PANEL:?}" \
      --ram-base "${RAM_BASE:?}" --verify-boot "$O/boot.img" || exit 1 ;;
  reviewed-plain) ;;
  *) exit 1 ;;
esac
find "$O" -name '*target_files*.zip' -print
```

Use the release team's existing key mapping and approved signing workflow.
With standard releasetools, set TF to the unique inspected target files ZIP,
KEYDIR to the approved mapping directory and OTA_KEY to the configured key
prefix. Keep keys outside this package. Check signing output for unmapped
APKs, APEX and boot verification requirements.

```bash
sign_target_files_apks -o -d "$KEYDIR" "$TF" "$OUT_DIR/ido-signed-target.zip"
ota_from_target_files -k "$OTA_KEY" "$OUT_DIR/ido-signed-target.zip" "$OUT_DIR/ido-signed.zip"
unzip -t "$OUT_DIR/ido-signed.zip"
unzip -Z1 "$OUT_DIR/ido-signed-target.zip" | grep -Ei 'egl/|dri/|gralloc|composer|a420|mapper|allocator|vintf|ueventd'
check_target_files_vintf "$OUT_DIR/ido-signed-target.zip"
sha256sum "$OUT_DIR/ido-signed.zip"
```

For the 6.1 target files, compare the exact first-stage file and the
unchanged vendor fstab with their reviewed sources. Inspect recovery
separately. Check both the target files and the actual unpacked boot
ramdisk, init imports and file labels. Verify there is no competing DT,
ODM or vendor fstab at first-stage lookup. If force_normal_boot changes
the root, stop and adapt the location. Confirm that the signing policy
and any required AVB or verity metadata are enforced. For rollback
verify the original DT entry, old controller and console, and absence
of the experimental ramdisk entry.

```bash
Z="$OUT_DIR/ido-signed-target.zip"
unzip -p "$Z" BOOT/RAMDISK/fstab.qcom | cmp - device/xiaomi/ido/freedreno/fstab.first-stage || exit 1
V=$(unzip -Z1 "$Z" | grep -Ex '(VENDOR|SYSTEM/vendor)/etc/fstab.qcom') || exit 1
unzip -p "$Z" "$V" | cmp - device/xiaomi/ido/rootdir/etc/fstab.qcom || exit 1
unzip -Z1 "$Z" | grep -E 'fstab|ueventd.rc|init.(recovery.)?qcom.rc|BOOT/cmdline'
unzip -p "$Z" BOOT/cmdline
```

For K15 repeat the boot check on the boot.img extracted from the final
signed target files. Verify it is the one shipped by the OTA. Keep the
same RAM_BASE, PANEL, kernel build and aboot version throughout.

```bash
if [[ ${IDO_PACKAGING:?} == aboot-wrapper ]]; then
  unzip -p "$OUT_DIR/ido-signed-target.zip" IMAGES/boot.img >"$OUT_DIR/ido-signed-boot.img" || exit 1
  python3 "$P/scripts/pack-ido-aboot.py" --panel "${PANEL:?}" \
    --ram-base "${RAM_BASE:?}" --verify-boot "$OUT_DIR/ido-signed-boot.img" || exit 1
fi
```

Inspect the signed target and unpacked final images, including system/vendor
on non-Treble builds. Use `readelf -h -d -W FILE` for architecture, SONAME
and dependencies. Verify both ARM ABIs for vendor/lib{,64}/egl/libGLES_mesa.so,
dri/gallium_dri.so, dri/msm_dri.so symlink and hw/gralloc.ido.so. Verify
hw/hwcomposer.ido.so for the service ABI. Expect one default instance
each of allocator 2.0, mapper 2.0 (32+64 passthrough) and composer 2.1,
one selected implementation per ABI and no legacy EGL, gralloc.msm8916
or hwcomposer.msm8916 override. Check the three ro.hardware properties,
GLES version and absence of AEP claims. Compare remaining vendor content
against the stock build. Check the final ramdisk, init ordering, labels,
neverallows and ueventd precedence in enforcing mode.

Linux drivers/gpu/drm/msm/adreno/adreno_gpu.c tries direct qcom/NAME,
direct NAME and request_firmware(qcom/NAME). The product stages files in
/vendor/firmware/qcom and keeps bare copies. firmware_class.path is
/vendor/firmware. For probes before mount include the same files at
/lib/firmware/qcom in the early root or defer probing. Verify with sha256sum
against inputs/vendor/xiaomi/ido/proprietary/vendor/firmware/.

| File | SHA-256 |
|---|---|
| a420_pfp.fw | cca23b697d4a08d8146893985f8196960106a936de74d9a60d6e70cca79d46eb |
| a420_pm4.fw | 52eced2d9a908651d3f34ad5f68fc5f17d2c46c00b20530bbf1bedd54e5d5512 |

### Resolve residual display consumers before device acceptance

Repeat in both full builds. Follow [A06–A08](ANDROID-LEGACY.md) and [A09–A11](DISPLAY-SPLIT.md). Record
the selected source paths for memtrack.msm8916 and the light HAL.
Compare hardware/interfaces, system/memory/libmemtrack and the resolved
CAF checkout against the [A11 references](MEMTRACK.md). Check installed
memtrack modules, service and SELinux domain in each variant.
Use the [A10 and K21 limits](BACKLIGHT.md) when inspecting brightness.
Inspect linker namespaces and dependencies of copied vendor ELF files
after removing the old HWC package. Verify that every declared service
is provided and that no legacy calibration interface is advertised when
its required nodes are absent.

```bash
cd "$A"
get_build_var DEVICE_MANIFEST_FILE
get_build_var TARGET_ADDITIONAL_GRALLOC_10_USAGE_BITS
m -j4 "$O/module-info.json"
stack=rollback
light=android.hardware.light@2.0-service.aw2013
if [[ ${IDO_FREEDRENO:-false} == true ]]; then
    stack=mesa
    light=android.hardware.light@2.0-service.ido
fi
python3 "$P/scripts/check-ido-providers.py" --stack "$stack" --module-info "$O/module-info.json"
Z="$OUT_DIR/ido-signed-target.zip"
unzip -Z1 "$Z" | grep -E '(^|/)bin/hw/android[.]hardware[.]lights?(@|-)|/init/.*light.*[.]rc$'
test "$(unzip -Z1 "$Z" | grep -Ec '^(VENDOR|SYSTEM/vendor)/bin/hw/android[.]hardware[.]lights?(@|-)')" = 1 || exit 1
unzip -Z1 "$Z" | grep -Fx -e "VENDOR/bin/hw/$light" -e "SYSTEM/vendor/bin/hw/$light" || exit 1
U=$(unzip -Z1 "$Z" | grep -Ex '(VENDOR|SYSTEM/vendor)/ueventd.rc') || exit 1
rules=(device/cyanogen/msm8916-common/rootdir/etc/ueventd.qcom.rc)
if [[ $stack == mesa ]]; then
    rules+=(device/xiaomi/ido/freedreno/light/ueventd.backlight.rc)
fi
unzip -p "$Z" "$U" | cmp - <(cat "${rules[@]}") || exit 1
git -C hardware/lineage/interfaces rev-parse HEAD
git -C hardware/qcom-caf/msm8916/display rev-parse HEAD
find "$O" -name 'init.qcom.display.rc' -print -exec cat {} \;
rg --no-ignore -n 'vendor.lineage.livedisplay|IDisplayColorCalibration' "$O" -g '*.xml' || true
rg -n 'memtrack[.]|service[.]aw2013|livedisplay@2.0|mm-pp-daemon|ctl.start.*ppd' device hardware vendor -g '*.mk' -g 'Android.bp' -g '*.rc' -g '*.cpp'
rg --no-ignore -n 'kgsl|graphics/fb|lcd-backlight|mm-pp|[[:space:]]ppd|mdpcomp|sglscale|hwc.ptor|ro.frp.pst' "$O" -g '*.rc' -g '*.prop' -g '*.sh'
roots=("$O/system")
if [[ -d "$O/vendor" ]]; then roots+=("$O/vendor"); fi
find "${roots[@]}" -type f \
  \( -name 'mm-pp-daemon' -o -name 'libmm-*.so' -o -name 'libgsl.so' -o -name 'libOpenCL.so' -o -name 'memtrack.*.so' \) \
  -print -exec readelf -h -d -W {} \;
```

Run the provider script in the prepared host environment with work/linux
and the 19 references cached. If building elsewhere, copy module-info.json
to that environment. Investigate every mismatched path and compare actual
source revisions against manifests/DISPLAY-SOURCES.tsv. Confirm installation
in target-files separately. A path match does not establish a revision.

Require one vendor.light-hal-2-0 service and ILight/default instance.
Check its binary and rc, source path, executable label and merged policy.
The experiment needs vendor_ido_light and its two dedicated sysfs types.
Check for competing light services in every partition. Module metadata
alone can list both available implementations. Only the intended one
should ship. The rollback must retain AW2013 and its RGB initialization.

Check for one vendor etc/init/hw/init.qcom.display.rc in each image and
one import in init.qcom.rc. Compare unpacked content to the selected source.
Rollback needs the LED trigger, ten fb0 commands, disabled ppd, four legacy
defaults, LiveDisplay package, its service rc and calibration interface.
The experiment needs only the conditional DRM relabel in the fragment.
Reject any reintroduction by inherited packages or VINTF fragments.
Compare persisted properties separately after OTA. Check both builds for
init parse errors, checkvintf failures and unresolved ppd clients.

Check logcat for HwcLoader fallback to gralloc and any framebuffer_open
attempt. Verify the composer service loads hwcomposer.ido, registers the
expected HIDL interface and owns the correct card in the experiment. Stop if the stack needs
a legacy framebuffer adapter. Confirm system, vendor, ODM and hardware
ueventd rule order and the actual SELinux contexts.

## 4. Physical test and rollback

Use the owner's verified recovery procedure only after coherent full-image
and board acceptance gates. Capture UART from cold power-on. When a debug
channel is available collect the following before and after each failure.

```bash
adb shell 'uname -a; cat /proc/cmdline; getenforce; ls -lZ /dev/dri'
adb shell 'getprop | grep -Ei "egl|gralloc|hwcomposer|opengles|bootdevice|boot_devices|ido_soc|boot.console"'
adb shell 'cat /proc/consoles; readlink -f /sys/class/mmc_host/mmc0/device'
adb shell 'cat /sys/class/block/mmcblk*p*/uevent; ls -lZ /dev/block/bootdevice'
adb shell 'ls -lZ /dev/block/platform/soc@0/7824900.mmc/by-name /dev/block/by-name/system'
adb shell 'cat /proc/mounts /proc/swaps; cat /sys/block/zram0/comp_algorithm'
adb shell 'lshal | grep -Ei "graphics|memtrack|livedisplay|light@"; dumpsys SurfaceFlinger'
adb shell 'getprop init.svc.ppd; getprop init.svc.perfd; getprop ro.frp.pst; getprop ro.config.avoid_gfx_accel'
adb shell 'ls -lZ /dev/graphics /dev/kgsl* /dev/ion /dev/dma_heap /dev/socket/pps /sys/class/graphics/fb0/'
adb shell 'dumpsys meminfo surfaceflinger; dumpsys meminfo system_server'
adb shell 'cat /sys/class/drm/card*-DSI-*/{status,modes}; cat /sys/class/backlight/*/{brightness,max_brightness}'
adb shell 'cat /sys/kernel/debug/devices_deferred; cat /sys/kernel/debug/dri/0/state'
adb shell 'cat /sys/class/thermal/thermal_zone*/{type,temp}; cat /sys/kernel/debug/clk/clk_summary'
adb shell 'cat /sys/kernel/debug/regulator/regulator_summary; dmesg' >ido-kernel.log
adb logcat -b all -d -v threadtime >ido-android.log
adb shell 'dumpsys media.camera; dumpsys media.codec; dumpsys power'
```

Confirm ILight registration and brightness write results independently.

```bash
adb shell 'ps -AZ | grep -i light; getprop init.svc.vendor.light-hal-2-0'
adb shell 'for n in /sys/class/backlight/*; do readlink -f "$n"; ls -lZ "$n"/brightness "$n"/max_brightness; done'
adb shell 'logcat -b all -d | grep -Ei "ido-light|avc: denied|vendor.light-hal"'
```

Identify the backlight provider, its max_brightness, permissions and label.
After electrical approval test off, 1, 25, 26, midrange and maximum via
the framework on each supported SKU. Check for unintended blanking and
retry after a late probe, cold boot and suspend/resume. Ramp through
the top three PWM indices and measure actual period, duty and minimum
usable pulse against 3.10. Stop on electrical limits, flicker or loss of
control. Record saturation separately from the requested sysfs values.
The experiment advertises BACKLIGHT only. Confirm unsupported status for
RGB and buttons and check their original behavior on rollback.

Run the memtrack 1.0 VTS suite and independently compare a controlled
GLES allocation with a gralloc surface shared between two test PIDs.
Collect before allocation, after touching pages, after duplicating
an FD, after import and closing the DMA-BUF FD, and after final release.

```bash
atest VtsHalMemtrackV1_0TargetTest
adb shell dumpsys meminfo "$TEST_PID"
adb shell dumpsys meminfo "$PEER_PID"
adb shell 'ps -AZ | grep memtrack'
```

Use the test processes' actual PIDs. Log each direct IMemtrack::getMemory
status, vector length, flags and bytes, and the libmemtrack query return
code in the test client. Include OTHER first. Discard failed queries.
For a known resident allocation verify that duplication preserves totals,
the surface appears only in GRAPHICS and shared PSS matches ownership.
Check smaps overlap and explain retained bytes after release. Treat
successful empty vectors under load as inconclusive. Record permission
failures without weakening policy. See [the controls](MEMTRACK.md).

Record the selected SKU,
RAM size, SurfaceFlinger renderer, LiveDisplay interfaces and brightness
path. Do not manually start ppd or write to unknown display controls.

Compare the actual controller ancestor and PARTNAME=system event with
the ramdisk path. Confirm that both system links resolve to the same
partition, verify read-only system mount and policy, and investigate
any config/frp discrepancy without writing either partition. Keep UART
logs of first-stage lookup, SwitchRoot and the later vendor mount_all.

1. Check selected live DT, carveouts, storage, TSENS readings, regulator
   transitions, interrupt counts, MSM/MDP5/DSI probes and firmware. Stop
   on unsafe power, thermal, SMMU faults, probe loops or repeated resets.
2. Confirm stable boot animation, correct geometry/colors, gradients, PWM
   minimum/maximum, blank/unblank, rotation and brightness after resume.
   Use authorized debug access for KMS state and VBlank/page flip traces.
   No persistent black screen, underflow, corruption or flicker.
3. Confirm an Adreno 405 Freedreno renderer in SurfaceFlinger and independent
   ARM32/ARM64 EGL apps. Exercise GLES2 and GLES3 render/readback, native
   windows, overlays and real 3D. Verify actual EGL capabilities before
   retaining ro.opengles.version=196608. Reject software rendering.
4. Trace format, usage, stride, offsets, dma-buf import, modifier and fence
   ownership on UI, rotation, video playback, front/rear camera preview,
   JPEG, recording and replay. Check color range, UV order, stale frames,
   FD growth and protected-content failure handling. Compare with stock.
5. Repeat ten screen-off/on cycles, verify actual suspend entry and wake
   in logs, perform three cold boots and a service restart under memory
   pressure. Compare clock votes, temperatures and idle current with stock.
   Log each SKU separately. One phone covers only its own panel.
6. On failure stop the test, collect logs if safe, enter previously tested
   recovery, restore the complete known-good signed downstream set and
   verify boot, display and camera. For a fresh rollback build use a new
   shell, OUT_DIR and IDO_FREEDRENO=false before lunch. Repeat the image
   inventory with stock expectations. Never mix kernel, vendor and system
   from the two selections. No blob deletion until acceptance is recorded.
