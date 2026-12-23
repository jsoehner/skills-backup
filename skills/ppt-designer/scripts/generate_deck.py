#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "python-pptx>=1.0.2",
#   "Pillow>=10.0.0",
#   "lxml>=5.0.0",
#   "numpy>=1.26.0",
# ]
# ///
"""Multi-plane themed PowerPoint (.pptx) generator with icons, native charts, small print,
and inline superscript + per-slide hyperlinked footnote citations."""

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from icon_renderer import prepare_aspect_image, render_gradient_bg, render_icon_png  # noqa: E402

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MARGIN_X = 0.55
CONTENT_W = 13.333 - 2 * MARGIN_X
CONTENT_BOTTOM = 6.86

TOKEN_RE = re.compile(r"(\[\^\d+\]|\*\*[^*]+\*\*|\{\{[^}]+\}\})")

CHART_TYPES = {
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "doughnut": XL_CHART_TYPE.DOUGHNUT,
    "stacked_column": XL_CHART_TYPE.COLUMN_STACKED,
    "stacked_bar": XL_CHART_TYPE.BAR_STACKED,
}


def rgb(hex_color: str) -> RGBColor:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _strip_markup(text: str) -> str:
    return re.sub(r"\[\^\d+\]|\*\*", "", str(text or ""))


