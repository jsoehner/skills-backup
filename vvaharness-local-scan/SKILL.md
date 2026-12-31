---
name: vvaharness-local-scan
description: Run the vvaharness security scanner (Visa Vulnerability Agentic Harness) against a target repo using the local llama.cpp gateway. Use when the user asks to scan code for vulnerabilities, run vvaharness, or set up the vvaharness environment. Covers environment prerequisites, the local-model overlay, safe scan invocation, and expected timing/artifacts.
---

# vvaharness — Local Gateway Scan Runbook

vvaharness is a **released CLI product**. Operate it; never edit files under
`vvaharness/` to make a scan run. Full manual: `AGENTS.md` in the repo root.

## When to use

- User asks to "scan this repo", "run vvaharness", "find vulnerabilities in code".
- User asks to set up / update / re-verify the vvaharness environment.

## Environment (verified 2026-02 on Windows, Pentest2)

| Item | Value |
|---|---|
| Repo | `C:\Users\jsoehner\VisaVulnerabilityAgenticHarness` (origin `visa/visa-vulnerability-agentic-harness`, guardrail: ALLOWED_STANDALONE) |
| Version | 1.6.0 |
| Python/uv | Python 3.11.15, uv 0.12.10 |
| Gateway | llama-server (Llama-GUI) at `http://127.0.0.1:9931/v1`, OpenAI-compatible |
| Model | `unsloth/Qwen4-35B-A3B-GGUF:UD-IQ2_XXS` (only model served; use it) |
| Credentials | `.env` in repo root (git-ignored): `ANTHROPIC_API_KEY` (placeholder) + `OPENAI_API_KEY=local-llama-server` (any non-empty value works for the local server) |
| Overlay | `vvaharness/config/profiles/config.local.yaml` — the only sanctioned file you may add under `vvaharness/`; routes every LLM role to the local gateway |

### Verify the gateway before scanning

```powershell
Invoke-WebRequest http://127.0.0.1:9931/v1/models -UseBasicParsing | Select-Object -ExpandProperty Content
```

If the served model name differs from the overlay's `id`, update the overlay's
model IDs (quoted, because the name contains `:`) or load the expected model
first.

## Run sequence

```powershell
cd C:\Users\jsoehner\VisaVulnerabilityAgenticHarness
uv sync                                   # deps (idempotent)
uv run vvaharness setup                   # expect: 0 blocking issues
uv run vvaharness estimate --repo <target>   # scope preview, no spend
uv run vvaharness scan --repo <target> --stop-after s9
```

- `--stop-after s9` ends after report+SARIF; skips S10 remediation and S11
  validation. **Keep it unless the user explicitly asks for fixes.**
- Never set `EV_API_COLLECTION`; never arm exploit verification unasked.
- Run from the repo root (outside the target) with the overlay auto-applied;
  the tool refuses a `--config` inside a scan target anyway.
## Use from any project folder

The tool is a general-purpose CLI: `--repo` accepts any folder. Verified from
an arbitrary cwd (e.g. `%TEMP%`) with the globally installed binary:

```powershell
vvaharness scan --repo <any-project-folder> --stop-after s9 `
  --config C:\Users\jsoehner\VisaVulnerabilityAgenticHarness\vvaharness\config\profiles\default.yaml
```

Requirements when running from outside the checkout:

1. Global binary installed: `uv tool install .` from the checkout puts
   `vvaharness` on PATH (done 2026-12-10, v1.6.0).
2. `--config` must point into the checkout's `vvaharness/config/profiles/` —
   the `config.local.yaml` overlay loads from the same directory as the chosen
   config, so local-gateway routing applies from anywhere. The overlay is NOT
   part of the global install (it is git-ignored in the checkout).
3. `OPENAI_API_KEY` must resolve: set as a user environment variable
   (`local-llama-server`). The checkout `.env` is only loaded when cwd is the
   repo root.
4. Run from OUTSIDE the target: the tool refuses a `--config` inside a scan
   target and ignores any `config.yaml`/`.env` there, so a hostile repo cannot
   configure its own scan.

## Timing expectations (local model)

- S0 (pattern seed): ~2 s. S1 (pre-process): ~3 s.
- S2+ (agentic LLM stages): **minutes per step**; S2 alone hit its 400 s
  deadline and auto-resumed once). Verified end-to-end: a 2-file target
  completed S0–S9 in **14m 44s** with 4 findings; S2 alone took ~5 min
  (10 LLM calls, ~50k tokens), S8 chain 38 s, S9 SARIF instant.
- **Run scans in a background task with output redirected to a log**, then
  poll the log — a foreground call with a 20-minute timeout will be killed
  mid-scan and write no artifacts.

```powershell
uv run vvaharness scan --repo <target> --stop-after s9 *> <target>\scan.log
# then: Get-Content <target>\scan.log -Tail 25
```

## Outputs
- `<target>/security-scan/*_report.md`, `*_report.sarif`, `findings.json`
- `<target>/security-scan/*_errors.jsonl` — may appear with benign, recovered
  warnings (e.g. `VVAH-E003 response too short` in s1 autoexclude,
  `"recovered": true`); not a failure if the scan exits 0.
- `run_manifest_*.json` in the current directory (repo root when run from there)
- Findings are **triage candidates, not confirmed vulnerabilities** — say so.
- Verified: a 2-file Python target produced 4 correct findings (SQLi, command
  injection, eval code execution, path traversal) with 100% line coverage.

## Failure playbook

1. Read the `✗ scan failed: …` line from the log.
2. `uv run vvaharness doctor` — fix every ✗ (usually a credential or the
   gateway being down).
3. Re-run the same command. Add `VVAHARNESS_DEBUG=1` for a full trace.
4. Still failing with green doctor? Report a bug; attach the traceback from
   `<target>/security-scan/*_errors.jsonl` (check for secrets first).

## Gotchas

- The overlay prints a long `config overlay: … applied` line on every run —
  normal, not an error.
- `setup` warns about unset `GEMINI_API_KEY`/`OPENAI_API_KEY`-style creds for
  profiles you are not using — warnings are fine when the blocking count is 0.
- The overlay's `ownership unverified (non-POSIX platform)` warning is
  informational on Windows.
- `ANTHROPIC_API_KEY` in `.env` is a placeholder; the local overlay routes
  everything to the OpenAI-compatible gateway, so it is never used.