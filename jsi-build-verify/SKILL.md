---
name: jsi-build-verify
description: "End-to-end onboarding, secret verification, SHA-pinned workflow setup, and live execution of the JSI Build & Functional Verification GitHub Actions workflow (jsoehner/jsi-build-verify). Use when asked to run, onboard, upgrade, or troubleshoot Build and Functional Verification (verify.yml) on any non-forked GitHub repository, or to refresh a repo's README verification badge and docs/BUILD_VERIFICATION.md. Keywords: jsi-build-verify, verify.yml, build and functional verification, functional verification, BUILD_VERIFICATION.md, verification badge, commit_mode auto."
---

# JSI Build & Functional Verification Skill

Onboard, upgrade, configure secrets, trigger, watch, and verify the `jsoehner/jsi-build-verify` GitHub Actions workflow on any standalone (non-forked) GitHub repository—ensuring `README.md` verification badges and `docs/BUILD_VERIFICATION.md` update automatically on manual/default-branch runs while pull requests stay `report-only`.

## Freedom Calibration

- **Low Freedom (Strict Gates)**: Fork guardrails, 40-character commit SHA pinning (`uses:` AND `workflow_ref:`), least-privilege explicit `secrets:` mapping (never `secrets: inherit`), secret non-disclosure (never print or commit API keys), weekly `schedule` + `workflow_dispatch` triggers (no per-commit/per-PR triggers unless explicitly requested with `--with-pr`), and `commit_mode: auto`.
- **Medium Freedom (Tunable)**: Direct push vs. Pull Request onboarding (follow branch protection and `adr-gatekeeper` requirements), optional `provider`/`model`/`thinking` overrides, and optional `screenshot_mode`.

## Workflow Decision Tree

```
Target Repo (<owner/repo> or local git workspace)
 ├─ Step 1: Preflight Audit (scripts/check_and_render_verify.py --repo <owner/repo> --format json)
 │   ├─ is_fork == true (active upstream) → HALT (never onboard/modify active forks)
 │   ├─ is_archived == true               → HALT
 │   └─ Source repo ready                 → Continue
 ├─ Step 2: Secret Readiness Check
 │   ├─ configured_llm_secrets non-empty  → Continue
 │   └─ missing_default_llm_secret == true
 │       ├─ Check local env ($GEMINI_API_KEY) → Offer to set via `gh secret set GEMINI_API_KEY --repo <repo>`
 │       └─ Not in local env                  → Ask user to add `GEMINI_API_KEY` in GitHub Secrets, then resume
 ├─ Step 3: Onboard or Upgrade .github/workflows/verify.yml
 │   ├─ needs_onboard_or_upgrade == false → Skip to Step 4
 │   └─ needs_onboard_or_upgrade == true
 │       ├─ Render latest SHA-pinned verify.yml (`--format yaml`)
 │       ├─ If branch_protected or PR-only workflow → Open PR (include ADR if docs/adr/ + adr-gatekeeper enforced)
 │       └─ Otherwise → Commit with Conventional Commit (`ci(verify): ...`) and push to default branch
 ├─ Step 4: Trigger & Watch Workflow Run
 │   ├─ `gh workflow run verify.yml --repo <owner/repo>`
 │   └─ `gh run watch <run-id> --repo <owner/repo> --interval 10 --exit-status`
 └─ Step 5: Verify Auto-Published Docs & Badge
     └─ Confirm `Check for Gitleaks FPs`, `Publish Verification Documentation`, updated `README.md` badge, and `docs/BUILD_VERIFICATION.md`
```

## Step-by-Step Execution Procedure

### Step 1: Run Preflight Audit
Resolve the target repository (`<owner/repo>` from the user request or `gh repo view --json nameWithOwner --jq .nameWithOwner` in a local clone) and run:

```bash
python3 scripts/check_and_render_verify.py --repo <owner/repo> --format json
```

Inspect the JSON output:
- If `is_fork` is `true` (and upstream is not verified abandoned) or `is_archived` is `true`, **HALT** and explain that forks are excluded per the Forked Repository Governance policy.
- Note `harness_latest_tag`, `harness_latest_sha`, `configured_llm_secrets`, `has_trusted_oss_mtls`, `verify_yml_present`, `verify_yml_sha_current`, `verify_yml_commit_mode`, `branch_protected`, and `has_adr_dir`.

### Step 2: Ensure Required LLM Secret Is Configured
- If `missing_default_llm_secret` is `true`:
  - Check whether `GEMINI_API_KEY` is available in the local shell environment without printing its value:
    ```bash
    test -n "${GEMINI_API_KEY:-}" && echo "PRESENT" || echo "MISSING"
    ```
  - If `PRESENT`, ask the user for confirmation and set it securely via stdin:
    ```bash
    printf '%s' "$GEMINI_API_KEY" | gh secret set GEMINI_API_KEY --repo <owner/repo>
    ```
  - If `MISSING`, pause and instruct the user to add `GEMINI_API_KEY` under `https://github.com/<owner/repo>/settings/secrets/actions` (or run `gh secret set GEMINI_API_KEY --repo <owner/repo>`), then resume once confirmed.

### Step 3: Onboard or Upgrade `.github/workflows/verify.yml`
If `needs_onboard_or_upgrade` is `true` (missing `verify.yml`, outdated SHA, or `commit_mode: report-only`):

