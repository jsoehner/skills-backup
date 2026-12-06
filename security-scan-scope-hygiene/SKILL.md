---
name: security-scan-scope-hygiene
description: Configure and proactively fix security-scanning scope exclusions across GitHub repositories so supporting CI/CD scripts, custom GitHub Actions, SBOM/CBOM helpers, and prior scan outputs are deterministically excluded from application SAST and agentic audits (Piolium, VVAH, Semgrep, CodeQL, Trivy) while keeping secret scanning (Gitleaks) active. Use when onboarding a repo, when scanners waste tokens or flag false positives on CI/scanning scripts in `scripts/` or `.github/actions/`, or before running Piolium/VVAH scans.
---

# Security Scan Scope Hygiene

Deterministically exclude non-runtime CI/CD tooling, custom GitHub Actions, SBOM/CBOM helper scripts, and generated scan artifacts from application security scans — even when supporting scripts share a `scripts/` directory with application code or when a scanner (such as **Piolium**) does not natively read `.gitignore` / `.scanignore`.

---

## Core Strategy

1. **Externalize when possible**: Move reusable custom GitHub Actions and scanning helpers (`analyze_cbom.py`, `scan_crypto_ast.py`, etc.) into a dedicated reusable action repository (e.g., `owner/sbom-cbom-workflow`) pinned by full commit SHA. They never exist on disk in application repos, so no scanner can spend tokens on them.
2. **Single Source of Truth (`.scanignore`)**: For repo-local custom actions (`.github/actions/`), CI helpers (`.github/scripts/`), or mixed `scripts/` directories, maintain one canonical `.scanignore` file at the repository root.
3. **Hard Exclusion for Piolium (Filtered Staging Copy)**: Because Piolium's `candidate-scan.ts` uses a hardcoded `SKIP_DIRS` set and ignores `.gitignore`/`.semgrepignore`, run Piolium against a filtered temporary staging copy with all `.scanignore` paths physically stripped (`scripts/run_piolium_scoped.py`).
4. **Keep Secret & Supply-Chain Scanning Active**: Never exclude `.github/workflows/`, `.github/actions/`, or `scripts/` from **Gitleaks** secret scanning or GitHub Actions security linters (`zizmor`, `actionlint`).

---

## Proactive Setup & Fix Workflow

### Step 1: Audit and Generate Exclusions (Dry-Run First)
Run the bundled self-contained setup script [`scripts/setup_scan_scope.py`](scripts/setup_scan_scope.py) against any repository:

```bash
python3 scripts/setup_scan_scope.py --repo /path/to/repo --dry-run
```

It proactively detects:
- Custom GitHub Actions under `.github/actions/`
- CI/scanner helper scripts under `.github/scripts/` or mixed inside `scripts/` (e.g., `*cbom*`, `*sbom*`, `*crypto_ast*`, `*trivy*`, `*semgrep*`, `*gitleaks*`, `*guardrail*`, `*audit*`)
- Generated scan output directories (`security-scan/`, `security-remediation/`, `piolium/`, `.vvaharness/`)

Apply the configuration:
```bash
python3 scripts/setup_scan_scope.py --repo /path/to/repo --apply
```

Add repo-specific exclusions when needed:
```bash
python3 scripts/setup_scan_scope.py --repo /path/to/repo --apply \
  --extra-exclude "scripts/custom_release_helper.py" \
  --extra-exclude "tools/ci/"
```

**What `--apply` creates/updates idempotently:**
- `.scanignore` — canonical exclusion list (preserves any custom entries already present)
- `.semgrepignore` — synced with `.scanignore`
- `piolium/KNOWLEDGE-BASE.md` — documents excluded CI/custom-action paths as offline tooling outside the application attack surface
- `.gitignore` — ensures generated scan artifacts (`security-scan/`, `security-remediation/`, `piolium/`, `.vvaharness/`) are ignored
- Prints ready-to-paste snippets for **VVAH** (`config.local.yaml` `step1.exclude_dirs` / `exclude_globs`), **CodeQL** (`paths-ignore`), and **Trivy** (`--skip-dirs`).

### Step 2: Run Piolium Against a Filtered Staging Copy
Use [`scripts/run_piolium_scoped.py`](scripts/run_piolium_scoped.py) to guarantee Piolium never reads or spends tokens on `.scanignore` paths:

```bash
# Default provider configured in ~/.piolium
python3 scripts/run_piolium_scoped.py --repo /path/to/repo --mode lite

# Forced 100% local llama.cpp slot (prevents OpenRouter/cloud sub-agent hijacks)
python3 scripts/run_piolium_scoped.py \
  --repo /path/to/repo \
  --mode lite \
  --local-url http://127.0.0.1:9931/v1 \
  --model gemma-4-12b-it-Q6_K
```

How the wrapper guarantees clean, local-safe execution:
- Copies the repo into an isolated temp staging directory (skipping `.git`, `node_modules`, symlinks outside repo, and every pattern in `.scanignore`).
- On Windows, invokes `pi-launcher.js` directly with `stdin=subprocess.DEVNULL` (prevents `piolium.mjs` `pi: not found` and PowerShell stdin hangs).
- When `--local-url` is provided, creates an ephemeral local-only `--agent-dir` with empty `auth.json` (`{}`) and unsets cloud API key env vars (`OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, etc.) so Piolium's `resolveAgentModel()` falls back to `llama-cpp` for every sub-agent.
- Copies `<staging>/piolium/` results back to `<repo>/piolium/` and deletes the temporary staging directory.

---

## Scanner Matrix

| Scanner | Exclusion Mechanism | Notes |
|---|---|---|
| **Piolium** | `scripts/run_piolium_scoped.py` (filtered staging copy) + `piolium/KNOWLEDGE-BASE.md` | Hard filesystem strip is required because `candidate-scan.ts` only checks hardcoded `SKIP_DIRS`. |
| **VVAH** | `.gitignore` + `step1.exclude_dirs` / `step1.exclude_globs` in `config.local.yaml` | Respects `.gitignore` natively since v1.6.0; also runs `step1.auto_exclude`. |
| **Semgrep** | `.semgrepignore` | Identical syntax to `.scanignore`. |
| **CodeQL** | `.github/codeql/codeql-config.yml` (`paths-ignore`) | Reference via `config-file:` in `github/codeql-action/init`. |
| **Trivy** | `--skip-dirs` / `trivy.yaml` | Exclude generated scan output dirs and offline CI scripts. |
| **Gitleaks** | `.gitleaks.toml` allowlist (outputs/fixtures only) | **Keep** `.github/actions/`, `.github/workflows/`, and `scripts/` scanned for real secrets. |
