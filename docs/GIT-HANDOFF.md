# Git commit and push handoff

This workflow lets the external agent commit its work and push it back to this repository without receiving unrelated account access. The recommended result is a dedicated `freedreno-6.1` branch that the owner reviews before merging into `master`.

## Current starting state

At initial preparation, the local repository had no commits and no configured remote. The owner subsequently published the initial baseline on **`master`**. External agents must start from `origin/master`; the owner commands below document the baseline procedure for reference and reproduction. Keeping the baseline separate avoids mixing the entire bootstrap import with the agent's implementation changes.

## Owner: publish the initial baseline

1. Create an empty GitHub repository, private or public as desired. Do not initialize it with an unrelated README, license, or `.gitignore`.
2. Review the local package, especially `git status --short` and the ignore rules. Generated `.tools/`, `.cache/`, `work/`, and `out/` content must remain untracked.
3. From `/srv/build/ido-freedreno-bootstrap`, create and inspect the baseline commit:

   ```bash
   git add -- .
   git diff --cached --check
   git diff --cached --stat
   git commit -m "Prepare ido Freedreno bootstrap"
   ```

   If the cached inventory is wrong, unstage it and correct it before committing. Do not add credentials, local agent configuration, downloaded tools, build outputs, or debugger projects.

4. Add the new GitHub repository as `origin`, replacing `OWNER` and `REPOSITORY` with the real values:

   ```bash
   git remote add origin git@github.com:OWNER/REPOSITORY.git
   git push -u origin master
   ```

   Use the HTTPS remote instead if that is how the owner's authentication is configured. Never embed a token in the remote URL.

5. Give the external agent the repository URL and confirm that it can see the baseline commit.

## Owner: grant only the required access

Use one of these repository-scoped routes:

- **Dedicated machine account, recommended for an autonomous agent:** add it as a collaborator with **Write**, not Admin, on this repository only. Authenticate it with a fine-grained personal access token restricted to this repository, with **Contents: Read and write**. Add **Pull requests: Read and write** only if the agent is expected to create the PR itself. Use an appropriate expiration and revoke the token/access after delivery.
- **Repository deploy key:** add the agent-provided public key as a deploy key with **Allow write access** on this repository only. Keep the private key outside the checkout and revoke the deploy key after delivery.

The agent does not need organization ownership, Admin, Actions administration, secrets access, all-repository tokens, or permission to change branch protections. Do not send credentials in chat, commit them, place them in this repository, or put them in command-line remote URLs. Use the host's reviewed credential store, GitHub CLI authentication, or SSH agent/configuration.

Protect `master` if desired. The agent only needs to push its dedicated result branch; the owner can open/review/merge the PR. If branch protection requires additional status checks, configure those separately rather than bypassing them.

Also decide which identity should appear in commits. A dedicated name/email such as an agent or bot identity is preferable to impersonating the repository owner.

## External agent: create and push the result branch

Start from the owner's published baseline and configure only repository-local identity:

```bash
git clone git@github.com:OWNER/REPOSITORY.git ido-freedreno-bootstrap
cd ido-freedreno-bootstrap
git switch -c freedreno-6.1
git config user.name "EXTERNAL_AGENT_NAME"
git config user.email "EXTERNAL_AGENT_EMAIL"
./scripts/check-inputs.sh
```

If the checkout was delivered by another mechanism, verify that `origin` identifies the owner's repository and that `origin/master` is the published baseline before creating the same branch.

### Commit discipline

- Keep the owner's baseline commit unchanged. Make small, logical commits for source, tests, and accompanying documentation after the relevant checks pass.
- Give each commit a scoped subject and a body explaining what motivated the change, why this implementation was chosen, what was tested and what remains unverified. Keep the reasoning understandable without the chat.
- Stage exact intended paths. Review `git status --short`, `git diff --check`, `git diff --cached --check`, and `git diff --cached --stat` before committing.
- Run `python3 scripts/check-staged.py` before each commit. It reads the index
  and flags binary diffs, protected paths, ignored files and common scratch
  names. Review the text too. A temporary text file can have a source name.
  Before delivery check the cumulative index against the published baseline
  with `python3 scripts/check-staged.py --base origin/master` and review the
  individual commits for files added and later removed.
- After each stage remove known disposable files from that run. Use scoped
  temporary directories under ignored work/ for fixtures. Retain needed
  caches, evidence and build results locally. Avoid blanket cleanup commands.
- Preserve reusable test sources and evidence. Do not commit ignored downloads, extracted kernels/toolchains, Mesa/kernel build outputs, host executables, Ghidra projects, debugger scratch, core dumps, credentials, or local configuration.
- Do not amend published commits, rewrite the owner's history, force-push, push tags/releases, or push directly to `master` unless the owner explicitly requests that exact operation.
- Keep each pushed branch buildable/reviewable. A commit is not proof of hardware acceptance; preserve the verification boundaries in `evidence/`.

Push the result branch:

```bash
git push -u origin freedreno-6.1
# Later, ordinary updates to the same branch:
git push
```

If a push is rejected as non-fast-forward, stop and inspect the fetched remote history. Do not use `--force` or `--force-with-lease` to make it succeed without the owner's explicit approval.

At completion, report:

- Repository and result-branch names.
- The pushed commit range and final SHA, for example `git log --oneline origin/master..HEAD` and `git rev-parse HEAD`.
- Checks run and their results, plus all blocked/untested hardware behavior.
- Whether the worktree is clean and whether any intended file remains untracked.

If write access is unavailable or authentication fails, do not create a different remote, broaden permissions, or claim a push. Leave the completed local commits intact and report the exact blocker and `git status --short` so the owner can publish them.

## Owner: review and finish

1. Compare the result branch with the baseline; inspect source, tests, evidence, and the verification limits.
2. Run independent clean-checkout checks and the required full-tree/device integration before treating the port as accepted.
3. Merge through the chosen review process. Do not delete the old downstream rollback merely because the branch merges.
4. Revoke the agent's collaborator/token/deploy-key access when it is no longer needed. Keep the result branch until integration and recovery needs are satisfied.
