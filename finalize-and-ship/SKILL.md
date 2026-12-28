---
name: finalize-and-ship
description: End-to-end wrap-up workflow triggered by the key phrase "finalize and ship". Always runs fork guardrail checks, updates documentation and key design decisions (ADRs), enriches FAQs with answers, adds visual imagery and Mermaid diagrams where appropriate, crafts a comprehensive commit message listing all steps taken since the last commit, and pushes all changed files to GitHub.
---

# Finalize and Ship Workflow

Triggered whenever the user says **"finalize and ship"** (case-insensitive). Executes a complete, deterministic wrap-up pipeline so every pushed milestone leaves the repository documented, visual, auditable, and clean.

## Sequential Execution Protocol

### Step 1: Pre-Flight, Fork Guardrail & Change Inventory
1. **Fork Guardrail (Mandatory)**:
   ```bash
   python3 ~/memory_system/check_fork_guardrail.py .
   ```
   - Per `okf:forked_repository_governance_and_upstream_sync_policy`, if the repo is an active fork (`BLOCKED`), **HALT** before committing or pushing to the fork's default branch and report the block to the user.
2. **Audit Changes Since Last Commit**:
   ```bash
   git log -1 --stat
   git status --short
   git diff --stat
   ```
   - Build a complete inventory of all code, configuration, infrastructure, and operational steps taken since the last commit so nothing is omitted from documentation or the commit message.

### Step 2: Update Documentation & Key Design Decisions
1. Update `README.md` and any affected guides under `docs/` so setup instructions, architecture summaries, usage examples, and configuration tables match the current codebase.
2. Capture significant architectural or design choices in `docs/adr/` (or the repo's existing design-decisions document).
   - Follow `okf:readme_adr_progressive_disclosure_standard`: keep `README.md` concise with the Last-4 ADRs table linking to `docs/adr/README.md` when ADRs are used.

### Step 3: Enrich Frequently Asked Questions (FAQ)
1. Locate `docs/FAQ.md` (or the FAQ section in `README.md` / `docs/`). Create `docs/FAQ.md` and link it from `README.md` if none exists and the project benefits from one.
2. Add or refine Q&A entries covering:
   - New capabilities or behavioral changes introduced since the last commit.
   - Common setup, troubleshooting, or configuration questions surfaced during the session.
   - Rationale behind non-obvious design tradeoffs.

### Step 4: Provide Visual Imagery & Mermaid Diagrams
1. **Visual Imagery**:
   - Where visual assets strengthen comprehension (e.g., hero banner, system overview graphic, feature visual, or UI screenshot), generate or update imagery (using `image-generator` / `nano-banana-pro` or captured screenshots), save under `docs/images/`, and embed with descriptive alt text in the relevant Markdown docs.
2. **Mermaid Diagrams**:
   - Add or update Mermaid diagrams (`flowchart`, `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`, `classDiagram`) wherever architecture, request flows, state machines, or pipelines are easier to understand visually.
   - Quote labels containing special characters like parentheses or brackets to avoid Mermaid syntax errors.

### Step 5: Craft Comprehensive Commit Message
1. Write a clear Conventional Commits header summarizing the milestone (e.g., `feat(scope): ...` or `docs(scope): ...`).
2. In the commit body, include a complete, structured list of **all steps taken since the last commit was created/updated**, covering:
   - Code, configuration, and test changes
   - Documentation and key design decision (ADR) updates
   - FAQ additions/enrichments
   - Visual imagery and Mermaid diagrams added or updated
   - Verification checks performed

### Step 6: Hygiene Check, Commit & Push to GitHub
1. **Secret & File Hygiene Check**:
   - Inspect `git status` and `git diff --cached` to confirm no `.env`, private keys, credentials, database files, or LAN-only local configs are staged.
2. **Commit & Push**:
   - Stage all intended changed and newly created files (`git add ...`).
   - Commit with the full multi-line commit message.
   - Push to the configured GitHub remote (`git push` or `git push -u origin <branch>`).
3. **Final Summary**:
   - Report the commit hash, pushed branch/remote, updated docs/ADRs/FAQs, added imagery/diagrams, and any verification notes.
