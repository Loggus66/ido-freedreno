# Build record

Host Ubuntu 26.04, GCC 15.2, glibc 2.43, Meson 1.10.1, Ninja 1.13.2.
Bootstrap 5a895c802a80e565743ffa560c1c91724dce6141. Input verification passed.
Fetched Linux 6.1 (archive SHA-256 2ca1f17051a430f6fed1196e4952717507171acfd97d96577212502703b25deb),
minigbm aa65a6a67cd41390d4e8a0f87e20d3191db2994d and drm_hwcomposer
e6aedbde1d66fb03c078726fcb8eda55983bdb75 via scripts/fetch-sources.sh.

## A11 · db66db4

[Memory accounting](MEMTRACK.md). Reuse work/linux and out/kernel
from 7bf8e27 plus the A06 and A09 caches. Add --fetch once to the
new command for missing sources. It checks all three manifests.
The [new pins](../manifests/MEMTRACK-SOURCES.tsv) total 21,595 bytes
decoded. A clean fetch reproduced all nine files and a deliberately
altered libmemtrack.cpp in a temporary cache failed hash verification.

Repeat the A10 and K21 command block below, then run

```bash
python3 scripts/test-ido-memtrack.py
```

All ten checks passed at db66db4, including clean patch application and
both CAF and msm8909 fixtures. The new check reproduced false success
on ENOENT and EACCES, early exit on an injected unsupported type and
two different ownership cases with identical visible fields. Verified
all six pinned kernel sources against the 6.1 tarball and all three
fdinfo symbols in vmlinux. No change to production code or kernel build.
No device, full Android build, live procfs sample or VTS run.

## A10 and K21 · 42259dd and cea6802

[Scope, paths and PWM results](BACKLIGHT.md). Repeat with the kernel
tree and DTBs used by K19, the prior Android caches and the new
[17 references](../manifests/LIGHT-SOURCES.tsv) totaling 337,106 bytes.
For an empty work/a10 cache add --fetch to test-ido-light.py once.
Use the [single-patch integration sequence](DEVICE-TEST-PLAN.md) on a
clean snapshot, including the updated common rootdir/Android.mk.

```bash
set -eo pipefail
source work/local-env
export PYTHONPATH=$PWD/.tools/dt-schema PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
./scripts/check-inputs.sh
IDO_FREEDRENO=true python3 scripts/test-ido-integration.py
python3 scripts/check-ido-legacy.py
python3 scripts/check-ido-providers.py
python3 scripts/test-ido-light.py
python3 scripts/test-ido-pwm.py
python3 scripts/check-ido-boot.py
python3 scripts/test-ido-fixups.py
python3 scripts/test-ido-kernel.py
```

All passed at cea6802. Verified clean patches, four switch and earlycon
combinations plus two unset controls, seven rejected configurations,
12 negative module path controls, 41 retained vendor copies, 35 legacy,
19 provider and 14 boot references. The light test derived both paths
across six DTBs and checked both vendor rc outputs. With Clang 21 the
backend passed 512 grey values, RGB and alpha cases, disappearance and
reprobe, multiple providers, unexpected ranges, short writes and errors.
The initial rc test mistook a comment for a rule. It now ignores comments.

Also ran separately from the repository root in an environment permitting
LeakSanitizer to inspect the test process.

```bash
ulimit -c 0
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test-ido-light.py --sanitize
```

Passed with GCC ASan, UBSan and leak checking. The initial Clang link
lacked libclang_rt.asan. GCC linked but LeakSanitizer could not inspect
threads inside the sandbox. The unrestricted host run succeeded without
changing system packages. Only the sysfs backend was compiled here.

K21 matched all four SHA-256 pins in test-ido-pwm.py to files in the
verified Linux 6.1 tarball. Host C replay reproduced saturation on five
tables. The alternative calculation produced eleven distinct codes per
table. Kernel, DTBs, original PWM tables and timings remain unchanged.
The handoff checks for light package and rc selection were also exercised
with temporary module-info.json files and synthetic target ZIPs. Both
expected layouts passed. An extra service and incorrect ueventd.rc each
failed on both layouts. No Android, binder, merged SELinux, PMIC or
display acceptance.

