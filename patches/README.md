# Patch delivery

Create `linux/`, `mesa/`, `drm_hwcomposer/`, `minigbm/`, and `aosp/` only when they contain actual patches. Use numeric prefixes for dependencies, for example `0001-...patch`.

For every patch, record in `evidence/BUILD-RESULTS.md`:

- Exact baseline commit/archive and source root.
- Purpose and dependencies on earlier patches.
- Application command (`git apply`, `git am`, or `patch`) and required strip level.
- Build/test evidence and any remaining warnings or limitations.

Use ignored `work/` trees for edits and local tracking commits. Do not commit downloaded source into this bootstrap repository. Test every patch from a clean copy before delivery; a diff that applies only to an editor's current unrecorded state is not reproducible.

New files normally belong in `linux-overlay/` or `android-overlay/` instead of binary-unfriendly patches. Existing files should normally use minimal patches rather than complete replacements.

The kernel patch baseline is Linux 6.1. When repurposing the work for 5.4+, record the new baseline and every API, binding, dependency, and backport change, then test from a clean tree of that version. Never present a 6.1 application/build result as validation on 5.4+.
