---
name: jsi-depend-manager
description: Deploy standardized GitHub Dependabot configurations, detect ecosystems across all major programming languages and infrastructure stacks (Python, JavaScript/TypeScript, Java/Kotlin, Go, Rust, C#/.NET, Ruby, PHP, Swift, Dart/Flutter, Elixir, Docker, Terraform, Helm, GitHub Actions), audit dependency update PRs and CI pass rates, and safely triage or auto-merge passing minor/patch upgrades across GitHub repository fleets. Use when rolling out Dependabot, auditing fleet dependency posture, triaging Dependabot PRs, or setting up safe SHA-pinned auto-merge workflows. Keywords: dependabot, dependency updates, fleet manager, dependabot.yml, security alerts, auto-merge, pip, uv, npm, bun, maven, gradle, gomod, cargo, nuget, bundler, composer, swift, pub, mix, docker, terraform, helm, github-actions.
---

# JSI Depend Manager — Multi-Language GitHub Dependabot Fleet Skill

Orchestrate Dependabot configuration rollout, fleet-wide effectiveness audits, and safe PR triage/auto-merge across polyglot GitHub repositories with strict fork, supply-chain cooldown, and CI safety gates.

## Freedom Calibration

- **Low Freedom (Strict Gates)**: Fork guardrails, dry-run confirmations, major-version merge blocks, SHA-pinned GitHub Actions, and supply-chain cooldowns are mandatory. Never relax these.
- **Medium Freedom (Tunable)**: Update schedules (`daily` vs `weekly`), PR grouping boundaries, and `open-pull-requests-limit` may be tuned to repository velocity.

## Expert Mindset — Before Executing Any Fleet Action, Ask:

1. **Fork Guardrail**: Is the target repository a fork of an active upstream project? If yes, **HALT** — do not open Dependabot PRs or modify default branches on active forks (only adopted forks whose upstream is archived, deleted, or >18 months inactive qualify).
2. **Test Safety**: Does the repository have automated CI workflows? A repo with zero CI checks can pass GitHub's mergeability check while breaking production — flag it as `No Automated Tests` and block auto-merge.
3. **PR Storm Prevention**: Does the repo span multiple ecosystems or monorepo subdirectories? Use `directories:` globs, `groups:`, and `multi-ecosystem-groups` with a 4-day `cooldown` so a single fleet rollout does not exhaust CI runners or ingest a zero-day supply-chain compromise.
4. **Scope & Auth Verification**: Confirm `gh auth status` succeeds and the token holds `repo`, `workflow`, and `security_events` scopes before scanning alerts.

## Workflow Decision Tree

Select the workflow matching the user's intent:

```
User Request
 ├─ Detect ecosystems / check fork & CI readiness across repos
 │   └─ Execute Workflow 1 (run scripts/detect_ecosystems.py)
 ├─ Create, standardize, or roll out .github/dependabot.yml
 │   └─ Execute Workflow 2 (MANDATORY: read references/ecosystems-and-templates.md)
 ├─ Audit open Dependabot PRs, CI pass rates, and security alerts
 │   └─ Execute Workflow 3 (generate Fleet Effectiveness Summary table)
 └─ Triage, bulk-merge, or deploy CI auto-merge for safe upgrades
     └─ Execute Workflow 4 (MANDATORY: read references/auto-merge-and-ci.md)
```

---

## Workflow 1: Fleet Discovery & Ecosystem Detection

Run the bundled detection script to inspect target repositories (remote `org/repo` via `gh` or local directories) for fork status, CI presence, and all 18 supported Dependabot ecosystems:

```bash
# Single repository (JSON output)
python3 scripts/detect_ecosystems.py --repo org/repo --format json

# Fleet list from repos.txt (one org/repo per line) -> Markdown readiness table
python3 scripts/detect_ecosystems.py --repos-file repos.txt --format table

# Generate a tailored .github/dependabot.yml directly for a repo
python3 scripts/detect_ecosystems.py --repo org/repo --format yaml
```

- Any repository flagged `FORK_ACTIVE` MUST be excluded from automated modifications.
- Any repository flagged `NO_CI` MUST be excluded from auto-merge eligibility.

---

## Workflow 2: Standardize & Roll Out `.github/dependabot.yml`

**MANDATORY - READ ENTIRE FILE**: Before generating or modifying `.github/dependabot.yml`, read [`references/ecosystems-and-templates.md`](references/ecosystems-and-templates.md) completely from start to finish. **NEVER set range limits when reading this file.**

**Do NOT load** `references/auto-merge-and-ci.md` for this workflow unless the user also requests CI auto-merge setup.

### Execution Protocol
1. Run `scripts/detect_ecosystems.py` across the target repository list and present a **dry-run summary** (detected ecosystems, skipped active forks, repos missing CI) for user confirmation. For multi-repo fleets, offer a **single-repo pilot PR** first before rolling out fleet-wide.
2. Enable Dependabot vulnerability alerts and automated security fixes where missing:
   ```bash
   gh api -X PUT "repos/$repo/vulnerability-alerts"
   gh api -X PUT "repos/$repo/automated-security-fixes"
   ```
3. Before generating `.github/dependabot.yml`, inspect the target repo for:
   - Existing custom `ignore:` rules and `assignees:` in `.github/dependabot.yml` (preserve them).
   - Conventional Commit enforcement (`commit-lint.yml` / `commitlint.config.*`): include `commit-message: { prefix: "chore(deps)" }` (or `ci(deps)` / `chore(docker)`).
   - ADR governance gates (`scripts/adr_gatekeeper.py` / `docs/adr/`): when modifying `.github/workflows/*.yml` or adding ecosystems like `docker`, author a matching MADR in `docs/adr/` and update `docs/adr/README.md` in the same PR so the ADR gate passes.
4. Generate `.github/dependabot.yml` using only detected ecosystems (applying `cooldown: default-days: 4`, `groups:` for `minor`/`patch`, and `github-actions` updates **only** when `.github/workflows/*.yml` or `action.yml` exists — omit `github-actions` on `NO_CI` repos).
5. Open a pull request on branch `chore/setup-dependabot` in each eligible repository — never commit directly to the default branch.

---

## Workflow 3: Audit Fleet & Evaluate Effectiveness

**Do NOT load** `references/ecosystems-and-templates.md` or `references/auto-merge-and-ci.md` for read-only fleet audits.

### 1. Query Open Dependabot PRs & CI Statuses
```bash
while IFS= read -r repo; do
  [[ -z "$repo" || "$repo" == \#* ]] && continue
  echo "=== $repo ==="
  gh pr list --repo "$repo" --author "dependabot[bot]" --state open \
    --json number,title,createdAt,mergeable,statusCheckRollup \
    --template '{{range .}}#{{.number}} | {{.title}} | Mergeable: {{.mergeable}} | Checks: {{len .statusCheckRollup}}{{"\n"}}{{end}}'
done < repos.txt
```

### 2. Query Open Security Alerts (Distinguish `0` from `403/404`)
```bash
while IFS= read -r repo; do
  [[ -z "$repo" || "$repo" == \#* ]] && continue
  if resp=$(gh api "repos/$repo/dependabot/alerts?state=open" 2>&1); then
    count=$(printf '%s' "$resp" | jq 'length')
    echo "$repo: $count open alerts"
  else
    echo "$repo: UNAVAILABLE (alerts disabled or missing security_events scope)"
  fi
done < repos.txt
```

### 3. Categorize & Synthesize Required Audit Report
Classify every open PR into one of four buckets:
- **Ready to Merge**: CI checks all green, `minor`/`patch` bump, `mergeable == MERGEABLE`, repo has CI.
- **Needs Review (Major)**: CI green, but includes a `major` semver bump (or breaking migration).
- **Blocked / Failing**: CI failed, pending indefinitely, or merge conflict (`CONFLICTING`).
- **Stale / Unaddressed**: Open security alert with no matching active Dependabot PR.

Present results in this exact format:

```markdown
### Dependabot Fleet Effectiveness Summary
* **Repositories Scanned:** `<count>` (Active Forks Skipped: `<count>`)
* **Total Open Dependabot PRs:** `<count>`
* **CI Pass Rate:** `<percentage>%`
* **Open Security Alerts:** `<count>` (`<count>` repos alerts-unavailable)

| Repository | Ecosystem(s) | CI Present | Open PRs | Passing CI | Failing / Blocked | Open Alerts | Recommended Action |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `org/repo-1` | pip, npm, github-actions | Yes | 2 | 2 | 0 | 0 | Safe to merge (minor/patch) |
| `org/repo-2` | gomod, docker | Yes | 1 | 0 | 1 | 3 | Investigate build failure |
| `org/repo-3` | cargo | No | 1 | 0 | 0 | 0 | No Automated Tests — manual review |
```

---

## Workflow 4: Triage & Auto-Merge Safe Upgrades

**MANDATORY - READ ENTIRE FILE**: Before deploying auto-merge workflows or executing bulk merges, read [`references/auto-merge-and-ci.md`](references/auto-merge-and-ci.md) completely from start to finish. **NEVER set range limits when reading this file.**

**Do NOT load** `references/ecosystems-and-templates.md` for this workflow.

### Execution Protocol
1. **Dry-Run Gate**: Print every candidate PR (`repo`, `#number`, `title`, `semver type`, `CI status`, `CI check count > 0`) and wait for explicit user approval before merging.
2. **Bulk-Merge Verified `minor`/`patch` PRs**:
   ```bash
   gh pr merge <PR_NUMBER> --repo <ORG/REPO> --squash --auto
   ```
3. **Optional Ongoing Automation**: Offer to deploy the SHA-pinned `.github/workflows/dependabot-auto-merge.yml` from `references/auto-merge-and-ci.md` via PR on `chore/dependabot-auto-merge`.

---

## Critical Anti-Patterns (NEVER List)

| NEVER Do This | Why (Hard-Won Operational Reality) | Required Alternative |
| :--- | :--- | :--- |
| **NEVER** push Dependabot configs or merges to active forked repos | Diverges the fork's default branch from upstream and breaks `gh repo sync` | Run `detect_ecosystems.py` fork check; skip active forks and submit upstream PRs instead |
| **NEVER** auto-merge `major` version updates or repos with `0` CI checks | Major bumps introduce silent API breaks; zero-check repos report green by default | Gate auto-merge strictly to `semver-minor`/`semver-patch` AND `len(statusCheckRollup) > 0` |
| **NEVER** omit `cooldown` on public package registries (`npm`, `pip`, `cargo`, `bundler`) | Maliciously hijacked packages are typically detected and yanked within 24–72 hours | Enforce `cooldown: default-days: 4` (security updates bypass cooldown automatically) |
| **NEVER** pin `dependabot/fetch-metadata` by mutable tag (`@v2`) in auto-merge workflows | Workflows with `contents: write` + `pull-requests: write` are prime tag-hijacking targets | Pin all actions to full 40-character commit SHAs with a trailing version comment |
| **NEVER** roll out ungrouped configs across polyglot/monorepo fleets | Creates dozens of concurrent PRs per repo, saturating CI runners and causing PR fatigue | Use `groups:` for `minor`/`patch`, `multi-ecosystem-groups`, and `open-pull-requests-limit` |
| **NEVER** report `0 open alerts` when `dependabot/alerts` returns `403`/`404` | Silently hides disabled security scanning or missing `security_events` token scope | Explicitly report `UNAVAILABLE` and surface remediation steps in the audit table |
| **NEVER** commit directly to default branches or force-push past branch protection | Bypasses required reviews, audit trails, and CI status gates | Open branch PRs (`chore/setup-dependabot`) and use `gh pr merge --auto --squash` |

---

## Common Error Scenarios & Fallbacks

| Failure Symptom | Root Cause | Recovery / Fallback |
| :--- | :--- | :--- |
| `HTTP 403` on `dependabot/alerts` | Dependabot alerts disabled or PAT lacks `security_events` scope | Mark repo `UNAVAILABLE` in report; run `gh auth refresh -s security_events` or enable alerts via PUT API |
| `HTTP 403` rate limit exceeded during large fleet scan | Unauthenticated or burst GitHub REST API calls (>5,000/hr) | Throttle with `--delay 0.5` in `detect_ecosystems.py` or batch `repos.txt` in chunks of 50 |
| `gh pr merge --auto` fails with `Auto-merge is not allowed` | Repo setting "Allow auto-merge" is disabled | Enable via `gh repo edit <repo> --enable-auto-merge` (with approval) or merge synchronously once checks pass |
| Dependabot PR fails with lockfile conflict in monorepo | Multiple PRs modified the same lockfile concurrently | Comment `@dependabot rebase` via `gh pr comment <num> --repo <repo> --body "@dependabot rebase"` |
| `pip` and `uv` both detected in Python repo | `pyproject.toml` + `uv.lock` present alongside legacy `requirements.txt` | Prefer `uv` if `uv.lock` is authoritative; keep `pip` only for separate non-uv requirement directories |
| `Unknown JSON field: "autoMergeAllowed"` from `gh repo view` | Older/divergent `gh` CLI GraphQL schema omits `autoMergeAllowed` | Query REST API instead: `gh api repos/<repo> --jq '.allow_auto_merge'` |
| `ADR Significance & Integrity Gate` fails on rollout PR | Repo enforces `adr_gatekeeper.py` on `.github/workflows/*.yml` or `docker` changes | Add a numbered MADR in `docs/adr/` and update `docs/adr/README.md` in the same PR |
| `dependency_file_not_found: /action.yml or /.github/workflows/<anything>.yml not found` | `package-ecosystem: github-actions` was added to a `NO_CI` repo with no workflows or root `action.yml` | Remove `github-actions` from `.github/dependabot.yml` until the repo adds a workflow or action |
