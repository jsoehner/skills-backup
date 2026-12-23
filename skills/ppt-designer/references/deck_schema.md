# PPT-Designer Deck JSON Specification (`deck_spec.json`)

Use this schema to author the JSON specification passed to `scripts/generate_deck.py`.

## Top-Level Structure

```json
{
  "title": "Deck Title",
  "subtitle": "Optional Subtitle",
  "theme": "executive-navy",
  "aspect_ratio": "16:9",
  "author": "Organization / Author",
  "date": "December 2026",
  "footer_brand": "Confidential | Enterprise Architecture",
  "references": {
    "1": {
      "label": "Gartner Cloud Strategy Report 2026",
      "url": "https://www.gartner.com/example-cloud-2026"
    },
    "2": {
      "label": "NIST SP 800-207 Zero Trust Architecture",
      "url": "https://csrc.nist.gov/publications/detail/sp/800-207/final"
    }
  },
  "slides": [ ]
}
```

### Reference & Hyperlinked Footnote Mechanics
- Define references once in the top-level `"references"` dictionary keyed by string integers (`"1"`, `"2"`, ...), OR override/extend per slide with a slide-level `"references"` dictionary.
- Inside **any** text field (`title`, `subtitle`, `callout`, `bullets`, `cards[].body`, `cards[].small_print`, `small_print`, `table.rows`, `quote`, `layers[].detail`), embed inline numeric markers using `[^1]`, `[^2]`, etc.
- The generator automatically:
  1. Converts `[^n]` into a **superscript numeric run** (`baseline="30000"`) colored with the theme's `accent` color and attached to a clickable hyperlink (`run.hyperlink.address = url`).
  2. Collects every `[^n]` cited on that slide (in order of appearance) and renders a **per-slide Footnote Bar** along the bottom margin (`[1] Label  ·  [2] Label`) where each footnote entry is ALSO a clickable hyperlink to its URL.
  3. **No separate appendix slide is generated.** Readers click references directly on the slide where the claim appears.

---

## Common Slide Fields (All Layouts)

| Field | Type | Required | Plane | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `layout` | string | Yes | All | One of the 12 layout slugs below. |
| `kicker` | string | No | Plane 1 | Short uppercase category tag above the title (e.g. `EXECUTIVE BRIEF`). |
| `title` | string | Yes | Plane 1 | **Assertion-led action title** (max ~14 words; states the takeaway, not just the topic). |
| `subtitle` | string | No | Plane 1 | Supporting context line beneath the title. |
| `small_print` | string | No | Plane 3 | Analytical fine print: methodology, scope, assumptions, caveats, or technical specs (rendered at 8pt muted with hairline top rule). Supports `[^n]` links. |
| `speaker_notes` | string | No | Presenter | Detailed talking points stored in PowerPoint speaker notes. |
| `references` | object | No | Plane 3 | Optional slide-local reference overrides/additions (`{"9": {"label": "...", "url": "..."}}`). |

---

## Layout-Specific Schemas (12 Layouts)

### 1. `cover`
```json
{
  "layout": "cover",
  "kicker": "STRATEGIC BRIEFING",
  "title": "Modernizing Enterprise Data Platforms",
  "subtitle": "A Three-Plane Architecture for Executive, Operational, and Engineering Alignment",
  "meta": "Prepared by Architecture Office  |  Q4 2026",
  "image": "optional/path/to/hero.jpg",
  "small_print": "Classification: Internal Strategy Draft. Metrics reflect FY26 audited baselines[^1]."
}
```

### 2. `section_divider`
```json
{
  "layout": "section_divider",
  "section_number": "02",
  "kicker": "PART TWO",
  "title": "Architecture & Implementation Blueprint",
  "subtitle": "Translating strategic pillars into resilient cloud-native controls",
  "icon": "layers"
}
```

