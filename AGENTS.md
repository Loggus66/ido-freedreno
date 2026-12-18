# Agent instructions: ido Freedreno and mainline display

## Resume protocol

Run `python3 scripts/resume.py` from the repository root. Read its
NEXT.md and checklist output, then the latest entry in
`evidence/JOURNAL.md`. Reconcile them with the current user request,
`git status -sb` and `git log -6 --oneline`. The user request controls scope.
Keep NEXT short. At each checkpoint update the current scope, exact next
action, open blockers and last tested revision. Append decisions, failures,
fixes and evidence references to JOURNAL. Never claim a target or physical
pass based on host tests. Record which source version each test covered.
Save reproducible changes outside ignored work trees before switching tasks.

Keep `evidence/CHECKLIST.md` as the single task register. Preserve IDs,
including blocked and untested items. Give each row one of HOST, PARTIAL,
BLOCKED, UNTESTED or PLAN, an outcome or closing condition, and a working
evidence link. Use HOST only for a named offline check. Keep one full Git
SHA in backticks above the table for the last reviewed source and test
snapshot. Commit code and tests before updating this SHA. For unchanged
areas preserve the earlier test revision. If an affected check is stale,
reopen the row before advancing the snapshot. Never advance it just to
clear a warning. A separate documentation commit avoids a self-reference.
Run `python3 scripts/resume.py --json` to validate the register. A zero
exit validates the checkpoint structure and Git comparison only. Ignored
builds, external tools and actual test outcomes require separate checks.

## Mission

Develop an open-source Freedreno/Mesa and mainline MSM DRM/KMS display stack for Xiaomi Redmi 3 `ido`. The Android build platform is `msm8916`; the supplied board DTS identifies the actual SoC as **MSM8939 v3.0** and the GPU as Adreno 405/A4xx. Work independently: there is no phone, ADB, recovery, original agent, or live debugging channel available to you.

The development host is **Kubuntu 26.04 LTS on x86_64**. Linux 6.1 is the pinned source baseline for the kernel being ported to the phone, not the required version of the host's running kernel. Downloading and cross-compiling that source does not install or boot it on the host.

This repository is a bootstrap/input package, not a completed port. Produce source changes, patches, build/test evidence, and an explicit handoff for integration into a separate full LineageOS 18.1 checkout.

The production roadmap remains source-first on the working downstream 3.10 system, followed by staged 5.4+ kernel migrations. This package targets Linux 6.1 as the mainline display/GPU reference. Do not prescribe a direct production jump from 3.10 to this branch, and do not imply that display/GPU work ports the phone's other hardware. Record what must be adapted for 5.4+ instead of assuming the 6.1 patches apply unchanged.

## Non-negotiable boundaries

- Do not download or initialize a full Android/AOSP/LineageOS tree. Do not run `repo init` or `repo sync`.
- Keep new downloads around 1 GB. `manifests/DOWNLOADS.json` pins 876,833,454 bytes of large archives; REA, Rizin, small Git repositories, and distro packages are additional. Avoid optional GUI tools, full debug-symbol packages, and unrelated source checkouts.
- No phone claims. Never state or imply that code booted, displayed, rendered, suspended/resumed, drove a panel, or passed camera/video testing unless you actually observed it here. You cannot observe those things in this environment.
- No ADB, fastboot, recovery flashing, device emulation presented as hardware, or execution of ARM Android vendor binaries on the x86_64 host. Static inspection and host-safe tests only.
- Do not modify `inputs/` or the retained binaries. Treat them as pristine evidence. Work under ignored `work/`, put new source overlays in `linux-overlay/` and `android-overlay/`, and put reproducible diffs in `patches/`.
- Do not replace Freedreno with software rendering, a transport stub, a fake DRM device, or a renamed proprietary library. Do not backport MSM DRM into the downstream 3.10 kernel: use the pinned mainline baseline.
- Keep A420 firmware, C2D, OpenCL, RenderScript, and unrelated proprietary components outside the deletion scope. Freedreno addresses EGL/GLES and the GPU driver, not every graphics-adjacent API.
- Preserve all downstream panel selections and power sequences until their selection contract is proven. Do not choose a panel merely from its resolution or assume the user's SKU uses a particular panel.
- Keep the existing downstream stack available as a rollback in integration patches. Do not delete production blobs in this bootstrap repository.
- Do not commit downloaded archives, extracted kernels/toolchains, build outputs, Ghidra databases, core dumps, or generated host executables. Keep tests and reproducible evidence, not bulky artifacts.
- At each checkpoint remove only your own confirmed disposable files after
  recording the results. Prefer temporary directories with automatic cleanup
  under ignored work/. Preserve useful caches, active builds and user files.
  Never run a blanket clean. Stage exact paths and run
  `python3 scripts/check-staged.py` plus manual index review before committing.
  Check the full delivery with `python3 scripts/check-staged.py --base origin/master`.

