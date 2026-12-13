# ADR-0019: `ppt-designer` v4.1 Visual Craft — Gamma Editorial, SlidesPilot Pastel Studio, Kimi Morandi, Multi-Theme Mixing & Scotia Typography

- **Status**: Accepted
- **Date**: 2026-12-13
- **Deciders**: Repository Maintainers
- **Related**: [ADR-0018](0018-ppt-designer-multi-plane-presentation-architecture.md)

## Context

Following the initial release of `ppt-designer` (ADR-0018), iterative visual testing on real executive documents (*Applied Post-Quantum Cryptography in Software* and *Atomic TrueAuth WebView Threat Model*) and comparative benchmarks against **Gamma.app**, **SlidesPilot**, **Kimi.ai PPT Skills for Agents**, and saved **Gemini Library infographics** exposed four aesthetic limitations:

1. **Box-in-box "borderitis"** and fixed rigid card heights left hollow voids inside text boxes while squeezing hero visuals into skinny 1/3 columns or brutally cropping 4:3 illustrations into ultra-wide thin banners.
2. **Sharp, dated typography** (`Arial` / `Calibri`) clashed with rounded pastel pills and lacked native support for organizational branding (`Scotia`).
3. **Single-theme lock-in** prevented mixing moody dark openers with airy light pastel summaries and warm editorial Bento deep dives in the same deck.
4. **No automated 5-second rule density guardrail** to catch over-stuffed slides before rendering.

## Decision

We upgraded `ppt-designer` to **v4.1** across four cohesive architectural pillars:

1. **Organic Proportions & Aspect-Safe Hero Composition**:
   - Added `_auto_font_size()` and proportional height weighting so cards and pills scale cleanly to their actual text volume (`11.5–16pt` body/headers, capped sleek pill heights).
   - Added `_render_hero_column()` (~46–50% hero width balanced vertically with companion `hero_pills`) and an aspect-ratio safety guard in `icon_renderer.py` (automatically switching from crop to `ImageOps.contain` when aspect mismatch exceeds `1.75×`).
2. **11 New Native Editorial & Infographic Layouts (25 Total)**:
   - **Gamma-Inspired**: `gamma_bleed_split` (edge-to-edge full-bleed hero + borderless canvas), `gamma_bento_showcase` (atmospheric diagonal gradient + borderless soft Bento tiles), `gamma_editorial_pillars` (borderless 3-column layout with oversized `01`/`02`/`03` numerals).
   - **SlidesPilot-Inspired**: `pastel_quadrant_cards`, `dual_pill_list`, `workstream_playbook`, and `pastel_checklist_rows` on a pure white `#FFFFFF` canvas with two-tone `{{accent}}` titles.
   - **Gemini Infographic-Inspired**: `swimlane_pipeline`, `hero_banner_pros_cons` (right/left-aligned uncropped hero banner), `three_pillar_flow`, and `governance_ecosystem_map`.
3. **14 Curated Themes, Multi-Theme Mixing & Corporate `Scotia` Typography**:
   - Added `pastel-studio`, `scotia-executive`, and `morandi-editorial` (Kimi-inspired low-saturation palette), switched sharp `Arial`/`Calibri` defaults to soft `Open Sans`, enabled per-slide `"theme"` switching, and added universal `--font <family>` / `"font": "Scotia"` override.
   - Shipped `templates/executive_signature_mix.json` blending dark full-bleed, airy pastel, warm Bento, and editorial closing slides.
4. **Kimi-Inspired Director Outline & 5-Second Rule QA Gate**:
   - Added a `185`-word body density check in `scripts/gate_check.py` to nudge offloading long prose to `speaker_notes` and technical caveats to `small_print`.

## Visual Architecture & Multi-Theme Flow

```mermaid
flowchart LR
    A["Source Document"] --> B["Director Outline (5-Second Rule)"]
    B --> C["Multi-Theme & Template Selector"]
    C --> D["gamma_bleed_split (quantum-midnight)"]
    D --> E["pastel_quadrant_cards (pastel-studio)"]
    E --> F["gamma_bento_showcase (editorial-warm)"]
    F --> G["workstream_playbook / pastel_checklist_rows"]
    G --> H["gamma_editorial_pillars (executive-navy / scotia-executive)"]
    H --> I["gate_check.py + render_preview.py"]
```

## Visual Verification Showcases

![Executive Signature Mix Multi-Theme Showcase](../images/ppt-designer-signature-mix-showcase.png)

![Pastel Studio SlidesPilot-Inspired Showcase](../images/ppt-designer-pastel-studio-showcase.png)

## Consequences

- **Positive**: Publication-grade visual variety matching Gamma, SlidesPilot, and Kimi aesthetics while retaining 100% native PowerPoint editability, zero AI-image text typos, native `Scotia` corporate font support, and compact clickable per-slide footnotes.
- **Trade-offs**: `render_gradient_bg()` adds `numpy>=1.26.0` to the PEP 723 inline script dependencies of `generate_deck.py` (resolved automatically by `uv run`).
