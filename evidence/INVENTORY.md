# ido hardware and ABI evidence

Observed in inputs/images/ido-Image.gz-dtb (SHA-256
dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893).
The FDT at byte 7688235 spans 218374 bytes to EOF. Run
`python3 scripts/ido-panels.py` for reset level/duration pairs, PHY bytes,
traffic mode, porches and decoded command counts. All six profiles are RGB888
video at 60 Hz. Estimated lane rates below use total pixels × refresh × 24 /
lanes, before link rounding. H/V order is active, front, pulse, back.

|Variant|H|V|Lanes|Mbit/s per lane|Reset high/low alternating ms|Backlight|On/off packets|
|---|---|---|---:|---:|---|---|---|
|NT35596 SKUK|1080/100/8/82|1920/3/2/7|4|883|20/20/20|DCS|480/2|
|R63350 Tianma|1080/92/12/50|1920/4/2/4|4|857|10/10/20|PWM 40 µs|5/3|
|NT35596 EBBG|1080/124/4/120|1920/8/5/15|4|931|20/10/20/10/20|PWM 40 µs|9/2|
|HX8394F BOE|720/160/24/160|1280/15/4/12|4|502|50/20/5|PWM 100 µs|3/2|
|NT35521S EBBG|720/240/20/241|1280/35/2/28|3|788|5/10/30|PWM 100 µs|17/2|
|ILI9881C Tianma|720/86/8/180|1280/40/4/18|4|480|5/10/80|PWM 100 µs|25/2|

Under inputs/lineageos/kernel/xiaomi/msm8916/arch/arm/boot/dts/qcom,
msm8939-qrd-ido.dts includes six dsi-panel-*.dtsi files and msm8939-v3.0.dtsi.
The DTB confirms MSM IDs 239/241/263, revision 0x30000 and board
pairs (0x1000b,11) and (0x2000b,11). The Android platform name msm8916
does not identify the CPU. msm8939-v3.0-gpu.dtsi gives chip ID 0x04000500.
Linux v6.12 msm8939.dtsi provides two A53 clusters, separate APCS/PLLs,
MSM8939 GCC/RPM domains, two MDP memory paths, apps IOMMU context 4 and
GPU contexts 1/2. It explicitly reuses qcom,msm8916-pinctrl. Linux 6.1
already has that driver. Its msm8916.dtsi instead has four CPUs and A306.

For the Linux 6.1 electrical assumptions, ideal PLL rates, protections
and remaining measurements see [the kernel review](STAGE1.md).

## Selection and sequencing

Downstream drivers/video/msm/mdss/mdss_mdp.c parses mdss_mdp.panel.
mdss_dsi.c looks up the named controller panel under MDP. Its fallback
reads qcom,dsi-pref-prim-pan (R63350). The four sub references name EBBG
NT35596, BOE, EBBG NT35521S and Tianma ILI9881C. SKUK is also present.
No matching sub-property reader was found in the supplied drivers.
[Stock aboot](STOCK-BOOT.md) is available separately for one MIUI build.
The [conditional auto list](ABOOT.md) for type/subtype 11/11 contains
OTM1285A Tianma and omits NT35596 SKUK. Its stock tree contains both.
The six profiles above come from the supplied image. No OTM profile
has been ported. Capture /proc/cmdline and live DT on
the known-good system before choosing a variant. Never concatenate six DTBs
with identical board IDs and rely on ordering. No automatic fallback on 6.1.

DSI0 uses L2 at 1.2 V and L6 at 1.8 V. Panel supply order is PM8916 L17
2.85 V (shared, always on), L6 1.8 V, TPS65132 positive then negative 5 V
magnitude on BLSP I2C2 at 0x3e, GPIO97/98, 800 µs per rail, discharge
enabled. Negative off precedes positive off by 3 ms. Reset uses TLMM25.
Five PWM variants request LP11 and 50 ms initial delay. All on packets are
LP, off packets HS except ILI9881C LP. NT35521S uses sync event, all others
burst. mdss_dsi_panel.c converts PWM periods to ns. PM8916 bank 0 maps
to 0xbc00. [K21](BACKLIGHT.md) reproduces shorter PWM periods and
upper code saturation in 6.1. Verify output pad routing and actual
waveform on hardware.
Full reset is the reference path. Splash address/ownership, active panel,
firmware carveouts at boot and secondary CPU release mechanism need device
confirmation. Check bootloader RAM fixups, spin table and UART before boot.

## CPU voltage and boot placement

The appended DTB above has qcom,cpr-regulator at 0xb018000, with
qcom,cpr-enable, three fuse corners and an APC step of 12500 µV.
This is evidence of downstream configuration. It does not show a live
voltage or support for the QCS404 CPU power-domain API. See
[the Linux pass](STAGE1.md) for the loader address hypotheses from
BoardConfigCommon.mk and the ido BoardConfig.mk override.

## Android

Under inputs/lineageos, device/cyanogen/msm8916-common/msm8916.mk
selects allocator/mapper 2.0 and composer 2.1. BoardConfigCommon.mk
permits 0x02000000. frameworks/native/libs/ui/Gralloc2.cpp extends the
1.0 usage validation mask. Bit 25 also means GPU_CUBE_MAP in graphics
common 1.1. PRIV_FLAGS_TILE_RENDERED is in another field. The original
producer and its intent are unknown. Trace requests at allocation and
import for camera, codec and UI before deciding whether to translate it.
hardware/qcom/display/msm8909/libgralloc/alloc_controller.cpp dynamically
loads libadreno_utils for padding/UBWC. ION private handles cannot be cast
to minigbm handles. Check format, plane fds, strides, offsets and fences
end to end. A linear UI path gives no evidence about proprietary YUV paths.

## Rendering and buffer decisions

