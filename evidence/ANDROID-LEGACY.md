# A06–A08 · Android 11 display dependencies after switching EGL

**Historical snapshot.** See [A09–A11](DISPLAY-SPLIT.md) for the current
init, property and LiveDisplay split and the two HAL candidates.

Host audit at 42c387f and 91c29a4. [Commands](BUILD-RESULTS.md).
**The 6.1 product still has legacy dependencies.** The source tests reproduce
them. No merged image, hardware access, active process or actual loaded
library was observed. A missing counter or color calibration feature alone
does not establish a boot failure.

## Scope and reproducibility

Use paths under inputs/lineageos unless noted. Common means
device/cyanogen/msm8916-common, ido means device/xiaomi/ido, display means
hardware/qcom/display/msm8909. [Source revisions](../manifests/SOURCES.tsv)
cover these inputs. The [extra files](../manifests/LEGACY-SOURCES.tsv)
map each work/a06 basename to an exact URL and SHA-256, including 15
vendor ELF files. The [graphics manifest](../manifests/GRAPHICS-BLOBS.tsv)
records hashes and direct dependencies relative to
inputs/vendor/xiaomi/ido/proprietary. Keep both sets of binaries out of
new commits. Only the supplied host C/C++ sources are compiled.

The product chain from lineage_ido.mk through full_ido.mk and device.mk
inherits the common and vendor fragments. The host Make test explicitly
includes selected fragments, including common/system_prop.mk and
ido/vendor_prop.mk. It does not merge a complete product. In particular,
the reviewed chain does not establish that vendor_prop.mk is inherited.
In the model both selections retain 26 non-EGL graphics libraries and
15 additional vendor copies. Only the rollback selects the 27 vendor EGL
files, gralloc.msm8916, hwcomposer.msm8916 and copybit.msm8916.

## A06 · Services, boot actions and permissions