## A09–A11 · ceac692 and 155f572

Use the A06 and K19 source caches and work/linux. On an empty provider
cache pass --fetch once to check-ido-providers.py. The 19 pinned sources
total 73,222 bytes. See [the findings](DISPLAY-SPLIT.md) and [patch
order](DEVICE-TEST-PLAN.md). Replace the earlier AOSP patch on a clean
snapshot. Keep the existing Linux and Mesa builds.

```bash
set -eo pipefail
source work/local-env
export PYTHONPATH=$PWD/.tools/dt-schema PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
./scripts/check-inputs.sh
IDO_FREEDRENO=true python3 scripts/test-ido-integration.py
python3 scripts/check-ido-legacy.py
python3 scripts/check-ido-providers.py
python3 scripts/check-ido-boot.py
python3 scripts/test-ido-fixups.py
python3 scripts/test-ido-kernel.py
```

All passed on 155f572. Four explicit Make combinations and two unset
controls, 27 versus 0 EGL entries, 41 retained copies, five negative
configurations, 35 legacy references, two memtrack parsers, 19 provider
references, six negative module path controls, 14 boot references and
six DTBs. Initial CAF test data used literal backslashes in place of
line endings and failed the unaccounted size assertion. Correcting only
the fixture reproduced the expected totals. The binaries are temporary.
No merged Android, actual module paths, boot or hardware test.

## A06–A08 · 42c387f and 91c29a4

[Findings and physical limits](ANDROID-LEGACY.md). Use the same ignored
environment and dt-schema setup as K19 below. The integration test
exports pristine minigbm aa65a6a67cd41390d4e8a0f87e20d3191db2994d and
drm_hwcomposer e6aedbde1d66fb03c078726fcb8eda55983bdb75. Apply the
updated single minigbm patch once to the pristine pin, as in the
[integration commands](DEVICE-TEST-PLAN.md). Do not stack it on the old
version. No kernel changes. For an empty audit cache add --fetch to
check-ido-legacy.py once. Its 35 URL and hash pins total 1,376,638 bytes
in work/a06. This includes vendor ELF files for static inspection only.

```bash
./scripts/check-inputs.sh
python3 scripts/check-ido-legacy.py
python3 scripts/test-ido-integration.py
python3 scripts/check-ido-boot.py
python3 scripts/test-ido-fixups.py
python3 scripts/test-ido-kernel.py
```

All passed at 91c29a4. Tested both products, four stack and earlycon
combinations, the 14 boot references and six DTBs. The audit reports
known dependencies as findings. Eight ARM32 and seven AArch64 retained
libraries directly require libgsl. ARM64 OpenCL uses dlopen. Injecting
a direct ppd start in a temporary rc failed the audit as intended.
Missing and truncated source controls were rejected. The seven LiveDisplay
files were compared byte-for-byte against commit 3e298771b18d6c0e28350f50c7204c3c036662b8.

Before the fix, `bash scripts/test-ido-gralloc.sh` on the earlier
cc429e3 patch returned 3 with `cached fb0 returned 0, allocator alias=1`.
The first host compilation needed nativebase headers, Mesa's android/rect.h,
standard C++ declarations and the other backends referenced from drv.c.
Clang flagged the reversed gralloc field designators. Corrected their
order to match the supplied Android header. The new test builds the
actual gralloc0 entry points using Clang C++14, aborts on device opens
and uses synthetic cache states. It runs inside the clean integration
test. The memtrack C test links the supplied parser with an intercepted
fopen. Neither program emulates a working GPU or executes ARM code.

## K19, K20 and A05 · 7bf8e27, 535510e and 15d821f