### 3. `executive_summary`
```json
{
  "layout": "executive_summary",
  "kicker": "EXECUTIVE SUMMARY",
  "title": "Unified governance cuts audit cycles by 62% while improving release velocity[^1]",
  "callout": {
    "icon": "lightbulb",
    "label": "GOVERNING INSIGHT",
    "text": "Treating security and telemetry as shared platform primitives eliminates 140+ hours/quarter of manual compliance sign-offs."
  },
  "pillars": [
    {
      "icon": "shield",
      "metric": "62%",
      "title": "Faster Audit Readiness",
      "bullets": ["Automated SBOM/CBOM evidence collection[^2]", "Continuous policy-as-code enforcement"],
      "small_print": "Measured across 18 tier-1 services over 2 quarters."
    }
  ],
  "small_print": "Methodology: Pre/post deployment telemetry from Jan–Sep 2026 across production clusters[^1][^2]."
}
```
*(Supports 2–4 `pillars`.)*

### 4. `two_column_visual`
```json
{
  "layout": "two_column_visual",
  "kicker": "VISUAL CONTEXT",
  "title": "Edge inference brings real-time anomaly detection directly to plant floors",
  "visual_side": "right",
  "image": "path/to/visual.png",
  "image_caption": "Figure 1: Sub-15ms inference loop at regional edge gateways[^2].",
  "visual_fallback_callout": {
    "icon": "cpu",
    "headline": "< 15 ms",
    "subtext": "End-to-end edge inference latency"
  },
  "points": [
    {
      "icon": "zap",
      "heading": "Zero Round-Trip Dependency",
      "body": "Local ONNX runtimes evaluate sensor streams even during WAN outages[^2]."
    }
  ],
  "small_print": "Hardware baseline: Industrial ARM64 edge nodes (16GB RAM, INT8 quantized models)."
}
```
*(If `image` is omitted or missing, renders a crisp themed visual graphic panel using `visual_fallback_callout`.)*

### 5. `chart_and_insights`
```json
{
  "layout": "chart_and_insights",
  "kicker": "PERFORMANCE TELEMETRY",
  "title": "Unit compute cost fell 41% after migrating batch jobs to spot-aware pools[^1]",
  "chart": {
    "type": "column",
    "title": "Monthly Compute Spend ($K)",
    "categories": ["Q1", "Q2", "Q3", "Q4"],
    "series": [
      {"name": "Legacy Dedicated", "values": [142, 138, 135, 131]},
      {"name": "Spot-Aware Pool", "values": [142, 112, 91, 84]}
    ],
    "show_data_labels": true,
    "number_format": "$#,##0"
  },
  "highlight": {
    "icon": "trend_down",
    "metric": "-41%",
    "label": "Annualized infrastructure run-rate reduction"
  },
  "insights": [
    "Automated checkpointing recovers 99.4% of preempted tasks within 12 seconds.",
    "Reserved capacity baseline covers deterministic SLA workloads[^1]."
  ],
  "small_print": "Excludes one-time migration engineering ($48K amortized over 12 months); AWS us-east-1 list pricing."
}
```
*(Supported `chart.type`: `column`, `bar`, `line`, `pie`, `doughnut`, `stacked_column`, `stacked_bar`.)*

### 6. `kpi_dashboard`
```json
{
  "layout": "kpi_dashboard",
  "kicker": "KEY METRICS",
  "title": "All four operational resilience targets exceeded FY26 thresholds[^1]",
  "kpis": [
    {
      "icon": "clock",
      "value": "99.97%",
      "label": "Platform Availability",
      "delta": "+0.07% vs SLA",
      "status": "positive",
      "detail": "Zero Sev-1 outages across 4 consecutive quarters."
    }
  ],
  "synthesis": {
    "icon": "target",
    "title": "Executive Takeaway",
    "body": "Multi-region active-active failover eliminated single-zone blast radius while cutting mean recovery time to 4.2 minutes[^2]."
  },
  "small_print": "SLA window: 24x7x365 excluding pre-announced 15-minute schema maintenance windows."
}
```
*(Supports 3–4 `kpis`; `status` is `positive`, `warning`, `negative`, or `neutral`.)*

