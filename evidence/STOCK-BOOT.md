# Redmi 3 stock boot evidence · K12

The [release listing](https://xmfirmwareupdater.com/miui/ido/stable/V9.6.1.0.LAIMIFD/)
identifies Redmi 3/3 Pro Global, Android 5.1, V9.6.1.0.LAIMIFD.
[Recovery ZIP on Xiaomi CDN](https://cdnorg.d.miui.com/V9.6.1.0.LAIMIFD/miui_HM3Global_V9.6.1.0.LAIMIFD_1554942108_5.1.zip)
has length 1,005,131,406. Two other Xiaomi mirrors returned 403.
The working endpoint returned HTTP 206 with a consistent ETag across
requests. Only the central directory, signed metadata and selected
members were retrieved. No full archive hash or whole-OTA verification.

## Repeat from the repository root

```bash
./scripts/check-inputs.sh
python3 scripts/check-ido-stock.py --fetch
python3 scripts/check-ido-stock.py
readelf -hl work/k10/emmc_appsboot.mbn
strings -a -t x work/k10/emmc_appsboot.mbn | grep -E 'mdss_mdp.panel|mdss_dsi_|Device Tree Table|Appended Device Tree'
```

The first invocation downloads missing ranges only, about 9.17 MB.
The second is offline. The script uses curl, OpenSSL and fdtget.
No Android code runs. Keep all output binaries in ignored work/k10.
Range pins are in the script. The loader ZIP record covers bytes
40084961–40295800 inclusive. Each member was checked against its ZIP
CRC and size and the legacy SHA-1 in MANIFEST.MF. CERT.SF covers that
manifest and its CMS signature verified. The signer matched the embedded
otacert with DER SHA-256
`d45f076fe23a1a5b7f486e3ff41547a2023dbfe1fe73353b1e48ebdfed72cc6f`.
This establishes internal consistency. No external CA or independent
vendor key was used. SHA-256 pins record this observation.

| Extracted artifact or ZIP member | SHA-256 |
|---|---|
| work/k10/emmc_appsboot.mbn | `54a5eea636f6b72b43eda14b1454ce5639b9f9b9394c144fbcd8e12c648862da` |
| work/k10/boot.img | `85611ea85349e95722bb4af65d9aef3c6a2b90573470a7b2581b1a16bff14591` |
| work/k10/stock-msm8939.dtb | `9eb69a546bb240846d35e01a6c22014b23dcfcc476f9308f286f6d8aa7e852b0` |
| META-INF/com/android/metadata | `56e35baf9c01db54b48ce1282a5b85333859c7c47307246b69a5153edc09467d` |
| META-INF/com/google/android/updater-script | `c604e6b38157f407b9147c01c6e95c34ca5b83951f080c4f55608d9f168948ee` |

## Observations

- pre-device is ido. The build string identifies Xiaomi/ido/ido,
  Android 5.1.1 and V9.6.1.0.LAIMIFD. The updater maps the same
  firmware-update/emmc_appsboot.mbn to aboot and abootbak.
- The 530,912-byte aboot is an ARM32 little-endian ELF, entry 0x8f600000.
  Its executable LOAD starts at file offset 0x8000 and VA 0x8f600000.
  mdss_mdp.panel= occurs at file offset 0x544d0. Absence of a literal
  spin-table or cpu-release-addr does not resolve secondary CPU bring-up.
- The stock ANDROID! header has page size 2048, kernel 0x80008000,
  ramdisk 0x82000000, tags 0x80000100 and DT size 0xc6000. The kernel
  starts with gzip. These are stored fields. Do not copy them into the
  K10 checker as measured physical addresses.
- QCDT v3 at file offset 0x85d000 contains 30 entries referencing three
  DTBs. Six rows cover MSM IDs 239/241/263, revision 0x30000 and boards
  (0x1000b,11) or (0x2000b,11). All six point to one MSM8939v3.0 SKUK
  tree at table offset 0x74000. They do not select six panel-specific
  DTBs. The reference package's single appended DTB differs from this
  stock packaging. Error strings for both formats cannot prove which
  paths are reachable on this unit.
- Compared to inputs/images/ido-Image.gz-dtb, SHA-256
  `dd0688a6c45d842e64d1b73903750521d9b4f7c008816505e80b7338f3344893`,
  the selected stock FDT contains all six named panels. All off command
  streams and five on streams match. On HX8394F BOE the delay after
  DCS 0x29 is 20 ms stock versus 10 ms in the supplied image. No runtime
  changes made. Investigate before changing the BOE profile.

| Exact panel name suffix | aboot string file offset |
|---|---|
| nt35596_1080p_skuk_video | no exact match |
| r63350_1080p_video | 0x54b7c |
| nt35596_1080p_video | 0x54b34 |
| hx8394f_boe_720p_video | 0x54ae8 |
| nt35521s_ebbg_720p_video | 0x54ac0 |
| ili9881c_tianma_720p_video | 0x549f0 |

## Limits and next step

This is one release. Device firmware version and active panel remain
unknown. Trace the references to the panel argument and QCDT versus
appended DTB selection in aboot, checking candidate branches against
ARM/Thumb disassembly. Confirm final address handling separately. No
hardware, boot compatibility, CPU release, panel selection or flashing
claim follows from the static file checks.
