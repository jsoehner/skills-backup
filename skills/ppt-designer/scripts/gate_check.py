#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "python-pptx>=1.0.2",
# ]
# ///
"""Automated structural, citation, WCAG contrast, and bounds QA gate for ppt-designer."""

import argparse
import json
import os
import re
import sys
import zipfile
from typing import Dict, List, Tuple

from pptx import Presentation

CITE_RE = re.compile(r"\[\^(\d+)\]")
SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.strip().lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def _relative_luminance(hex_color: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(hex1: str, hex2: str) -> float:
    l1, l2 = _relative_luminance(hex1), _relative_luminance(hex2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _extract_strings(obj) -> List[str]:
    found: List[str] = []
    if isinstance(obj, str):
        found.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_extract_strings(item))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in ("references", "url", "image", "layout", "theme", "icon"):
                found.extend(_extract_strings(v))
    return found


def run_gate(spec_path: str, pptx_path: str, theme_override: str = "") -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    themes_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "themes.json")
    with open(themes_path, "r", encoding="utf-8") as f:
        themes = json.load(f)

    theme_slug = theme_override or spec.get("theme", "executive-navy")
    if theme_slug not in themes:
        errors.append(f"Unknown theme '{theme_slug}'. Valid: {', '.join(sorted(themes.keys()))}")
    else:
        c = themes[theme_slug]["colors"]
        body_cr = contrast_ratio(c["text"], c["bg"])
        if body_cr < 4.5:
            errors.append(f"Theme '{theme_slug}' text/bg contrast {body_cr:.2f} < 4.5 WCAG AA.")
        cover_cr = contrast_ratio(c["cover_text"], c["cover_bg"])
        if cover_cr < 4.5:
            errors.append(f"Theme '{theme_slug}' cover_text/cover_bg contrast {cover_cr:.2f} < 4.5 WCAG AA.")

    deck_refs: Dict[str, dict] = spec.get("references", {}) or {}
    slides = spec.get("slides", [])
    if not slides:
        errors.append("Spec contains zero slides.")
        return errors, warnings

    total_citations = 0
    prev_layout = None
    for idx, slide in enumerate(slides, start=1):
        layout = slide.get("layout", "")
        title = slide.get("title", "")
        if layout == prev_layout and layout not in ("chart_and_insights",):
            warnings.append(f"Slide {idx}: repeats previous layout '{layout}' consecutively.")
        prev_layout = layout

        if len(title) > 115:
            warnings.append(f"Slide {idx}: title length ({len(title)} chars) may wrap beyond 2 lines.")

        if re.search(r"^\s*(references|bibliography|appendix\s*[:\-]?\s*references)\s*$", title, re.IGNORECASE):
            warnings.append(
                f"Slide {idx}: standalone '{title}' slide detected. Prefer inline [^n] hyperlinked footnotes on each slide."
            )

        sp = slide.get("small_print", "")
        if len(sp) > 280:
            warnings.append(f"Slide {idx}: small_print ({len(sp)} chars) may exceed 2 lines; tighten phrasing.")

        # Kimi-inspired 5-second rule density check (body word budget excluding speaker_notes & small_print)
        body_words = sum(
            len(s.split())
            for k, v in slide.items()
            if k not in ("speaker_notes", "small_print", "references", "image", "layout", "theme", "background", "font")
            for s in _extract_strings(v)
        )
        if body_words > 185:
            warnings.append(
                f"Slide {idx}: high density ({body_words} body words > 185). Consider splitting or offloading detail to speaker_notes."
            )

        slide_refs = {**deck_refs, **(slide.get("references", {}) or {})}
        texts = _extract_strings(slide)
        for text in texts:
            for m in CITE_RE.finditer(text):
                ref_id = m.group(1)
                total_citations += 1
                if ref_id not in slide_refs:
                    errors.append(f"Slide {idx}: unresolved citation [^{ref_id}] not found in references.")
                else:
                    ref_obj = slide_refs[ref_id]
                    if not ref_obj.get("label"):
                        errors.append(f"Slide {idx}: reference [^{ref_id}] missing 'label'.")
                    url = ref_obj.get("url", "")
                    if not (url.startswith("http://") or url.startswith("https://")):
                        warnings.append(f"Slide {idx}: reference [^{ref_id}] URL '{url}' is not http(s)://.")

    if pptx_path and os.path.isfile(pptx_path):
        prs = Presentation(pptx_path)
        if len(prs.slides) != len(slides):
            errors.append(f"Slide count mismatch: spec={len(slides)} vs pptx={len(prs.slides)}.")

        for s_idx, slide in enumerate(prs.slides, start=1):
            for shape in slide.shapes:
                left = shape.left / 914400.0
                top = shape.top / 914400.0
                width = shape.width / 914400.0
                height = shape.height / 914400.0
                if left < -0.05 or top < -0.05 or (left + width) > SLIDE_W_IN + 0.08 or (top + height) > SLIDE_H_IN + 0.08:
                    warnings.append(
                        f"Slide {s_idx}: shape '{shape.name}' bounds ({left:.2f},{top:.2f},{left+width:.2f},{top+height:.2f}) exceed 16:9 canvas."
                    )

        # Verify hyperlink XML actually exists if citations were used
        hlink_count = 0
        with zipfile.ZipFile(pptx_path, "r") as zf:
            for name in zf.namelist():
                if name.startswith("ppt/slides/slide") and name.endswith(".xml"):
                    xml_text = zf.read(name).decode("utf-8", errors="ignore")
                    hlink_count += xml_text.count("hlinkClick")
        if total_citations > 0 and hlink_count == 0:
            errors.append("Spec has inline [^n] citations, but generated .pptx contains 0 hlinkClick elements.")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ppt-designer deck spec and compiled .pptx.")
    parser.add_argument("--spec", required=True, help="Path to deck_spec.json")
    parser.add_argument("--pptx", default="", help="Path to generated .pptx file")
    parser.add_argument("--theme", default="", help="Optional theme slug override")
    args = parser.parse_args()

    errors, warnings = run_gate(args.spec, args.pptx, args.theme)
    print(f"=== PPT-DESIGNER QA GATE: {len(errors)} error(s), {len(warnings)} warning(s) ===")
    for w in warnings:
        print(f"  [WARN]  {w}")
    for e in errors:
        print(f"  [ERROR] {e}")
    if not errors:
        print("  [PASS]  Structural, citation, contrast, and canvas-bounds checks passed.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