### 7. `comparison_matrix`
```json
{
  "layout": "comparison_matrix",
  "kicker": "TRADE-OFF ANALYSIS",
  "title": "Hybrid deployment balances data sovereignty with elastic AI throughput[^2]",
  "headers": ["Dimension", "Public Cloud Only", "On-Premises Only", "Hybrid (Recommended)"],
  "rows": [
    ["Data Residency", "Region-locked", "Full physical control", "PII local; burst anonymized[^2]"],
    ["Peak Elasticity", "Instant scale", "6-month procurement", "Auto-burst within 90s"]
  ],
  "highlight_column": 3,
  "callout_note": {
    "icon": "award",
    "title": "Decision Rationale",
    "body": "Hybrid satisfies EU/US sovereignty mandates while avoiding $2.4M upfront GPU CapEx[^1]."
  },
  "small_print": "TCO modeled over 36 months at 68% average GPU utilization; power/cooling estimated at $0.11/kWh."
}
```

### 8. `process_timeline`
```json
{
  "layout": "process_timeline",
  "kicker": "IMPLEMENTATION ROADMAP",
  "title": "Four-phase rollout delivers production value within 16 weeks",
  "steps": [
    {
      "phase": "PHASE 1 · WKS 1–4",
      "icon": "compass",
      "title": "Baseline & Guardrails",
      "bullets": ["Inventory APIs & schemas", "Deploy policy-as-code gates[^2]"],
      "deliverable": "Signed ADR & Risk Register"
    }
  ],
  "small_print": "Critical path assumes security review sign-off by Week 3 and dedicated SRE allocation (1.5 FTE)."
}
```
*(Supports 3–5 `steps`.)*

### 9. `multi_card_grid`
```json
{
  "layout": "multi_card_grid",
  "kicker": "CAPABILITY MATRIX",
  "title": "Six modular controls protect every stage of the software supply chain[^2]",
  "columns": 3,
  "cards": [
    {
      "icon": "lock",
      "badge": "PRE-COMMIT",
      "title": "Secret & Policy Scanning",
      "body": "Blocks leaked credentials and unpinned CI actions before merge.",
      "small_print": "Latency: <1.2s local hook; Gitleaks + Semgrep ruleset v4.2."
    }
  ],
  "small_print": "Controls map directly to NIST SSDF PW.4 and SLSA Build Level 3 requirements[^2]."
}
```
*(Supports 4 or 6 `cards` with `columns`: 2 or 3.)*

### 10. `architecture_layers`
```json
{
  "layout": "architecture_layers",
  "kicker": "REFERENCE ARCHITECTURE",
  "title": "Four decoupled planes isolate business logic from infrastructure churn",
  "layers": [
    {
      "icon": "users",
      "name": "Experience Plane",
      "components": ["Web Portal", "CLI", "Partner APIs"],
      "detail": "Role-aware interfaces with unified OIDC SSO[^2]"
    }
  ],
  "side_pillar": {
    "icon": "shield",
    "title": "Cross-Cutting Governance",
    "items": ["mTLS Service Mesh", "OpenTelemetry Tracing", "Immutable Audit Log", "Automated SBOM/CBOM"]
  },
  "small_print": "All inter-plane RPCs enforce TLS 1.3 + hybrid ML-KEM-768 key exchange where supported."
}
```
*(Supports 3–5 `layers`.)*

### 11. `quote_spotlight`
```json
{
  "layout": "quote_spotlight",
  "kicker": "STAKEHOLDER PERSPECTIVE",
  "title": "Field teams adopted the new workflow without formal retraining",
  "quote": "For the first time, executives see the headline risk in three seconds while engineers click straight through to the exact telemetry and CVE proof.",
  "attribution": "VP of Platform Engineering",
  "attribution_detail": "Global Financial Services Customer · 4,200 Developers[^1]",
  "image": "optional/path/to/photo.jpg",
  "supporting_stat": {
    "value": "94%",
    "label": "Weekly active adoption within 30 days"
  },
  "small_print": "Source: Post-deployment survey (n=312 respondents, 78% response rate) conducted Q3 2026[^1]."
}
```