- The supplied Mesa tree under `inputs/lineageos/external/mesa3d` lists 405
  in `src/gallium/drivers/freedreno/freedreno_screen.c`. In that directory
  `a4xx/fd4_format.c` maps R8G8B8A8, R8G8B8X8, B8G8R8A8 and B5G6R5 UNORM
  to texture and color formats. `fd4_screen.c` checks supported usages.
  `src/freedreno/Android.drm.mk` uses `Makefile.sources` with msm_device,
  msm_bo, msm_pipe and msm_ringbuffer. `fd_device_new` checks the DRM version.
  No KGSL bridge or software fallback is included in this selection.
- `frameworks/native/opengl/libs/EGL/Loader.cpp` uses ro.hardware.egl to
  find libGLES_mesa.so. Gallium's Android target creates msm_dri.so pointing
  to gallium_dri.so. `src/egl/drivers/dri2/platform_android.c` prefers
  CrOS Gralloc perform operation 4 with createImageFromDmaBufs2, then tries
  its legacy PRIME path. R46 minigbm only implements ops 0 through 3.
  The patch adds op 4 with borrowed plane fds, fourcc, byte offsets,
  byte strides and linear modifier. Width and height still come from
  ANativeWindowBuffer. Set BOARD_USES_DRM_GRALLOC false to use the render
  node path. Exercise both word sizes in the real loader.
- The gralloc0 and HWC2 modules sit behind the existing allocator/mapper
  2.0 and composer 2.1 adapters. Verify gralloc0 passthrough support in
  the actual vendor image. The old minigbm allocation code subtracts fd
  count from a byte count and publishes the result as numInts. This can
  make native_handle_clone copy past the allocation. Correct the units,
  zero storage, release partial exports and validate header/plane bounds
  before reading private metadata. This is a structural check. GEM import,
  the actual dma-buf length, cache maintenance and process fd ownership
  still need platform tests.
- Minigbm accepts only the msm render driver in this build. The initial
  scanout set is linear, one plane, zero offset, valid RGB stride and
  size. RGBA/RGBX map to ABGR/XBGR8888, BGRA to ARGB8888 and RGB565 to
  RGB565. The HWC importer also handles XRGB8888. BO_USE_SCANOUT requests
  come from HW_FB or HW_COMPOSER. Force Mesa client composition for
  ordinary non-HW_FB layers via CanImportBuffer. Check client target
  import separately. No app overlays or YUV scanout are assumed.
- Camera/codec implementation-defined buffers resolve to NV12, others to
  XBGR8888. Flexible 420 resolves to NV12. The R46 layout uses a 128-byte
  aligned pitch, 32-line aligned luma, 16-line aligned chroma and 12 KiB
  padding. This Venus convention and YV12 planarity require producer
  confirmation. JPEG BLOB is R8 with height one and a provisional 64 MiB
  limit. Unsupported formats, protected buffers and unknown bit 25 fail
  closed. No translation of vendor tiled layouts, private ION metadata
  or secure playback is provided. Reject compressed-only modifier lists.
  Linear sharing may increase bandwidth and composition cost.
- The composer keeps the R46 atomic planner, test commits, blocking
  modesets and VSync worker. Import PRIME, reference GEM through the FB
  lifetime and release on AddFB failure. Pass acquire fences to IN_FENCE_FD
  where present, otherwise wait up to 3000 ms before real commits. Use
  signed 32-bit OUT_FENCE_PTR storage initialized to -1. Check release
  timelines, page flips, property availability, error cleanup, CPU
  lock/unlock and the gralloc sync_wait path with actual producers.
- R46 source cross-checks used individual files from android.googlesource.com
  at tag android-11.0.0_r46 in platform/hardware/libhardware (hardware.c),
  platform/system/core (rootdir/ueventd.rc) and platform/system/sepolicy
  (private/file_contexts, public/hal_graphics_allocator.te and
  public/hal_graphics_composer.te). libhardware checks ro.hardware.<module>.
  A generic /dev/dri/* rule can affect node mode. Inspect the final merged
  ueventd rules and file labels. KMS is assigned to the composer domain,
  renderD128 uses gpu_device for EGL and allocation. Verify exact ioctl
  policy, neverallows, init restorecon and DRM master ownership in enforcing
  mode. The shared rc files also contain the node rules in rollback mode.
  They have no intended target on the stock KGSL kernel. The init action
  itself requires ro.hardware.egl=mesa and is now installed only in the
  experiment. See [A09–A11](DISPLAY-SPLIT.md) for both HAL candidates.

See [A06–A08](ANDROID-LEGACY.md) for the conditional Composer framebuffer
adapter, the gralloc0 open fix, memtrack parser and surviving display
services. The Linux 6.1 reference enables DRM fbdev emulation. Verify
the interface behind any fb0 node before inferring MDSS compatibility.

## Retained dependency boundary

`python3 scripts/check-graphics-elf.py` compares the actual bytes and ELF
headers/DT_NEEDED with each row of `manifests/GRAPHICS-BLOBS.tsv`.
Within these 53 libraries no retained non-EGL object directly names
one of the 27 proprietary EGL basenames in DT_NEEDED. This check cannot
cover dlopen, SONAME aliases, framework dispatch or external consumers.
For example, under `inputs/vendor/xiaomi/ido/proprietary/vendor/lib64/`,
`libC2D2.so` (SHA-256 25497e8200673c579b9a314fa89e6c04bbb2aad26df74a23c181182a7723e260)
needs libgsl.so. `libRSDriver_adreno.so` (SHA-256
638d8806a16131ee48cb432b2bf0f091f81ea3324486b11f2e6f45f0cf61fe51)
needs framework EGL/GLES libraries and librs_adreno.so. Keep them.