1. Render the tailored, SHA-pinned weekly workflow directly from the latest `jsoehner/jsi-build-verify` release (staggered across 7 days inside `03:00-07:29 UTC`, which is strictly `10:00 PM–3:29 AM EST` / `11:00 PM–3:29 AM EDT` year-round to protect private Trusted OSS Registry bandwidth, plus `workflow_dispatch`; pass `--with-pr` only if the user explicitly requests PR gating):
   ```bash
   python3 scripts/check_and_render_verify.py --repo <owner/repo> --format yaml > .github/workflows/verify.yml
   ```
   Verify that `on:` uses weekly `schedule` + `workflow_dispatch`, `uses:` and `workflow_ref:` both reference the exact same 40-character SHA, `commit_mode: auto` is set, and `secrets:` explicitly maps only the required secrets (`GEMINI_API_KEY` and, if `has_trusted_oss_mtls` is `true`, `OSS_MTLS_CLIENT_CERT` + `OSS_MTLS_CLIENT_KEY`).
2. Commit and push:
   - Use a Conventional Commit message:
     `ci(verify): onboard jsi-build-verify <tag> with commit_mode auto` (or `ci(verify): pin jsi-build-verify <tag> and enable commit_mode auto`).
   - If `branch_protected` is `true` (or the user prefers PR-based onboarding), push to branch `ci/onboard-jsi-build-verify` and open a PR; if `has_adr_dir` is `true` and `security-governance.yml` enforces `adr-gatekeeper` on pull requests, add a concise numbered MADR in `docs/adr/` and update `docs/adr/README.md` in the same PR.
   - If `branch_protected` is `false` and the user requested direct onboarding + execution, pull `--rebase` and push to the default branch.

### Step 4: Trigger and Watch the Verification Run
Trigger the workflow on the default branch and monitor it to completion:

```bash
gh workflow run verify.yml --repo <owner/repo>
sleep 3
RUN_ID=$(gh run list --repo <owner/repo> --workflow verify.yml --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$RUN_ID" --repo <owner/repo> --interval 10 --exit-status
```

### Step 5: Verify Auto-Published Badge & Report
Once the run succeeds:
1. Confirm `Check for Gitleaks FPs` and `Publish Verification Documentation (Gated & Hygiene-Checked)` both passed (not skipped).
2. Pull the latest commit (`git pull --ff-only`) if working in a local clone, or verify via `gh api`:
   - New bot commit: `docs(verification): record YYYY-MM-DD functional build verification [skip ci]`
   - `README.md` badge updated to `VERIFIED (YYYY-MM-DD)`
   - `docs/BUILD_VERIFICATION.md` refreshed with today's date
3. Report the run URL, duration, commit SHA of the auto-published docs commit, and final verdict concisely.

## Critical Anti-Patterns (NEVER List)

| NEVER Do This | Why | Required Alternative |
| :--- | :--- | :--- |
| **NEVER** onboard or run `verify.yml` on an active forked repo | Diverges fork from upstream and violates Forked Repository Governance | Run `scripts/check_and_render_verify.py` first; HALT if `is_fork == true` |
| **NEVER** hardcode `commit_mode: report-only` on `workflow_dispatch` | Silently skips `Publish Verification Documentation` so `README.md` badges go stale | Use `commit_mode: auto` (`report-only` on PR, `direct` on dispatch/push) |
| **NEVER** pin `jsi-build-verify.yml@main` or leave `workflow_ref` floating | Supply-chain risk and version skew between workflow and `.jsi-verify-tools/` | Pin both `uses:` and `workflow_ref:` to the exact 40-char release commit SHA |
| **NEVER** use `secrets: inherit` in `verify.yml` | Violates least-privilege secret scoping | Explicitly map only the required provider secret (and mTLS secrets if present) |
| **NEVER** echo, log, or commit `GEMINI_API_KEY` or other secrets | Exposes credentials in terminal logs or git history | Check with `test -n` and pipe via stdin to `gh secret set` |
| **NEVER** keep `verify.yml` on repos whose verification exceeds 10 minutes | Consumes excessive LLM tokens, runner minutes, and private OSS Registry bandwidth | If initial verification exceeds 10 minutes, remove `.github/workflows/verify.yml` and delete the unused `GEMINI_API_KEY` secret |

## Common Error Scenarios & Fallbacks

| Failure Symptom | Root Cause | Recovery / Fallback |
| :--- | :--- | :--- |
| `Missing Required GitHub Secret (GEMINI_API_KEY)` | Target repo lacks the configured LLM provider secret | Set `GEMINI_API_KEY` via `gh secret set` (or GitHub UI) and re-run `verify.yml` |
| `Publish Verification Documentation` skipped (`-`) | `verify.yml` uses `commit_mode: report-only` or pins `< v1.0.4` | Upgrade `verify.yml` to latest SHA (`>= v1.0.4`) with `commit_mode: auto` |
| `403 Resource not accessible by integration` on doc push | `verify.yml` missing `permissions: contents: write` or branch protection blocks `github-actions[bot]` | Ensure `contents: write` + `pull-requests: write` are declared; use `commit_mode: pr` on strictly protected branches |
| `ADR Security Gatekeeper` fails on onboarding PR | Repo enforces ADR checks on `.github/workflows/*.yml` changes | Add a numbered MADR in `docs/adr/` and update `docs/adr/README.md` in the same PR |