def _estimate_lines(text: str, width_in: float, font_pt: float) -> int:
    clean = _strip_markup(text)
    if not clean:
        return 1
    chars_per_line = max(12, int((width_in * 72.0) / max(font_pt * 0.50, 3.5)))
    return max(1, (len(clean) + chars_per_line - 1) // chars_per_line)


def _auto_font_size(items: List[str], width_in: float, avail_h_in: float, min_pt: float = 8.8, max_pt: float = 12.2, space_after_pt: float = 4.0) -> float:
    """Pick the largest readable font size so text fills its container organically without overflow."""
    if not items:
        return max_pt
    for step in range(int(max_pt * 2), int(min_pt * 2) - 1, -1):
        pt = step / 2.0
        line_h_in = (pt * 1.24) / 72.0
        total_h = sum(_estimate_lines(it, width_in, pt) * line_h_in + (space_after_pt / 72.0) for it in items)
        if total_h <= avail_h_in * 0.96:
            return pt
    return min_pt


def _render_hero_column(ctx: "SlideContext", x: float, y: float, w: float, h: float, data: dict) -> None:
    """Render a commanding ~50%-width hero visual paired with symmetrical companion pill boxes
    occupying the exact vertical balance of the column."""
    pills = data.get("hero_pills", [])[:4]
    caption = data.get("image_caption", "")
    cap_h = 0.28 if caption else 0.0

    # Reserve proportional height for companion pills so hero + pills fill `h` symmetrically
    if pills:
        pill_rows = 2 if len(pills) == 4 else 1
        pills_h = (1.36 if pill_rows == 2 else 0.86)
        gap_below_img = 0.14
    else:
        pills_h = 0.0
        gap_below_img = 0.0

    img_h = max(1.8, h - cap_h - pills_h - gap_below_img)
    img_path = data.get("image", "")
    img_buf = prepare_aspect_image(img_path, w, img_h, radius_px=18) if img_path else None

    if img_buf:
        ctx.slide.shapes.add_picture(img_buf, Inches(x), Inches(y), width=Inches(w), height=Inches(img_h))
        if data.get("hero_badge"):
            hb = data["hero_badge"]
            badge = add_rect(ctx.slide, x + 0.16, y + 0.16, min(2.65, w * 0.52), 0.48, ctx.c["cover_bg"], border_hex=ctx.c["accent"], border_pt=1.2, rounded=True)
            p = badge.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            ctx.add_rich_runs(p, f"{hb.get('metric', '')}  {hb.get('label', '')}", font_name=ctx.f["heading"], font_size=10.5, color_hex="#FFFFFF", bold=True)
    else:
        add_rect(ctx.slide, x, y, w, img_h, ctx.c["surface"], border_hex=ctx.c["accent"], rounded=True)
        ctx.add_textbox(x + 0.3, y + img_h * 0.4, w - 0.6, 0.5, text="Hero Visual", font_size=16.0, color_hex=ctx.c["primary"], bold=True, align=PP_ALIGN.CENTER)

    cur_y = y + img_h
    if caption:
        ctx.add_textbox(x, cur_y + 0.03, w, cap_h, text=caption, font_size=8.0, color_hex=ctx.c["text_muted"], italic=True)
        cur_y += cap_h

    if pills:
        py0 = cur_y + gap_below_img
        cols = 2 if len(pills) in (2, 4) else len(pills)
        rows = (len(pills) + cols - 1) // cols
        pgap_x, pgap_y = 0.12, 0.10
        pw = (w - pgap_x * (cols - 1)) / cols
        ph = (y + h - py0 - pgap_y * (rows - 1)) / rows
        for idx, pill in enumerate(pills):
            r, c_i = divmod(idx, cols)
            px = x + c_i * (pw + pgap_x)
            py = py0 + r * (ph + pgap_y)
            ac = ctx.c["chart_series"][idx % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, px, py, pw, ph, ctx.c["surface"], border_hex=ac, border_pt=1.0, rounded=True)
            add_rect(ctx.slide, px, py, 0.08, ph, ac)
            icon_sz = min(0.34, ph * 0.50)
            ctx.add_icon(pill.get("icon", "star"), px + 0.14, py + (ph - icon_sz) / 2, size_in=icon_sz, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
            tx_x = px + 0.18 + icon_sz + 0.06
            tx_w = pw - (tx_x - px) - 0.08
            ctx.add_textbox(
                tx_x, py + 0.06, tx_w, ph * 0.48,
                text=str(pill.get("value", "")),
                font_name=ctx.f["heading"], font_size=12.5 if rows == 1 else 11.0, color_hex=ac, bold=True,
            )
            ctx.add_textbox(
                tx_x, py + ph * 0.48, tx_w, ph * 0.46,
                text=str(pill.get("label", "")),
                font_size=8.2, color_hex=ctx.c["text_muted"],
            )


def set_slide_bg(slide, hex_color: str) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = rgb(hex_color)


def set_gradient_bg(slide, top_hex: str, bottom_hex: str, glow_hex: Optional[str] = None, glow_strength: float = 0.14) -> None:
    """Place a full-bleed silky atmospheric gradient backdrop behind all slide shapes."""
    buf = render_gradient_bg(top_hex, bottom_hex, glow_hex=glow_hex, glow_strength=glow_strength)
    slide.shapes.add_picture(buf, Inches(0), Inches(0), width=SLIDE_W, height=SLIDE_H)


def add_rect(slide, left: float, top: float, width: float, height: float, fill_hex: str, border_hex: Optional[str] = None, border_pt: float = 0.75, rounded: bool = False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        try:
            shape.adjustments[0] = 0.06
        except Exception:
            pass
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill_hex)
    if border_hex:
        shape.line.color.rgb = rgb(border_hex)
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    return shape


class SlideContext:
    """Manages per-slide styling, inline [^n] citation tracking, and 3-plane chrome."""

    def __init__(self, slide, theme: dict, refs: Dict[str, dict], slide_num: int, total_slides: int, footer_brand: str):
        self.slide = slide
        self.theme = theme
        self.c = theme["colors"]
        self.f = theme["fonts"]
        self.refs = refs
        self.slide_num = slide_num
        self.total_slides = total_slides
        self.footer_brand = footer_brand
        self.cited_ids: List[str] = []

    def _register_ref(self, ref_id: str) -> Optional[dict]:
        if ref_id not in self.cited_ids:
            self.cited_ids.append(ref_id)
        return self.refs.get(ref_id)

    def add_rich_runs(
        self,
        paragraph,
        text: str,
        font_name: Optional[str] = None,
        font_size: float = 11.5,
        color_hex: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        cite_color_hex: Optional[str] = None,
    ) -> None:
        """Render text with **bold** emphasis and clickable superscript [^n] reference links."""
        fname = font_name or self.f["body"]
        fcolor = color_hex or self.c["text"]
        ccolor = cite_color_hex or self.c["accent"]

        parts = TOKEN_RE.split(str(text or ""))
        for part in parts:
            if not part:
                continue
            if part.startswith("[^") and part.endswith("]"):
                ref_id = part[2:-1]
                ref_obj = self._register_ref(ref_id)
                run = paragraph.add_run()
                run.text = f"[{ref_id}]"
                run.font.name = fname
                run.font.size = Pt(max(6.5, font_size * 0.72))
                run.font.bold = True
                run.font.color.rgb = rgb(ccolor)
                rPr = run._r.get_or_add_rPr()
                rPr.set("baseline", "30000")
                if ref_obj and ref_obj.get("url"):
                    run.hyperlink.address = ref_obj["url"]
            elif part.startswith("{{") and part.endswith("}}") and len(part) > 4:
                run = paragraph.add_run()
                run.text = part[2:-2]
                run.font.name = fname
                run.font.size = Pt(font_size)
                run.font.bold = True
                run.font.italic = italic
                run.font.color.rgb = rgb(ccolor)
            elif part.startswith("**") and part.endswith("**") and len(part) > 4:
                run = paragraph.add_run()
                run.text = part[2:-2]
                run.font.name = fname
                run.font.size = Pt(font_size)
                run.font.bold = True
                run.font.italic = italic
                run.font.color.rgb = rgb(fcolor)
            else:
                run = paragraph.add_run()
                run.text = part
                run.font.name = fname
                run.font.size = Pt(font_size)
                run.font.bold = bold
                run.font.italic = italic
                run.font.color.rgb = rgb(fcolor)

    def add_textbox(
        self,
        left: float,
        top: float,
        width: float,
        height: float,
        text: str = "",
        font_name: Optional[str] = None,
        font_size: float = 11.5,
        color_hex: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        align=PP_ALIGN.LEFT,
        valign=MSO_ANCHOR.TOP,
        cite_color_hex: Optional[str] = None,
    ):
        tb = self.slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = valign
        tf.margin_left = Inches(0.03)
        tf.margin_right = Inches(0.03)
        tf.margin_top = Inches(0.02)
        tf.margin_bottom = Inches(0.02)
        if text:
            p = tf.paragraphs[0]
            p.alignment = align
            self.add_rich_runs(
                p,
                text,
                font_name=font_name,
                font_size=font_size,
                color_hex=color_hex,
                bold=bold,
                italic=italic,
                cite_color_hex=cite_color_hex,
            )
        return tb

    def add_icon(self, icon_name: str, left: float, top: float, size_in: float = 0.42, fg_hex: Optional[str] = None, bg_hex: Optional[str] = None, badge_shape: str = "circle"):
        fg = fg_hex or "#FFFFFF"
        bg = bg_hex if bg_hex is not None else self.c["accent"]
        png = render_icon_png(icon_name, fg_hex=fg, bg_hex=bg, badge_shape=badge_shape, size=128)
        return self.slide.shapes.add_picture(png, Inches(left), Inches(top), width=Inches(size_in), height=Inches(size_in))

    def add_header(self, kicker: str = "", title: str = "", subtitle: str = "") -> float:
        """Render Plane 1 executive header and return content_top in inches."""
        # Top accent bar
        add_rect(self.slide, 0, 0, 13.333, 0.07, self.c["primary"])
        add_rect(self.slide, 0, 0, 3.2, 0.07, self.c["accent"])

        y = 0.18
        if kicker:
            self.add_textbox(
                MARGIN_X, y, CONTENT_W, 0.24,
                text=kicker.upper(),
                font_name=self.f["heading"],
                font_size=9.0,
                color_hex=self.c["accent"],
                bold=True,
            )
            y += 0.22

        self.add_textbox(
            MARGIN_X, y, CONTENT_W, 0.62,
            text=title,
            font_name=self.f["heading"],
            font_size=21.0,
            color_hex=self.c["primary"],
            bold=True,
        )
        y += 0.62 if len(title) > 68 else 0.48

        if subtitle:
            self.add_textbox(
                MARGIN_X, y, CONTENT_W, 0.30,
                text=subtitle,
                font_name=self.f["body"],
                font_size=11.0,
                color_hex=self.c["text_muted"],
            )
            y += 0.30

        # Hairline separator
        add_rect(self.slide, MARGIN_X, y + 0.04, CONTENT_W, 0.015, self.c["border"])
        return y + 0.16

    def add_footer(self, small_print: str = "", dark_mode_override: bool = False) -> None:
        """Render ultra-compact Plane 3 small-print strip + clickable per-slide footnote bar."""
        is_dark = dark_mode_override or (self.theme.get("mode") == "dark")
        sp_color = "#CBD5E1" if is_dark else self.c["small_print"]
        accent_c = "#38BDF8" if is_dark else self.c["accent"]
        rule_c = "#334155" if is_dark else self.c["border"]

        if small_print:
            add_rect(self.slide, MARGIN_X, 6.94, CONTENT_W, 0.010, rule_c)
            tb = self.slide.shapes.add_textbox(Inches(MARGIN_X), Inches(6.97), Inches(CONTENT_W), Inches(0.22))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = Inches(0.01)
            tf.margin_top = tf.margin_bottom = Inches(0.0)
            p = tf.paragraphs[0]
            self.add_rich_runs(
                p,
                small_print,
                font_name=self.f["body"],
                font_size=7.0,
                color_hex=sp_color,
                italic=True,
                cite_color_hex=accent_c,
            )

        # Compact footnote bar (y=7.21 to 7.45 — ~0.24" tall, flush near bottom edge)
        fn_y = 7.21 if small_print else 7.18
        fn_tb = self.slide.shapes.add_textbox(Inches(MARGIN_X), Inches(fn_y), Inches(11.15), Inches(0.24))
        fn_tf = fn_tb.text_frame
        fn_tf.word_wrap = True
        fn_tf.margin_left = fn_tf.margin_right = Inches(0.01)
        fn_tf.margin_top = fn_tf.margin_bottom = Inches(0.0)
        fn_p = fn_tf.paragraphs[0]

        if self.cited_ids:
            ordered_ids = sorted(self.cited_ids, key=lambda x: int(x) if str(x).isdigit() else 999)
            for i, ref_id in enumerate(ordered_ids):
                ref_obj = self.refs.get(ref_id, {})
                label = ref_obj.get("label", f"Reference {ref_id}")
                url = ref_obj.get("url", "")
                if len(label) > 54:
                    label = label[:51] + "..."
                if i > 0:
                    sep = fn_p.add_run()
                    sep.text = "  ·  "
                    sep.font.name = self.f["body"]
                    sep.font.size = Pt(6.8)
                    sep.font.color.rgb = rgb(sp_color)
                r_num = fn_p.add_run()
                r_num.text = f"[{ref_id}] "
                r_num.font.name = self.f["body"]
                r_num.font.size = Pt(6.8)
                r_num.font.bold = True
                r_num.font.color.rgb = rgb(accent_c)
                if url:
                    r_num.hyperlink.address = url

                r_lbl = fn_p.add_run()
                r_lbl.text = label
                r_lbl.font.name = self.f["body"]
                r_lbl.font.size = Pt(6.8)
                r_lbl.font.color.rgb = rgb(sp_color)
                if url:
                    r_lbl.hyperlink.address = url
        elif self.footer_brand:
            r_b = fn_p.add_run()
            r_b.text = self.footer_brand
            r_b.font.name = self.f["body"]
            r_b.font.size = Pt(6.8)
            r_b.font.color.rgb = rgb(sp_color)

        # Slide number (bottom right, aligned with footnote bar)
        self.add_textbox(
            11.80, fn_y, 0.98, 0.24,
            text=f"{self.slide_num:02d} / {self.total_slides:02d}",
            font_name=self.f["heading"],
            font_size=7.5,
            color_hex=sp_color,
            bold=True,
            align=PP_ALIGN.RIGHT,
        )


# ---------------------------------------------------------------------------
# 12 Layout Renderers
# ---------------------------------------------------------------------------

def render_cover(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["cover_bg"])
    has_img = bool(data.get("image") and os.path.isfile(data["image"]))

    # Geometric accent strips
    add_rect(ctx.slide, 0, 0, 0.22, 7.5, ctx.c["accent"])
    add_rect(ctx.slide, 0.22, 0, 0.06, 7.5, ctx.c["accent_alt"])

    text_w = 7.3 if has_img else 11.4
    if has_img:
        img_buf = prepare_aspect_image(data["image"], 4.8, 5.6, radius_px=20)
        if img_buf:
            ctx.slide.shapes.add_picture(img_buf, Inches(8.1), Inches(0.85), width=Inches(4.8), height=Inches(5.6))

    if data.get("kicker"):
        pill = add_rect(ctx.slide, 0.85, 1.15, 3.2, 0.36, ctx.c["accent"], rounded=True)
        pill.text_frame.word_wrap = False
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        ctx.add_rich_runs(p, data["kicker"].upper(), font_name=ctx.f["heading"], font_size=9.5, color_hex="#FFFFFF", bold=True)

    ctx.add_textbox(
        0.85, 1.75, text_w, 2.2,
        text=data.get("title", "Untitled Presentation"),
        font_name=ctx.f["heading"],
        font_size=36.0,
        color_hex=ctx.c["cover_text"],
        bold=True,
        cite_color_hex=ctx.c["accent"],
    )

    if data.get("subtitle"):
        ctx.add_textbox(
            0.85, 3.95, text_w, 1.1,
            text=data["subtitle"],
            font_name=ctx.f["body"],
            font_size=16.0,
            color_hex="#CBD5E1",
            cite_color_hex=ctx.c["accent"],
        )

    add_rect(ctx.slide, 0.85, 5.25, 2.2, 0.05, ctx.c["accent"])

    if data.get("meta"):
        ctx.add_textbox(
            0.85, 5.48, text_w, 0.45,
            text=data["meta"],
            font_name=ctx.f["body"],
            font_size=11.5,
            color_hex="#94A3B8",
            bold=True,
        )

    ctx.add_footer(data.get("small_print", ""), dark_mode_override=True)


def render_section_divider(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["cover_bg"])
    add_rect(ctx.slide, 0, 0, 13.333, 0.10, ctx.c["accent"])
    add_rect(ctx.slide, 0.85, 2.2, 0.12, 2.8, ctx.c["accent"])

    sec_num = str(data.get("section_number", f"{ctx.slide_num:02d}"))
    ctx.add_textbox(
        1.25, 1.55, 3.0, 1.2,
        text=sec_num,
        font_name=ctx.f["heading"],
        font_size=56.0,
        color_hex=ctx.c["accent"],
        bold=True,
    )
    if data.get("icon"):
        ctx.add_icon(data["icon"], 11.4, 2.55, size_in=1.15, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"], badge_shape="rounded")

    if data.get("kicker"):
        ctx.add_textbox(1.25, 2.75, 9.5, 0.35, text=data["kicker"].upper(), font_name=ctx.f["heading"], font_size=11.0, color_hex=ctx.c["accent_alt"], bold=True)

    ctx.add_textbox(
        1.25, 3.10, 9.5, 1.35,
        text=data.get("title", ""),
        font_name=ctx.f["heading"],
        font_size=32.0,
        color_hex=ctx.c["cover_text"],
        bold=True,
        cite_color_hex=ctx.c["accent"],
    )
    if data.get("subtitle"):
        ctx.add_textbox(1.25, 4.55, 9.5, 0.9, text=data["subtitle"], font_name=ctx.f["body"], font_size=14.5, color_hex="#CBD5E1")

    ctx.add_footer(data.get("small_print", ""), dark_mode_override=True)


def render_executive_summary(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    # Plane 1 Governing Insight Banner
    callout = data.get("callout")
    if callout:
        add_rect(ctx.slide, MARGIN_X, y, CONTENT_W, 0.92, ctx.c["surface_alt"], border_hex=ctx.c["border"], rounded=True)
        add_rect(ctx.slide, MARGIN_X, y, 0.10, 0.92, ctx.c["accent"])
        ctx.add_icon(callout.get("icon", "lightbulb"), MARGIN_X + 0.24, y + 0.20, size_in=0.50, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"])
        ctx.add_textbox(
            MARGIN_X + 0.88, y + 0.10, CONTENT_W - 1.05, 0.24,
            text=callout.get("label", "GOVERNING INSIGHT").upper(),
            font_name=ctx.f["heading"], font_size=8.5, color_hex=ctx.c["accent"], bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.88, y + 0.34, CONTENT_W - 1.05, 0.52,
            text=callout.get("text", ""),
            font_name=ctx.f["body"], font_size=12.0, color_hex=ctx.c["text"], bold=True,
        )
        y += 1.08

    # Plane 2 Pillar Cards
    pillars = data.get("pillars", [])[:4]
    if pillars:
        n = len(pillars)
        gap = 0.22
        card_w = (CONTENT_W - gap * (n - 1)) / n
        card_h = max(2.8, CONTENT_BOTTOM - y)
        for i, pdata in enumerate(pillars):
            cx = MARGIN_X + i * (card_w + gap)
            accent_c = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, cx, y, card_w, card_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, cx, y, card_w, 0.08, accent_c)

            ctx.add_icon(pdata.get("icon", "target"), cx + 0.18, y + 0.22, size_in=0.44, fg_hex="#FFFFFF", bg_hex=accent_c)
            if pdata.get("metric"):
                ctx.add_textbox(
                    cx + 0.72, y + 0.18, card_w - 0.86, 0.50,
                    text=str(pdata["metric"]),
                    font_name=ctx.f["heading"], font_size=24.0, color_hex=accent_c, bold=True,
                )
            ctx.add_textbox(
                cx + 0.18, y + 0.78, card_w - 0.36, 0.44,
                text=pdata.get("title", ""),
                font_name=ctx.f["heading"], font_size=13.0, color_hex=ctx.c["primary"], bold=True,
            )

            tb = ctx.slide.shapes.add_textbox(Inches(cx + 0.18), Inches(y + 1.24), Inches(card_w - 0.36), Inches(card_h - 1.80))
            tf = tb.text_frame
            tf.word_wrap = True
            for b_idx, bullet in enumerate(pdata.get("bullets", [])[:4]):
                p = tf.paragraphs[0] if b_idx == 0 else tf.add_paragraph()
                p.space_after = Pt(5)
                ctx.add_rich_runs(p, f"▸  {bullet}", font_size=10.5, color_hex=ctx.c["text"])

            if pdata.get("small_print"):
                add_rect(ctx.slide, cx + 0.16, y + card_h - 0.56, card_w - 0.32, 0.01, ctx.c["border"])
                ctx.add_textbox(
                    cx + 0.16, y + card_h - 0.50, card_w - 0.32, 0.44,
                    text=pdata["small_print"],
                    font_size=7.8, color_hex=ctx.c["small_print"], italic=True,
                )

    ctx.add_footer(data.get("small_print", ""))


def render_two_column_visual(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    visual_side = data.get("visual_side", "right").lower()
    col_h = CONTENT_BOTTOM - y
    text_w = CONTENT_W * 0.43
    vis_w = CONTENT_W * 0.54
    gap = CONTENT_W * 0.03

    if visual_side == "left":
        vis_x, text_x = MARGIN_X, MARGIN_X + vis_w + gap
    else:
        text_x, vis_x = MARGIN_X, MARGIN_X + text_w + gap

    # Visual Column
    img_path = data.get("image", "")
    caption_h = 0.42 if data.get("image_caption") else 0.0
    img_h = col_h - caption_h
    img_buf = prepare_aspect_image(img_path, vis_w, img_h, radius_px=18) if img_path else None
    if img_buf:
        ctx.slide.shapes.add_picture(img_buf, Inches(vis_x), Inches(y), width=Inches(vis_w), height=Inches(img_h))
    else:
        # Styled high-impact visual fallback card
        add_rect(ctx.slide, vis_x, y, vis_w, img_h, ctx.c["cover_bg"], rounded=True)
        add_rect(ctx.slide, vis_x, y, vis_w, 0.10, ctx.c["accent"])
        fb = data.get("visual_fallback_callout", {})
        ctx.add_icon(fb.get("icon", "layers"), vis_x + vis_w / 2 - 0.55, y + img_h * 0.18, size_in=1.10, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"], badge_shape="rounded")
        ctx.add_textbox(
            vis_x + 0.4, y + img_h * 0.48, vis_w - 0.8, 0.85,
            text=fb.get("headline", "Visual Anchor"),
            font_name=ctx.f["heading"], font_size=34.0, color_hex=ctx.c["cover_text"], bold=True, align=PP_ALIGN.CENTER,
        )
        ctx.add_textbox(
            vis_x + 0.5, y + img_h * 0.68, vis_w - 1.0, 0.75,
            text=fb.get("subtext", ""),
            font_name=ctx.f["body"], font_size=13.0, color_hex="#CBD5E1", align=PP_ALIGN.CENTER,
        )

    if data.get("image_caption"):
        ctx.add_textbox(
            vis_x, y + img_h + 0.06, vis_w, 0.36,
            text=data["image_caption"],
            font_size=8.5, color_hex=ctx.c["text_muted"], italic=True,
        )

    # Narrative / Icon Points Column
    points = data.get("points", [])[:4]
    if points:
        step_h = (col_h - 0.14 * (len(points) - 1)) / len(points)
        for i, pt_item in enumerate(points):
            py = y + i * (step_h + 0.14)
            accent_c = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, text_x, py, text_w, step_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, text_x, py, 0.08, step_h, accent_c)
            ctx.add_icon(pt_item.get("icon", "check"), text_x + 0.20, py + 0.18, size_in=0.40, fg_hex="#FFFFFF", bg_hex=accent_c)
            ctx.add_textbox(
                text_x + 0.72, py + 0.12, text_w - 0.86, 0.32,
                text=pt_item.get("heading", ""),
                font_name=ctx.f["heading"], font_size=12.5, color_hex=ctx.c["primary"], bold=True,
            )
            ctx.add_textbox(
                text_x + 0.72, py + 0.44, text_w - 0.86, max(0.45, step_h - 0.52),
                text=pt_item.get("body", ""),
                font_size=10.5, color_hex=ctx.c["text"],
            )

    ctx.add_footer(data.get("small_print", ""))


def render_chart_and_insights(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    col_h = CONTENT_BOTTOM - y
    chart_w = CONTENT_W * 0.59
    side_w = CONTENT_W * 0.38
    side_x = MARGIN_X + chart_w + CONTENT_W * 0.03

    # Chart surface card
    add_rect(ctx.slide, MARGIN_X, y, chart_w, col_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)

    cspec = data.get("chart", {})
    ctype = CHART_TYPES.get(cspec.get("type", "column").lower(), XL_CHART_TYPE.COLUMN_CLUSTERED)
    chart_data = CategoryChartData()
    chart_data.categories = cspec.get("categories", ["A", "B", "C"])
    for series in cspec.get("series", []):
        chart_data.add_series(series.get("name", "Series"), series.get("values", []))

    chart_shape = ctx.slide.shapes.add_chart(
        ctype, Inches(MARGIN_X + 0.16), Inches(y + 0.16), Inches(chart_w - 0.32), Inches(col_h - 0.32), chart_data
    )
    chart = chart_shape.chart
    if cspec.get("title"):
        chart.has_title = True
        chart.chart_title.text_frame.text = cspec["title"]
        for p in chart.chart_title.text_frame.paragraphs:
            p.font.name = ctx.f["heading"]
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = rgb(ctx.c["primary"])
    else:
        chart.has_title = False

    chart.has_legend = len(cspec.get("series", [])) > 1 or cspec.get("type", "") in ("pie", "doughnut")
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.name = ctx.f["body"]
        chart.legend.font.size = Pt(9.5)
        chart.legend.font.color.rgb = rgb(ctx.c["text_muted"])

    palette = ctx.c["chart_series"]
    for idx, series in enumerate(chart.series):
        s_color = rgb(palette[idx % len(palette)])
        if cspec.get("type", "") not in ("pie", "doughnut"):
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = s_color
            if cspec.get("type", "") == "line":
                series.format.line.color.rgb = s_color
                series.format.line.width = Pt(2.5)
        if cspec.get("show_data_labels", True):
            series.has_data_labels = True
            dl = series.data_labels
            dl.font.name = ctx.f["body"]
            dl.font.size = Pt(8.5)
            dl.font.color.rgb = rgb(ctx.c["text"])
            if cspec.get("number_format"):
                dl.number_format = cspec["number_format"]

    # Right Insights Panel
    iy = y
    hl = data.get("highlight")
    if hl:
        add_rect(ctx.slide, side_x, iy, side_w, 1.25, ctx.c["primary"], rounded=True)
        ctx.add_icon(hl.get("icon", "trend_up"), side_x + 0.22, iy + 0.34, size_in=0.52, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"])
        ctx.add_textbox(
            side_x + 0.88, iy + 0.16, side_w - 1.05, 0.54,
            text=str(hl.get("metric", "")),
            font_name=ctx.f["heading"], font_size=28.0, color_hex=ctx.c["cover_text"], bold=True,
        )
        ctx.add_textbox(
            side_x + 0.88, iy + 0.72, side_w - 1.05, 0.44,
            text=hl.get("label", ""),
            font_size=10.0, color_hex="#CBD5E1",
        )
        iy += 1.42

    add_rect(ctx.slide, side_x, iy, side_w, CONTENT_BOTTOM - iy, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
    ctx.add_textbox(
        side_x + 0.20, iy + 0.16, side_w - 0.40, 0.30,
        text="KEY ANALYTICAL INSIGHTS",
        font_name=ctx.f["heading"], font_size=9.5, color_hex=ctx.c["accent"], bold=True,
    )
    tb = ctx.slide.shapes.add_textbox(Inches(side_x + 0.20), Inches(iy + 0.50), Inches(side_w - 0.40), Inches(6.14 - iy - 0.50))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, ins in enumerate(data.get("insights", [])[:5]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        ctx.add_rich_runs(p, f"▸  {ins}", font_size=11.0, color_hex=ctx.c["text"])

    ctx.add_footer(data.get("small_print", ""))


def render_kpi_dashboard(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    kpis = data.get("kpis", [])[:4]
    has_synth = bool(data.get("synthesis"))
    kpi_h = 3.15 if has_synth else (CONTENT_BOTTOM - y)
    if kpis:
        n = len(kpis)
        gap = 0.22
        cw = (CONTENT_W - gap * (n - 1)) / n
        for i, k in enumerate(kpis):
            cx = MARGIN_X + i * (cw + gap)
            status = k.get("status", "neutral").lower()
            st_color = ctx.c.get(status, ctx.c["accent"])
            add_rect(ctx.slide, cx, y, cw, kpi_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, cx, y, cw, 0.09, st_color)
            ctx.add_icon(k.get("icon", "chart_bar"), cx + 0.20, y + 0.22, size_in=0.44, fg_hex="#FFFFFF", bg_hex=st_color)

            ctx.add_textbox(
                cx + 0.20, y + 0.80, cw - 0.40, 0.68,
                text=str(k.get("value", "")),
                font_name=ctx.f["heading"], font_size=32.0, color_hex=ctx.c["primary"], bold=True,
            )
            ctx.add_textbox(
                cx + 0.20, y + 1.48, cw - 0.40, 0.36,
                text=k.get("label", ""),
                font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["text"], bold=True,
            )
            if k.get("delta"):
                pill = add_rect(ctx.slide, cx + 0.20, y + 1.90, min(cw - 0.40, 1.95), 0.30, ctx.c["surface_alt"], border_hex=st_color, rounded=True)
                p = pill.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(p, k["delta"], font_size=9.0, color_hex=st_color, bold=True)
            if k.get("detail"):
                ctx.add_textbox(
                    cx + 0.20, y + 2.30, cw - 0.40, kpi_h - 2.40,
                    text=k["detail"],
                    font_size=9.5, color_hex=ctx.c["text_muted"],
                )

    if has_synth:
        sy = y + kpi_h + 0.24
        sh = CONTENT_BOTTOM - sy
        synth = data["synthesis"]
        add_rect(ctx.slide, MARGIN_X, sy, CONTENT_W, sh, ctx.c["surface_alt"], border_hex=ctx.c["border"], rounded=True)
        add_rect(ctx.slide, MARGIN_X, sy, 0.12, sh, ctx.c["accent"])
        ctx.add_icon(synth.get("icon", "target"), MARGIN_X + 0.28, sy + (sh - 0.52) / 2, size_in=0.52, fg_hex="#FFFFFF", bg_hex=ctx.c["primary"])
        ctx.add_textbox(
            MARGIN_X + 0.96, sy + 0.14, CONTENT_W - 1.15, 0.30,
            text=synth.get("title", "SYNTHESIS").upper(),
            font_name=ctx.f["heading"], font_size=9.5, color_hex=ctx.c["accent"], bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.96, sy + 0.44, CONTENT_W - 1.15, sh - 0.52,
            text=synth.get("body", ""),
            font_size=11.5, color_hex=ctx.c["text"],
        )

    ctx.add_footer(data.get("small_print", ""))


def render_comparison_matrix(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    headers = data.get("headers", [])
    rows = data.get("rows", [])
    hl_col = data.get("highlight_column", -1)
    callout = data.get("callout_note")

    tbl_h = (CONTENT_BOTTOM - y - (1.05 if callout else 0.0))
    if headers and rows:
        n_rows = len(rows) + 1
        n_cols = len(headers)
        tbl_shape = ctx.slide.shapes.add_table(n_rows, n_cols, Inches(MARGIN_X), Inches(y), Inches(CONTENT_W), Inches(tbl_h))
        table = tbl_shape.table

        for c_idx, h_text in enumerate(headers):
            cell = table.cell(0, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(ctx.c["accent"] if c_idx == hl_col else ctx.c["primary"])
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            ctx.add_rich_runs(p, str(h_text), font_name=ctx.f["heading"], font_size=11.0, color_hex="#FFFFFF", bold=True)

        for r_idx, row in enumerate(rows):
            bg_hex = ctx.c["surface"] if r_idx % 2 == 0 else ctx.c["surface_alt"]
            for c_idx in range(n_cols):
                val = row[c_idx] if c_idx < len(row) else ""
                cell = table.cell(r_idx + 1, c_idx)
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(ctx.c["surface_alt"] if c_idx == hl_col else bg_hex)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = cell.text_frame.paragraphs[0]
                ctx.add_rich_runs(
                    p,
                    str(val),
                    font_size=10.0,
                    color_hex=ctx.c["primary"] if (c_idx == 0 or c_idx == hl_col) else ctx.c["text"],
                    bold=(c_idx == 0 or c_idx == hl_col),
                )

    if callout:
        cy = y + tbl_h + 0.16
        add_rect(ctx.slide, MARGIN_X, cy, CONTENT_W, 0.86, ctx.c["surface_alt"], border_hex=ctx.c["accent"], rounded=True)
        ctx.add_icon(callout.get("icon", "award"), MARGIN_X + 0.20, cy + 0.18, size_in=0.46, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"])
        ctx.add_textbox(
            MARGIN_X + 0.80, cy + 0.10, CONTENT_W - 0.96, 0.24,
            text=callout.get("title", "RECOMMENDATION").upper(),
            font_name=ctx.f["heading"], font_size=9.0, color_hex=ctx.c["accent"], bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.80, cy + 0.34, CONTENT_W - 0.96, 0.46,
            text=callout.get("body", ""),
            font_size=10.5, color_hex=ctx.c["text"],
        )

    ctx.add_footer(data.get("small_print", ""))


def render_process_timeline(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    steps = data.get("steps", [])[:5]
    if steps:
        n = len(steps)
        gap = 0.20
        cw = (CONTENT_W - gap * (n - 1)) / n
        card_top = y + 0.42
        card_h = CONTENT_BOTTOM - card_top

        # Horizontal connector line behind badges
        add_rect(ctx.slide, MARGIN_X + cw / 2, y + 0.24, CONTENT_W - cw, 0.05, ctx.c["border"])

        for i, st in enumerate(steps):
            cx = MARGIN_X + i * (cw + gap)
            accent_c = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            ctx.add_icon(st.get("icon", "compass"), cx + cw / 2 - 0.26, y, size_in=0.52, fg_hex="#FFFFFF", bg_hex=accent_c)

            add_rect(ctx.slide, cx, card_top + 0.18, cw, card_h - 0.18, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, cx, card_top + 0.18, cw, 0.08, accent_c)

            ctx.add_textbox(
                cx + 0.14, card_top + 0.34, cw - 0.28, 0.24,
                text=st.get("phase", f"STEP {i+1}").upper(),
                font_name=ctx.f["heading"], font_size=8.5, color_hex=accent_c, bold=True, align=PP_ALIGN.CENTER,
            )
            ctx.add_textbox(
                cx + 0.14, card_top + 0.60, cw - 0.28, 0.46,
                text=st.get("title", ""),
                font_name=ctx.f["heading"], font_size=12.5, color_hex=ctx.c["primary"], bold=True, align=PP_ALIGN.CENTER,
            )

            tb = ctx.slide.shapes.add_textbox(Inches(cx + 0.14), Inches(card_top + 1.12), Inches(cw - 0.28), Inches(card_h - 1.95))
            tf = tb.text_frame
            tf.word_wrap = True
            for bi, b in enumerate(st.get("bullets", [])[:4]):
                p = tf.paragraphs[0] if bi == 0 else tf.add_paragraph()
                p.space_after = Pt(5)
                ctx.add_rich_runs(p, f"▸  {b}", font_size=10.0, color_hex=ctx.c["text"])

            if st.get("deliverable"):
                pill = add_rect(ctx.slide, cx + 0.14, card_top + card_h - 0.62, cw - 0.28, 0.46, ctx.c["surface_alt"], border_hex=accent_c, rounded=True)
                p = pill.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(p, f"Output: {st['deliverable']}", font_size=8.5, color_hex=ctx.c["primary"], bold=True)

    ctx.add_footer(data.get("small_print", ""))


def render_multi_card_grid(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    cards = data.get("cards", [])[:6]
    cols = int(data.get("columns", 3 if len(cards) > 4 else 2))
    rows = (len(cards) + cols - 1) // cols if cards else 1
    gap_x, gap_y = 0.22, 0.20
    cw = (CONTENT_W - gap_x * (cols - 1)) / cols
    ch = (CONTENT_BOTTOM - y - gap_y * (rows - 1)) / rows

    for idx, card in enumerate(cards):
        r, c_idx = divmod(idx, cols)
        cx = MARGIN_X + c_idx * (cw + gap_x)
        cy = y + r * (ch + gap_y)
        accent_c = ctx.c["chart_series"][idx % len(ctx.c["chart_series"])]

        add_rect(ctx.slide, cx, cy, cw, ch, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
        add_rect(ctx.slide, cx, cy, cw, 0.07, accent_c)
        ctx.add_icon(card.get("icon", "layers"), cx + 0.16, cy + 0.18, size_in=0.38, fg_hex="#FFFFFF", bg_hex=accent_c)

        if card.get("badge"):
            ctx.add_textbox(
                cx + 0.64, cy + 0.16, cw - 0.80, 0.22,
                text=card["badge"].upper(),
                font_name=ctx.f["heading"], font_size=8.0, color_hex=accent_c, bold=True,
            )
        ctx.add_textbox(
            cx + 0.64, cy + 0.36, cw - 0.80, 0.32,
            text=card.get("title", ""),
            font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["primary"], bold=True,
        )
        body_h = ch - (1.22 if card.get("small_print") else 0.78)
        ctx.add_textbox(
            cx + 0.16, cy + 0.72, cw - 0.32, max(0.55, body_h),
            text=card.get("body", ""),
            font_size=10.0, color_hex=ctx.c["text"],
        )
        if card.get("small_print"):
            add_rect(ctx.slide, cx + 0.16, cy + ch - 0.46, cw - 0.32, 0.01, ctx.c["border"])
            ctx.add_textbox(
                cx + 0.16, cy + ch - 0.42, cw - 0.32, 0.36,
                text=card["small_print"],
                font_size=7.5, color_hex=ctx.c["small_print"], italic=True,
            )

    ctx.add_footer(data.get("small_print", ""))


def render_architecture_layers(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    layers = data.get("layers", [])[:5]
    side = data.get("side_pillar")
    main_w = CONTENT_W * (0.74 if side else 1.0)
    total_h = CONTENT_BOTTOM - y

    if layers:
        gap = 0.14
        lh = (total_h - gap * (len(layers) - 1)) / len(layers)
        for i, lyr in enumerate(layers):
            ly = y + i * (lh + gap)
            accent_c = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, MARGIN_X, ly, main_w, lh, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, MARGIN_X, ly, 0.12, lh, accent_c)
            ctx.add_icon(lyr.get("icon", "layers"), MARGIN_X + 0.24, ly + (lh - 0.40) / 2, size_in=0.40, fg_hex="#FFFFFF", bg_hex=accent_c)

            ctx.add_textbox(
                MARGIN_X + 0.76, ly + 0.10, 2.45, 0.34,
                text=lyr.get("name", ""),
                font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["primary"], bold=True,
            )
            if lyr.get("detail"):
                ctx.add_textbox(
                    MARGIN_X + 0.76, ly + 0.44, 2.45, max(0.35, lh - 0.50),
                    text=lyr["detail"],
                    font_size=8.8, color_hex=ctx.c["text_muted"],
                )

            comps = lyr.get("components", [])[:4]
            if comps:
                comp_x0 = MARGIN_X + 3.30
                comp_area_w = main_w - 3.48
                cgap = 0.10
                pw = (comp_area_w - cgap * (len(comps) - 1)) / len(comps)
                for ci, comp in enumerate(comps):
                    px = comp_x0 + ci * (pw + cgap)
                    pill = add_rect(ctx.slide, px, ly + (lh - 0.46) / 2, pw, 0.46, ctx.c["surface_alt"], border_hex=accent_c, rounded=True)
                    p = pill.text_frame.paragraphs[0]
                    p.alignment = PP_ALIGN.CENTER
                    ctx.add_rich_runs(p, str(comp), font_size=9.5, color_hex=ctx.c["text"], bold=True)

    if side:
        sx = MARGIN_X + main_w + 0.22
        sw = CONTENT_W - main_w - 0.22
        add_rect(ctx.slide, sx, y, sw, total_h, ctx.c["primary"], rounded=True)
        ctx.add_icon(side.get("icon", "shield"), sx + sw / 2 - 0.26, y + 0.22, size_in=0.52, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"])
        ctx.add_textbox(
            sx + 0.16, y + 0.84, sw - 0.32, 0.50,
            text=side.get("title", "Cross-Cutting"),
            font_name=ctx.f["heading"], font_size=12.5, color_hex=ctx.c["cover_text"], bold=True, align=PP_ALIGN.CENTER,
        )
        items = side.get("items", [])[:6]
        if items:
            iy = y + 1.48
            ih = min(0.60, (total_h - 1.66) / len(items) - 0.10)
            for item in items:
                pill = add_rect(ctx.slide, sx + 0.18, iy, sw - 0.36, ih, ctx.c["secondary"], rounded=True)
                p = pill.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(p, str(item), font_size=9.5, color_hex="#FFFFFF", bold=True)
                iy += ih + 0.10

    ctx.add_footer(data.get("small_print", ""))


def render_quote_spotlight(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    col_h = CONTENT_BOTTOM - y
    has_img = bool(data.get("image") and os.path.isfile(data["image"]))
    quote_w = CONTENT_W * (0.60 if has_img else 0.72)

    add_rect(ctx.slide, MARGIN_X, y, quote_w, col_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
    add_rect(ctx.slide, MARGIN_X, y, 0.12, col_h, ctx.c["accent"])

    ctx.add_textbox(MARGIN_X + 0.28, y + 0.08, 1.0, 0.80, text="“", font_name=ctx.f["heading"], font_size=64.0, color_hex=ctx.c["accent"], bold=True)
    ctx.add_textbox(
        MARGIN_X + 0.42, y + 0.78, quote_w - 0.72, col_h - 1.90,
        text=data.get("quote", ""),
        font_name=ctx.f["heading"], font_size=18.0, color_hex=ctx.c["primary"], italic=True,
    )
    add_rect(ctx.slide, MARGIN_X + 0.42, y + col_h - 1.02, 1.4, 0.04, ctx.c["accent"])
    ctx.add_textbox(
        MARGIN_X + 0.42, y + col_h - 0.90, quote_w - 0.72, 0.34,
        text=data.get("attribution", ""),
        font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["text"], bold=True,
    )
    if data.get("attribution_detail"):
        ctx.add_textbox(
            MARGIN_X + 0.42, y + col_h - 0.56, quote_w - 0.72, 0.34,
            text=data["attribution_detail"],
            font_size=10.0, color_hex=ctx.c["text_muted"],
        )

    rx = MARGIN_X + quote_w + 0.24
    rw = CONTENT_W - quote_w - 0.24
    stat = data.get("supporting_stat")
    stat_h = 1.65 if stat else 0.0

    if has_img:
        img_h = col_h - (stat_h + 0.18 if stat else 0.0)
        img_buf = prepare_aspect_image(data["image"], rw, img_h, radius_px=16)
        if img_buf:
            ctx.slide.shapes.add_picture(img_buf, Inches(rx), Inches(y), width=Inches(rw), height=Inches(img_h))

    if stat:
        sy = y + (col_h - stat_h) if has_img else y
        sh = stat_h if has_img else col_h
        add_rect(ctx.slide, rx, sy, rw, sh, ctx.c["primary"], rounded=True)
        ctx.add_textbox(
            rx + 0.24, sy + (sh * 0.22), rw - 0.48, 0.72,
            text=str(stat.get("value", "")),
            font_name=ctx.f["heading"], font_size=36.0, color_hex=ctx.c["accent"], bold=True, align=PP_ALIGN.CENTER,
        )
        ctx.add_textbox(
            rx + 0.24, sy + (sh * 0.22) + 0.74, rw - 0.48, 0.60,
            text=stat.get("label", ""),
            font_size=11.0, color_hex=ctx.c["cover_text"], align=PP_ALIGN.CENTER,
        )

    ctx.add_footer(data.get("small_print", ""))


def render_closing_cta(ctx: SlideContext, data: dict) -> None:
    set_slide_bg(ctx.slide, ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    actions = data.get("actions", [])[:4]
    contact = data.get("contact")
    act_h = (CONTENT_BOTTOM - y - (1.02 if contact else 0.0))

    if actions:
        gap = 0.16
        row_h = (act_h - gap * (len(actions) - 1)) / len(actions)
        for i, act in enumerate(actions):
            ay = y + i * (row_h + gap)
            accent_c = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, MARGIN_X, ay, CONTENT_W, row_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, MARGIN_X, ay, 0.10, row_h, accent_c)
            ctx.add_icon(act.get("icon", "check"), MARGIN_X + 0.24, ay + (row_h - 0.44) / 2, size_in=0.44, fg_hex="#FFFFFF", bg_hex=accent_c)

            ctx.add_textbox(
                MARGIN_X + 0.84, ay + 0.12, 7.6, 0.34,
                text=f"{i+1}. {act.get('title', '')}",
                font_name=ctx.f["heading"], font_size=13.0, color_hex=ctx.c["primary"], bold=True,
            )
            ctx.add_textbox(
                MARGIN_X + 0.84, ay + 0.46, 7.6, max(0.36, row_h - 0.54),
                text=act.get("detail", ""),
                font_size=10.5, color_hex=ctx.c["text"],
            )

            # Owner & Timeline pills on right
            if act.get("owner"):
                p1 = add_rect(ctx.slide, MARGIN_X + 8.65, ay + (row_h - 0.36) / 2, 1.85, 0.36, ctx.c["surface_alt"], border_hex=ctx.c["border"], rounded=True)
                pp = p1.text_frame.paragraphs[0]
                pp.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(pp, act["owner"], font_size=9.0, color_hex=ctx.c["primary"], bold=True)
            if act.get("timeline"):
                p2 = add_rect(ctx.slide, MARGIN_X + 10.62, ay + (row_h - 0.36) / 2, 1.45, 0.36, accent_c, rounded=True)
                pp = p2.text_frame.paragraphs[0]
                pp.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(pp, act["timeline"], font_size=9.0, color_hex="#FFFFFF", bold=True)

    if contact:
        cy = y + act_h + 0.16
        add_rect(ctx.slide, MARGIN_X, cy, CONTENT_W, 0.82, ctx.c["primary"], rounded=True)
        ctx.add_textbox(
            MARGIN_X + 0.26, cy + 0.10, CONTENT_W - 0.52, 0.26,
            text=contact.get("headline", "CONTACT").upper(),
            font_name=ctx.f["heading"], font_size=9.0, color_hex=ctx.c["accent"], bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.26, cy + 0.38, CONTENT_W - 0.52, 0.36,
            text=contact.get("details", ""),
            font_size=11.0, color_hex=ctx.c["cover_text"],
        )

    ctx.add_footer(data.get("small_print", ""))


def render_risk_verdict_split(ctx: SlideContext, data: dict) -> None:
    """High-contrast security/risk verdict slide with semantic green/amber contrast cards,
    optional bespoke hero visual, and bottom decision bar."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    # 1. Semantic Verdict Banner
    verdict = data.get("verdict")
    if verdict:
        v_status = verdict.get("status", "positive").lower()
        v_bar = ctx.c.get(v_status, ctx.c["positive"])
        v_fill = "#14532D" if v_status == "positive" else ("#78350F" if v_status == "warning" else "#7F1D1D")
        if ctx.theme.get("mode") != "dark":
            v_fill = ctx.c.get(f"{v_status}_surface", ctx.c["surface_alt"])
        v_text_c = "#F8FAFC" if ctx.theme.get("mode") == "dark" else ctx.c["text"]
        v_label_c = "#86EFAC" if (v_status == "positive" and ctx.theme.get("mode") == "dark") else (
            "#FDE68A" if (v_status == "warning" and ctx.theme.get("mode") == "dark") else v_bar
        )
        add_rect(ctx.slide, MARGIN_X, y, CONTENT_W, 0.80, v_fill, border_hex=v_bar, rounded=True)
        add_rect(ctx.slide, MARGIN_X, y, 0.12, 0.80, v_bar)
        ctx.add_icon(verdict.get("icon", "shield"), MARGIN_X + 0.24, y + 0.17, size_in=0.46, fg_hex="#FFFFFF", bg_hex=v_bar)
        ctx.add_textbox(
            MARGIN_X + 0.84, y + 0.08, CONTENT_W - 1.00, 0.24,
            text=verdict.get("label", "VERDICT").upper(),
            font_name=ctx.f["heading"], font_size=9.5, color_hex=v_label_c, bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.84, y + 0.31, CONTENT_W - 1.00, 0.44,
            text=verdict.get("text", ""),
            font_size=11.0, color_hex=v_text_c, cite_color_hex="#7DD3FC" if ctx.theme.get("mode") == "dark" else ctx.c["accent"],
        )
        y += 0.94

    # 2. Middle Split: Organic Balanced Layout
    #    - With hero image: Left 52% stacked contrast cards (sized proportionally to text volume)
    #      + Right 45.5% commanding Hero Visual + symmetrical companion pill boxes!
    #    - Without hero image: Full-width 50/50 side-by-side semantic contrast cards.
    decision = data.get("decision")
    dec_h = 0.88 if decision else 0.0
    mid_h = CONTENT_BOTTOM - y - (dec_h + 0.14 if decision else 0.0)

    has_img = bool(data.get("image") and os.path.isfile(data["image"]))
    left_card = data.get("left_card", {})
    right_card = data.get("right_card", {})

    if has_img:
        cards_w = CONTENT_W * 0.515
        hero_x = MARGIN_X + cards_w + CONTENT_W * 0.025
        hero_w = CONTENT_W - cards_w - CONTENT_W * 0.025

        # Weight stacked card heights organically by text length
        l_weight = max(120, sum(len(_strip_markup(b)) for b in left_card.get("bullets", [])) + 60)
        r_weight = max(120, sum(len(_strip_markup(b)) for b in right_card.get("bullets", [])) + 60)
        tot_w = l_weight + r_weight
        vgap = 0.14
        avail_stack = mid_h - vgap
        lh = max(avail_stack * 0.38, min(avail_stack * 0.62, avail_stack * (l_weight / tot_w)))
        rh = avail_stack - lh

        card_specs = [
            (left_card, MARGIN_X, y, cards_w, lh, ctx.c.get("positive_surface", "#ECFDF5"), ctx.c.get("positive_text", "#064E3B"), ctx.c["positive"]),
            (right_card, MARGIN_X, y + lh + vgap, cards_w, rh, ctx.c.get("warning_surface", "#FFFBEB"), ctx.c.get("warning_text", "#78350F"), ctx.c["warning"]),
        ]
        _render_hero_column(ctx, hero_x, y, hero_w, mid_h, data)
    else:
        gap = 0.22
        cw = (CONTENT_W - gap) / 2
        card_specs = [
            (left_card, MARGIN_X, y, cw, mid_h, ctx.c.get("positive_surface", "#ECFDF5"), ctx.c.get("positive_text", "#064E3B"), ctx.c["positive"]),
            (right_card, MARGIN_X + cw + gap, y, cw, mid_h, ctx.c.get("warning_surface", "#FFFBEB"), ctx.c.get("warning_text", "#78350F"), ctx.c["warning"]),
        ]

    for cdata, cx, cy, cw, ch, surf_hex, hdr_hex, bar_hex in card_specs:
        add_rect(ctx.slide, cx, cy, cw, ch, surf_hex, border_hex=bar_hex, border_pt=1.0, rounded=True)
        add_rect(ctx.slide, cx, cy, cw, 0.08, bar_hex)
        ctx.add_icon(cdata.get("icon", "check"), cx + 0.14, cy + 0.14, size_in=0.34, fg_hex="#FFFFFF", bg_hex=bar_hex)
        ctx.add_textbox(
            cx + 0.56, cy + 0.15, cw - 0.70, 0.32,
            text=cdata.get("title", "").upper(),
            font_name=ctx.f["heading"], font_size=11.0, color_hex=hdr_hex, bold=True,
        )
        sp_h = 0.34 if cdata.get("small_print") else 0.0
        bullets = cdata.get("bullets", [])[:6]
        body_h = max(0.65, ch - 0.54 - sp_h)
        auto_pt = _auto_font_size(bullets, cw - 0.30, body_h, min_pt=8.8, max_pt=11.2, space_after_pt=3.0)
        tb = ctx.slide.shapes.add_textbox(Inches(cx + 0.14), Inches(cy + 0.50), Inches(cw - 0.28), Inches(body_h))
        tf = tb.text_frame
        tf.word_wrap = True
        for bi, b in enumerate(bullets):
            p = tf.paragraphs[0] if bi == 0 else tf.add_paragraph()
            p.space_after = Pt(3)
            ctx.add_rich_runs(p, f"▸  {b}", font_size=auto_pt, color_hex="#1E293B", cite_color_hex="#0284C7")
        if cdata.get("small_print"):
            add_rect(ctx.slide, cx + 0.14, cy + ch - 0.34, cw - 0.28, 0.01, bar_hex)
            ctx.add_textbox(
                cx + 0.14, cy + ch - 0.31, cw - 0.28, 0.28,
                text=cdata["small_print"], font_size=7.4, color_hex="#475569", italic=True, cite_color_hex="#0284C7",
            )

    # 3. Bottom Decision / Action Strip
    if decision:
        dy = y + mid_h + 0.14
        dec_bg = ctx.c["surface"] if ctx.theme.get("mode") == "dark" else ctx.c["primary"]
        dec_bar = ctx.c["accent_alt"]
        add_rect(ctx.slide, MARGIN_X, dy, CONTENT_W, dec_h, dec_bg, border_hex=ctx.c["border"], rounded=True)
        add_rect(ctx.slide, MARGIN_X, dy, 0.12, dec_h, dec_bar)
        ctx.add_textbox(
            MARGIN_X + 0.26, dy + 0.08, CONTENT_W - 0.44, 0.24,
            text=decision.get("label", "THE REAL DECISION").upper(),
            font_name=ctx.f["heading"], font_size=9.5, color_hex=dec_bar, bold=True,
        )
        ctx.add_textbox(
            MARGIN_X + 0.26, dy + 0.32, CONTENT_W - 0.44, dec_h - 0.36,
            text=decision.get("text", ""),
            font_size=10.0, color_hex="#F1F5F9", cite_color_hex="#7DD3FC",
        )

    ctx.add_footer(data.get("small_print", ""))


def render_engineering_infographic(ctx: SlideContext, data: dict) -> None:
    """High-density engineering / domain infographic with top phase ribbon,
    asymmetric bespoke hero visual (or chart) + stacked technical insight cards, and bottom callout bar."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    # 1. Top Compact Phase / Domain Ribbon (4-5 chips)
    ribbon = data.get("ribbon_steps", [])[:5]
    if ribbon:
        rn = len(ribbon)
        rgap = 0.14
        rw = (CONTENT_W - rgap * (rn - 1)) / rn
        rh = 0.86
        for i, step in enumerate(ribbon):
            rx = MARGIN_X + i * (rw + rgap)
            ac = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, rx, y, rw, rh, ctx.c["surface"], border_hex=ac, border_pt=1.0, rounded=True)
            add_rect(ctx.slide, rx, y, rw, 0.06, ac)
            ctx.add_icon(step.get("icon", "layers"), rx + 0.10, y + 0.14, size_in=0.30, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
            ctx.add_textbox(
                rx + 0.46, y + 0.11, rw - 0.54, 0.26,
                text=step.get("title", "").upper(),
                font_name=ctx.f["heading"], font_size=8.5, color_hex=ac, bold=True,
            )
            ctx.add_textbox(
                rx + 0.10, y + 0.46, rw - 0.20, 0.36,
                text=step.get("detail", ""),
                font_size=8.2, color_hex=ctx.c["text_muted"],
            )
        y += rh + 0.16

    # 2. Middle Balanced Split: Left ~48% Hero Visual + Companion Pill Boxes,
    #    Right ~49.5% Proportionally Sized Insight Cards with Auto-Fitted Font Sizing
    bottom_bar = data.get("bottom_callout")
    bot_h = 0.56 if bottom_bar else 0.0
    mid_h = CONTENT_BOTTOM - y - (bot_h + 0.14 if bottom_bar else 0.0)

    left_w = CONTENT_W * 0.48
    right_w = CONTENT_W * 0.495
    right_x = MARGIN_X + left_w + CONTENT_W * 0.025

    _render_hero_column(ctx, MARGIN_X, y, left_w, mid_h, data)

    # Right Panel: Proportionally weighted stacked insight cards with organic font sizing
    cards = data.get("insight_cards", [])[:4]
    if cards:
        cgap = 0.12
        avail_h = mid_h - cgap * (len(cards) - 1)
        weights = [max(80, len(_strip_markup(c.get("body", ""))) + 45) for c in cards]
        tot_wt = sum(weights)
        cy = y
        for i, card in enumerate(cards):
            ch = avail_h * (weights[i] / tot_wt)
            ac = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, right_x, cy, right_w, ch, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
            add_rect(ctx.slide, right_x, cy, 0.10, ch, ac)
            ctx.add_icon(card.get("icon", "zap"), right_x + 0.20, cy + (ch - 0.38) / 2, size_in=0.38, fg_hex="#FFFFFF", bg_hex=ac)
            ctx.add_textbox(
                right_x + 0.70, cy + 0.08, right_w - 0.84, 0.28,
                text=card.get("title", ""),
                font_name=ctx.f["heading"], font_size=11.2, color_hex=ac, bold=True,
            )
            body_text = card.get("body", "")
            body_h = max(0.38, ch - 0.40)
            body_pt = _auto_font_size([body_text], right_w - 0.86, body_h, min_pt=9.0, max_pt=11.0, space_after_pt=1.0)
            ctx.add_textbox(
                right_x + 0.70, cy + 0.36, right_w - 0.84, body_h,
                text=body_text,
                font_size=body_pt, color_hex=ctx.c["text"],
            )
            cy += ch + cgap

    # 3. Bottom Callout Strip (Runtime Floors / Reality Check)
    if bottom_bar:
        by = y + mid_h + 0.14
        ac = ctx.c["accent"]
        add_rect(ctx.slide, MARGIN_X, by, CONTENT_W, bot_h, ctx.c["surface_alt"], border_hex=ac, rounded=True)
        pill = add_rect(ctx.slide, MARGIN_X + 0.12, by + 0.12, 2.25, 0.34, ac, rounded=True)
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        ctx.add_rich_runs(p, bottom_bar.get("label", "KEY BASELINE").upper(), font_name=ctx.f["heading"], font_size=8.5, color_hex="#FFFFFF", bold=True)
        ctx.add_textbox(
            MARGIN_X + 2.50, by + 0.10, CONTENT_W - 2.66, 0.40,
            text=bottom_bar.get("text", ""),
            font_size=9.5, color_hex=ctx.c["text"],
        )

    ctx.add_footer(data.get("small_print", ""))


def render_swimlane_pipeline(ctx: SlideContext, data: dict) -> None:
    """Two-phase horizontal swimlane pipeline inspired by CI/CD & DevSecOps infographics:
    stacked color-coded phase containers with centered header pills, numbered icon stages, and flow arrows."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    lanes = data.get("lanes", [])[:2]
    if lanes:
        lgap = 0.28
        avail_h = CONTENT_BOTTOM - y - 0.08
        lane_h = (avail_h - lgap * (len(lanes) - 1)) / len(lanes)
        step_counter = 1

        for l_idx, lane in enumerate(lanes):
            ly = y + l_idx * (lane_h + lgap)
            ac = ctx.c["chart_series"][l_idx % len(ctx.c["chart_series"])]
            lane_bg = ctx.c["surface"] if ctx.theme.get("mode") == "dark" else ctx.c["surface_alt"]

            # Outer rounded swimlane container
            add_rect(ctx.slide, MARGIN_X, ly + 0.16, CONTENT_W, lane_h - 0.16, lane_bg, border_hex=ac, border_pt=1.5, rounded=True)

            # Centered overlapping phase pill badge on top border
            pill_w = min(5.4, max(3.4, len(lane.get("title", "")) * 0.12 + 0.8))
            pill = add_rect(ctx.slide, MARGIN_X + (CONTENT_W - pill_w) / 2, ly, pill_w, 0.34, ac, rounded=True)
            p = pill.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            ctx.add_rich_runs(p, lane.get("title", f"PHASE {l_idx+1}").upper(), font_name=ctx.f["heading"], font_size=10.0, color_hex="#FFFFFF", bold=True)

            steps = lane.get("steps", [])[:5]
            if steps:
                sn = len(steps)
                arrow_w = 0.34
                inner_pad = 0.24
                usable_w = CONTENT_W - 2 * inner_pad - arrow_w * (sn - 1)
                sw = usable_w / sn
                st_y = ly + 0.44
                st_h = lane_h - 0.54

                for s_idx, st in enumerate(steps):
                    sx = MARGIN_X + inner_pad + s_idx * (sw + arrow_w)
                    s_ac = ctx.c["chart_series"][(l_idx * 2 + s_idx) % len(ctx.c["chart_series"])]

                    # Step card
                    add_rect(ctx.slide, sx, st_y, sw, st_h, ctx.c["surface_alt"] if ctx.theme.get("mode") == "dark" else ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)

                    # Numbered circular badge (top-left)
                    num_pill = add_rect(ctx.slide, sx + 0.10, st_y + 0.10, 0.30, 0.30, s_ac, rounded=True)
                    np = num_pill.text_frame.paragraphs[0]
                    np.alignment = PP_ALIGN.CENTER
                    ctx.add_rich_runs(np, str(st.get("number", step_counter)), font_name=ctx.f["heading"], font_size=9.5, color_hex="#FFFFFF", bold=True)
                    step_counter += 1

                    # Centered icon
                    icon_sz = min(0.50, st_h * 0.30)
                    ctx.add_icon(st.get("icon", "gear"), sx + (sw - icon_sz) / 2, st_y + 0.14, size_in=icon_sz, fg_hex="#FFFFFF", bg_hex=s_ac, badge_shape="circle")

                    # Stage title + organic body
                    ctx.add_textbox(
                        sx + 0.10, st_y + icon_sz + 0.22, sw - 0.20, 0.36,
                        text=st.get("title", ""),
                        font_name=ctx.f["heading"], font_size=10.5, color_hex=ctx.c["primary"], bold=True, align=PP_ALIGN.CENTER,
                    )
                    detail = st.get("detail", "")
                    det_h = max(0.36, st_h - icon_sz - 0.64)
                    det_pt = _auto_font_size([detail], sw - 0.22, det_h, min_pt=8.2, max_pt=9.8, space_after_pt=1.0)
                    ctx.add_textbox(
                        sx + 0.10, st_y + icon_sz + 0.58, sw - 0.20, det_h,
                        text=detail, font_size=det_pt, color_hex=ctx.c["text_muted"], align=PP_ALIGN.CENTER,
                    )

                    # Connector arrow to next stage
                    if s_idx < sn - 1:
                        ax = sx + sw + 0.04
                        ay = st_y + st_h * 0.38
                        ctx.add_textbox(ax, ay, arrow_w - 0.08, 0.36, text="➜", font_name=ctx.f["heading"], font_size=16.0, color_hex=ac, bold=True, align=PP_ALIGN.CENTER)

    ctx.add_footer(data.get("small_print", ""))


def render_hero_banner_pros_cons(ctx: SlideContext, data: dict) -> None:
    """Panoramic top hero banner + dual 50/50 2x2 pros/cons quadrant containers + bottom impact strip."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    # 1. Top Hero Framing Band: Right- (or Left-) aligned full-visibility Hero Visual
    #    paired with executive framing text & optional metric pills (never brutally crops the artwork!)
    impact = data.get("impact_bar")
    imp_h = 0.60 if impact else 0.0
    has_img = bool(data.get("image") and os.path.isfile(data["image"]))
    hero_h = 1.66 if has_img else 0.0

    if hero_h > 0:
        add_rect(ctx.slide, MARGIN_X, y, CONTENT_W, hero_h, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
        add_rect(ctx.slide, MARGIN_X, y, 0.10, hero_h, ctx.c["accent"])

        # Right- or left-aligned aspect-true visual box (~2.35" x 1.50" -> ~1.56:1 natural frame)
        img_pad = 0.08
        img_h = hero_h - 2 * img_pad
        img_w = min(3.45, img_h * 1.65)
        align_side = data.get("hero_align", "right").lower()

        if align_side == "left":
            img_x = MARGIN_X + 0.18
            txt_x = img_x + img_w + 0.24
            txt_w = CONTENT_W - (txt_x - MARGIN_X) - 0.18
        else:
            img_x = MARGIN_X + CONTENT_W - img_w - 0.14
            txt_x = MARGIN_X + 0.26
            txt_w = img_x - txt_x - 0.24

        img_buf = prepare_aspect_image(data["image"], img_w, img_h, radius_px=14, pad_bg_hex=ctx.c["cover_bg"])
        if img_buf:
            ctx.slide.shapes.add_picture(img_buf, Inches(img_x), Inches(y + img_pad), width=Inches(img_w), height=Inches(img_h))

        # Executive framing copy inside the complementary side of the banner
        ov = data.get("hero_overlay", "ARCHITECTURAL CONTEXT")
        pill = add_rect(ctx.slide, txt_x, y + 0.14, min(4.4, txt_w * 0.62), 0.32, ctx.c["accent"], rounded=True)
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        ctx.add_rich_runs(p, ov.upper(), font_name=ctx.f["heading"], font_size=8.8, color_hex="#FFFFFF", bold=True)

        summary = data.get("hero_summary", "")
        if summary:
            sum_pt = _auto_font_size([summary], txt_w, 0.56, min_pt=9.2, max_pt=11.0, space_after_pt=1.0)
            ctx.add_textbox(txt_x, y + 0.52, txt_w, 0.56, text=summary, font_size=sum_pt, color_hex=ctx.c["text"])

        # Optional inline metric pills along bottom of text area
        hpills = data.get("hero_pills", [])[:3]
        if hpills:
            pgap = 0.12
            pw = (txt_w - pgap * (len(hpills) - 1)) / len(hpills)
            py = y + hero_h - 0.48
            for idx, hp in enumerate(hpills):
                px = txt_x + idx * (pw + pgap)
                ac = ctx.c["chart_series"][idx % len(ctx.c["chart_series"])]
                b = add_rect(ctx.slide, px, py, pw, 0.36, ctx.c["surface_alt"], border_hex=ac, border_pt=0.9, rounded=True)
                bp = b.text_frame.paragraphs[0]
                bp.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(bp, f"**{hp.get('value', '')}**  {hp.get('label', '')}", font_size=8.5, color_hex=ctx.c["text"])

        y += hero_h + 0.14

    # 2. Middle 50/50 Dual Containers (Left: Benefits/Pros 2x2, Right: Caveats/Cons 2x2)
    mid_h = CONTENT_BOTTOM - y - (imp_h + 0.14 if impact else 0.0)
    col_gap = 0.22
    col_w = (CONTENT_W - col_gap) / 2

    panels = [
        (data.get("left_panel", {}), MARGIN_X, ctx.c["positive"], "#0F2A26" if ctx.theme.get("mode") == "dark" else "#ECFDF5"),
        (data.get("right_panel", {}), MARGIN_X + col_w + col_gap, ctx.c["negative"], "#2A151B" if ctx.theme.get("mode") == "dark" else "#FEF2F2"),
    ]

    for pdata, px, ac, bg_tint in panels:
        add_rect(ctx.slide, px, y, col_w, mid_h, bg_tint, border_hex=ac, border_pt=1.3, rounded=True)
        add_rect(ctx.slide, px, y, col_w, 0.36, ac, rounded=False)
        ctx.add_textbox(
            px + 0.14, y + 0.05, col_w - 0.28, 0.28,
            text=pdata.get("title", "").upper(),
            font_name=ctx.f["heading"], font_size=10.5, color_hex="#FFFFFF", bold=True, align=PP_ALIGN.CENTER,
        )
        items = pdata.get("items", [])[:4]
        if items:
            igap_x, igap_y = 0.12, 0.12
            cols = 2 if len(items) > 2 else 1
            rows = (len(items) + cols - 1) // cols
            iw = (col_w - 0.28 - igap_x * (cols - 1)) / cols
            ih = (mid_h - 0.54 - igap_y * (rows - 1)) / rows
            for idx, item in enumerate(items):
                r, c_i = divmod(idx, cols)
                ix = px + 0.14 + c_i * (iw + igap_x)
                iy = y + 0.46 + r * (ih + igap_y)
                add_rect(ctx.slide, ix, iy, iw, ih, ctx.c["surface"], border_hex=ctx.c["border"], rounded=True)
                ctx.add_icon(item.get("icon", "check"), ix + 0.10, iy + 0.12, size_in=0.34, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
                ctx.add_textbox(
                    ix + 0.50, iy + 0.10, iw - 0.58, 0.34,
                    text=item.get("title", ""),
                    font_name=ctx.f["heading"], font_size=9.8, color_hex=ctx.c["primary"], bold=True,
                )
                body = item.get("body", "")
                bh = max(0.36, ih - 0.48)
                bpt = _auto_font_size([body], iw - 0.20, bh, min_pt=8.2, max_pt=9.6, space_after_pt=1.0)
                ctx.add_textbox(ix + 0.10, iy + 0.46, iw - 0.20, bh, text=body, font_size=bpt, color_hex=ctx.c["text"])

    # 3. Bottom Impact / Synthesis Strip
    if impact:
        iy = y + mid_h + 0.14
        add_rect(ctx.slide, MARGIN_X, iy, CONTENT_W, imp_h, ctx.c["surface_alt"], border_hex=ctx.c["accent"], rounded=True)
        pill = add_rect(ctx.slide, MARGIN_X + 0.14, iy + 0.13, 2.30, 0.36, ctx.c["accent"], rounded=True)
        p = pill.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        ctx.add_rich_runs(p, impact.get("label", "KEY IMPACT").upper(), font_name=ctx.f["heading"], font_size=9.0, color_hex="#FFFFFF", bold=True)
        ctx.add_textbox(MARGIN_X + 2.58, iy + 0.11, CONTENT_W - 2.74, 0.42, text=impact.get("text", ""), font_size=9.8, color_hex=ctx.c["text"])

    ctx.add_footer(data.get("small_print", ""))


def render_three_pillar_flow(ctx: SlideContext, data: dict) -> None:
    """Three tall vertical numbered columns (e.g. Creation -> Storage -> Assertion) with bold pill headers
    and stacked visual step cards inside each column."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    pillars = data.get("pillars", [])[:3]
    if pillars:
        n = len(pillars)
        gap = 0.24
        cw = (CONTENT_W - gap * (n - 1)) / n
        total_h = CONTENT_BOTTOM - y

        for i, pil in enumerate(pillars):
            px = MARGIN_X + i * (cw + gap)
            ac = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]

            # Bold numbered pill header
            hdr = add_rect(ctx.slide, px, y, cw, 0.56, ac, rounded=True)
            p = hdr.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            ctx.add_rich_runs(p, f"{i+1}  ·  {pil.get('title', '').upper()}", font_name=ctx.f["heading"], font_size=11.5, color_hex="#FFFFFF", bold=True)
            if pil.get("subtitle"):
                p2 = hdr.text_frame.add_paragraph()
                p2.alignment = PP_ALIGN.CENTER
                ctx.add_rich_runs(p2, pil["subtitle"], font_size=8.2, color_hex="#F1F5F9")

            # Stacked visual step cards
            cards = pil.get("cards", [])[:4]
            if cards:
                cy0 = y + 0.68
                cgap = 0.14
                avail = total_h - 0.68 - cgap * (len(cards) - 1)
                weights = [max(60, len(_strip_markup(c.get("body", ""))) + 40) for c in cards]
                tw = sum(weights)
                cy = cy0
                for ci, card in enumerate(cards):
                    ch = avail * (weights[ci] / tw)
                    add_rect(ctx.slide, px, cy, cw, ch, ctx.c["surface"], border_hex=ac, border_pt=1.0, rounded=True)
                    ctx.add_icon(card.get("icon", "layers"), px + 0.14, cy + 0.14, size_in=0.38, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
                    ctx.add_textbox(
                        px + 0.60, cy + 0.12, cw - 0.72, 0.34,
                        text=card.get("title", ""),
                        font_name=ctx.f["heading"], font_size=10.5, color_hex=ac, bold=True,
                    )
                    body = card.get("body", "")
                    bh = max(0.38, ch - 0.54)
                    bpt = _auto_font_size([body], cw - 0.28, bh, min_pt=8.5, max_pt=10.5, space_after_pt=2.0)
                    ctx.add_textbox(px + 0.14, cy + 0.50, cw - 0.28, bh, text=body, font_size=bpt, color_hex=ctx.c["text"])
                    cy += ch + cgap

    ctx.add_footer(data.get("small_print", ""))


def render_governance_ecosystem_map(ctx: SlideContext, data: dict) -> None:
    """Enterprise ecosystem map: Left Inputs sidebar + Center 4-tier color-coded hierarchy/hero +
    Right Consumers & Outcomes sidebar + Bottom 3-stage Verification/Feedback loop."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = ctx.add_header(data.get("kicker", ""), data.get("title", ""), data.get("subtitle", ""))

    loop = data.get("feedback_loop", [])[:3]
    loop_h = 0.92 if loop else 0.0
    mid_h = CONTENT_BOTTOM - y - (loop_h + 0.14 if loop else 0.0)

    side_w = CONTENT_W * 0.225
    center_w = CONTENT_W * 0.51
    gap = CONTENT_W * 0.02
    cx = MARGIN_X + side_w + gap
    rx = cx + center_w + gap

    # Left Sidebar: INPUTS / DRIVERS
    left_box = data.get("inputs", {})
    add_rect(ctx.slide, MARGIN_X, y, side_w, mid_h, ctx.c["surface"], border_hex=ctx.c["primary"], border_pt=1.0, rounded=True)
    add_rect(ctx.slide, MARGIN_X, y, side_w, 0.34, ctx.c["primary"])
    ctx.add_textbox(MARGIN_X + 0.10, y + 0.05, side_w - 0.20, 0.26, text=left_box.get("title", "INPUTS (DRIVERS)").upper(), font_name=ctx.f["heading"], font_size=9.2, color_hex=ctx.c["cover_text"] if ctx.theme.get("mode") != "dark" else "#0F172A", bold=True, align=PP_ALIGN.CENTER)
    in_items = left_box.get("items", [])[:6]
    if in_items:
        ih = (mid_h - 0.44) / len(in_items)
        for idx, it in enumerate(in_items):
            iy = y + 0.40 + idx * ih
            ctx.add_icon(it.get("icon", "compass"), MARGIN_X + 0.10, iy + 0.06, size_in=0.26, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"])
            ctx.add_textbox(MARGIN_X + 0.42, iy + 0.04, side_w - 0.50, ih - 0.06, text=it.get("text", ""), font_size=8.6, color_hex=ctx.c["text"])

    # Center Stack: 4-Tier Hierarchy (or Hero Image + Tiers)
    tiers = data.get("tiers", [])[:4]
    if tiers:
        tgap = 0.10
        th = (mid_h - tgap * (len(tiers) - 1)) / len(tiers)
        for i, tier in enumerate(tiers):
            ty = y + i * (th + tgap)
            # Subtle pyramid taper from top to bottom (84% -> 100%)
            frac = 0.84 + 0.16 * (i / max(1, len(tiers) - 1))
            tw = center_w * frac
            tx = cx + (center_w - tw) / 2
            ac = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, tx, ty, tw, th, ac, rounded=True)
            ctx.add_textbox(
                tx + 0.16, ty + 0.08, tw - 0.32, 0.30,
                text=f"{i+1}. {tier.get('title', '').upper()}",
                font_name=ctx.f["heading"], font_size=10.8, color_hex="#FFFFFF", bold=True, align=PP_ALIGN.CENTER,
            )
            detail = tier.get("detail", "")
            dpt = _auto_font_size([detail], tw - 0.36, max(0.32, th - 0.38), min_pt=8.2, max_pt=9.6, space_after_pt=1.0)
            ctx.add_textbox(tx + 0.16, ty + 0.36, tw - 0.32, max(0.32, th - 0.40), text=detail, font_size=dpt, color_hex="#F1F5F9", align=PP_ALIGN.CENTER)

    # Right Sidebar: CONSUMERS & OUTCOMES
    right_box = data.get("outcomes", {})
    add_rect(ctx.slide, rx, y, side_w, mid_h, ctx.c["surface"], border_hex=ctx.c["positive"], border_pt=1.0, rounded=True)
    add_rect(ctx.slide, rx, y, side_w, 0.34, ctx.c["positive"])
    ctx.add_textbox(rx + 0.10, y + 0.05, side_w - 0.20, 0.26, text=right_box.get("title", "CONSUMERS & OUTCOMES").upper(), font_name=ctx.f["heading"], font_size=9.2, color_hex="#FFFFFF", bold=True, align=PP_ALIGN.CENTER)
    out_items = right_box.get("items", [])[:6]
    if out_items:
        oh = (mid_h - 0.44) / len(out_items)
        for idx, it in enumerate(out_items):
            oy = y + 0.40 + idx * oh
            ctx.add_icon(it.get("icon", "check"), rx + 0.10, oy + 0.06, size_in=0.26, fg_hex="#FFFFFF", bg_hex=ctx.c["positive"])
            ctx.add_textbox(rx + 0.42, oy + 0.04, side_w - 0.50, oh - 0.06, text=it.get("text", ""), font_size=8.6, color_hex=ctx.c["text"])

    # Bottom Continuous Feedback Loop (3 boxes: Evidence -> Verification -> Validation)
    if loop:
        ly = y + mid_h + 0.14
        bgap = 0.26
        bw = (CONTENT_W - bgap * (len(loop) - 1)) / len(loop)
        for i, stage in enumerate(loop):
            bx = MARGIN_X + i * (bw + bgap)
            ac = ctx.c["chart_series"][i % len(ctx.c["chart_series"])]
            add_rect(ctx.slide, bx, ly, bw, loop_h, ctx.c["surface_alt"], border_hex=ac, border_pt=1.0, rounded=True)
            add_rect(ctx.slide, bx, ly, bw, 0.26, ac)
            ctx.add_textbox(bx + 0.10, ly + 0.03, bw - 0.20, 0.22, text=stage.get("title", "").upper(), font_name=ctx.f["heading"], font_size=8.8, color_hex="#FFFFFF", bold=True, align=PP_ALIGN.CENTER)
            ctx.add_textbox(bx + 0.12, ly + 0.30, bw - 0.24, loop_h - 0.34, text=stage.get("detail", ""), font_size=8.4, color_hex=ctx.c["text"])
            if i < len(loop) - 1:
                ctx.add_textbox(bx + bw + 0.02, ly + 0.30, bgap - 0.04, 0.32, text="➜", font_size=14.0, color_hex=ac, bold=True, align=PP_ALIGN.CENTER)

    ctx.add_footer(data.get("small_print", ""))


# ---------------------------------------------------------------------------
# Gamma-Inspired Editorial & Atmospheric Layouts (Zero Borderitis, Generous Whitespace)
# ---------------------------------------------------------------------------

def render_gamma_bleed_split(ctx: SlideContext, data: dict) -> None:
    """Full-bleed magazine-style split: edge-to-edge hero artwork (41% width, full 7.5" height)
    paired with an airy, borderless editorial canvas with oversized typography and generous whitespace."""
    is_dark = ctx.theme.get("mode") == "dark"
    if is_dark:
        set_gradient_bg(ctx.slide, ctx.c["cover_bg"], ctx.c["bg"], glow_hex=ctx.c["accent"], glow_strength=0.10)
    else:
        set_gradient_bg(ctx.slide, ctx.c["bg"], ctx.c["surface_alt"], glow_hex=ctx.c["accent"], glow_strength=0.05)

    side = data.get("visual_side", "right").lower()
    img_w = 5.45  # ~41% full-bleed edge-to-edge
    if side == "left":
        img_x = 0.0
        txt_x = img_w + 0.62
        txt_w = 13.333 - txt_x - 0.60
    else:
        img_x = 13.333 - img_w
        txt_x = 0.68
        txt_w = img_x - txt_x - 0.62

    # Full-bleed hero artwork (edge-to-edge, zero boxy frame)
    img_path = data.get("image", "")
    img_buf = prepare_aspect_image(img_path, img_w, 7.5, radius_px=0, pad_bg_hex=ctx.c["cover_bg"]) if img_path else None
    if img_buf:
        ctx.slide.shapes.add_picture(img_buf, Inches(img_x), Inches(0), width=Inches(img_w), height=SLIDE_H)
    else:
        add_rect(ctx.slide, img_x, 0, img_w, 7.5, ctx.c["cover_bg"])

    # Subtle floating translucent-style stat badge near bottom of hero photo if provided
    if data.get("hero_badge"):
        hb = data["hero_badge"]
        bx = img_x + 0.36
        by = 6.18
        add_rect(ctx.slide, bx, by, img_w - 0.72, 0.88, ctx.c["cover_bg"], rounded=True)
        add_rect(ctx.slide, bx, by, 0.08, 0.88, ctx.c["accent"])
        ctx.add_textbox(bx + 0.24, by + 0.10, img_w - 1.12, 0.38, text=str(hb.get("metric", "")), font_name=ctx.f["heading"], font_size=18.0, color_hex=ctx.c["accent"], bold=True)
        ctx.add_textbox(bx + 0.24, by + 0.48, img_w - 1.12, 0.32, text=str(hb.get("label", "")), font_size=9.5, color_hex="#E2E8F0")

    # Airy editorial typography on the 59% canvas (NO outer boxes, NO heavy header bar)
    y = 0.56
    if data.get("kicker"):
        ctx.add_textbox(txt_x, y, txt_w, 0.28, text=data["kicker"].upper(), font_name=ctx.f["heading"], font_size=9.5, color_hex=ctx.c["accent"], bold=True)
        y += 0.32

    title = data.get("title", "")
    title_pt = 26.0 if len(title) > 62 else 30.0
    ctx.add_textbox(txt_x, y, txt_w, 1.25, text=title, font_name=ctx.f["heading"], font_size=title_pt, color_hex=ctx.c["primary"], bold=True)
    y += 1.28 if len(title) > 48 else 0.88

    if data.get("lead"):
        ctx.add_textbox(txt_x, y, txt_w, 0.72, text=data["lead"], font_size=12.5, color_hex=ctx.c["text_muted"])
        y += 0.86

    # Short understated accent rule (editorial signature)
    add_rect(ctx.slide, txt_x, y, 0.90, 0.05, ctx.c["accent"])
    y += 0.28

    # Borderless icon-anchored editorial points (generous whitespace, zero cages)
    points = data.get("points", [])[:4]
    if points:
        avail = 6.72 - y
        step_h = avail / len(points)
        for i, pt_item in enumerate(points):
            py = y + i * step_h
            ctx.add_icon(pt_item.get("icon", "check"), txt_x, py + 0.04, size_in=0.42, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"], badge_shape="rounded")
            ctx.add_textbox(txt_x + 0.58, py, txt_w - 0.58, 0.32, text=pt_item.get("heading", ""), font_name=ctx.f["heading"], font_size=13.0, color_hex=ctx.c["primary"], bold=True)
            body = pt_item.get("body", "")
            bpt = _auto_font_size([body], txt_w - 0.58, max(0.42, step_h - 0.38), min_pt=9.8, max_pt=11.5, space_after_pt=2.0)
            ctx.add_textbox(txt_x + 0.58, py + 0.32, txt_w - 0.58, max(0.42, step_h - 0.38), text=body, font_size=bpt, color_hex=ctx.c["text"])

    # Constrain compact footer cleanly to the text half so it never overlaps the full-bleed photo
    sp = data.get("small_print", "")
    sp_color = "#CBD5E1" if is_dark else ctx.c["small_print"]
    accent_c = "#38BDF8" if is_dark else ctx.c["accent"]
    if sp:
        ctx.add_textbox(txt_x, 6.86, txt_w, 0.26, text=sp, font_size=6.9, color_hex=sp_color, italic=True, cite_color_hex=accent_c)
    fn_tb = ctx.slide.shapes.add_textbox(Inches(txt_x), Inches(7.16), Inches(txt_w - 0.72), Inches(0.24))
    fn_tf = fn_tb.text_frame
    fn_tf.word_wrap = True
    fn_tf.margin_left = fn_tf.margin_right = fn_tf.margin_top = fn_tf.margin_bottom = Inches(0.0)
    fn_p = fn_tf.paragraphs[0]
    if ctx.cited_ids:
        for i, ref_id in enumerate(sorted(ctx.cited_ids, key=lambda x: int(x) if str(x).isdigit() else 999)):
            ref_obj = ctx.refs.get(ref_id, {})
            lbl = ref_obj.get("label", f"Ref {ref_id}")
            if len(lbl) > 36:
                lbl = lbl[:33] + "..."
            url = ref_obj.get("url", "")
            if i > 0:
                sep = fn_p.add_run()
                sep.text = " · "
                sep.font.name = ctx.f["body"]
                sep.font.size = Pt(6.6)
                sep.font.color.rgb = rgb(sp_color)
            for txt_part, is_b, col in ((f"[{ref_id}] ", True, accent_c), (lbl, False, sp_color)):
                r = fn_p.add_run()
                r.text = txt_part
                r.font.name = ctx.f["body"]
                r.font.size = Pt(6.6)
                r.font.bold = is_b
                r.font.color.rgb = rgb(col)
                if url:
                    r.hyperlink.address = url
    ctx.add_textbox(txt_x + txt_w - 0.68, 7.16, 0.68, 0.24, text=f"{ctx.slide_num:02d}/{ctx.total_slides:02d}", font_name=ctx.f["heading"], font_size=7.2, color_hex=sp_color, bold=True, align=PP_ALIGN.RIGHT)


def render_gamma_bento_showcase(ctx: SlideContext, data: dict) -> None:
    """Gamma-style borderless Bento grid on a silky atmospheric gradient: 60-30-10 color restraint,
    soft tonal cards (ZERO harsh outline borders), generous padding, and one oversized focal anchor."""
    is_dark = ctx.theme.get("mode") == "dark"
    if is_dark:
        set_gradient_bg(ctx.slide, ctx.c["cover_bg"], ctx.c["bg"], glow_hex=ctx.c["accent"], glow_strength=0.12)
    else:
        set_gradient_bg(ctx.slide, ctx.c["bg"], ctx.c["surface_alt"], glow_hex=ctx.c["accent"], glow_strength=0.06)

    # Clean airy header (no rigid top stripe or heavy divider)
    y = 0.44
    if data.get("kicker"):
        ctx.add_textbox(0.68, y, CONTENT_W - 0.26, 0.24, text=data["kicker"].upper(), font_name=ctx.f["heading"], font_size=9.2, color_hex=ctx.c["accent"], bold=True)
        y += 0.26
    b_title = data.get("title", "")
    ctx.add_textbox(0.68, y, CONTENT_W - 0.26, 0.90, text=b_title, font_name=ctx.f["heading"], font_size=24.0, color_hex=ctx.c["primary"], bold=True)
    y += 0.96 if len(b_title) > 52 else 0.72

    # Asymmetric Bento Grid: Left 40% Focal Anchor Card + Right 57.5% 2x2 Borderless Soft Tiles
    grid_x = 0.68
    grid_w = 13.333 - 1.36
    grid_h = CONTENT_BOTTOM - y - 0.06
    gap = 0.24
    left_w = grid_w * 0.39
    right_w = grid_w - left_w - gap
    right_x = grid_x + left_w + gap

    # Left Focal Tile (either Hero Visual + Stat, or Accent Verdict Anchor)
    focal = data.get("focal", {})
    focal_bg = ctx.c["surface_alt"] if is_dark else ctx.c["primary"]
    add_rect(ctx.slide, grid_x, y, left_w, grid_h, focal_bg, rounded=True)
    img_path = data.get("image", "")
    if img_path and os.path.isfile(img_path):
        ih = grid_h * 0.56
        ibuf = prepare_aspect_image(img_path, left_w - 0.36, ih, radius_px=14, pad_bg_hex=focal_bg)
        if ibuf:
            ctx.slide.shapes.add_picture(ibuf, Inches(grid_x + 0.18), Inches(y + 0.18), width=Inches(left_w - 0.36), height=Inches(ih))
        fy = y + ih + 0.32
    else:
        ctx.add_icon(focal.get("icon", "shield"), grid_x + 0.32, y + 0.36, size_in=0.58, fg_hex="#FFFFFF", bg_hex=ctx.c["accent"], badge_shape="rounded")
        fy = y + 1.15

    if focal.get("metric"):
        ctx.add_textbox(grid_x + 0.32, fy, left_w - 0.64, 0.64, text=str(focal["metric"]), font_name=ctx.f["heading"], font_size=34.0, color_hex=ctx.c["accent"], bold=True)
        fy += 0.64
    ctx.add_textbox(grid_x + 0.32, fy, left_w - 0.64, 0.38, text=focal.get("title", ""), font_name=ctx.f["heading"], font_size=14.0, color_hex="#FFFFFF", bold=True)
    ctx.add_textbox(grid_x + 0.32, fy + 0.38, left_w - 0.64, max(0.55, y + grid_h - fy - 0.52), text=focal.get("body", ""), font_size=10.5, color_hex="#CBD5E1")

    # Right 2x2 Borderless Soft Bento Tiles (NO harsh borders — pure soft elevation & whitespace)
    tiles = data.get("tiles", [])[:4]
    if tiles:
        tw = (right_w - gap) / 2
        th = (grid_h - gap) / 2
        for idx, tile in enumerate(tiles):
            r, c_i = divmod(idx, 2)
            tx = right_x + c_i * (tw + gap)
            ty = y + r * (th + gap)
            # Restrained 2-tone accent (primary accent vs semantic highlight only when flagged)
            t_ac = ctx.c.get(tile.get("tone", ""), ctx.c["accent"])
            add_rect(ctx.slide, tx, ty, tw, th, ctx.c["surface"], rounded=True)
            ctx.add_icon(tile.get("icon", "layers"), tx + 0.26, ty + 0.26, size_in=0.40, fg_hex="#FFFFFF", bg_hex=t_ac, badge_shape="rounded")
            if tile.get("tag"):
                ctx.add_textbox(tx + 0.78, ty + 0.32, tw - 1.00, 0.28, text=tile["tag"].upper(), font_name=ctx.f["heading"], font_size=8.5, color_hex=t_ac, bold=True)
            ctx.add_textbox(tx + 0.26, ty + 0.80, tw - 0.52, 0.38, text=tile.get("title", ""), font_name=ctx.f["heading"], font_size=13.0, color_hex=ctx.c["primary"], bold=True)
            body = tile.get("body", "")
            bh = max(0.60, th - 1.32)
            bpt = _auto_font_size([body], tw - 0.52, bh, min_pt=9.5, max_pt=11.0, space_after_pt=2.0)
            ctx.add_textbox(tx + 0.26, ty + 1.20, tw - 0.52, bh, text=body, font_size=bpt, color_hex=ctx.c["text_muted"])

    ctx.add_footer(data.get("small_print", ""))


def render_gamma_editorial_pillars(ctx: SlideContext, data: dict) -> None:
    """Magazine-grade borderless 3-column editorial layout: warm atmospheric canvas,
    large display headline, oversized muted numerals (01/02/03), airy whitespace, and a calm takeaway strip."""
    is_dark = ctx.theme.get("mode") == "dark"
    if is_dark:
        set_gradient_bg(ctx.slide, ctx.c["cover_bg"], ctx.c["bg"], glow_hex=ctx.c["accent"], glow_strength=0.10)
    else:
        set_gradient_bg(ctx.slide, ctx.c["bg"], ctx.c["surface_alt"], glow_hex=ctx.c["accent"], glow_strength=0.05)

    mx = 0.72
    mw = 13.333 - 2 * mx
    y = 0.52
    if data.get("kicker"):
        ctx.add_textbox(mx, y, mw, 0.26, text=data["kicker"].upper(), font_name=ctx.f["heading"], font_size=9.5, color_hex=ctx.c["accent"], bold=True)
        y += 0.28
    ctx.add_textbox(mx, y, mw, 0.82, text=data.get("title", ""), font_name=ctx.f["heading"], font_size=26.0, color_hex=ctx.c["primary"], bold=True)
    y += 0.88
    if data.get("subtitle"):
        ctx.add_textbox(mx, y, mw * 0.85, 0.44, text=data["subtitle"], font_size=12.5, color_hex=ctx.c["text_muted"])
        y += 0.56

    # 3 Airy Borderless Editorial Columns separated by whisper-thin vertical hairlines
    pillars = data.get("pillars", [])[:3]
    takeaway = data.get("takeaway")
    tk_h = 0.78 if takeaway else 0.0
    col_h = CONTENT_BOTTOM - y - (tk_h + 0.26 if takeaway else 0.10)

    if pillars:
        n = len(pillars)
        gap = 0.52
        cw = (mw - gap * (n - 1)) / n
        for i, pil in enumerate(pillars):
            px = mx + i * (cw + gap)
            if i > 0:
                add_rect(ctx.slide, px - gap / 2, y + 0.16, 0.012, col_h - 0.32, ctx.c["border"])

            # Oversized refined numeral + subtle icon
            ctx.add_textbox(px, y, 1.20, 0.76, text=f"0{i+1}", font_name=ctx.f["heading"], font_size=38.0, color_hex=ctx.c["accent"], bold=True)
            ctx.add_icon(pil.get("icon", "compass"), px + cw - 0.44, y + 0.14, size_in=0.44, fg_hex="#FFFFFF", bg_hex=ctx.c["primary"] if not is_dark else ctx.c["surface_alt"], badge_shape="rounded")

            ctx.add_textbox(px, y + 0.84, cw, 0.44, text=pil.get("title", ""), font_name=ctx.f["heading"], font_size=15.0, color_hex=ctx.c["primary"], bold=True)
            add_rect(ctx.slide, px, y + 1.32, 0.55, 0.04, ctx.c["accent"])

            bullets = pil.get("bullets", [])[:4]
            bh = max(1.2, col_h - 1.52)
            bpt = _auto_font_size(bullets, cw, bh, min_pt=10.0, max_pt=12.0, space_after_pt=8.0)
            tb = ctx.slide.shapes.add_textbox(Inches(px), Inches(y + 1.48), Inches(cw), Inches(bh))
            tf = tb.text_frame
            tf.word_wrap = True
            for bi, b in enumerate(bullets):
                p = tf.paragraphs[0] if bi == 0 else tf.add_paragraph()
                p.space_after = Pt(8)
                ctx.add_rich_runs(p, b, font_size=bpt, color_hex=ctx.c["text"])

    if takeaway:
        ty = y + col_h + 0.20
        add_rect(ctx.slide, mx, ty, mw, tk_h, ctx.c["surface"], rounded=True)
        add_rect(ctx.slide, mx, ty, 0.10, tk_h, ctx.c["accent"])
        ctx.add_textbox(mx + 0.30, ty + 0.12, mw - 0.50, 0.24, text=takeaway.get("label", "KEY TAKEAWAY").upper(), font_name=ctx.f["heading"], font_size=8.8, color_hex=ctx.c["accent"], bold=True)
        ctx.add_textbox(mx + 0.30, ty + 0.36, mw - 0.50, 0.36, text=takeaway.get("text", ""), font_size=11.0, color_hex=ctx.c["primary"], bold=True)

    ctx.add_footer(data.get("small_print", ""))


# ---------------------------------------------------------------------------
# SlidesPilot-Inspired Airy Pastel Studio Layouts (Pure White Canvas, Soft Pastel Cards, Floating White Pills)
# ---------------------------------------------------------------------------

def _pastel_palettes(ctx: SlideContext):
    tints = ctx.c.get("pastel_tints", ["#EFF6FF", "#ECFDF5", "#FFFBEB", "#F5F3FF", "#FEF2F2"])
    accents = ctx.c.get("pastel_accents", ["#2563EB", "#059669", "#D97706", "#7C3AED", "#DC2626"])
    return tints, accents


def _add_clean_airy_header(ctx: SlideContext, title: str, subtitle: str = "", kicker: str = "") -> float:
    """Airy SlidesPilot-style header on pure white canvas: no top stripe, no heavy divider, supports {{two-tone}} accent."""
    mx = 0.65
    mw = 13.333 - 2 * mx
    y = 0.38
    if kicker:
        ctx.add_textbox(mx, y, mw, 0.24, text=kicker.upper(), font_name=ctx.f["heading"], font_size=8.8, color_hex=ctx.c["accent"], bold=True)
        y += 0.24
    ctx.add_textbox(mx, y, mw, 0.56, text=title, font_name=ctx.f["heading"], font_size=24.0, color_hex=ctx.c["primary"], bold=True)
    y += 0.54
    if subtitle:
        ctx.add_textbox(mx, y, mw, 0.42, text=subtitle, font_size=11.0, color_hex=ctx.c["text_muted"])
        y += 0.46
    else:
        y += 0.14
    return y


def render_pastel_quadrant_cards(ctx: SlideContext, data: dict) -> None:
    """2x2 borderless soft-pastel cards (Sky, Mint, Cream, Lavender) on a pure white canvas
    with generous left icon medallions — inspired by SlidesPilot executive summary slides."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = _add_clean_airy_header(ctx, data.get("title", ""), data.get("subtitle", ""), data.get("kicker", ""))
    tints, accents = _pastel_palettes(ctx)

    mx = 0.72
    mw = 13.333 - 2 * mx
    cards = data.get("cards", [])[:4]
    if cards:
        gap_x, gap_y = 0.30, 0.28
        cw = (mw - gap_x) / 2
        ch = min(2.32, (CONTENT_BOTTOM - y - gap_y) / 2)
        y_start = y + max(0.0, (CONTENT_BOTTOM - y - (2 * ch + gap_y)) / 2)
        for idx, card in enumerate(cards):
            r, c_i = divmod(idx, 2)
            cx = mx + c_i * (cw + gap_x)
            cy = y_start + r * (ch + gap_y)
            tint = tints[idx % len(tints)]
            ac = accents[idx % len(accents)]

            # Borderless soft pastel card
            add_rect(ctx.slide, cx, cy, cw, ch, tint, rounded=True)

            # Generous left white squircle medallion + centered icon
            med_sz = 0.92
            add_rect(ctx.slide, cx + 0.28, cy + (ch - med_sz) / 2, med_sz, med_sz, "#FFFFFF", rounded=True)
            ctx.add_icon(card.get("icon", "shield"), cx + 0.28 + 0.16, cy + (ch - med_sz) / 2 + 0.16, size_in=0.60, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")

            tx = cx + 1.42
            tw = cw - 1.66
            ctx.add_textbox(tx, cy + 0.24, tw, 0.42, text=card.get("title", ""), font_name=ctx.f["heading"], font_size=16.0, color_hex=ac, bold=True)
            body = card.get("body", "")
            bh = max(0.95, ch - 0.80)
            bpt = _auto_font_size([body], tw, bh, min_pt=11.5, max_pt=13.5, space_after_pt=2.0)
            ctx.add_textbox(tx, cy + 0.68, tw, bh, text=body, font_size=bpt, color_hex=ctx.c["text"])

    ctx.add_footer(data.get("small_print", ""))


def render_dual_pill_list(ctx: SlideContext, data: dict) -> None:
    """Two tall soft-pastel columns with rounded colored header bars, each containing
    4-5 crisp floating white pill rows with numbered badges & icons."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = _add_clean_airy_header(ctx, data.get("title", ""), data.get("subtitle", ""), data.get("kicker", ""))
    tints, accents = _pastel_palettes(ctx)

    mx = 0.70
    mw = 13.333 - 2 * mx
    cols = [data.get("left_column", {}), data.get("right_column", {})]
    gap = 0.30
    cw = (mw - gap) / 2
    max_rows = max(len(c.get("rows", [])[:5]) for c in cols) or 1
    rgap = 0.12
    rh = min(0.82, (CONTENT_BOTTOM - y - 0.96 - rgap * (max_rows - 1)) / max_rows)
    col_h = 0.84 + max_rows * rh + (max_rows - 1) * rgap + 0.16
    y_start = y + max(0.0, (CONTENT_BOTTOM - y - col_h) / 2)

    for ci, col in enumerate(cols):
        cx = mx + ci * (cw + gap)
        tint = tints[ci % len(tints)]
        ac = accents[ci % len(accents)]

        # Soft pastel outer container hugging its pill rows cleanly
        add_rect(ctx.slide, cx, y_start, cw, col_h, tint, rounded=True)

        # Rounded colored header bar
        add_rect(ctx.slide, cx + 0.16, y_start + 0.14, cw - 0.32, 0.54, ac, rounded=True)
        ctx.add_icon(col.get("icon", "shield"), cx + 0.28, y_start + 0.23, size_in=0.36, fg_hex=ac, bg_hex="#FFFFFF", badge_shape="rounded")
        ctx.add_textbox(cx + 0.76, y_start + 0.22, cw - 1.00, 0.38, text=col.get("title", ""), font_name=ctx.f["heading"], font_size=14.0, color_hex="#FFFFFF", bold=True)

        # Sleek floating white pill rows with bolder, larger typography
        rows = col.get("rows", [])[:5]
        if rows:
            ry0 = y_start + 0.82
            for ri, row in enumerate(rows):
                ry = ry0 + ri * (rh + rgap)
                r_ac = accents[(ci + ri) % len(accents)]
                add_rect(ctx.slide, cx + 0.16, ry, cw - 0.32, rh, "#FFFFFF", rounded=True)

                if col.get("numbered", False):
                    num_b = add_rect(ctx.slide, cx + 0.28, ry + (rh - 0.36) / 2, 0.36, 0.36, tints[ri % len(tints)], rounded=True)
                    np = num_b.text_frame.paragraphs[0]
                    np.alignment = PP_ALIGN.CENTER
                    ctx.add_rich_runs(np, str(ri + 1), font_name=ctx.f["heading"], font_size=11.0, color_hex=r_ac, bold=True)
                    ctx.add_icon(row.get("icon", "check"), cx + 0.74, ry + (rh - 0.42) / 2, size_in=0.42, fg_hex="#FFFFFF", bg_hex=r_ac, badge_shape="rounded")
                    tx = cx + 1.28
                else:
                    ctx.add_icon(row.get("icon", "check"), cx + 0.28, ry + (rh - 0.44) / 2, size_in=0.44, fg_hex="#FFFFFF", bg_hex=r_ac, badge_shape="rounded")
                    tx = cx + 0.86

                tw = (cx + cw - 0.24) - tx
                ctx.add_textbox(tx, ry + 0.08, tw, 0.30, text=row.get("heading", ""), font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["primary"], bold=True)
                det = row.get("detail", "")
                dpt = _auto_font_size([det], tw, max(0.32, rh - 0.40), min_pt=10.0, max_pt=11.5, space_after_pt=1.0)
                ctx.add_textbox(tx, ry + 0.38, tw, max(0.32, rh - 0.40), text=det, font_size=dpt, color_hex=ctx.c["text_muted"])

    ctx.add_footer(data.get("small_print", ""))


def render_workstream_playbook(ctx: SlideContext, data: dict) -> None:
    """Three tall soft-pastel workstream columns (WS 1, WS 2, WS 3), each containing
    3-4 crisp white numbered step cards (01-04) with icons."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = _add_clean_airy_header(ctx, data.get("title", ""), data.get("subtitle", ""), data.get("kicker", ""))
    tints, accents = _pastel_palettes(ctx)

    mx = 0.70
    mw = 13.333 - 2 * mx
    streams = data.get("workstreams", [])[:3]
    if streams:
        gap = 0.26
        cw = (mw - gap * (len(streams) - 1)) / len(streams)
        max_steps = max(len(s.get("steps", [])[:4]) for s in streams) or 1
        sgap = 0.14
        sh = min(0.96, (CONTENT_BOTTOM - y - 1.02 - sgap * (max_steps - 1)) / max_steps)
        col_h = 0.90 + max_steps * sh + (max_steps - 1) * sgap + 0.16
        y_start = y + max(0.0, (CONTENT_BOTTOM - y - col_h) / 2)

        for si, ws in enumerate(streams):
            cx = mx + si * (cw + gap)
            tint = tints[si % len(tints)]
            ac = accents[si % len(accents)]

            add_rect(ctx.slide, cx, y_start, cw, col_h, tint, rounded=True)
            ctx.add_icon(ws.get("icon", "gear"), cx + 0.20, y_start + 0.18, size_in=0.50, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
            ctx.add_textbox(cx + 0.80, y_start + 0.14, cw - 0.96, 0.24, text=ws.get("code", f"WS {si+1}").upper(), font_name=ctx.f["heading"], font_size=9.5, color_hex=ac, bold=True)
            ctx.add_textbox(cx + 0.80, y_start + 0.36, cw - 0.96, 0.42, text=ws.get("title", ""), font_name=ctx.f["heading"], font_size=14.0, color_hex=ctx.c["primary"], bold=True)

            steps = ws.get("steps", [])[:4]
            if steps:
                sy0 = y_start + 0.88
                for idx, st in enumerate(steps):
                    sy = sy0 + idx * (sh + sgap)
                    add_rect(ctx.slide, cx + 0.16, sy, cw - 0.32, sh, "#FFFFFF", rounded=True)
                    ctx.add_textbox(cx + 0.24, sy + (sh - 0.32) / 2, 0.38, 0.32, text=f"0{idx+1}", font_name=ctx.f["heading"], font_size=11.0, color_hex=ac, bold=True)
                    ctx.add_icon(st.get("icon", "check"), cx + 0.64, sy + (sh - 0.38) / 2, size_in=0.38, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="circle")
                    body = st.get("text", "")
                    tw = cw - 1.24
                    bpt = _auto_font_size([body], tw, sh - 0.14, min_pt=10.5, max_pt=12.0, space_after_pt=1.0)
                    ctx.add_textbox(cx + 1.10, sy + 0.08, tw, sh - 0.14, text=body, font_size=bpt, color_hex=ctx.c["text"], valign=MSO_ANCHOR.MIDDLE)

    ctx.add_footer(data.get("small_print", ""))


def render_pastel_checklist_rows(ctx: SlideContext, data: dict) -> None:
    """Airy horizontal pastel checklist strips (Ownership + Control Area + Action Target)
    replacing rigid grid tables with soft, scannable rounded bands."""
    set_slide_bg(ctx.slide, data.get("background") or ctx.c["bg"])
    y = _add_clean_airy_header(ctx, data.get("title", ""), data.get("subtitle", ""), data.get("kicker", ""))
    tints, accents = _pastel_palettes(ctx)

    mx = 0.65
    mw = 13.333 - 2 * mx
    headers = data.get("headers", ["Ownership Layer", "Control Area", "Required Action & Assurance Target"])
    col_w1, col_w2 = mw * 0.21, mw * 0.22
    col_w3 = mw - col_w1 - col_w2 - 0.20

    # Clean borderless column header labels
    ctx.add_textbox(mx + 0.18, y, col_w1, 0.28, text=headers[0], font_name=ctx.f["heading"], font_size=10.5, color_hex=ctx.c["text_muted"], bold=True)
    ctx.add_textbox(mx + col_w1 + 0.14, y, col_w2, 0.28, text=headers[1], font_name=ctx.f["heading"], font_size=10.5, color_hex=ctx.c["text_muted"], bold=True)
    ctx.add_textbox(mx + col_w1 + col_w2 + 0.22, y, col_w3, 0.28, text=headers[2], font_name=ctx.f["heading"], font_size=10.5, color_hex=ctx.c["text_muted"], bold=True)
    y += 0.34

    rows = data.get("rows", [])[:5]
    if rows:
        rgap = 0.16
        rh = min(0.86, (CONTENT_BOTTOM - y - rgap * (len(rows) - 1)) / len(rows))
        y_start = y + max(0.0, (CONTENT_BOTTOM - y - (len(rows) * rh + (len(rows) - 1) * rgap)) / 2)
        for i, row in enumerate(rows):
            ry = y_start + i * (rh + rgap)
            tint = tints[i % len(tints)]
            ac = accents[i % len(accents)]
            add_rect(ctx.slide, mx, ry, mw, rh, tint, rounded=True)
            add_rect(ctx.slide, mx, ry, 0.09, rh, ac)

            # Col 1: Owner + icon
            ctx.add_icon(row.get("owner_icon", "users"), mx + 0.22, ry + (rh - 0.42) / 2, size_in=0.42, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="rounded")
            ctx.add_textbox(mx + 0.72, ry + 0.08, col_w1 - 0.62, rh - 0.16, text=row.get("owner", ""), font_name=ctx.f["heading"], font_size=12.0, color_hex=ctx.c["primary"], bold=True, valign=MSO_ANCHOR.MIDDLE)

            # Col 2: Control Area + icon
            c2x = mx + col_w1 + 0.14
            ctx.add_icon(row.get("control_icon", "shield"), c2x, ry + (rh - 0.40) / 2, size_in=0.40, fg_hex="#FFFFFF", bg_hex=ac, badge_shape="circle")
            ctx.add_textbox(c2x + 0.48, ry + 0.08, col_w2 - 0.50, rh - 0.16, text=row.get("control", ""), font_name=ctx.f["heading"], font_size=11.8, color_hex=ac, bold=True, valign=MSO_ANCHOR.MIDDLE)

            # Col 3: Action Target (larger, crisper typography)
            c3x = mx + col_w1 + col_w2 + 0.22
            act = row.get("action", "")
            apt = _auto_font_size([act], col_w3 - 0.18, rh - 0.14, min_pt=10.5, max_pt=12.0, space_after_pt=1.0)
            ctx.add_textbox(c3x, ry + 0.06, col_w3 - 0.18, rh - 0.12, text=act, font_size=apt, color_hex=ctx.c["text"], valign=MSO_ANCHOR.MIDDLE)

    ctx.add_footer(data.get("small_print", ""))


LAYOUT_DISPATCH = {
    "cover": render_cover,
    "section_divider": render_section_divider,
    "executive_summary": render_executive_summary,
    "two_column_visual": render_two_column_visual,
    "chart_and_insights": render_chart_and_insights,
    "kpi_dashboard": render_kpi_dashboard,
    "comparison_matrix": render_comparison_matrix,
    "process_timeline": render_process_timeline,
    "multi_card_grid": render_multi_card_grid,
    "architecture_layers": render_architecture_layers,
    "quote_spotlight": render_quote_spotlight,
    "closing_cta": render_closing_cta,
    "risk_verdict_split": render_risk_verdict_split,
    "engineering_infographic": render_engineering_infographic,
    "swimlane_pipeline": render_swimlane_pipeline,
    "hero_banner_pros_cons": render_hero_banner_pros_cons,
    "three_pillar_flow": render_three_pillar_flow,
    "governance_ecosystem_map": render_governance_ecosystem_map,
    "gamma_bleed_split": render_gamma_bleed_split,
    "gamma_bento_showcase": render_gamma_bento_showcase,
    "gamma_editorial_pillars": render_gamma_editorial_pillars,
    "pastel_quadrant_cards": render_pastel_quadrant_cards,
    "dual_pill_list": render_dual_pill_list,
    "workstream_playbook": render_workstream_playbook,
    "pastel_checklist_rows": render_pastel_checklist_rows,
}


def _set_theme_hyperlink_colors(prs: Presentation, hlink_hex: str, fol_hex: str) -> None:
    """Update Slide Master theme <a:hlink> and <a:folHlink> so clickable links have high contrast on dark slides."""
    from lxml import etree
    a_ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    h_val = hlink_hex.strip().lstrip("#").upper()
    f_val = fol_hex.strip().lstrip("#").upper()
    for rel in prs.slide_masters[0].part.rels.values():
        if "theme" in rel.reltype:
            theme_part = rel.target_part
            root = etree.fromstring(theme_part.blob)
            for tag, val in (("hlink", h_val), ("folHlink", f_val)):
                node = root.find(f".//{{{a_ns}}}clrScheme/{{{a_ns}}}{tag}")
                if node is not None:
                    for child in list(node):
                        node.remove(child)
                    srgb = etree.SubElement(node, f"{{{a_ns}}}srgbClr")
                    srgb.set("val", val)
            theme_part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def build_deck(spec_path: str, output_path: str, theme_override: str = "", font_override: str = "") -> str:
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    themes_path = os.path.join(SKILL_ROOT, "assets", "themes.json")
    with open(themes_path, "r", encoding="utf-8") as f:
        themes = json.load(f)

    theme_slug = theme_override or spec.get("theme", "executive-navy")
    if theme_slug not in themes:
        raise ValueError(f"Unknown theme '{theme_slug}'. Available: {', '.join(sorted(themes.keys()))}")
    theme = themes[theme_slug]
    global_font = font_override or spec.get("font", "")

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    if theme.get("mode") == "dark":
        _set_theme_hyperlink_colors(prs, "#38BDF8", "#7DD3FC")
    blank_layout = prs.slide_layouts[6]

    deck_refs = spec.get("references", {}) or {}
    footer_brand = spec.get("footer_brand", "")
    slides = spec.get("slides", [])
    total = len(slides)

    for idx, sdata in enumerate(slides, start=1):
        slide = prs.slides.add_slide(blank_layout)
        merged_refs = {**deck_refs, **(sdata.get("references", {}) or {})}
        # Support per-slide theme switching and corporate font override (e.g. --font Scotia)
        s_theme_slug = sdata.get("theme") or theme_slug
        base_t = themes.get(s_theme_slug, theme)
        s_font = sdata.get("font") or global_font
        if s_font:
            s_theme = {
                **base_t,
                "fonts": {**base_t["fonts"], "heading": s_font, "body": s_font},
            }
        else:
            s_theme = base_t
        ctx = SlideContext(slide, s_theme, merged_refs, idx, total, footer_brand)
        layout = sdata.get("layout", "executive_summary")
        renderer = LAYOUT_DISPATCH.get(layout)
        if not renderer:
            raise ValueError(f"Slide {idx}: unknown layout '{layout}'. Valid: {', '.join(sorted(LAYOUT_DISPATCH.keys()))}")
        renderer(ctx, sdata)

        if sdata.get("speaker_notes"):
            slide.notes_slide.notes_text_frame.text = sdata["speaker_notes"]

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    prs.save(output_path)
    print(f"Generated {total} slides -> {output_path} (theme: {theme_slug})")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a multi-plane themed .pptx deck from JSON spec.")
    parser.add_argument("--input", "-i", help="Path to deck_spec.json")
    parser.add_argument("--output", "-o", help="Path to output .pptx")
    parser.add_argument("--theme", "-t", default="", help="Override theme slug from assets/themes.json")
    parser.add_argument("--font", "-f", default="", help="Override heading & body font family across all slides (e.g., 'Scotia', 'Open Sans')")
    parser.add_argument("--validate", action="store_true", help="Run scripts/gate_check.py after generation")
    parser.add_argument("--list-themes", action="store_true", help="List available theme slugs and exit")
    args = parser.parse_args()

    if args.list_themes:
        themes_path = os.path.join(SKILL_ROOT, "assets", "themes.json")
        with open(themes_path, "r", encoding="utf-8") as f:
            themes = json.load(f)
        for slug, info in themes.items():
            print(f"  {slug:20s} — {info['name']}: {info['description']}")
        return 0

    if not args.input or not args.output:
        parser.error("--input and --output are required unless --list-themes is specified.")

    build_deck(args.input, args.output, theme_override=args.theme, font_override=args.font)

    if args.validate:
        from gate_check import run_gate
        errors, warnings = run_gate(args.input, args.output, args.theme)
        print(f"=== QA GATE: {len(errors)} error(s), {len(warnings)} warning(s) ===")
        for w in warnings:
            print(f"  [WARN]  {w}")
        for e in errors:
            print(f"  [ERROR] {e}")
        return 1 if errors else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