[Source review, inferences and remaining gates](EARLY-BOOT.md). Existing
Linux 6.1 tree with patches 0001–0006. Only the defconfig changed in
the kernel sources. Incremental build with the same cross toolchain.
Use the earlier environment setup below. For K12 and K17 use the
[stock](STOCK-BOOT.md) and [lk2nd](RAM-SMP.md) cache instructions.
For the new test add --fetch on the first run to retrieve 14 text files
(482,626 bytes total) under work/k19. Use a host C++17 compiler.

```bash
mkdir -p work/home work/tmp .cache
export HOME="$PWD/work/home" TMPDIR="$PWD/work/tmp" XDG_CACHE_HOME="$PWD/.cache"
export PYTHONDONTWRITEBYTECODE=1 JOBS=4
source scripts/env.sh
export PYTHONPATH="$PWD/.tools/dt-schema"
cp linux-overlay/arch/arm64/configs/ido_freedreno_defconfig work/linux/arch/arm64/configs/
JOBS=4 ./scripts/build-kernel.sh
./scripts/check-inputs.sh
python3 scripts/test-ido-kernel.py
python3 scripts/test-ido-integration.py
python3 scripts/test-ido-bindings.py
python3 scripts/check-ido-stock.py
python3 scripts/check-ido-aboot.py
python3 scripts/test-ido-wrapper.py
python3 scripts/test-ido-fixups.py
python3 scripts/check-ido-lk2nd.py
python3 scripts/test-ido-handoff.py
python3 scripts/check-ido-boot.py
sha256sum out/kernel/arch/arm64/boot/Image{,.gz}
```

All ten scripts and input verification passed. Four known array-bounds
warnings in arch/arm64/kernel/setup.c and net/socket.c. As before,
unrelated old schema warnings, 15 changed binding documents passed,
zero DTB diagnostics. Clean patch tests passed all four combinations
of IDO_FREEDRENO and IDO_EARLYCON, including unchanged recovery fstab
selection and 27 or zero proprietary EGL copies. Missing and corrupted
cache controls failed closed in a temporary directory. No full Android
build or physical test.

| Path under out/kernel/arch/arm64/boot | Bytes | SHA-256 |
|---|---|---|
| Image | 12063232 | `c941c3105ce9ee1c2550969f7c92a779f945547f10f5098643547e82e658acdb` |
| Image.gz | 5030193 | `bf2951128bb41e165e4a3881c456271bd8842ae91d8b9807a15eafcd0152432c` |
| dts/qcom/msm8939-xiaomi-ido-hx8394f-boe-720p.dtb | 43822 | `2a9a002edb59b055a052dfbdeb980f446f5c4021429830606f4be5ab4a8cdee6` |

K14 reproduced the conflict at +0x80000. The larger Image has
text_offset 0, flags 0xa and effective size 0xbf0000. In the two K15
fixtures the wrapped kernel starts at 0x80200000 and ends at 0x80df0000
(exclusive). Reproduced the first synthetic case with
`python3 scripts/pack-ido-aboot.py --ram-base 0x80000000 --panel hx8394f-boe-720p --output "$newtmp/fixture.gz-dtb"`
in a fresh temporary directory. The 5,083,172-byte payload had SHA-256
`c7c99bf9af135f683a468abb3de1f7aa71298b3936596996f96fd0fd1dad227f`.
The example base and panel have no device provenance. Neither is a
default. K16 model growth was 350 bytes or 362 with earlycon. All six
raw trees still lack the seven required secondary CPU slots in the
model. K10 and D01 remain blocked.

## Earlier Linux pass

See [STAGE1](STAGE1.md) for the clean Linux 6.1 run with patches
0001–0006 and the hashes from that run. At b4a1f4a the six DTBs passed full
validation with 15 changed binding documents. At 31a9313 the expanded
handoff tests passed with both clean and incremental Image builds.
The raw DTBs still fail the loader check. The earlier 102 diagnostics
at 3f170d0 and the Linux hashes at 8d4aa87 are historical.

## Stock loader lookup at e0a22f6

