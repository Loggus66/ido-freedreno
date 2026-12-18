# Linux 6.1 engineering checkpoint

Kernel changes `f55d111`, tests `3f170d0`. The current checklist uses
K01–K10 for this pass. The source of hardware observations is
`inputs/images/ido-Image.gz-dtb`, SHA-256
`dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893`.
See [board inventory](INVENTORY.md) for panel identities. Below, downstream
means `inputs/lineageos/kernel/xiaomi/msm8916`, DTS files under
`arch/arm/boot/dts/qcom`. Kernel paths refer to the patched 6.1.0 tree.

## Reproduce the checks

Use the [fresh checkout recipe](BUILD-RESULTS.md) through the kernel test.
The Linux archive SHA-256 is
`2ca1f17051a430f6fed1196e4952717507171acfd97d96577212502703b25deb`.
Apply the overlay first, then 0001 build, 0002 compatible, 0003 TPS65132,
0004 DSI and 0005 providers in lexical order. The clean repeat used a
fresh directory under work, an independent extraction of the archive
and a reflink-capable copy of that pristine tree. Equivalent commands
after preparing the local tool environment and cache are below.

```bash
set -euo pipefail
c=$(mktemp -d "$PWD/work/ido-check.XXXXXX")
mkdir -p "$c"/{scripts,work/linux}
cp scripts/build-kernel.sh "$c/scripts/"
tar -xJf .cache/downloads/linux-6.1.tar.xz --strip-components=1 -C "$c/work/linux"
cp -a linux-overlay/{Documentation,arch,drivers} "$c/work/linux/"
for f in patches/linux/*.patch; do
    patch --batch --fuzz=0 -p1 -d "$c/work/linux" <"$f"
done
(cd "$c" && JOBS=4 ./scripts/build-kernel.sh)
python3 scripts/ido-panels.py --check
python3 scripts/test-ido-kernel.py "$c/out/kernel"
python3 scripts/test-ido-handoff.py "$c/out/kernel"
for f in patches/linux/*.patch; do
    work/linux/scripts/checkpatch.pl --root work/linux --no-tree --no-signoff - <"$f"
done
make -C work/linux O="$PWD/out/kernel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
    -j4 W=1 drivers/regulator/tps65132-regulator.o drivers/gpu/drm/panel/panel-xiaomi-ido.o
# This last check currently returns 1. Keep the diagnostics.
PYTHONPATH="$PWD/.tools/dt-schema" python3 scripts/test-ido-bindings.py
```

All five patches applied with zero fuzz. Image.gz and six DTBs built.
The six DTBs matched the incremental build byte for byte. GCC 15 emitted
four array-bounds warnings in unchanged arm64/kernel/setup.c and
net/socket.c. No ido DTC warnings. The two W=1 objects passed.
All five patches passed checkpatch via stdin. Passing committed patch
paths directly triggered file mode and flagged required diff context spaces.
With -f on the changed overlay files the only warning was the literal
qcom,adreno-405.0. The regular expression in display/msm/gpu.yaml covers it.

SHA-256 for the clean build only. Kernel build metadata can change Image.gz.

```text
fcb96cb711f0cc1aa532eeae1bb9b53c923a1866a853e6885566daf5f7bbf732  Image.gz
2a9a002edb59b055a052dfbdeb980f446f5c4021429830606f4be5ab4a8cdee6  dts/qcom/msm8939-xiaomi-ido-hx8394f-boe-720p.dtb
feb0cf740e09c9c105fa7bf3e630cf60f6d0dd013adda737b8a84445ef69e05a  dts/qcom/msm8939-xiaomi-ido-ili9881c-tianma-720p.dtb
7172fb43ef138ade9ee0cfddcc7f7b9316e78c52985d399dc66c885e868e43aa  dts/qcom/msm8939-xiaomi-ido-nt35521s-ebbg-720p.dtb
c3b59265526af34029fe1ce2dc326fdc5ed79f04330f8a93824e496e4b910dc2  dts/qcom/msm8939-xiaomi-ido-nt35596-1080p-skuk.dtb
ce9f1f6377bc161c4572c03636bdc62d384057028e68ccc22c5e24ee6db952e6  dts/qcom/msm8939-xiaomi-ido-nt35596-1080p.dtb
2c448790812596e73280ea77fd6b3728a14c811cbee7041fc73a000d55ca740b  dts/qcom/msm8939-xiaomi-ido-r63350-1080p.dtb
```

## Probe and rate review

- drivers/base/arch_topology.c looks up cpu-map under cpus. The old
  root-level map compiled but was ignored. The test checks the actual
  eight phandles, cluster 0 MPIDRs 0–3 and cluster 1 MPIDRs 0x100–103.
  UART2 and SDHC1 aliases, L8/L5 supplies, APCS, SMEM, SMD RPM, RPMCC,
  RPMPD, ICC, SCM, QUP, TLMM, display, thermal and regulator probe
  symbols were checked in DTB or vmlinux. A symbol proves linkage only.
  Check probe order, RPM votes, interrupts and deferred devices live.
- The display context uses secure ID 17, bank 4, physical 0x1e24000,
  SPI 58. GPU uses ID 18, banks 1/2, 0x1f09000/0x1f0a000, SPI 241/242.
  The tests translate ranges and check nonsecure contexts against the
  downstream map. Secure ownership, SCM calls, fault delivery and DMA
  mappings remain unknown.
