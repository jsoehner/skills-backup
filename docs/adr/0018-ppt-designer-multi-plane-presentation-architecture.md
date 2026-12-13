# ADR-0018: `ppt-designer` Multi-Plane Presentation Engine, Subject-Aware Theming, and Inline Hyperlinked Footnotes

- **Status**: Accepted
- **Date**: 2026-12-13
- **Deciders**: Repository Maintainers

## Context

General-purpose `.pptx` generation skills often default to repetitive white 4-column templates, rasterize charts into uneditable images, omit analytical fine print, or relegate citations to a detached appendix slide that readers rarely consult. Furthermore, dark-mode PowerPoint themes frequently suffer from illegible `#0000FF` default hyperlink colors when `<a:hlinkClick>` runs are added via `python-pptx`.

We designed and integrated a self-contained **`ppt-designer`** skill (`ppt-designer/`) combining best-in-class patterns from `hugohe3/ppt-master`, `microsoft/cat-agent-skills`, consulting-deck frameworks, and Gemini visual design benchmarks.

## Decision

1. **Three-Plane Information Architecture**: Every analytical slide separates content into **Plane 1** (Executive 3-second scan: kicker, assertion-led title, verdict/callout, bespoke hero visual), **Plane 2** (Operational 30-second core: icon-anchored cards, native editable charts/tables, contrast matrices, timelines), and **Plane 3** (Analytical 2-minute fine print: compact `small_print` methodology strip + clickable per-slide footnotes).
2. **Subject-to-Theme & Template Auto-Routing**: Added 11 curated themes (`assets/themes.json`, including `quantum-midnight`, `threat-obsidian`, and `editorial-crimson`), 14 native DrawingML layouts (`scripts/generate_deck.py`), and 4 starter templates (`templates/`) so distinct domains automatically receive distinct visual identities and bespoke Nano Banana hero artwork.
3. **Inline Superscript + Compact Numerically Sorted Per-Slide Footnotes**: Inline `[^n]` markers compile to clickable superscript runs (`baseline="30000"`) and populate a compact ~0.24" bottom footnote bar (`CONTENT_BOTTOM = 6.86"`), auto-sorted numerically (`[1] · [2] · ...`), eliminating separate reference appendix slides.
4. **OOXML `<a:hlink>` Dark-Mode Theme Override**: On dark themes (`mode == "dark"`), `generate_deck.py` updates the Slide Master `ppt/theme/theme1.xml` `<a:hlink>` / `<a:folHlink>` scheme colors to `#38BDF8` / `#7DD3FC` so links render with high contrast in both PowerPoint and LibreOffice.
5. **Zero-Setup PEP 723 Execution & QA Gate**: Embedded PEP 723 dependency blocks in `scripts/*.py` for instant `uv run` execution, paired with `scripts/gate_check.py` (WCAG AA contrast, citation resolution, `<a:hlinkClick>` XML verification, canvas bounds) and `scripts/render_preview.py` (LibreOffice + `pdftoppm` contact sheets).

## Architecture Overview

```mermaid
flowchart LR
    A["Source Docs / Notes / URLs"] --> B["Subject-to-Theme & Template Router"]
    B --> C["Bespoke Hero Visual (image-generator)"]
    B --> D["deck_spec.json (3-Plane Spec + [^n] Refs)"]
    C --> E["generate_deck.py (python-pptx + OOXML hlink)"]
    D --> E
    E --> F["gate_check.py (Citations, WCAG AA, Bounds)"]
    F --> G["render_preview.py (LibreOffice + Contact Sheet)"]
    G --> H["Production .pptx Deck"]
```

## Visual Verification Showcases

![Applied PQC Engineering Infographic Showcase](../images/ppt-designer-pqc-showcase.png)

![Atomic TrueAuth Threat Model Verdict Showcase](../images/ppt-designer-trueauth-showcase.png)

## Consequences

- **Positive**: Distinct visual identities per subject domain; fully editable native PowerPoint shapes, charts, and tables; verifiable clickable references directly on each slide; +0.60" extra vertical content space via compact footer geometry.
- **Trade-offs**: Visual thumbnail rendering requires LibreOffice (`soffice`) and `pdftoppm` locally (with `gate_check.py` serving as a resilient headless fallback when unavailable).