[Reproduction and hashes](STOCK-BOOT.md). Retrieved five pinned ranges
with curl. Offline verification and a clean extraction using cached
responses passed. A truncated loader range was rejected. Kernel and
Android sources are unchanged from the preceding pass.

## RAM and CPU source review at 20091b4, 023c038 and 65414a9

[Inputs, hashes and interpretation](RAM-SMP.md). Used the existing Linux
6.1 Image and six compiled trees. No kernel overlay, Android source or
bootloader was changed. The new download was the 5,447,424-byte source
archive for lk2nd 23.1. With empty caches use the two documented fetch
options first. Final repeat at 65414a9 used cached inputs.

```bash
export PYTHONPATH="$PWD/.tools/dt-schema"
./scripts/check-inputs.sh
python3 scripts/check-ido-stock.py
python3 scripts/check-ido-aboot.py
python3 scripts/test-ido-kernel.py
python3 scripts/test-ido-wrapper.py
python3 scripts/test-ido-fixups.py
python3 scripts/check-ido-lk2nd.py
python3 scripts/test-ido-handoff.py
```

All passed on the host. The RAM model used synthetic SMEM entries and
the experimental BoardConfig command line. The stock model reproduced
seven missing release properties per DTB. The lk2nd descriptor and
all CPU references were checked. Missing reservation and fixed RMTFS
conflict were rejected separately. The opt-in dedicated-page model
passed on six temporary FDTs and rejected the negative cases. A new
K15 regression rejects a reservation exactly covering the wrapper.
The earlier raw K14 alignment failure is still expected. No device,
full bootloader build, Android integration or physical SMP test ran.

## Optional stock loader wrapper at 7d6bca2 and 95aa312

[Reproduction, source constraints and hashes](WRAPPER.md). Existing
ido Linux 6.1 build, no kernel, bootloader or Android source changes.
The K11 two-build run at 31a9313 is historical. The extended checker
ran on the current build.

```bash
./scripts/check-inputs.sh
python3 scripts/check-ido-stock.py
python3 scripts/check-ido-aboot.py
python3 scripts/test-ido-kernel.py
python3 scripts/test-ido-wrapper.py
python3 scripts/test-ido-handoff.py
python3 scripts/test-ido-integration.py
```

All passed. K14 still reproduced the unwrapped conflict. K15 compared
six payloads against the raw Image and their separate DTBs, verified
both A64 branch encodings against GNU as and reproduced the same file
on repeated packing. The v0 and payload tests rejected a wrong panel,
wrong base residue, extra or truncated DTB, damaged gzip, invalid
layout and oversized ramdisk. The handoff suite rejected a reservation
inside the prefix and all six unmodified DTBs without fixups. Both
prebuilt paths from DEVICE-TEST-PLAN.md reproduced the expected bytes
in temporary directories with the BOE fixture. The clean Android patch
and package selection tests passed in both modes. No real Android v0
target image, signed image or phone was tested.

## A32 review and placement regression at 00bde26

[Commands, offsets and hashes](ABOOT.md). Ran the following on the
existing Linux 6.1 build. No kernel or Android source changed.

```bash
./scripts/check-inputs.sh
python3 scripts/check-ido-stock.py
python3 scripts/check-ido-aboot.py
python3 scripts/test-ido-handoff.py
```

All passed offline. The new check succeeds when it reproduces the
placement conflict. Capstone 5.0.7 decoded six handlers and descriptors.
LLVM confirmed the three indexed jumps and the address and DT branches.
Six individual gzip boundaries passed. The handoff suite rejected all
six raw DTBs and the synthetic misaligned Image case as expected.
Spot checks rejected a truncated loader and indices −1 and 6.
`rea doctor --provider ghidra --json` reported missing_analysis_engine.
No Ghidra installation or target execution was needed.

## Unmodified baselines

