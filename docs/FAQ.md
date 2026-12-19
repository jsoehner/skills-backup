# Frequently Asked Questions (FAQ)

## `ppt-designer` Skill

### How does `ppt-designer` choose different layouts and color schemes automatically?
`ppt-designer` includes a **Subject-to-Theme & Template Auto-Routing Matrix** in [ppt-designer/SKILL.md](../ppt-designer/SKILL.md) backed by 11 themes (`ppt-designer/assets/themes.json`), 14 native layouts, and 4 starter blueprints under `ppt-designer/templates/`:
- **Threat Models & Security Gates** → `threat-obsidian` + `risk_verdict_split` (semantic mint/amber contrast cards + Verdict banner + *"The Real Decision"* bar)
- **Cryptography, AI & Systems Engineering** → `quantum-midnight` + `engineering_infographic` (5-step top ribbon + bespoke hero graphic + stacked insight cards + runtime floors strip)
- **Executive Storytelling & Plain-English Risk Briefs** → `editorial-crimson` / `editorial-warm` + `two_column_visual`
- **Strategy, KPIs & Roadmaps** → `executive-navy` / `ocean-analytics` / `emerald-growth` + rotating `kpi_dashboard`, `chart_and_insights`, `comparison_matrix`, and `process_timeline` layouts

### How do inline numeric footnotes work without a separate Appendix slide?
Define references once in the top-level `"references"` object of `deck_spec.json` (`{"1": {"label": "NIST IR 8547 (2026)", "url": "https://..."}}`) and embed `[^1]`, `[^2]` anywhere in titles, bullets, tables, or `small_print`. `scripts/generate_deck.py` automatically:
1. Renders each `[^n]` as a **clickable superscript** (`baseline="30000"`).
2. Populates an ultra-compact (~0.24" tall), numerically sorted **per-slide hyperlinked footnote bar** along the bottom margin (`[1] Label · [2] Label ...`).
3. Overrides the Slide Master `<a:hlink>` XML color to `#38BDF8` on dark themes so links stay crisp and legible in PowerPoint and LibreOffice.

### How do I use my organization's corporate font (such as `Scotia`)?
Pass `--font Scotia` on the CLI or set `"font": "Scotia"` at the deck or slide level in `deck_spec.json` (or use the built-in `scotia-executive` theme). Every text run, pill box, small-print strip, and footnote is tagged with `typeface="Scotia"` in the OOXML so PowerPoint renders it natively on corporate workstations. For native Linux LibreOffice preview rendering, copy `Scotia*.ttf` into `~/.local/share/fonts/` and run `fc-cache -f`.

### Can a single presentation mix multiple themes and visual styles?
Yes. Set `"theme"` on any individual slide inside `slides[]` (e.g., `quantum-midnight` for a dramatic full-bleed opener, `pastel-studio` for airy summary/workstream slides, `editorial-warm` for a Bento deep dive, and `executive-navy` or `morandi-editorial` for the closing playbook). See `ppt-designer/templates/executive_signature_mix.json` for a ready-to-use multi-theme blueprint.

### How does `ppt-designer` prevent cropped hero graphics and overcrowded text boxes?
- **Aspect-Crop Safety Guard**: `icon_renderer.py` automatically switches from center-crop to aspect-preserving `contain` when target/source aspect ratios differ by more than `1.75×`, and `hero_banner_pros_cons` aligns full uncropped illustrations cleanly beside framing copy and metric pills.
- **Organic Sizing & 5-Second Rule Gate**: Cards and pills auto-scale typography (`_auto_font_size`) to fill containers cleanly without hollow voids, and `gate_check.py` warns when any slide exceeds 185 Plane 1/2 body words so deep prose is offloaded to `speaker_notes` or `small_print`.

### Do I need to manually install `python-pptx` or `Pillow`?
No. All scripts in `ppt-designer/scripts/` embed PEP 723 dependency metadata, so running `uv run ppt-designer/scripts/generate_deck.py ...` resolves `python-pptx`, `Pillow`, and `lxml` automatically.

### What if LibreOffice (`soffice`) hangs or locks during `render_preview.py`?
Run with an isolated profile directory:
```bash
HOME=/tmp uv run ppt-designer/scripts/render_preview.py deck.pptx preview_out/
```

## `bitwarden-cli` Skill

### How can an AI agent use my Bitwarden secrets without me pasting them in chat?
Unlock Bitwarden in your own terminal and write the raw session key to your RAM-backed runtime directory (`chmod 600`, auto-cleared on reboot):
```bash
install -m 600 /dev/null "/run/user/$(id -u)/bw_session" && bw unlock --raw > "/run/user/$(id -u)/bw_session"
```
The agent reads the session file inside a subshell and injects fetched credentials directly into the target command's environment (`TARGET_SECRET="$(BW_SESSION="$(cat ...)" bw get password "<item>")" <cmd>`) without printing either the session key or the secret value.

### Why does `export BW_SESSION="..."` in my terminal not carry over to agent commands?
Each agent tool invocation runs in a fresh, isolated subshell, so environment variables exported in a separate interactive terminal are not inherited. Storing the session token in `/run/user/$(id -u)/bw_session` (`tmpfs`, `chmod 600`) bridges subshells without writing secrets to disk or Git.

### What should I do if I accidentally paste `BW_SESSION` into chat?
Treat it as exposed in the conversation history: immediately run `bw lock` to invalidate the session, then generate a fresh session locally with `bw unlock --raw > "/run/user/$(id -u)/bw_session"` without pasting the new token.

### When should I use Bitwarden Secrets Manager (`bws`) instead of `bw`?
Whenever you want least-privilege isolation. An unlocked `bw` session can access your full personal vault, whereas `bws` lets you scope a read-only Machine Account to a single project and specific secret IDs.

## Repository & Deployment

### How do I deploy newly added skills like `ppt-designer` to my local AI clients?
Run the cross-client restore script from the repository root:
```bash
./setup.sh --client gemini
./setup.sh --client claude
./setup.sh --client pi
```

### How are ADRs and the README catalog kept in sync?
Run `python3 scripts/update_readme.py`. It regenerates all `categories/*.md` indices and updates `README.md` with the latest 4 Architecture Decision Records linking to [docs/adr/README.md](adr/README.md).
