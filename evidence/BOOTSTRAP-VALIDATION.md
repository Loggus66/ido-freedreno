# Bootstrap package validation

This records preparation of the handoff repository, not implementation or physical acceptance of the Freedreno port.

## Passed checks

- `scripts/check-inputs.sh`: all 11,803 input checksum entries passed; 55 graphics artifacts, required display sources, and zero broken input symlinks verified.
- Independent regeneration: `assemble-from-lineageos.sh` produced a second snapshot and `diff -qr --no-dereference inputs .cache/reassembly/inputs` reported no differences.
- Export simulation: every file visible through `git ls-files --others --exclude-standard` was extracted to a separate directory and its `scripts/check-inputs.sh` passed without access to ignored host tools or downloads.
- Source fetching: the original run resolved `drm_hwcomposer` and `minigbm` to the peeled Android 11 R46 commits in `DOWNLOADS.json` and created writable Mesa/libdrm copies. After the target correction, Linux 6.1 was separately downloaded from kernel.org, verified against SHA-256 `2ca1f17051a430f6fed1196e4952717507171acfd97d96577212502703b25deb` and size 134,728,520 bytes, and extracted successfully through `bootstrap_fetch_archive linux`.
- Mainline evidence: direct 6.1 inspection found native revision-405/A405 support and `qcom/a420_{pm4,pfp}.fw` declarations in `drivers/gpu/drm/msm/adreno/adreno_device.c`, plus MSM8939 GCC/A53-PLL/RPM power-domain support. It also found that `msm8939.dtsi`, an MSM8939 pinctrl driver, and `panel-himax-hx8394.c` are absent, while the MSM8916 GPU node describes Adreno 306. The guide now makes the missing SoC/panel support explicit backport/porting work rather than claiming native board support.
- Retarget revalidation: `scripts/fetch-sources.sh` completed with the 6.1 archive marker and the expected `drm_hwcomposer`/`minigbm` commits. `scripts/check-inputs.sh` passed both in the repository and in a clean export without generated work trees; it verified the revised 876,833,454-byte large-archive total. Shell syntax, JSON parsing, manifest pins, and changed-text whitespace/final-newline checks passed. No kernel or Mesa compilation was added to these checks.
- Local Node 22.23.4, REA 7.1.0, Temurin JDK 25.0.5.1+2, and Ghidra 12.2 downloads installed successfully with hash/size verification.
- `rea doctor --provider ghidra --json`: `healthy=true`; Ghidra 12.2, its native x86_64 decompiler, headless launcher, and full 64-bit JDK 25 all passed. This was a scoped provider check. No agent registration was changed during preparation.
- A real `rea inspect-elf-dependencies` call analyzed the supplied AArch64 `libGLESv2_adreno.so`, matching SHA-256 `269034974841ed9d341f2f380dbb55ec5833ef41de9284d101a336cf7ba6dee6` and reporting eight `DT_NEEDED` entries with complete static coverage. Evidence ID: `ev_0f2898cd5f05f61f7c0f87a7373d371291393883385f9217ed9c7ad32432dc7d`; the compact result is retained as `rea-elf-dependencies.json`.
- All 59 Debian package names in `install-debian-deps.sh` resolved through `apt-cache` on the Debian 13 preparation host.
- `SNAPSHOT-CHANGES.patch` passed `git apply --check` against the three corresponding files at their recorded HEAD commits.
- `bash -n scripts/*.sh`, Python byte-compilation, JSON parsing, text/whitespace checks, and `git diff --check` passed.
- Git inclusion audit: every input file/symlink is included, no nested Git metadata is included, and no deliverable file exceeds 100,000,000 bytes.

## Rizin verification

- Rizin 0.9.1 built successfully from pinned commit `c3a90e9226d977f58f4e9c75f78fa6b07afe13c7` and installed under the ignored local tool directory. Temporary local Meson/Ninja packages were used so the preparation host's system packages remained unchanged.
- A fresh `install-tools.sh --all` invocation then passed, confirming the completed Node/REA/JDK/Ghidra/Rizin installation and the final script state.
- The separate system-package route was inspected without replacing the pinned tool: Debian 13's RizinOrg OBS repository supplies `/usr/bin/rizin` 0.8.2-1, and its public `Release.key` fingerprint is `D40A 4741 F581 F612 2C23 24E4 B8E4 03CB 8BC7 DC50`. The OBS index and direct `Release` check showed no `xUbuntu_26.04` repository (HTTP 404), so no OBS package installation or repository change was made for the Kubuntu target. The pinned 0.9.1 source build remains the recommended route.
- `rea execute-rizin-command <libGLESv2_adreno.so> iI --json` completed with Rizin 0.9.1, identified a 64-bit ARM AArch64 Android ELF, and reported the same artifact SHA-256 before and after analysis. Evidence ID: `ev_e56ec7b66a63cd190c2cfab9c0d9028e0f5e1b3b0a28dae6faea6621a6778379`; the compact result is retained as `rea-rizin-info.json`. Rizin's stripped-shared-object entrypoint warning is retained in that Evidence and is not treated as a successful-entrypoint claim.

## Deliberately not run here

- No full Android/LineageOS image build, OTA creation, flashing, ADB, or physical display/GPU testing.
- No mainline kernel or Mesa compilation on the preparation host: its AArch64 cross-compiler and several Mesa development packages are absent. The package installer supplies those dependencies to the clean agent, and all package names were checked. Do not represent the successful source fetch or script syntax checks as kernel/Mesa build evidence.
- No system package installation or `rea setup` was performed on the preparation host. REA's existing client registrations were left untouched. The clean agent must run its own reviewed registration flow or use the CLI.
- No Git commit, remote configuration, credential setup, push, or pull request was performed during preparation. `docs/GIT-HANDOFF.md` describes the owner/agent delivery workflow; the owner must publish the baseline and grant repository-scoped access before the external agent can push.
- No Ghidra target analysis was run concurrently with another build. The scoped installation/doctor check does not claim decompilation correctness for any particular function.

Downloaded tools, extracted work trees, temporary verification copies, and command logs are generated content and are excluded from Git. They are removed from the delivered working directory after validation; the clean agent reproduces them with the supplied scripts.