- DEFCONFIG=defconfig JOBS=4 ./scripts/build-kernel.sh passed for Image.gz and the baseline DTBs before applying changes.
- JOBS=4 ./scripts/build-mesa-host.sh on 4bc5ec21cffcb1686f1414950df63a087edff36d failed
  in u_format_table.c and u_format_bptc.c. The host stdlib.h with _GNU_SOURCE
  declares once_flag and call_once before include/c11/threads_posix.h defines
  its conflicting pthread wrappers. JOBS=4 ./scripts/test-mesa-host.sh could
  not start (missing xmlconfig_test).

## Reproduction on a fresh checkout

Run from the package root in Bash. Existing work trees may already have the
patches. Do not reapply them. The initial defconfig and Mesa observations
above used the original bootstrap. Fetch on this branch copies new Linux
overlay files automatically. It does not patch existing files.

```bash
set -euo pipefail
./scripts/check-inputs.sh
./scripts/fetch-sources.sh
source scripts/env.sh
mkdir -p work/home work/tmp .cache
export HOME="$PWD/work/home" TMPDIR="$PWD/work/tmp" XDG_CACHE_HOME="$PWD/.cache"
export PYTHONDONTWRITEBYTECODE=1 JOBS=4
for f in patches/linux/*.patch; do patch --batch --fuzz=0 -p1 -d work/linux <"$f"; done
patch --batch --fuzz=0 -p1 -d work/mesa3d <patches/mesa/0001-modern-host.patch
python3 scripts/ido-panels.py --check
./scripts/build-kernel.sh
python3 scripts/test-ido-kernel.py
python3 scripts/test-ido-handoff.py
# With dtschema 2026.12 available in .tools/dt-schema
PYTHONPATH="$PWD/.tools/dt-schema" python3 scripts/test-ido-bindings.py
make -C work/linux O="$PWD/out/kernel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
    -j4 W=1 drivers/gpu/drm/panel/panel-xiaomi-ido.o
./scripts/build-mesa-host.sh
./scripts/test-mesa-host.sh
python3 scripts/check-graphics-elf.py
python3 scripts/test-ido-integration.py
./scripts/check-inputs.sh
```

## Historical results at 8d4aa87

- Linux patches 0001 (Kconfig, Makefiles) and 0002 (board binding)
  applied with zero fuzz. Repeated from a fresh extraction using
  `tar -xJf .cache/downloads/linux-6.1.tar.xz -C work/verify/work/linux --strip-components=1`,
  `cp -a linux-overlay/{Documentation,arch,drivers} work/verify/work/linux/`
  and the same patch loop targeting that directory. Copied build-kernel.sh
  into work/verify/scripts and ran it from work/verify. The canonical
  outputs are under out/kernel/arch/arm64/boot. The six DTBs are under
  dts/qcom/msm8939-xiaomi-ido-*.dtb. No concatenation or implicit SKU.
  DTC produced no ido diagnostics. GCC 15 array-bounds warnings in
  arch/arm64/kernel/setup.c and net/socket.c are in unmodified code.
  W=1 panel object passed. The Python check uses gzip, nm, .config
  and fdtget for symbols, active nodes, supplies, lane counts, graph,
  IOMMU IDs, TSENS cell, reset and backlight. It passed for all six.
- Mesa 0001 against 4bc5ec21cffcb1686f1414950df63a087edff36d
  guards the pthread shim, fixes missing integer/legacy stat declarations
  and C++ control flow in the bundled DRM header. After compilation,
  76/86 initially passed. Three symbol checks lacked python, six compiler
  tests lacked glcpp/GLSL helpers and st_renumerate_test aborted on
  empty vector indexing. Python 3, building helpers with tests and data()
  resolved them. Repeated using a fresh copy of inputs/lineageos/external/mesa3d
  under work/repro/work/mesa3d, zero-fuzz patch and the same two scripts
  under work/repro/scripts. All 1891 Ninja steps finished and **86/86**
  Meson tests passed. This is native x86_64 coverage only.
