# Stock ido aboot · static review K13 and K14

The Linux Image sizes, hashes and end addresses below describe the
earlier build. See the [K19 rebuild](BUILD-RESULTS.md) for updated
values and the repeated placement checks.

**Stop before a direct boot of the current Linux 6.1 Image.** The reviewed
ARM64 path violates its placement requirement. The automatic panel list
also differs from both the stock tree and the supplied downstream tree.
No loader was run. Device firmware, panel and final handoff remain unknown.

## Scope and reproduction

One MIUI Global V9.6.1.0.LAIMIFD release, [ZIP provenance](STOCK-BOOT.md).
The script rejects different stock hashes before using the offsets below.

| Repository path | SHA-256 |
|---|---|
| work/k10/emmc_appsboot.mbn | `54a5eea636f6b72b43eda14b1454ce5639b9f9b9394c144fbcd8e12c648862da` |
| work/k10/boot.img | `85611ea85349e95722bb4af65d9aef3c6a2b90573470a7b2581b1a16bff14591` |
| work/k10/stock-msm8939.dtb | `9eb69a546bb240846d35e01a6c22014b23dcfcc476f9308f286f6d8aa7e852b0` |
| inputs/images/ido-Image.gz-dtb | `dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893` |
| out/kernel/arch/arm64/boot/Image | `63e23bfdf25db5ae8f87b5a5ca213f23f88d16870be311db7cf4a91e9b64d7e7` |

Use the [ido build](STAGE1.md) and K12 cache. Run from the repository root.
Python Capstone 5.0.7 and fdtget were already present. The checker reads
specific A32 instructions, table entries, names, headers and DT properties.
The longer control flow below is manual disassembly review. LLVM provides
an independent decode of the instructions and jump sites. The object is
an unmodified byte view with file-relative addresses, for inspection only.

```bash
python3 scripts/check-ido-stock.py
python3 scripts/check-ido-aboot.py
python3 scripts/test-ido-handoff.py
mkdir -p work/k13
llvm-objcopy -I binary -O elf32-littlearm -B arm \
  --rename-section .data=.text,alloc,load,readonly,code,contents \
  work/k10/emmc_appsboot.mbn work/k13/aboot.o
llvm-objdump -d --triple=armv7 work/k13/aboot.o >work/k13/llvm.txt
grep -E '^ *(9f44|9fe8|a0ec|20fec|27444|2745c|288f8|28a40|28aa8|28abc):' work/k13/llvm.txt
```

All aboot locations below are hexadecimal **file offsets** unless marked VA.
The executable ELF32 LOAD starts at 8000, VA 8f600000. Subtract 8f5f8000
from mapped pointers. A32 instruction 979ff103 at 9fe8, a0ec and 9f44
loads PC from a VA table at PC + 8 relative to the instruction, indexed
by r3 times four. Decode these words as data.

## K13 · conditional panel selection

- 2bf00 → 9ca0 handles display setup. On the normal probing path
  9d68 → 2e61c → 2e65c → 9ea4 supplies active descriptor storage
  (VA 8f68d57c) and panel info (VA 8f68c540). At 9ef4 an explicit
  selector can match one of 22 names through 2f150. Each record at
  6fc58 has 64 bytes for the name and a 32-bit ID. A valid ID bypasses
  automatic selection. Special inputs can skip normal probing.
- 9ecc and 9ed4 call 17fb4 and 17ff4 for type and subtype. Compare
  the board fields at 1cdc0 and 1cdd0. For the six matching K12 rows
  the low bytes are both 0b. **If those values apply** and explicit
  lookup did not select a panel, 9fc8 tests type 11, 9fd8 subtracts
  seven from subtype, and slot four of 9ff0 leads to a0d4.
- Assuming an initially zero counter at VA 8f67c54c, a0ec dispatches
  through a0f4 in the following order. Each handler writes an ID through
  r7, advances the counter via a09c, then reaches 9f44 and table 9f4c.
  The case stores descriptor [r4], expected value [r6+100] and read
  configuration [r6+108]. Names below omit the qcom,mdss_dsi_ prefix.

| Slot | ID | Handler | Case | Descriptor | Read config | Expected | Node suffix |
|---|---|---|---|---|---|---|---|
| 0 | 12 | b414 | a840 | 71184 | 703d0 | 023c | r63350_1080p_video |
| 1 | 14 | b404 | a9d0 | 6ccbc | 72cf0 | 5596 | nt35596_1080p_video |
| 2 | 16 | b3f4 | ab64 | 6f6cc | 6da20 | 83940f | hx8394f_boe_720p_video |
| 3 | 17 | b434 | ac30 | 72840 | 743b0 | 5521 | nt35521s_ebbg_720p_video |
| 4 | 6 | b424 | a388 | 7137c | 6c6bc | 1285 | otm1285a_tianma_720p_video |
| 5 | 20 | b444 | ae88 | 72dd8 | 6d77c | 9881 | ili9881c_tianma_720p_video |

The first two explicit selector keys include tianma and ebbg respectively.
The node strings omit these qualifiers. The expected values are comparison
constants. No DSI response has been observed.