- Under drivers/gpu/drm/msm/dsi, dsi_cfg.c maps the anticipated 6G
  v1.3.1 host to msm8916_dsi_cfg. DSI0 at 0x1a98000 requires mdp_core,
  iface, bus, byte, pixel, core and L2/L6. The MDSS parent owns its
  GDSC. Actual host revision and clock parents require measurement.
  phy/dsi_phy_28nm.c permits 350–750 MHz VCO. With RGB888, byte rate
  equals pixel rate × 3 / lanes. A direct ×4 or indirect ×8 VCO gives
  an integer pixel divider for each profile. Ideal VCO MHz in inventory
  order are 441.654, 428.691, 465.651, 502.164, 394.140 and 480.222.
  Check actual rounding, PLL lock, LP11 before commands, porch flags
  and reset against a trace. The generator verifies lane order, HSE,
  brightness range, bank and LP11 delay as well as payloads.
- Downstream drivers/regulator/tps65132-regulator.c and msm8939-qrd-ido.dts
  motivate the board-specific path. Only xiaomi,ido-tps65132 requests L6
  for I2C and both EN lines before taking over ENN then ENP with a 3 ms
  gap. Fixed rails avoid DAC accesses during disabled voltage queries.
  On enable the driver asserts EN, writes phone mode and both discharge
  bits (0x03 on positive enable), then selector 0x0a per rail. Positive
  output is nominally 200 mA and negative 40 mA. At shutdown the panel
  releases negative before positive. A failed negative DAC write also
  gets the gap before positive rollback. Generic ti,tps65132 keeps its
  existing operations. Confirm actual VIN, pulls, I2C readiness, ±5 V,
  800 µs delays and current limits with instrumentation. An unmodelled
  VIN can result in a dummy regulator. Continuous splash is unsupported.

## Engineering limits

Downstream msm8939-v3.0-gpu.dtsi lists 19.2 MHz idle and 220/400/465/550
MHz. Linux drivers/clk/qcom/gcc-msm8939.c can derive 220 MHz from GPLL3/5.
The A4xx operations in adreno/a4xx_gpu.c lack gpu_busy. Consequently
msm_gpu_devfreq.c returns before registering cooling. adreno/adreno_gpu.c
takes the highest available OPP and msm_gpu.c requests that rate on resume.
The board disables the upper three OPPs. A request can fail. Verify the
measured rate and voltage, OXILI_GDSC, RPM corners and ICC votes before
load. No equivalence to the KGSL bandwidth policy is established.

Downstream msm8939-common.dtsi has 250 ms polling, 60 °C frequency control,
80 °C core control and 115 °C reset. The engineering board instead sets a
provisional **critical shutdown at 80 °C** on CPU sensors 5–9 and GPU 3.
TSENS calibration and sensor mapping still need independent validation.
Sensor 10 lacks a confirmed role. CPU frequency scaling is off. Neither
passive trips nor the devfreq thermal option establish active throttling.
The 5 s emergency poweroff fallback risks data loss. Use expendable test
storage, independent temperature monitoring and power cutoff. Do not rely
on these settings for protection or raise the caps without measurements.

## RAM and loader

The appended DTB memory reservations motivate exclusive ranges
[0x83000000, 0x85000000), [0x86000000, 0x8dd00000) and
[0xdfe00000, 0xe0000000). The middle span covers the 8 MiB external
region, modem, peripheral and TZ apps. The internal partitioning is a
mainline assumption. Dynamic reservations and splash remain unknown.
All six maps passed the coverage and overlap check. All six **raw** trees
failed the real handoff check as expected. RAM size is zero and seven
secondary addresses are absent. The positive test only exercised the
parser on a disposable synthetic copy. Invalid alignment, missing
addresses, out-of-RAM, unreserved slots and a changed carveout failed.
Follow [device steps](DEVICE-TEST-PLAN.md) before considering any boot.

## Binding diagnostics

Local dtschema 2026.12 validated 12 modified or new documents. The full
tree compiler still warns about an unrelated legacy Samsung I2C schema
and duplicate IDs. 0004 describes the legacy DSI clocks and 1–4 lanes,
preserving the generic four-lane constraints. 0005 adjusts SNOC,
PM8916 children, MPP, interrupts, PWM and SAW descriptions. Schemas
cannot provide missing SAW idle support. A temporary NT35521S copy with
vdda-supply deleted, clock-names set to invalid and OUTP max changed to
5100000 produced all three expected classes of errors.

**K09 remains open.** Full unfiltered validation dropped from 307 to
102 lines containing .dtb: on the same six variants. No errors were
subtracted from the reported count. The remaining two groups are

- 96 in cpufreq/qcom-cpufreq-nvmem.yaml, requiring power-domains and
  power-domain-names for eight CPUs × six DTBs. The binding selects
  msm8939, while drivers/cpufreq/qcom-cpufreq-nvmem.c associates cpr
  with qcs404 and lacks an msm8939 match. No CPR provider is established
  here. Review upstream binding and driver history together before
  proposing a correction. Never add a fictitious power domain.
- 6 dt-core errors for ahb-burst-config on disabled usb@78d9000. The
  property is documented in usb/ci-hdrc-usb2.txt. Review a typed binding
  against that controller when porting USB. No USB changes in this pass.