- R46 minigbm and drm_hwcomposer pins above were exported with git archive
  to temporary directories under work. The test applies each 0001, runs
  scripts/test-ido-buffers.sh on actual minigbm layout and shared handle
  helpers, then applies the AOSP patch to the device/common/vendor snapshot
  and copies android-overlay/device. See [exact target commands](DEVICE-TEST-PLAN.md).
  Positive and negative layout/handle checks passed. The GNU Make test
  evaluates the supplied fragments explicitly, skips missing camera,
  external policy and vendor includes, and checks the common manifest XML.
  Both product selections passed with 27 and 0 proprietary EGL copies
  respectively. No Soong, Kati, target C++ compilation, SELinux policy
  compilation, VINTF merge, image build or device test was possible.
- scripts/check-inputs.sh passed on 11,803 entries. The ELF checker
  verified 55 hashes and 53 DT_NEEDED lists. No ARM binaries executed.

## Kernel diagnostics at 8d4aa87

Run `work/linux/scripts/checkpatch.pl --root work/linux --no-tree --no-signoff`
on each patch, adding `-f` for each kernel overlay file. Both patches,
panel C/header, schema, board DTSI, six DTS files and defconfig passed.
The imported SoC DTSI had zero errors and nine undocumented-compatible
warnings (one Adreno 405 and eight MSM8939 SAW nodes).

Optional dt-schema check used local dtschema 2026.12, pylibfdt 1.7.2.post2
and SWIG in .tools/dt-schema. Equivalent commands with that directory set up:

```bash
export PYTHONPATH="$PWD/.tools/dt-schema"
b=work/linux/Documentation/devicetree/bindings
python3 -c 'from dtschema.doc_validate import main; main()' \
    "$b/display/panel/xiaomi,ido.yaml" "$b/arm/qcom.yaml"
python3 -c 'from dtschema.dtb_validate import main; main()' -s "$b" \
    out/kernel/arch/arm64/boot/dts/qcom/msm8939-xiaomi-ido-*.dtb
```

Both schema documents passed. Limiting validation to the panel and arm/qcom
schemas produced no DTB diagnostics. **Full schema validation remains
partial**. Counted 307 lines containing `.dtb:` across the six final files,
including repeated messages. Inspect stderr even with exit code zero.
TSENS, polling and SMSM findings were fixed. Remaining groups include
CPU power domains, SAW, legacy board IDs, IOMMU secure IDs, SNOC child,
SMD regulators, PM8916, USB and the DSI controller. The validator also
warned about unrelated old and duplicate schemas. See the adaptation
record for why modern DSI properties cannot simply be substituted.

## Local build identifiers at 8d4aa87

SHA-256 of the canonical out/kernel/arch/arm64/boot artifacts from this
run. Kernel timestamps, build path and build counters can change Image.gz
on rebuild. Recompute the hashes for the actual integration tree.

```text
af863d7f5f7f5ae6879ec358e2c4948ddd926b59081afcbdf89014c8ca20c3c2  Image.gz
0fefa0a78dd3166da39f4d5160966f2335ff0356d5bc5cec905c10dd2fb5a835  dts/qcom/msm8939-xiaomi-ido-hx8394f-boe-720p.dtb
bfa0931fe4503f0e73c79e8e0bf7b7c1a490cfbc15ad98035210793d1718b773  dts/qcom/msm8939-xiaomi-ido-ili9881c-tianma-720p.dtb
56ea8f5c2f7c6bb44368e83c997e7d442930e1cb07ccd39b9e89f107407e31b7  dts/qcom/msm8939-xiaomi-ido-nt35521s-ebbg-720p.dtb
263949316309ed01fd3862a99c8d042ef8268fe9d04530dea8dc80a65ee225ef  dts/qcom/msm8939-xiaomi-ido-nt35596-1080p-skuk.dtb
f9ab81c10f5be9130cc4028ba07afba6defe5bcf6f339af55a1bba90c3bc0447  dts/qcom/msm8939-xiaomi-ido-nt35596-1080p.dtb
90d65f9f44bce1b05e09578f6a14740918ddebca5597b5d34cc82e8dad000e39  dts/qcom/msm8939-xiaomi-ido-r63350-1080p.dtb
```