## Read first

1. `README.md` for the repository map and quick start.
2. `docs/INPUTS.md` for what every supplied source/binary is for and its limitations.
3. `docs/ENVIRONMENT.md` before installing REA, Ghidra, Java, Rizin, or build dependencies.
4. `docs/PORTING-PLAN.md` for the implementation sequence and technical obligations.
5. `docs/GIT-HANDOFF.md` for the owner's baseline/access setup and your commit/push workflow.
6. `docs/ACCEPTANCE.md` for what you may mark verified and what remains for the device-owning integrator.
7. `manifests/SOURCES.tsv`, `GRAPHICS-BLOBS.tsv`, `IMAGES.tsv`, and `DOWNLOADS.json` when exact provenance matters.

## Bootstrap

Run from the repository root:

```bash
./scripts/check-inputs.sh

# Debian/Ubuntu only; installs host/cross build dependencies, not Android source.
./scripts/install-debian-deps.sh

# Installs pinned local Node.js, REA, JDK, Ghidra, and source-built Rizin under .tools/.
# Use --rea or --ghidra instead of --all when a smaller staged install is needed.
./scripts/install-tools.sh --all
source scripts/env.sh

# REA registration is separate from package installation.
rea doctor --json
rea setup                         # review the plan, select your client, then restart it
rea doctor --provider ghidra --json

# If MCP registration is unavailable, use the documented REA CLI and continue.
./scripts/fetch-sources.sh
```

`rea setup` is not required for ordinary source work and must not be run repeatedly. If REA arrives through a client plugin, follow that plugin's registration model instead. Never install Hopper, IDA, Cutter, or another unrelated engine merely to satisfy this task. GNU objdump/readelf/nm are sufficient for many ELF questions; use Ghidra only when a specific binary behavior requires deeper analysis.

## Working method

1. Verify the supplied hashes before trusting an observation. Cite the artifact's repository-relative path and SHA-256 for significant binary conclusions.
2. Start with complete source and direct ELF/DTS evidence. Use REA for a specific unanswered binary question, not to decompile entire multi-megabyte compiler libraries without a goal.
3. Establish baselines before editing:
   - `DEFCONFIG=defconfig JOBS=4 ./scripts/build-kernel.sh` checks the mainline cross-build environment, not ido support.
   - `JOBS=4 ./scripts/build-mesa-host.sh` and `./scripts/test-mesa-host.sh` check the supplied Mesa/Freedreno host baseline, not Android or physical GPU behavior.
   Record baseline failures before changing source; do not relabel pre-existing failures as regressions or vice versa.
4. Keep changes in logical, independently buildable units: mainline SoC/display, panel support, Android Mesa, gralloc/hwcomposer, and integration configuration. Do not mix unrelated camera, modem, audio, DSP, or location work into this project.
5. Use the supplied downstream code as behavioral evidence, not as code to copy blindly across kernel generations. Respect mainline bindings, clock/regulator/IOMMU ownership, DRM helpers, and Linux 6.1 APIs. When importing missing support from later mainline, prefer specific upstream files/commits with provenance over downloading another complete kernel archive.
6. Check every assumption that normally needs a phone. Record it as `unknown`, choose a conservative implementation, and put the exact resolution command or physical test in the handoff.
7. Keep a finding ledger in `evidence/`: observation, inference, unknown, source/evidence path, and how the integrator can resolve it. Do not let a clean pseudocode result upgrade an inference into a fact.
8. After every source change, rerun the affected build/test. Run `scripts/check-inputs.sh` before final delivery to prove pristine evidence was not altered.

## Reproducing the reference branch

For this branch follow `evidence/BUILD-RESULTS.md` after the unmodified
baselines. Fetching copies the overlay but does not apply the ordered
Linux and Mesa patches. Check generated files with
`python3 scripts/ido-panels.py --check`, run `python3 scripts/test-ido-kernel.py`
after the target build and run `python3 scripts/test-ido-integration.py`
against the pinned Android components. The last check uses temporary
work copies and leaves Android integration to the full-tree owner.
See `evidence/DEVICE-TEST-PLAN.md` for the opt-in flag and rollback.

