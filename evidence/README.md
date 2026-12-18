# Evidence expectations

Start with [NEXT](NEXT.md) and [CHECKLIST](CHECKLIST.md). The latest
[decision log](JOURNAL.md) links the [6.1 checks](STAGE1.md) and
[early Android boot review](EARLY-BOOT.md). See the [legacy Android audit](ANDROID-LEGACY.md) for A06–A09.

Use this directory for concise, reviewable conclusions rather than generated binaries or unbounded logs.

`BOOTSTRAP-VALIDATION.md` records the preparing agent's package checks. `rea-elf-dependencies.json` and `rea-rizin-info.json` are small canonical REA results for the supplied AArch64 `libGLESv2_adreno.so`, retained as examples of artifact identity, dependency/command observations, coverage, and limitation reporting.

Required final files:

- `STATUS.md`: completed, partial, blocked, and untested scope.
- `INVENTORY.md`: SoC, panel, boot, GPU, buffer, and Android interface contracts.
- `BUILD-RESULTS.md`: commands, commits, results, diagnostics, and patch-application checks.
- `DEVICE-TEST-PLAN.md`: exact full-build, image inspection, physical acceptance, and rollback instructions.

For each material binary conclusion, cite the input path and SHA-256. Distinguish direct observation, derived fact, inference, and unknown. If using REA, retain the relevant Evidence ID or exported bundle reference when available, but make the conclusion readable without a live REA session.

Keep large command logs outside Git under `out/`; record their important excerpts and checksums in `BUILD-RESULTS.md`. Do not add Ghidra projects, debugger scratch, generated host executables, or core dumps.
