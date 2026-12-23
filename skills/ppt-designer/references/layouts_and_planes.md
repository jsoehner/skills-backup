# Multi-Plane Information Architecture & Layout Selection Guide

## The Three-Plane Information Model

Great professional decks serve **mixed audiences simultaneously** (C-suite scanners, managers, and technical skeptics) without dumbing down the content or turning slides into walls of prose. Design every analytical slide across three distinct visual planes:

| Plane | Audience | Reading Time | Visual Treatment | Content Elements |
| :--- | :--- | :--- | :--- | :--- |
| **Plane 1: Executive Scan** | Executives, Sponsors, Visual Learners | 3 seconds | Large bold type (22–26pt), high contrast, accent color, hero visual/icon | Kicker tag, **Assertion-Led Action Title**, Hero KPI / Callout Banner, Photo/Chart |
| **Plane 2: Operational Core** | Managers, Product, Strategy | 30 seconds | Structured cards, native charts, clean matrices, 11–13pt crisp body | Icon-anchored headings, concise bullets (≤14 words), data-labeled charts, comparison tables |
| **Plane 3: Analytical "Small Print"** | Engineers, Auditors, Analysts, Skeptics | 2+ minutes | Crisp 7.5–8.5pt muted text separated by subtle hairline rule | Methodology, sample size (`n=`), TCO assumptions, hardware baselines, caveats, **inline `[^n]` clickable superscripts & per-slide hyperlinked footnote bar** |

### Why Small Print + Per-Slide Hyperlinked Footnotes Beat Appendix Slides
- **Zero context-switching**: Readers who trust the headline skip the bottom 0.6 inches effortlessly; skeptics immediately verify the methodology and click the hyperlinked footnote right on the slide.
- **No dead appendix bloat**: Citations live where the claim is made, preserving narrative flow and keeping deck length tight.
- **Dual-clickable references**: Both the inline superscript `¹` AND the bottom footnote `[1] Source Title` carry the live URL hyperlink.

---

## Layout Selection Matrix

| Information Goal | Recommended Layout | When to Prefer Over Alternatives |
| :--- | :--- | :--- |
| Deck opening & framing | `cover` | Always Slide 1. Add a real hero image when visual emotion matters. |
| Narrative chapter break | `section_divider` | Decks ≥ 8 slides; resets cognitive load between acts. |
| Top-level synthesis / 3–4 strategic pillars | `executive_summary` | Slide 2 ("BLUF") or board summary combining governing insight + KPIs. |
| Concept where text alone may not resonate | `two_column_visual` | Pair an evocative photo, diagram, or visual metaphor (58%) with icon-led points (42%). |
| Quantitative trend, comparison, or share | `chart_and_insights` | Always prefer native editable charts (`column`, `bar`, `line`, `pie`, `doughnut`, `stacked_*`) over text lists of numbers. |
| Scorecard / health / ROI snapshot | `kpi_dashboard` | 3–4 headline metrics with positive/negative deltas + bottom synthesis. |
| Multi-option evaluation or feature matrix | `comparison_matrix` | 3–5 columns with a visually highlighted recommended column. |
| Phased plan, lifecycle, or customer journey | `process_timeline` | 3–5 sequential milestones with phase chips and deliverables. |
| Taxonomy, controls, or 4–6 parallel themes | `multi_card_grid` | Structured 2×2 or 3×2 cards with per-card technical fine print. |
| System stack, platform, or layered model | `architecture_layers` | 3–5 horizontal tiers + vertical cross-cutting governance pillar. |
| Voice of customer, case study, human proof | `quote_spotlight` | Breaks analytical rhythm with human resonance + supporting stat. |
| Decisions, owners, timeline, CTA | `closing_cta` | Final slide. Never end with a generic "Thank You / Questions?" slide. |

---

## Visual Rhythm & Image Strategy
1. **Never repeat the same layout twice in a row** (except rare multi-part data deep dives). Alternate visual anchors: *Executive Summary → Chart → Visual Split → Matrix → Architecture → Timeline*.
2. **Pictures where text doesn't resonate**: For abstract concepts (culture, field operations, user friction, physical infrastructure, brand vision), supply a real photo or generate a tailored visual via `image-generator` / `nano-banana-pro` and place it in `two_column_visual`, `cover`, or `quote_spotlight`. The engine automatically center-crops to match the frame's aspect ratio (zero stretching).
3. **Icon discipline**: Pick distinct semantic icons from `assets/icons_registry.json` (e.g., `shield`, `zap`, `database`, `compass`) rather than repeating `check` on every card.
4. **Density budget per slide**:
   - Action Title: ≤ 14 words (max 2 lines)
   - Bullets per card/column: 2–4 bullets, ≤ 15 words each
   - Small Print band: 1–2 concise lines (≤ 32 words)
   - Footnotes per slide: 1–4 cited references (automatically truncated cleanly if labels are long)