### 12. `closing_cta`
```json
{
  "layout": "closing_cta",
  "kicker": "NEXT STEPS",
  "title": "Approve Phase 1 funding to initiate pilot rollout next Monday",
  "actions": [
    {
      "icon": "check",
      "owner": "Architecture Board",
      "timeline": "This Week",
      "title": "Ratify Reference Architecture",
      "detail": "Approve hybrid boundary and data classification policy[^2]."
    }
  ],
  "contact": {
    "headline": "Program Contact & Artifacts",
    "details": "Architecture Office · arch-team@example.com · Wiki: https://internal.example.com/arch"
  },
  "small_print": "Pilot exit criteria will be reviewed at Week 8 steering committee; zero lock-in exit path preserved."
}
```

### 13. `risk_verdict_split`
Ideal for security threat models, pentest briefings, and executive go/no-go gates (pairs best with `threat-obsidian` or `editorial-crimson` and a bespoke hero visual):
```json
{
  "layout": "risk_verdict_split",
  "background": "#0F172A",
  "kicker": "SECURITY THREAT MODEL",
  "title": "Assertion-led verdict title[^1]",
  "verdict": {
    "status": "warning",
    "icon": "alert",
    "label": "VERDICT: CONDITIONAL YES",
    "text": "Summary of what is mitigated vs. what blocks production approval[^1]."
  },
  "left_card": {
    "icon": "check",
    "title": "Closed by Design / Verified",
    "bullets": ["**Control**: Verified mitigation[^1]"],
    "small_print": "Scope of verified controls."
  },
  "right_card": {
    "icon": "alert",
    "title": "Open Risks — Needs Owner",
    "bullets": ["**Gap**: Unverified behavior requiring dynamic test[^2]"],
    "small_print": "Required closure artifact."
  },
  "image": "path/to/bespoke_hero.jpg",
  "image_caption": "Visual perimeter showing verified vs. open inspection surfaces.",
  "hero_pills": [
    {"icon": "shield", "value": "TLS 1.3", "label": "Direct Portal Auth"},
    {"icon": "alert", "value": "Top 5", "label": "Pentest Gates"}
  ],
  "decision": {
    "label": "THE REAL DECISION",
    "text": "**Recommended Default**: Concrete decision path for stakeholders[^2]."
  },
  "small_print": "Evidence boundaries and audit caveats[^1][^2]."
}
```

### 14. `engineering_infographic`
Ideal for deep technical, cryptography, and architecture one-pagers (pairs best with `quantum-midnight` or `ocean-analytics` and a bespoke hero visual):
```json
{
  "layout": "engineering_infographic",
  "background": "#0B1221",
  "kicker": "ENGINEERING ARCHITECTURE BRIEF",
  "title": "Assertion-led engineering takeaway[^1]",
  "ribbon_steps": [
    {"icon": "compass", "title": "01 Discover", "detail": "Compact phase summary"}
  ],
  "image": "path/to/bespoke_hero.jpg",
  "hero_badge": {"metric": "73%", "label": "Production Traffic"},
  "image_caption": "Visual metaphor caption[^2].",
  "hero_pills": [
    {"icon": "lock", "value": "Mar '27", "label": "Chrome P-256 Cutoff"},
    {"icon": "clock", "value": "2030/35", "label": "NIST IR 8547"}
  ],
  "insight_cards": [
    {"icon": "zap", "title": "1. Key Technical Shift", "body": "Crisp operational takeaway[^1]."}
  ],
  "bottom_callout": {
    "label": "RUNTIME FLOORS",
    "text": "Minimum library/OS version floors required in production[^2]."
  },
  "small_print": "Engineering caveats, benchmarks, and standards[^1][^2]."
}
```