The init chain through 20638, 202f4 and 216e8 loads the comparison
fields at 21748/21754. See 21844 or 218f8 → 21190 and the branches
at 21290/2129c to 20ef8. The checker prints raw four-byte command
records at config+50 with stride 10 hex. 20f28 onwards uses count +b4,
byte reversal, mask +b8, shifts +bc/+c0 and accumulated value
(VA 8f680ff0). A zero count reuses the saved value. 20fec compares
against the expected signature, with a special case for ffff.
At 9d6c–9d74 zero or −24 ends the loop. Other failures can trigger cleanup
and retry at 9d34. The bound from 9e60 is seven on the enabled path.
Beyond slot five, b5b4 stores unknown ID 22, leading to the invalid case
b538 and the missing-panel error at 2e7bc. Six valid candidates do not
establish how many attempts occurred on a phone.

### Command line and inventory

27858–2786c tests the existing command line for mdss_mdp. The stock
header lacks this substring. On the append path, 27c40–27c50 calls
9b18 with a 128-byte buffer. Follow 9c10 → 2e2e0. The path at 2e528
requires an active descriptor and a positive result from 87a4 (flag
clear and type accepted). Each of the six descriptors has controller
`dsi:0:`, masked flags zero and a null secondary pointer. The copies
at 2e424–2e4b0 and fallback string at 2e514 produce the following form
when those conditions hold.

```text
 mdss_mdp.panel=1:dsi:0:qcom,mdss_dsi_<node suffix>:1:none
```

There are disabled/fallback forms at 2e578. Existing arguments, overrides,
failed probes or another firmware can change the outcome.

The stock MSM8939 FDT contains **seven** non-simulated video nodes.
The six supplied downstream profiles omit OTM1285A Tianma. The six
automatic candidates omit NT35596 SKUK. Five names intersect. Keep all
six existing variants. If the measured panel is OTM, stop and review
its commands, rails, clocks and reset as a new profile before use.
The command-line string alone cannot establish electrical compatibility.
Resolve D01 with the [device procedure](DEVICE-TEST-PLAN.md).

## K14 · boot image loading and DT selection

On the reviewed eMMC path (2bf60 → 2841c), 288a8 tests gzip, 28b88
calls 52aa8, and 28b98 selects the expanded buffer. 288d8–288f8
compares word +38 with 644d5241 and calls 273f8. Both stock and built
images have this ARM64 magic. Other entry paths, including a possible
preloaded header at 284b4, are outside this conclusion.

The helper rewrites header fields in memory before copies at 289bc
and 289e0. The ARM64 branch at 27418 takes 27458. The other branch
would use +8000. bb30 obtains B from the SMEM RAM table using d210,
d360 and d314. bb78–bbc8 selects the first qualifying record and
checks 1 MiB alignment. Actual RAM contents and B remain unknown.

| Field | Stored in stock header | Reviewed ARM64 assignment | Example only if B = 80000000 |
|---|---|---|---|
| kernel +0c | 80008000 | B + 80000 at 2745c | 80080000 |
| ramdisk +14 | 82000000 | B + 2000000 at 2742c | 82000000 |
| tags +20 | 80000100 | B + 1e00000 at 27444 | 81e00000 |

- At 289e4–289f4 a nonzero dt_size (+28) takes the table path.
  Stock has c6000. 28aa8 calls 1de44 for QCDT validation, 28abc
  calls 1df10 for selection, and 28af4/28c1c use the tags destination
  after optional decompression. See 1cd64 and 1cf70 for hardware and
  revision checks. Neither the live board nor PMIC match was observed.
- With zero dt_size, 28a40 calls 1d2a8 with original payload, size,
  consumed gzip offset and tags destination. 52be4–52bf0 accounts for
  the eight trailer bytes. A zero offset takes 1d9a0 and reads +2c.
  1d468–1d4e0 reads qcom,pmic-id, board-id and msm-id. 1d93c supports
  board pairs without pmic-id. See 1d8bc and 1d908 for selection and copy.
  Each separate host concatenation of Image.gz and one DTB left the
  exact DTB after gzip at 4bbd11. All six DTBs and the stock FDT share
  MSM pairs (ef/f1/107, 30000), board pairs (1000b/2000b, b) and absent
  pmic-id. The keys cannot distinguish the panels. Package only one
  proven variant. A host gzip boundary check cannot prove loader acceptance.
- 27f98 → 1e61c updates memory and /chosen including bootargs and
  initrd bounds (1e718–1e7e0). 27fe8–28080 checks ARM64 magic again
  and passes addresses toward firmware via 1a764. Final x0, memory,
  MPIDR and secondary release protocol remain unverified.

### Consequence for integration

The stock kernel header has text_offset 80000 and legacy image_size zero.
This 6.1 Image has text_offset zero and effective size bd0000. For any
MiB-aligned B, (B + 80000 − text_offset) modulo 200000 is 80000 or
180000. Both violate Linux 6.1 Documentation/arm64/booting.rst line 134
and arch/arm64/include/asm/boot.h. In the example above the effective
Image ends at 80c50000, below the relocated tags. The K11 header-only
collision is a different hypothetical layout. Changing BoardConfig
addresses alone cannot fix this path.

Linux 6.1 arch/arm64/kernel/head.S tracks misalignment in x23 and
setup.c:331–332 contains a warning. A protocol violation does not establish
a crash. Require a reviewed compatible handoff, for example a separately
validated second stage, before boot tests. Preserve the stock loader and
3.10 rollback. K10 still requires the measured final state.

[K15](WRAPPER.md) subsequently added an optional aligned packaging path.
The unwrapped K14 regression remains intentional. Its success confirms
the direct placement problem.

[K16](RAM-SMP.md) follows the SMEM export and /chosen writes in detail.
K17 and K18 compare lk2nd and test a separate spin-table reservation
on temporary copies. No address has been selected for hardware.
