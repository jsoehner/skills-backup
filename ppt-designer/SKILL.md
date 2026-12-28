---
name: ppt-designer
description: "Design and generate professional, multi-plane, themed PowerPoint (.pptx) presentations with rich graphics, crisp recolored icons, aspect-fitted photography, native editable charts and tables, analytical small-print methodology strips, and clickable inline numeric superscript citations linked directly to per-slide hyperlinked footnotes (eliminating separate reference appendix slides). Use whenever the user asks to create, design, or build a PowerPoint deck, executive briefing, consulting presentation, technical architecture deck, pitch deck, or visually rich slide deck from raw notes, markdown, documents, or URLs. Keywords: ppt-designer, powerpoint, pptx, slide deck, presentation, themed slides, consulting deck, executive deck, charts, icons, footnotes, hyperlinks, small print, multi-plane slides."
---

# PPT-Designer — Multi-Plane Themed Presentation Engine

Build natively editable, publication-grade `.pptx` decks that communicate simultaneously across **three information planes** (Executive Scan, Operational Core, and Analytical Small Print) with **inline clickable numeric footnotes** on every evidence slide.

## 1. Progressive Disclosure & Resource Loading Rules

Load supporting files strictly at the phase where they are needed:

- **Before selecting a visual style & template**: Match the document's domain using the **Subject-to-Theme & Template Matrix** in Section 3, then load ONLY the matching starter template from `templates/` ([executive_signature_mix.json](templates/executive_signature_mix.json), [cyber_threat_verdict.json](templates/cyber_threat_verdict.json), [engineering_domain_brief.json](templates/engineering_domain_brief.json), [executive_editorial_brief.json](templates/executive_editorial_brief.json), [strategy_roadmap_deck.json](templates/strategy_roadmap_deck.json), [swimlane_pipeline.json](templates/swimlane_pipeline.json), [hero_banner_pros_cons.json](templates/hero_banner_pros_cons.json), [three_pillar_flow.json](templates/three_pillar_flow.json), or [governance_ecosystem_map.json](templates/governance_ecosystem_map.json)).
- **Before writing `deck_spec.json`**: **MANDATORY — READ ENTIRE FILE**: Read [references/deck_schema.md](references/deck_schema.md) and [references/layouts_and_planes.md](references/layouts_and_planes.md) completely (no line limits). Inspect available themes via `uv run scripts/generate_deck.py --list-themes` and icon slugs in [assets/icons_registry.json](assets/icons_registry.json).
- **Before running final QA**: **MANDATORY — READ ENTIRE FILE**: Read [references/visual_qa_checklist.md](references/visual_qa_checklist.md) completely.
- **Do NOT load** [scripts/generate_deck.py](scripts/generate_deck.py), [scripts/icon_renderer.py](scripts/icon_renderer.py), [scripts/gate_check.py](scripts/gate_check.py), or [scripts/render_preview.py](scripts/render_preview.py) source code into context during normal deck generation; invoke them as CLI black boxes unless debugging an unexpected error.

---

## 2. Architect's Mindset (Pre-Design Inquiry)

Before drafting a single slide, answer these five questions:

1. **Multi-Audience Planes**: What must a C-suite scanner grasp in **3 seconds** (Plane 1), an operator verify in **30 seconds** (Plane 2), and a technical skeptic audit in **2 minutes** (Plane 3 small print + clickable footnotes)?
2. **Assertion Over Topic**: Does every slide title state a falsifiable conclusion (*"Hybrid burst cuts GPU TCO 41%"*) rather than a hollow label (*"Cloud Strategy"*)?
3. **Where Does Text Fail?**: Which slides convey abstract, physical, human, or emotional ideas where a **picture or visual diagram** will resonate faster than bullets?
4. **Evidence & Inline Citations**: Which claims, benchmarks, or stats require numeric `[^n]` citations pointing to live URLs in the slide's bottom footnote bar?
5. **Theme & Rhythm (Multi-Theme Freedom)**: Match themes from [assets/themes.json](assets/themes.json) to the message, and **don't hesitate to mix themes** across slides (`slide.theme` override) or contrast dark headers/heroes with bright semantic light-surface cards (`threat-obsidian` / `editorial-crimson`) when it makes the hierarchy pop. Alternate layouts so no two consecutive slides share the same grid.

