# K15 · optional ARM64 alignment wrapper for ido

The Linux Image sizes, hashes and end addresses below describe the
earlier build. See the [K19 rebuild](BUILD-RESULTS.md) for updated
values and the repeated placement checks.

**Host result only.** This packaging path addresses the [K14 alignment
conflict](ABOOT.md) for the reviewed MIUI V9.6.1.0.LAIMIFD loader and
the current Linux 6.1 Image. The shipping 3.10 configuration, aboot,
kernel, six source DTBs and default build remain unchanged. No boot,
panel selection, firmware acceptance or CPU bring-up has been observed.

## Why place the branch inside gzip?

The reviewed aboot path expands gzip, checks the ARM64 magic at offset
0x38 and overwrites the destination with the SMEM RAM base B plus
0x80000. Editing the Android header cannot control this address. An
outer ARM64 header at the decompressed destination lets aboot follow
the same path. A single unconditional A64 B instruction reaches the
unchanged inner Image. This follows the
[ARM64 maintainer discussion](https://lkml.iu.edu/hypermail/linux/kernel/2510.1/02489.html).
See Linux 6.1 Documentation/arm64/booting.rst and arch/arm64/kernel/head.S
for the inner contract.

```text
Android v0 kernel field, dt_size = 0
  gzip( outer 64-byte header | zero fill | unmodified Image ) | one ido DTB

L = B + 0x80000                aboot destination and outer entry
K = round_up(L, 0x200000)      physical start of the inner Image
P = K - L                      total prefix, including the header
```

The branch word is 0x14000000 OR (P >> 2), relative to L. It leaves
registers including x0 untouched. The following NOP is unreachable.
The outer header records L modulo 2 MiB as text_offset and P plus
the inner image_size as its effective size including BSS. The inner
Image keeps its own zero offset, flags 0xa and EFI header. The wrapper
is for the reviewed raw ARM64 entry path only. It has no EFI entry,
relocator, runtime base detection, RAM fixups or secondary holding pen.

| Synthetic B | L | P | K | Effective end | FDT | Ramdisk |
|---|---|---|---|---|---|---|
| 0x80000000 | 0x80080000 | 0x180000 | 0x80200000 | 0x80dd0000 | 0x81e00000 | 0x82000000 |
| 0x80100000 | 0x80180000 | 0x080000 | 0x80200000 | 0x80dd0000 | 0x81f00000 | 0x82100000 |

B is only known to be MiB-aligned on the reviewed path. These rows test
both residues. A package for one residue is wrong for the other. Bases
differing by a multiple of 2 MiB yield the same prefix. File inspection
cannot establish the actual RAM base. Require loader evidence for B,
L, K, actual x0, RAM, scratch regions and the secondary CPU protocol.
Do not infer them from BoardConfig, the example or a successful host test.

## Reproduce without a device

Run from the root after the [ido build](STAGE1.md). Dependencies are
Python 3, fdtget, dtc, fdtput and the existing GNU AArch64 binutils.
Use a fresh output directory for each run. The BOE example is a fixture
for byte comparison only.

```bash
set -euo pipefail
python3 scripts/test-ido-kernel.py
python3 scripts/test-ido-wrapper.py
python3 scripts/test-ido-handoff.py
tmp=$(mktemp -d "$PWD/work/ido-wrapper.XXXXXX")
python3 scripts/pack-ido-aboot.py --ram-base 0x80000000 \
  --panel hx8394f-boe-720p --output "$tmp/fixture.gz-dtb"
```

The packer checks the raw Image against the separate Image.gz from
the same build. It checks the board, keys, panel compatible and FDT
length. It writes one new prebuilt and refuses overwrite. No defaults
for RAM base or panel. To use an independent build pass
`--kernel-out /path/to/out/kernel`. The two test scripts take the kernel
output directory as an optional positional argument.

Observed on the existing build with Python gzip level 9 and mtime zero,
using the first row above. The original 11,928,064-byte Image has
effective size 0xbd0000. Recompressing the plain and wrapped data with
identical settings yielded 4,970,069 and 4,970,516 bytes (+447). Build
metadata, compressor and settings can change these numbers. The BOE
fixture including its DTB is 5,014,338 bytes.

| Artifact | SHA-256 |
|---|---|
| out/kernel/arch/arm64/boot/Image | `63e23bfdf25db5ae8f87b5a5ca213f23f88d16870be311db7cf4a91e9b64d7e7` |
| out/kernel/arch/arm64/boot/dts/qcom/msm8939-xiaomi-ido-hx8394f-boe-720p.dtb | `2a9a002edb59b055a052dfbdeb980f446f5c4021429830606f4be5ab4a8cdee6` |
| fixture.gz-dtb from the command above | `2afde8d691cb714b04e424a66fc8d69b415c077fed6db696b0e7ad542fe4f67a` |

## Integration gates

Use the [device procedure](DEVICE-TEST-PLAN.md) for the full-tree commands.
The Android prebuilt path is unchanged. Choose the wrapper only for a
verified matching loader. Never prepend it to an already wrapped Image
or treat it as a generic second stage. Keep the existing plain format
for a separately proven loader that already satisfies K10.

1. Prove the installed loader, SMEM base and physical panel. Stop on
   OTM1285A or an unresolved SKU. Check all six source DTBs before selecting one.
2. Run `--verify-boot` against the actual Android boot.img and repeat for
   the final signed image. It checks the 32 MiB partition limit, legacy
   page size 2048, zero second and dt_size fields, kernel and ramdisk
   bounds, splash limit, exact decompressed wrapper and Image, gzip
   integrity and a single byte-identical DTB. It does not authenticate
   the boot image or check the contents of the ramdisk.
3. Check observed addresses and the exported final DTB with
   `check-ido-handoff.py --wrapper-address`. The checker also covers the
   prefix against RAM, carveouts, release slots and /memreserve/. Use
   the original standalone Image and its measured inner address. K18
   also rejects an exact /memreserve/ match with the wrapper. See
   [the separate RAM and SMP checks](RAM-SMP.md). This
   check complements the package check. Neither proves EL, cache state,
   actual firmware entry, dynamic scratch use or spin-table fixups.
4. Keep K10 and D01 blocked pending real evidence. If any prerequisite
   fails, stop and retain the known-good signed 3.10 rollback.
