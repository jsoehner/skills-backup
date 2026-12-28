---
name: github-dependabot-fleet-manager
description: Walks through all non-forked private and public GitHub repositories for the authenticated user, verifies and enables Dependabot alerts and security updates, and ensures .github/dependabot.yml is configured with daily github-actions updates and sufficient open-pull-requests-limit.
---

# GitHub Dependabot Fleet Manager

An agent skill for auditing and standardizing Dependabot configuration across all **non-forked, non-archived** private and public GitHub repositories owned by the authenticated user.

## Guardrails

- **Never modify forked repositories** (`--source` / `isFork == false` enforced).
- **Never modify archived repositories** (`--no-archived` enforced).
- **Default to `--dry-run`**: Always inspect and present the fleet audit report before applying changes unless explicitly instructed to apply.
- **Pull Request workflow**: Configuration updates to `.github/dependabot.yml` are opened via a dedicated branch (`chore/dependabot-daily-actions`) and Pull Request rather than pushing directly to `main`.

## Workflow

1. **Pre-flight**: Verify `gh auth status` succeeds and `pyyaml` (or Python 3) is available.
2. **Dry-Run Fleet Audit**:
   ```bash
   python3 ~/.gemini/skills/github-dependabot-fleet-manager/scripts/fleet_dependabot_audit.py
   ```
   This checks every non-forked, non-archived private and public repository for:
   - Dependabot Vulnerability Alerts (`GET /repos/{owner}/{repo}/vulnerability-alerts`)
   - Dependabot Automated Security Fixes (`GET /repos/{owner}/{repo}/automated-security-fixes`)
   - Presence of `.github/workflows/`
   - Presence and settings of `.github/dependabot.yml` (`github-actions` ecosystem, `schedule.interval: daily`, `open-pull-requests-limit >= 5`)
3. **Apply Remediation (when approved)**:
   ```bash
   python3 ~/.gemini/skills/github-dependabot-fleet-manager/scripts/fleet_dependabot_audit.py --apply
   ```
   Use `--exclude <repo1,repo2>` to skip any repository that should not be modified yet.
