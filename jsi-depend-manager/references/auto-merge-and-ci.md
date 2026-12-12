# Hardened Auto-Merge Workflow & CI Verification Reference

Use this reference when deploying automated Dependabot PR merging or troubleshooting CI/branch-protection constraints across a repository fleet.

---

## 1. Pre-Deployment Requirements Checklist

Before deploying `.github/workflows/dependabot-auto-merge.yml` to any repository, verify:

1. **Automated CI Exists**: The repository has at least one required status check workflow (`test`, `build`, `lint`, or `security-governance`) that runs on `pull_request`. Never deploy auto-merge to a repo with zero CI checks.
2. **GitHub Auto-Merge Enabled**: Repository setting **Allow auto-merge** is enabled (`gh api repos/<repo> --jq '.allow_auto_merge'`).
3. **Actions Permissions**: Under *Settings → Actions → General → Workflow permissions*, **Allow GitHub Actions to create and approve pull requests** is enabled if branch protection requires approving reviews.
4. **Action SHA Pinning**: Always resolve and pin `dependabot/fetch-metadata` to its latest verified 40-character commit SHA before committing (verify current SHA via `gh api repos/dependabot/fetch-metadata/releases/latest` and `git/ref/tags/<tag>`).
5. **Conflict Check Against Existing Auto-Merge Workflows**: Inspect `.github/workflows/` for existing PR automation (e.g. `auto-manage-prs.yml`) that matches `dependabot[bot]` without semver checks. Remove `dependabot[bot]` from blanket auto-merge workflows so major bumps cannot bypass `dependabot-auto-merge.yml`.

---

## 2. Hardened `.github/workflows/dependabot-auto-merge.yml`

```yaml
name: Dependabot Auto-Merge

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: write
  pull-requests: write

jobs:
  dependabot-auto-merge:
    runs-on: ubuntu-latest
    if: >-
      github.event.pull_request.head.repo.full_name == github.repository &&
      github.event.pull_request.user.login == 'dependabot[bot]'
    steps:
      - name: Fetch Dependabot metadata
        id: metadata
        # Pin to full 40-char commit SHA (verify latest release SHA before rollout)
        uses: dependabot/fetch-metadata@25dd0e34f4fe68f24cc83900b1fe3fe149efef98 # v3.1.0
        with:
          github-token: "${{ secrets.GITHUB_TOKEN }}"

      - name: Approve and enable auto-merge for minor/patch updates
        if: >-
          steps.metadata.outputs.update-type == 'version-update:semver-minor' ||
          steps.metadata.outputs.update-type == 'version-update:semver-patch'
        run: |
          gh pr review --approve "$PR_URL"
          gh pr merge --auto --squash "$PR_URL"
        env:
          PR_URL: ${{ github.event.pull_request.html_url }}
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}

      - name: Label & guide manual review for major or Medium/High security updates
        if: steps.metadata.outputs.update-type == 'version-update:semver-major'
        run: |
          ALERT_STATE="${{ steps.metadata.outputs.alert-state }}"
          GHSA_ID="${{ steps.metadata.outputs.ghsa-id }}"
          CVSS="${{ steps.metadata.outputs.cvss }}"
          if [[ "$ALERT_STATE" == "FIXED" && -n "$CVSS" ]] && awk "BEGIN {exit !($CVSS >= 7.0)}"; then
            BODY="🚨 **Priority Security Update (Critical/High — ${GHSA_ID}, CVSS ${CVSS})**: This is a **major** version bump that resolves a Critical/High Dependabot alert. Auto-merge is skipped for major bumps; please review breaking changes and merge promptly once CI passes."
          elif [[ "$ALERT_STATE" == "FIXED" ]]; then
            BODY="🛡️ **Easy Manual Merge (Medium/Low Security Fix — ${GHSA_ID}, CVSS ${CVSS:-N/A})**: Once CI checks are green, verify the major-version changelog and accept with one click or \`gh pr merge --squash --auto\`."
          else
            BODY="Major version update detected by jsi-depend-manager. Auto-merge skipped; manual review required."
          fi
          gh pr comment "$PR_URL" --body "$BODY"
        env:
          PR_URL: ${{ github.event.pull_request.html_url }}
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

### Why `pull_request` (Not `pull_request_target`)?
- `dependabot/fetch-metadata` does not check out untrusted PR code, and `pull_request` on Dependabot branches runs with the repository's own workflow definition when scoped to `github.actor == 'dependabot[bot]'`.
- If a repository requires `pull_request_target` (e.g., because `GITHUB_TOKEN` lacks write scope on Dependabot PRs in certain org policies), **NEVER** add `actions/checkout` of the PR head ref in the same job.

---

## 3. Safe Bulk-Merge CLI Procedure (Interactive / Agent-Driven)

When manually triaging and merging across a fleet after user approval:

```bash
# 1. Inspect candidate PRs (read-only dry run)
gh pr list --repo "$repo" --author "dependabot[bot]" --state open \
  --json number,title,mergeable,statusCheckRollup \
  --jq '.[] | select(.mergeable == "MERGEABLE") | select((.statusCheckRollup | length) > 0) | select([.statusCheckRollup[].conclusion] | all(. == "SUCCESS" or . == "SKIPPED" or . == "NEUTRAL")) | "#\(.number) \(.title)"'

# 2. Verify PR is NOT a major bump before merging
#    Inspect title or Dependabot metadata; skip any major semver jump (e.g., 1.x -> 2.0)

# 3. Execute merge only after user confirms the candidate list
gh pr merge "$pr_number" --repo "$repo" --squash --auto
```

---

## 4. Handling Edge Cases

- **Private Registries / Internal mTLS Mirrors**: Dependabot PRs cannot access internal corporate mirrors unless configured via `registries:` in `.github/dependabot.yml` with repository/organization Dependabot secrets. Flag failing lockfile updates with `401/403` registry errors for registry configuration rather than retrying blindly.
- **Branch Protection Requires Signed Commits**: GitHub's `--squash --auto` merges using GitHub's web-flow GPG signature, which satisfies signed-commit rules automatically.
- **Stuck Rebase / Merge Conflict**: Trigger Dependabot to rebase rather than manually editing lockfiles:
  ```bash
  gh pr comment "$pr_number" --repo "$repo" --body "@dependabot rebase"
  ```
- **Ecosystem-Specific Lockfile Drift**:
  - `npm`/`yarn`/`pnpm`: If CI fails on `npm ci` lockfile mismatch, run `@dependabot recreate`.
  - `gomod`: If `go.sum` is out of sync after a grouped bump, run `@dependabot recreate`.
  - `cargo`: Ensure MSRV (Minimum Supported Rust Version) in CI matches crate requirements; pin incompatible major versions via `ignore:` in `dependabot.yml` if needed.