---

## 3. Subject-to-Theme, Template & Visual Routing

**Automatically match the visual identity, background color mood, and structural layout to the subject matter** — never reuse the same generic white 4-card template across different domains:

| Subject Matter / Document Type | Default Theme (Background Mood) | Starter Template & Primary Layout | Bespoke Hero Visual Direction |
| :--- | :--- | :--- | :--- |
| **Flagship Multi-Theme Executive Deck (Best Overall)** | Mixed per slide: `quantum-midnight` → `pastel-studio` → `editorial-warm` → `executive-navy` | [templates/executive_signature_mix.json](templates/executive_signature_mix.json) (`gamma_bleed_split` → `pastel_quadrant_cards` → `gamma_bento_showcase` → `workstream_playbook` → `gamma_editorial_pillars`) | Dramatic dark full-bleed opener, airy pastel summaries, warm Bento deep dive, crisp editorial closing |
| **Airy Multi-Slide Playbook / Security Assessment (SlidesPilot Style)** | `pastel-studio` (Pure `#FFFFFF` canvas + borderless sky/mint/cream/lavender cards + `{{two-tone}}` cobalt titles) | `pastel_quadrant_cards` → `dual_pill_list` → `workstream_playbook` → `pastel_checklist_rows` | Large white squircle icon medallions + floating white inner pill rows + generous white margins |
| **Gamma-Style Executive Story / Magazine Visual Deck** | `editorial-warm`, `editorial-crimson`, or `quantum-midnight` (mix per slide!) | `gamma_bleed_split` → `gamma_bento_showcase` → `gamma_editorial_pillars` | Full-bleed edge-to-edge hero art + borderless Bento cards + airy editorial columns |
| **Threat Model, Pentest, Security Audit, Go/No-Go Gate** | `threat-obsidian` (Deep `#0F172A` canvas + mint/amber contrast cards) | [templates/cyber_threat_verdict.json](templates/cyber_threat_verdict.json) (`risk_verdict_split`) | Isometric sandbox/shield/perimeter graphic on obsidian background |
| **Cryptography, AI Infra, Systems Architecture, Engineering Deep Dive** | `quantum-midnight` (Rich `#0B1221` canvas + cyan/emerald/violet glows) | [templates/engineering_domain_brief.json](templates/engineering_domain_brief.json) (`engineering_infographic`) | Translucent geometric tech/lattice/network illustration matching canvas |
| **Executive Risk Reframing, Plain-English Brief, Storytelling** | `editorial-crimson` or `editorial-warm` (Warm tinted ivory + bold crimson/terracotta) | [templates/executive_editorial_brief.json](templates/executive_editorial_brief.json) (`two_column_visual`) | Editorial metaphor illustration or crisp real-world photography |
| **Board Strategy, Roadmap, Financial / KPI Review** | `executive-navy`, `ocean-analytics`, or `emerald-growth` | [templates/strategy_roadmap_deck.json](templates/strategy_roadmap_deck.json) (`kpi_dashboard` / `chart_and_insights` / `process_timeline`) | Subtle geometric cover visual + native editable data charts |
| **CI/CD, DevSecOps, Multi-Stage Automation Flow** | `quantum-midnight` or `dark-cyber` | [templates/swimlane_pipeline.json](templates/swimlane_pipeline.json) (`swimlane_pipeline`) | Two-phase numbered swimlanes with flow arrows |
| **Hardware / Architecture Pros & Cons Trade-Offs** | `dark-cyber` or `executive-navy` | [templates/hero_banner_pros_cons.json](templates/hero_banner_pros_cons.json) (`hero_banner_pros_cons`) | Wide top panoramic hero visual + dual 2×2 pros/cons |
| **3-Stage Technical Lifecycle / Explainer (e.g., Auth, Data)** | `quantum-midnight` or `ocean-analytics` | [templates/three_pillar_flow.json](templates/three_pillar_flow.json) (`three_pillar_flow`) | Three numbered vertical columns with icon cards |
| **Enterprise Governance / Relationship Ecosystem Map** | `consulting-slate` or `executive-navy` | [templates/governance_ecosystem_map.json](templates/governance_ecosystem_map.json) (`governance_ecosystem_map`) | Inputs → 4-Tier Pyramid → Outcomes + Feedback Loop |