| Path | Observed selection or operation | Consequence and next check |
|---|---|---|
| Common rootdir/etc/init.qcom.rc, early-init and boot | One lcd-backlight LED trigger write and ten chown/chmod commands on fb0/{dyn_pu,dynamic_fps,idle_time,mode,modes} run without a stack condition. Only restorecon_recursive /dev/dri has the Mesa condition. | Separate the legacy actions in the experiment. Keep the 3.10 sequence. Never infer that a writable mode file is harmless. |
| Linux 6.1 drivers/gpu/drm/msm/msm_drv.c and msm_fbdev.c | CONFIG_FB and DRM_FBDEV_EMULATION are enabled. With KMS and fbdev enabled, MSM calls msm_fbdev_init. drivers/video/fbdev/core/fbsysfs.c exposes generic mode and modes. | fb0 may exist. Generic fbdev does not supply the reviewed MDSS display controls, RGB calibration or MSMFB postprocessing protocol. Confirm actual nodes. |
| Common msm8916.mk and manifest.xml | vendor.lineage.livedisplay@2.0-service-sysfs is selected in both modes. legacymm is commented out. The manifest declares IDisplayColorCalibration/default. | [The reference implementation](https://github.com/LineageOS/android_hardware_lineage_livedisplay/blob/3e298771b18d6c0e28350f50c7204c3c036662b8/sysfs/DisplayColorCalibration.cpp) requires read/write access to /sys/class/graphics/fb0/rgb. service.cpp guards registration. A running service can expose no calibration interface. Verify product revision and VINTF before splitting both declarations. |
| LiveDisplay init_rc | The selected reference service is class hal with no disabled option. Its init action sets modes and ownership for eight virtual fb0 controls. | Check acl, aco, cabc, hbm, rgb, sre, color_enhance and reading_mode. No corresponding 6.1 controls were identified. Do not equate this HAL with backlight brightness. |
| ido/device.mk and common manifest | The selected light service is android.hardware.light@2.0-service.aw2013. Its implementation is absent from the audited set. The generic QCOM liblight source uses an LED path. | Resolve the actual AW2013 source and HAL binary. The 6.1 panels use backlight-class devices via PWM or DCS. Check brightness range and labels per panel. The generic source cannot prove AW2013 behavior. |
| Common rootdir/etc/init.qcom.rc, ppd | class hal, disabled, socket pps, /system/vendor/bin/mm-pp-daemon. No explicit start, restart, enable or ctl.start for ppd found in the reviewed scripts. Old HWC and HWC2 color managers name pps. | Class startup alone does not start ppd. Inspect external clients, ctl properties and actual socket state. Preserve the binary for rollback. |
| perfd and qcom-post-boot | perfd is disabled in this rc. Its ELF contains /sys/class/graphics/fb0/mdp/power/runtime_status. Boot completion explicitly starts qcom-post-boot. | In work/a06/init.qcom.post_boot.sh the two fb0/modes reads belong to msm8952 and sdm660, outside the expected msm8916 target. Its 8939 path still uses gpubw tuning. Verify ro.board.platform, soc_id and revision. |
| Power scripts | Both supplied init.qcom.power variants write a gpubw devfreq knob. Common msm8916.mk requests init.qcom.power.rc, while the corresponding definition in work/k19/common.mk is commented. | Resolve the actual providing module and installed script in A03. No inferred execution of these two input files. |
| Common system_prop.mk | debug.enable.sglscale=1, debug.mdpcomp.idletime=600, persist.hwc.mdpcomp.enable=true and persist.hwc.ptor.enable=true survive the switch. | Check inherited and persisted values. libscale contains the sglscale key and fb0/mdp/caps. A property alone does not load a library. The similarly named libqcompostprocbundle is packaged with audio. |

**Access controls.** Four common ueventd KGSL entries grant mode 0666.
The common rules also name /dev/ion and /dev/msm_rotator. Four
untrusted_app_29 rules reference sysfs_kgsl. The common policy labels
fb0/idle_time and allows init sysfs_graphics writes. These permissions alone
cannot establish an open. TARGET_USES_ION remains true. A DMA-BUF system heap
alone cannot satisfy /dev/ion clients.

work/a06/ueventd.rc has a generic 0666 /dev/dri/* rule. The
[Android 11 parser inputs](../manifests/BOOT-SOURCES.tsv) in work/k19
include ueventd.cpp:291 and devices.cpp:234. The system rules precede
vendor, ODM and hardware rules. Device permission lookup searches in
reverse order. In the reviewed subset the vendor card0 rule wins with
0660 system graphics, renderD128 uses 0666 root graphics. Later overrides
and SELinux still require verification. The experimental file_contexts
and hal_graphics_composer_default.te assign a separate KMS device type,
leaving the render node as gpu_device. Avoid granting application access
to KMS or extending KGSL permissions to make a test pass.

## A07 · memtrack and vendor binaries

The common Make file still selects memtrack.msm8916 and the 1.0 HIDL
implementation and service. IMemtrack/default is declared. The supplied
display/libmemtrack/Android.mk builds memtrack_msm.c and kgsl.c. GL and
GRAPHICS query /d/kgsl/proc/PID/mem. The host test intercepts fopen,
checks the requested path and gives the parser two in-memory rows.
Both size queries reported two records. Both data calls returned -ENOENT
with a missing file. The controls returned GL 4096 accounted and 4096
unaccounted bytes, GRAPHICS 8192 unaccounted bytes.

[Memtrack.cpp](https://github.com/Loggus66/android_hardware_interfaces/blob/73214dc09c9c011054c85a87c7b4338f933b5535/memtrack/1.0/default/Memtrack.cpp)
reports SUCCESS with an empty vector on the observed backend error path.
A module lookup failure instead returns nullptr. Compare real accounting
during a controlled workload. A successful binder call is insufficient.
The supplied display parent Android.mk does not visibly select msm8909
for msm8916. Verify the actual module provider and aliases in the full
checkout before attributing this tested code to an installed product.

**Static ELF results.** Each row refers to both ABIs unless specified.
Exact paths, SHA-256 and source revisions are in the two manifests above.
An ELF dependency requires a loader resolution. An embedded string alone
cannot prove an executed call or a process start.

| Consumer | Evidence | Integration risk |
|---|---|---|
| libC2D2, libCB, libadreno_utils, libc2d30-a4xx, libllvm-glnext, librs_adreno, libsc-a3xx | Each directly needs libgsl.so. ARM32 libOpenCL adds an eighth consumer. | Retention does not make the proprietary stack DRM compatible. |
| libRSDriver_adreno | Needs librs_adreno.so and framework EGL. | Check RenderScript dispatch separately. |
| lib64/libOpenCL.so | No libgsl DT_NEEDED entry. Two dlopen call sites load libgsl.so and libCB.so. | Dependency scans limited to DT_NEEDED miss this path. |
| libgsl and libCB | KGSL node strings in both ABIs. The AArch64 GSL driver entry passes /dev/kgsl-3d0 to open. CB contains the KGSL gpuclk path. | No KGSL service is provided by the MSM DRM driver. |
| work/a06/arm-libmmcamera2_c2d_module.so | Contains /dev/ion and libC2D2.so. The latter is absent from DT_NEEDED. | Trace camera loading and buffers before changing C2D. |
| work/a06/mm-pp-daemon | Needs libdisp-aba, libmm-qdcm-diag, libmm-dspp-utils and libtinyxml. Contains /dev/graphics/fb, fb0/dyn_pu and histogram paths. Its SHA-1 matches the extraction list. | Check the disabled service and its clients without starting it on 6.1. |
| libmm-qdcm-diag and libmm-dspp-utils (64-bit), libmm-qdcm and libmm-abl | Need libqservice.so. libmm-qdcm also needs libqdutils.so. libmm-disp-apis needs libmm-abl. | These copies survive even though the old HWC dependency chain is absent. Check installed libraries and linker namespaces. No conclusion that they are missing from the final image. |

AArch64 sites checked by objdump against the supplied files under
inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/ follow.

- libgsl.so, SHA-256 `e5ca190e6c002d8e34e74e25fb0f4ee4fe26b58b3b8626f8e2a8a7960fc00cc8`.
  At 0x7fc5c–0x7fc8c x22 resolves to 0x104380 and is passed as x0 to
  open. The first LOAD maps file offset zero to virtual address zero.
- libOpenCL.so, SHA-256 `375377ed47ff1144e70286a2a037d69fd7eaa8b183013d151b2ddcf7a790e3c5`.
  The first LOAD has a 0x1000 bias. Addresses 0x12a10 and 0x12a60
  correspond to file offsets 0x11a10 and 0x11a60. Calls at 0xe02c and
  0xe0f0 pass these names to dlopen. No claim about runtime reachability.
- The separate work/a06/mm-pp-daemon has SHA-256
  `2f9e1c1ecc5163077869091a9a8e1e6e09510b565b812e457898c301e2db0f3c`.

## A08 · Composer fallback and minigbm repair

The supplied hardware/interfaces/graphics/composer/2.1/default/service.cpp
calls HwcLoader::load. The 2.1 passthrough HwcLoader.h retries gralloc
when hwcomposer module lookup fails. A failed open of an already found HWC
returns an error. On the gralloc route, hardware/libhardware/include/hardware/fb.h
passes fb0 to the module. R46 minigbm only implements gpu0.

Before 42c387f a cached allocator bypassed name validation and was returned
as a framebuffer object. Mapper registration could also initialize only
the driver. The patched gralloc0 validates the name first and serializes
driver setup and lazy allocator creation. This code is shared by minigbm
gralloc0 builds. Qualcomm gralloc on 3.10 is separate. The host regression
uses the real entry points and synthetic initialization states, trapping
unexpected device opens. It covers neither real allocation nor target ABI.

The normal path needs hwcomposer.ido, /dev/dri/card0, gralloc.ido and an
MSM render node. A missing composer must fail visibly. The old framebuffer
adapter is not a way to provide DRM scanout. Check [device gates](DEVICE-TEST-PLAN.md).
