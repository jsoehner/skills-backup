---
name: bom-workflow-migrator
group: devops_security
description: "Audits and modernizes GitHub repositories with legacy SBoM/CBoM workflows by replacing them with the unified jsoehner/jsi-bom-actions@v1.1.0 composite action via GitHub Pull Requests or direct local migration."
---

# BOM Workflow Migrator Skill

An autonomous agent skill that scans GitHub repositories for legacy, fragmented Software & Cryptographic Bill of Materials (SBOM / CBOM) workflows and modernizes them to use `jsoehner/jsi-bom-actions@v1.1.0`.

## Quick Start Commands

```bash
# 1. Audit a single repository (dry-run):
python C:/Users/jsoehner/bom-migrator-agent/migrate_bom_agent.py --repo <repo_name>

# 2. Audit all repositories (dry-run):
python C:/Users/jsoehner/bom-migrator-agent/migrate_bom_agent.py --all-repos

# 3. Create a branch and submit Pull Requests across all repos needing migration:
python C:/Users/jsoehner/bom-migrator-agent/migrate_bom_agent.py --all-repos --apply --create-pr

# 4. Modernize a local repository directory on disk:
python C:/Users/jsoehner/bom-migrator-agent/migrate_bom_agent.py --local-path <path_to_repo> --apply
```

## Migration Highlights
- Replaces legacy multi-step workflows (`anchore/sbom-action`, `cbomkit-action`, external python runners) with a clean composite action call:
  ```yaml
  - name: Run Multi-Language SBOM, CBOM & PQC Governance
    uses: jsoehner/jsi-bom-actions@f392195bb791bc9e7d39023d320f7d07175c2ac4 # v1.1.0
    with:
      target-dir: '.'
      output-dir: 'oss'
      publish-audit-report: 'true'
      comment-pr: 'true'
      upload-artifacts: 'true'
      retention-days: '90'
  ```
- Ensures required GitHub workflow permissions (`contents: write`, `id-token: write`, `pull-requests: write`).
- Configures `.github/dependabot.yml` to automatically bump actions over time.
- Implements the Fork Guardrail to protect against uncoordinated modifications on upstream forks.
