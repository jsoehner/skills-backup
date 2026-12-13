# Visual & Structural QA Checklist

Run both automated gate checks and visual thumbnail inspection before delivering any `.pptx` deck.

## 1. Automated Structural Gate (`scripts/gate_check.py`)

Execute:
```bash
python3 scripts/gate_check.py --spec deck_spec.json --pptx output.pptx --theme <theme-slug>
```

The gate checks:
1. **Citation & Hyperlink Integrity**:
   - Every inline `[^n]` marker resolves to a defined reference in slide or deck `references`.
   - Every cited reference has a non-empty `label` and valid `http://` or `https://` URL.
   - Verifies actual `<a:hlinkClick>` relationships exist in the generated `.pptx` XML.
   - Flags if a standalone "References" / "Appendix" slide was accidentally created when footnotes should be inline.
2. **WCAG AA Contrast Audit**:
   - Checks theme text/background, accent/surface, and cover text/background contrast ratios (≥ 4.5:1 for normal text, ≥ 3.0:1 for large text/accents).
3. **Density & Overflow Heuristics**:
   - Flags action titles exceeding 110 characters (risk of 3-line wrap).
   - Flags cards/bullets exceeding density limits or small-print strips exceeding 260 characters.
   - Flags consecutive slides using the exact same layout.
4. **Slide Bounds & Shape Overlap Check**:
   - Inspects every shape in the compiled `.pptx` to verify no shape extends outside the 13.333" × 7.5" (16:9) canvas.

## 2. Visual Thumbnail Inspection (`scripts/render_preview.py`)

Execute:
```bash
python3 scripts/render_preview.py output.pptx preview_out/
```

This converts the `.pptx` to PDF via LibreOffice (`soffice --headless`), rasterizes slides via `pdftoppm`, and builds `preview_out/contact_sheet.png`.

Inspect `contact_sheet.png` (and any dense individual slide PNGs) for:
- [ ] **Plane 1 Clarity**: Can you grasp the headline takeaway of every slide in 3 seconds?
- [ ] **Zero Collisions**: No text overlapping icons, charts, small-print rules, or footnote bars.
- [ ] **Image Aspect & Framing**: Photos are crisp, unstretched, and visually reinforce the message.
- [ ] **Footnote Readability**: Inline superscripts are distinct and the bottom footnote bar sits cleanly above the slide edge with no wrap collisions.
- [ ] **Visual Variety**: Color, icons, charts, and layouts create a cohesive, non-monotonous narrative arc.
