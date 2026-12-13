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

### Do I need to manually install `python-pptx` or `Pillow`?
No. All scripts in `ppt-designer/scripts/` embed PEP 723 dependency metadata, so running `uv run ppt-designer/scripts/generate_deck.py ...` resolves `python-pptx`, `Pillow`, and `lxml` automatically.

### What if LibreOffice (`soffice`) hangs or locks during `render_preview.py`?
Run with an isolated profile directory:
```bash
HOME=/tmp uv run ppt-designer/scripts/render_preview.py deck.pptx preview_out/
```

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