```mermaid
flowchart TD
    A[Analyze Content Domain] --> B{Single-Page Brief or Multi-Slide Deck?}
    B -->|Threat Model / Risk Gate| C[threat-obsidian + risk_verdict_split + Hero Graphic]
    B -->|Deep Tech / PQC / Architecture| D[quantum-midnight + engineering_infographic + Hero Graphic]
    B -->|Plain-English Executive Brief| E[editorial-crimson + two_column_visual + Editorial Art]
    B -->|Multi-Slide Strategy / Data| F[Rotate Layouts: cover -> executive_summary -> chart_and_insights -> matrix -> timeline -> closing_cta]
    C & D & E --> G{Bespoke Hero Visual?}
    G -->|No local photo| H[Generate text-free domain art via image-generator matching theme bg]
    G -->|User photo provided| I[Pass local path — auto aspect-fit & rounded crop]
```

---

## 4. Freedom Calibration

| Layer | Freedom | Rule |
| :--- | :--- | :--- |
| **Narrative, Theme, Visual Metaphors, Copy** | **High** | Tailor storytelling, color theme, icon choices, and photo subjects to the audience. |
| **Multi-Plane Density & Small Print** | **Medium** | Include `small_print` on analytical/data slides (scope, `n=`, methodology, caveats); keep titles ≤14 words and bullets ≤15 words. |
| **JSON Schema, `[^n]` Citations, Script Execution** | **Low (Strict)** | Follow [references/deck_schema.md](references/deck_schema.md) exactly. Use `[^n]` syntax for every cited claim. Run `--validate` and visual preview before delivery. |

---

## 5. End-to-End Execution Pipeline

### Phase 1 — Director Outline & Strategy (Kimi-Inspired 5-Second Rule)
1. Ingest user notes, documents, or URLs. Draft a **1-idea-per-slide narrative arc** (*Opening Claim → Focused Evidence Slides → Decision-Oriented Close*). Offload deep narrative prose into `speaker_notes` and technical qualifiers into `small_print` so Plane 1/2 body copy stays under ~165 words per slide.
2. Select a theme slug (`uv run scripts/generate_deck.py --list-themes`, including `morandi-editorial`, `pastel-studio`, `scotia-executive`, `quantum-midnight`, `threat-obsidian`, `editorial-warm`) — or mix themes per slide — and pass `--font Scotia` when building for Scotia audiences.

### Phase 2 — Prepare Visual Assets (Pictures Where Text Won't Resonate)
1. Identify 2–4 high-leverage slides (`cover`, `two_column_visual`, `quote_spotlight`) where imagery elevates comprehension or resonance.
2. Use user-supplied images or generate bespoke, text-free visuals via `image-generator` / `nano-banana-pro`. Do **not** manually crop; `icon_renderer.py` center-crops automatically to exact frame ratios.

### Phase 3 — Author `deck_spec.json` & Compile `.pptx`
1. Write `deck_spec.json` with top-level `"references": {"1": {"label": "...", "url": "https://..."}}` and embed `[^1]`, `[^2]` directly inside claims, bullets, table cells, or `small_print`.
2. Compile and run the automated structural/citation/contrast/bounds gate in one pass:
   ```bash
   python3 scripts/generate_deck.py \
     --input workspace/deck_spec.json \
     --output workspace/presentation.pptx \
     --theme executive-navy \
     --validate
   ```
3. Fix every `[ERROR]` (and address `[WARN]` items such as consecutive identical layouts or over-long titles) before proceeding.

### Phase 4 — Visual Thumbnail QA
1. Render per-slide PNGs and a contact sheet:
   ```bash
   python3 scripts/render_preview.py workspace/presentation.pptx workspace/preview/
   ```
2. Inspect `workspace/preview/contact_sheet.png` (and dense individual slides) using `read_file` against [references/visual_qa_checklist.md](references/visual_qa_checklist.md).
3. If any text wraps awkwardly, collides, or looks unbalanced, tighten the copy in `deck_spec.json`, re-run Phase 3 and Phase 4, and verify clean output.

---

## 6. Critical Anti-Patterns (`NEVER` List)