## Patch layout

- `linux-overlay/`: new files laid out exactly as they should appear under `work/linux/` and later under the integration kernel tree. `scripts/fetch-sources.sh` applies this overlay after fetching Linux 6.1.
- `patches/linux/`: ordered diffs against the pinned Linux 6.1 tarball for changes to existing mainline files.
- `patches/mesa/`: diffs against the supplied Mesa commit/work copy.
- `patches/drm_hwcomposer/` and `patches/minigbm/`: diffs against the pinned Android 11 R46 commits.
- `patches/aosp/`: diffs against supplied AOSP reference paths for changes not covered above.
- `android-overlay/`: new Android integration files in their final AOSP-relative paths. Do not put complete replacements for pristine files here when a minimal patch is clearer.

Each patch directory needs an application command and baseline commit in its evidence entry. Test patch application from a clean work copy before finishing. Do not require the integrator to guess patch order.

## Git delivery

Write each commit so a later maintainer can recover the decision from
`git log`. Use a scoped subject describing the change. In the body explain
the problem, why this approach fits the constraints, checks performed
and remaining limits. Keep host results separate from device acceptance.

Follow `docs/GIT-HANDOFF.md`. The owner should publish the initial bootstrap baseline and provide repository-scoped write access before you start. Work on `freedreno-6.1`, use a repository-local agent identity, and make logical reviewed commits. Push that branch with `git push -u origin freedreno-6.1`; do not push directly to `master`, force-push, rewrite the baseline, or create tags/releases without explicit owner authorization.

Never commit credentials or generated tools/work/output trees. If a baseline or write-capable remote is missing, continue the authorized source work, preserve local commits, and report the delivery blocker rather than claiming a push. Final reporting must include the branch, final SHA, commit range, worktree state, tests, and remaining untested behavior.

## Required deliverables

- Mainline ido DTS/DTSI and defconfig work covering MSM8939, MDP5, DSI, supported panels, Adreno 405, clocks, regulators, IOMMU, firmware, and necessary boot/storage/UART dependencies.
- Source or patches for required panel support and mainline changes, with panel-selection behavior explained.
- Mesa/Freedreno host-buildable source and any necessary Android build patches.
- DRM-aware gralloc/hwcomposer integration changes for Android 11, including buffer usage, pixel format, fence, and linear-vs-compressed-layout decisions.
- AOSP integration patches for BoardConfig/product packages/VINTF/init/SELinux that preserve a rollback and avoid duplicate EGL/gralloc/composer implementations.
- `evidence/STATUS.md`: completed, partially completed, blocked, and untested items.
- `evidence/BUILD-RESULTS.md`: exact commands, source commits, pass/fail results, and relevant diagnostics. Preserve reusable test source; do not add generated binaries.
- `evidence/DEVICE-TEST-PLAN.md`: exact integration, full-build, image-inspection, boot, display, GPU, camera/video, suspend/resume, and rollback steps for the person with the phone.
- `evidence/KERNEL-ADAPTATION.md`: version-dependent kernel APIs, bindings, imported/backported files, and rework needed to adapt the verified 6.1 result for 5.4+. Distinguish a reviewed adaptation map from patches actually built and tested on another version.
- A concise list of retained proprietary files that can be removed only after corresponding runtime acceptance. No runtime acceptance is possible here.

A buildable kernel without an ido display implementation is only a toolchain checkpoint. A Mesa host build is only a userspace checkpoint. Neither is completion of the mission.

## Resource and tool rules

- Default to `JOBS=4`; reduce to 2 after OOM/SIGKILL. Do not run Ghidra concurrently with a large kernel or Mesa build.
- Use `scripts/env.sh` for local REA/Java/Ghidra/Rizin paths. Do not edit system-wide agent configuration except through the reviewed REA setup/registration flow.
- Ghidra 12.2 has documented switch-analysis limitations. Confirm suspicious indirect branches and apparently truncated function bodies with assembly/objdump before using pseudocode as evidence.
- If a provider is unavailable, diagnose that provider with `rea doctor`; continue with supported source/ELF work. Do not reinstall everything or retry an identical timeout indefinitely.
- Do not access credentials, private configuration, unrelated user files, or secret handles. This task needs none.

Update this `AGENTS.md` and the affected documentation if you deliberately change the repository workflow. Final delivery must be understandable without this conversation.
