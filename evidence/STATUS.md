# ido reference port status

Branch `freedreno-6.1` starts at `5a895c802a80e565743ffa560c1c91724dce6141`.
The deliverable is an offline reference for integration. There is no
flashable image or evidence of phone operation. Preserve the downstream
3.10 production stack and proceed through separately reviewed 5.4+ stages.

See [the task register](CHECKLIST.md) for individual checks. The current
[Linux pass](STAGE1.md) produced zero DTB diagnostics across six variants.
Schema compilation still reports unrelated Linux 6.1 warnings. Raw DTBs
need RAM and spin-table fixups. Confirm final Image, FDT and initrd
placement before testing. Physical tests are blocked.

| Area | State | Evidence and remaining gate |
|---|---|---|
| Input and ABI inventory | completed | 11,803 SHA-256 entries, 55 graphics artifacts, ELF and downstream DTB checks. See [inventory](INVENTORY.md). |
| Kernel build | completed | ARM64 Linux 6.1 Image.gz, all six explicit ido DTBs, panel source and linked symbols checked. See [build record](BUILD-RESULTS.md). |
| SoC and display | partial | MDP5, DSI0, PHY, panel, A405, RPM, interconnects, IOMMUs, TSENS, UART and eMMC described. Bootloader, CPU voltage policy and physical power sequencing remain open. |
| UART and eMMC | partial | [K19–K20 and A05](EARLY-BOOT.md) cover six DTBs, kernel configuration, first-stage fstab and a host replay of Android block links. Confirm final ramdisk, console, GPT, mounts and encryption on target. |
| Mesa host | completed | Baseline failure reproduced. Patched native build with Freedreno enabled and 86/86 host tests passed. |
| Android graphics | partial | Opt-in packages, linear gralloc, composer, init and policy patches. Clean patch tests and host checks passed. Target linkage, HAL ABI and merged policy require full tree. |
| Android legacy dependencies | partial | [A06–A09](ANDROID-LEGACY.md) reproduce surviving KGSL, framebuffer and postprocessing references. Fixed minigbm cached fb0 dispatch. [A09–A11](DISPLAY-SPLIT.md) isolate fb0 actions, ppd, LiveDisplay and legacy defaults. [A11](MEMTRACK.md) reproduces false success on missing KGSL. The 6.1 fdinfo fields cannot attribute shared memory. Provider confirmation and a replacement remain open. |
| Android light | partial | [A10 and K21](BACKLIGHT.md) cover the opt-in backlight HAL, both ueventd selections and 512 input cases. The experiment omits button and RGB support. PWM upper codes saturate in the host model. Check merged policy, HAL build, minimum pulse and actual panel response. |
| Signed image | blocked | Missing full checkout, target boot chain and other board ports. See [integration plan](DEVICE-TEST-PLAN.md). |
| Hardware | untested | No phone. No boot, DRM probe, display, firmware execution, rendering, brightness, suspend, camera, codec or rollback claims. |
| 5.4+ | partial | [Reviewed adaptation map](KERNEL-ADAPTATION.md) only. No other version built. |
| Blob deletion | blocked | Runtime acceptance and separate dependent-component audit required. No inputs removed. |

[K12](STOCK-BOOT.md) identified a stock ido aboot and matching boot.img
for one MIUI release. [K13 and K14](ABOOT.md) trace its conditional
panel list, QCDT and appended paths. The reviewed ARM64 offset violates
the current Image alignment requirement. Stop before direct boot.
[K15](WRAPPER.md) provides an optional branch to an aligned, unchanged
Image. Offline packaging, synthetic Android v0 and memory coverage checks
passed. The device panel, installed firmware and final addresses remain unknown.

[K16–K18](RAM-SMP.md) modeled the stock SMEM v1 memory updates on all
six trees. Seven secondary release addresses were still missing per tree.
The lk2nd 23.1 fallback would use modem memory. A dedicated-page check
passed on synthetic trees only. No physical reservation was added.

## File policy

Only the experimental product excludes the two vendor EGL directories.
The exact future removal candidates are the 27 rows selected by
`awk -F '\t' '$1 ~ /^vendor\/lib(64)?\/egl\// {print $1}' manifests/GRAPHICS-BLOBS.tsv`.
Both ABIs contain eglSubDriverAndroid, eglsubAndroid, libEGL_adreno,
libESXEGL_adreno, libESXGLESv1_CM_adreno, libESXGLESv2_adreno,
libGLESv1_CM_adreno, libGLESv2_adreno, libQTapGLES, libRBEGL_adreno,
libRBGLESv1_CM_adreno, libRBGLESv2_adreno and libq3dtools_adreno
(all .so). lib64 also has libq3dtools_esx.so. Resolve the 25 SHA-1
mismatches and single unpinned extraction entry before regenerating
vendor makefiles. Use the actual snapshot hashes for this work.

Keep both A420 firmware files and **all** non-EGL rows including GSL,
C2D, OpenCL, RenderScript, LLVM, adreno_utils, CB and scaler components.
Preserving a library cannot guarantee its KGSL or ION dependencies work.
After acceptance, update extraction lists, vendor packaging and package
selection together. Retire gralloc0 perform op 4 only when all consumers
use a shared replacement metadata API. Remove the fence wait fallback
only after proving explicit synchronization on every active plane.