| Anti-Pattern | Why It Fails | Required Alternative |
| :--- | :--- | :--- |
| **NEVER** append a standalone "References" or "Appendix" slide for citations. | Breaks reader flow; audiences rarely flip to slide 25 to verify a claim made on slide 4. | Embed `[^n]` inline; let `generate_deck.py` render clickable superscripts + per-slide hyperlinked footnote bars. |
| **NEVER** omit `small_print` on slides containing metrics, TCO, or benchmarks. | Leaves technical and executive skeptics questioning scope, sample size, and assumptions. | Populate `small_print` with crisp methodology, baselines, or caveats (Plane 3). |
| **NEVER** use hollow topic titles (*"Architecture"*, *"Results"*, *"Overview"*). | Wastes Plane 1's 3-second scan window. | Write assertion-led action titles stating the core takeaway (*"Decoupled planes isolate business logic from infra churn"*). |
| **NEVER** suffer from "borderitis" (nesting harsh bright-bordered boxes inside boxes with 5–6 clashing rainbow colors). | Makes slides look like cluttered developer wireframes instead of calm, Gamma-grade executive design. | Use **60-30-10 color restraint**, silky gradient canvases, borderless soft-elevated Bento tiles (`gamma_bento_showcase`), full-bleed hero splits (`gamma_bleed_split`), and generous whitespace (`gamma_editorial_pillars`). |
| **NEVER** stretch or crop a 4:3/16:9 hero illustration into an ultra-wide thin banner (>2.2:1). | Slices off the top/bottom of the subject and leaves an unrecognizable zoomed-in strip. | Right- or left-align the full aspect-preserved illustration inside the banner beside executive framing text and metric pills. |
| **NEVER** squeeze a hero graphic into ≤1/3 of the slide width next to oversized text boxes. | Makes the visual feel like an afterthought and leaves hollow vertical voids inside text cards. | Give the hero column ~46–50% of the slide width, size text boxes & font sizes organically to their actual text volume, and balance the hero column vertically with companion `hero_pills` stat/metric tiles. |
| **NEVER** reuse the same white 4-card layout across unrelated topics. | Makes distinct technical, security, and executive topics look indistinguishable and generic. | Match subject matter to a distinct theme (including dark/tinted backgrounds), starter template in `templates/`, and bespoke hero visual. |
| **NEVER** repeat the same layout on two consecutive slides. | Creates visual fatigue and makes multi-plane decks feel templated. | Alternate visual anchors (`engineering_infographic` → `chart_and_insights` → `risk_verdict_split` → `comparison_matrix`). |
| **NEVER** render charts as flat raster images when data is structured. | Destroys native PowerPoint editability for downstream stakeholders. | Use `chart_and_insights` to emit native editable `python-pptx` charts. |
| **NEVER** deliver a `.pptx` without running `--validate` and inspecting `contact_sheet.png`. | Overlong copy or unresolved `[^n]` markers silently degrade slide quality. | Always run `gate_check.py` (via `--validate`) and visually inspect `render_preview.py` output. |
| **NEVER** end with a generic *"Thank You / Questions?"* slide. | Squanders the highest-attention closing moment. | Use `closing_cta` with numbered decisions, owners, timelines, and contact links. |

---

## 7. Error Scenarios & Fallbacks

- **Missing `python-pptx` in system Python**: All scripts embed PEP 723 dependency metadata. Run with `uv run scripts/generate_deck.py ...` (and `uv run scripts/gate_check.py ...` / `uv run scripts/render_preview.py ...`) or install via `pip install python-pptx Pillow lxml`.
- **Unresolved citation (`Slide X: unresolved citation [^n]`)**: Add the missing string key `"n": {"label": "...", "url": "https://..."}` to top-level or slide-level `references` in `deck_spec.json` and re-run `--validate`.
- **Missing local image path**: If a referenced image does not exist, `two_column_visual` falls back gracefully to `visual_fallback_callout`. Always populate `visual_fallback_callout` as a resilient safety net.
- **LibreOffice (`soffice`) lock or missing `pdftoppm` during preview**: If `soffice --headless` fails due to a stale lock profile, run with `HOME=/tmp` (`HOME=/tmp python3 scripts/render_preview.py ...`). If `pdftoppm` is unavailable, rely on `scripts/gate_check.py` bounds/XML validation and notify the user.
- **Long title or card text overflow**: Shorten titles to ≤95 characters, trim bullets to ≤14 words, or move technical qualifiers down into `small_print`.
