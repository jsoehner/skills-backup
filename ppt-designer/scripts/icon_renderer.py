#!/usr/bin/env python3
"""High-DPI anti-aliased icon and aspect-fit image renderer for ppt-designer."""

import io
import math
import os
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageOps


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """Convert #RRGGBB hex string to RGBA tuple."""
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, alpha)


def render_gradient_bg(
    top_hex: str,
    bottom_hex: str,
    glow_hex: Optional[str] = None,
    glow_strength: float = 0.14,
    width: int = 1280,
    height: int = 720,
) -> io.BytesIO:
    """Render a silky atmospheric diagonal gradient with an optional subtle radial accent glow."""
    import numpy as np

    c1 = np.array(hex_to_rgba(top_hex)[:3], dtype=np.float32)
    c2 = np.array(hex_to_rgba(bottom_hex)[:3], dtype=np.float32)

    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    t = 0.65 * y + 0.35 * x
    arr = c1 * (1.0 - t[:, :, None]) + c2 * t[:, :, None]

    if glow_hex:
        cg = np.array(hex_to_rgba(glow_hex)[:3], dtype=np.float32)
        dist2 = ((x - 0.82) ** 2) * 1.4 + ((y - 0.18) ** 2) * 2.2
        glow = np.exp(-dist2 * 3.2) * glow_strength
        arr = arr * (1.0 - glow[:, :, None]) + cg * glow[:, :, None]

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_icon_png(
    icon_name: str,
    fg_hex: str = "#FFFFFF",
    bg_hex: Optional[str] = "#0284C7",
    bg_alpha: int = 255,
    badge_shape: str = "circle",
    size: int = 128,
) -> io.BytesIO:
    """Render a crisp 2x-supersampled geometric icon to an in-memory PNG BytesIO."""
    s = size * 2  # 2x supersampling for clean anti-aliasing
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fg = hex_to_rgba(fg_hex, 255)
    pad = int(s * 0.06)

    if bg_hex:
        bg = hex_to_rgba(bg_hex, bg_alpha)
        if badge_shape == "rounded":
            draw.rounded_rectangle([pad, pad, s - pad, s - pad], radius=int(s * 0.22), fill=bg)
        elif badge_shape == "circle":
            draw.ellipse([pad, pad, s - pad, s - pad], fill=bg)

    # Inner drawing box (centered, ~52% of badge)
    m = int(s * 0.26)
    x0, y0, x1, y1 = m, m, s - m, s - m
    cx, cy = s // 2, s // 2
    w, h = x1 - x0, y1 - y0
    sw = max(4, int(s * 0.055))  # stroke width

    name = (icon_name or "star").strip().lower().replace("-", "_")

    if name == "shield":
        pts = [
            (cx, y0),
            (x1 - w * 0.08, y0 + h * 0.16),
            (x1 - w * 0.08, y0 + h * 0.52),
            (cx, y1),
            (x0 + w * 0.08, y0 + h * 0.52),
            (x0 + w * 0.08, y0 + h * 0.16),
        ]
        draw.polygon(pts, outline=fg, width=sw)
        draw.line([(cx - w * 0.16, cy + h * 0.02), (cx - w * 0.02, cy + h * 0.16), (cx + w * 0.20, cy - h * 0.12)], fill=fg, width=sw, joint="curve")

    elif name == "rocket":
        body = [(cx, y0), (cx + w * 0.22, cy - h * 0.05), (cx + w * 0.18, y1 - h * 0.22), (cx - w * 0.18, y1 - h * 0.22), (cx - w * 0.22, cy - h * 0.05)]
        draw.polygon(body, outline=fg, width=sw)
        draw.ellipse([cx - w * 0.08, cy - h * 0.18, cx + w * 0.08, cy - h * 0.02], fill=fg)
        draw.line([(cx - w * 0.20, y1 - h * 0.28), (x0 + w * 0.04, y1 - h * 0.08)], fill=fg, width=sw)
        draw.line([(cx + w * 0.20, y1 - h * 0.28), (x1 - w * 0.04, y1 - h * 0.08)], fill=fg, width=sw)
        draw.line([(cx, y1 - h * 0.18), (cx, y1)], fill=fg, width=sw)

    elif name == "chart_bar":
        bw = int(w * 0.22)
        draw.rounded_rectangle([x0, y0 + h * 0.48, x0 + bw, y1], radius=4, fill=fg)
        draw.rounded_rectangle([cx - bw // 2, y0 + h * 0.24, cx + bw // 2, y1], radius=4, fill=fg)
        draw.rounded_rectangle([x1 - bw, y0 + h * 0.04, x1, y1], radius=4, fill=fg)

    elif name == "trend_up":
        pts = [(x0, y1 - h * 0.15), (x0 + w * 0.34, cy + h * 0.04), (x0 + w * 0.56, cy + h * 0.18), (x1 - w * 0.04, y0 + h * 0.12)]
        draw.line(pts, fill=fg, width=sw, joint="curve")
        draw.line([(x1 - w * 0.28, y0 + h * 0.12), (x1 - w * 0.04, y0 + h * 0.12), (x1 - w * 0.04, y0 + h * 0.36)], fill=fg, width=sw)

    elif name == "trend_down":
        pts = [(x0, y0 + h * 0.15), (x0 + w * 0.34, cy - h * 0.04), (x0 + w * 0.56, cy - h * 0.18), (x1 - w * 0.04, y1 - h * 0.12)]
        draw.line(pts, fill=fg, width=sw, joint="curve")
        draw.line([(x1 - w * 0.28, y1 - h * 0.12), (x1 - w * 0.04, y1 - h * 0.12), (x1 - w * 0.04, y1 - h * 0.36)], fill=fg, width=sw)

    elif name == "cpu":
        inset = int(w * 0.18)
        draw.rounded_rectangle([x0 + inset, y0 + inset, x1 - inset, y1 - inset], radius=int(w * 0.08), outline=fg, width=sw)
        inner = int(w * 0.34)
        draw.rectangle([x0 + inner, y0 + inner, x1 - inner, y1 - inner], fill=fg)
        for frac in (0.34, 0.5, 0.66):
            px = int(x0 + w * frac)
            py = int(y0 + h * frac)
            draw.line([(px, y0), (px, y0 + inset)], fill=fg, width=sw)
            draw.line([(px, y1 - inset), (px, y1)], fill=fg, width=sw)
            draw.line([(x0, py), (x0 + inset, py)], fill=fg, width=sw)
            draw.line([(x1 - inset, py), (x1, py)], fill=fg, width=sw)

    elif name == "cloud":
        draw.ellipse([x0 + w * 0.22, y0 + h * 0.18, x0 + w * 0.72, y0 + h * 0.68], fill=fg)
        draw.ellipse([x0 + w * 0.04, y0 + h * 0.38, x0 + w * 0.46, y0 + h * 0.80], fill=fg)
        draw.ellipse([x0 + w * 0.52, y0 + h * 0.36, x1 - w * 0.02, y0 + h * 0.80], fill=fg)
        draw.rectangle([x0 + w * 0.24, y0 + h * 0.52, x0 + w * 0.76, y0 + h * 0.80], fill=fg)

    elif name == "lock":
        draw.arc([x0 + w * 0.22, y0 + h * 0.04, x1 - w * 0.22, y0 + h * 0.62], 180, 360, fill=fg, width=sw)
        draw.line([(x0 + w * 0.22, y0 + h * 0.33), (x0 + w * 0.22, y0 + h * 0.46)], fill=fg, width=sw)
        draw.line([(x1 - w * 0.22, y0 + h * 0.33), (x1 - w * 0.22, y0 + h * 0.46)], fill=fg, width=sw)
        draw.rounded_rectangle([x0 + w * 0.10, y0 + h * 0.44, x1 - w * 0.10, y1 - h * 0.04], radius=int(w * 0.10), outline=fg, width=sw)
        draw.ellipse([cx - sw // 2, y0 + h * 0.62, cx + sw // 2, y0 + h * 0.62 + sw], fill=fg)

    elif name == "users":
        r = int(w * 0.16)
        draw.ellipse([cx - r, y0 + h * 0.10, cx + r, y0 + h * 0.10 + 2 * r], outline=fg, width=sw)
        draw.arc([x0 + w * 0.14, y0 + h * 0.52, x1 - w * 0.14, y1 + h * 0.22], 180, 360, fill=fg, width=sw)
        r2 = int(w * 0.11)
        draw.ellipse([x0 + w * 0.04, y0 + h * 0.22, x0 + w * 0.04 + 2 * r2, y0 + h * 0.22 + 2 * r2], outline=fg, width=max(3, sw - 2))
        draw.ellipse([x1 - w * 0.04 - 2 * r2, y0 + h * 0.22, x1 - w * 0.04, y0 + h * 0.22 + 2 * r2], outline=fg, width=max(3, sw - 2))

    elif name == "globe":
        draw.ellipse([x0, y0, x1, y1], outline=fg, width=sw)
        draw.ellipse([x0 + w * 0.24, y0, x1 - w * 0.24, y1], outline=fg, width=max(3, sw - 2))
        draw.line([(x0, cy), (x1, cy)], fill=fg, width=max(3, sw - 2))
        draw.line([(x0 + w * 0.10, y0 + h * 0.30), (x1 - w * 0.10, y0 + h * 0.30)], fill=fg, width=max(3, sw - 3))
        draw.line([(x0 + w * 0.10, y1 - h * 0.30), (x1 - w * 0.10, y1 - h * 0.30)], fill=fg, width=max(3, sw - 3))

    elif name == "target":
        draw.ellipse([x0, y0, x1, y1], outline=fg, width=sw)
        draw.ellipse([x0 + w * 0.22, y0 + h * 0.22, x1 - w * 0.22, y1 - h * 0.22], outline=fg, width=sw)
        draw.ellipse([cx - w * 0.09, cy - h * 0.09, cx + w * 0.09, cy + h * 0.09], fill=fg)

    elif name == "zap":
        pts = [
            (cx + w * 0.06, y0),
            (x0 + w * 0.12, cy + h * 0.05),
            (cx - w * 0.02, cy + h * 0.05),
            (cx - w * 0.08, y1),
            (x1 - w * 0.12, cy - h * 0.05),
            (cx + w * 0.02, cy - h * 0.05),
        ]
        draw.polygon(pts, fill=fg)

    elif name == "layers":
        top_poly = [(cx, y0 + h * 0.06), (x1, y0 + h * 0.30), (cx, y0 + h * 0.54), (x0, y0 + h * 0.30)]
        draw.polygon(top_poly, outline=fg, width=sw)
        draw.line([(x0, y0 + h * 0.54), (cx, y0 + h * 0.76), (x1, y0 + h * 0.54)], fill=fg, width=sw)
        draw.line([(x0, y0 + h * 0.74), (cx, y0 + h * 0.96), (x1, y0 + h * 0.74)], fill=fg, width=sw)

    elif name == "check":
        draw.line([(x0 + w * 0.12, cy + h * 0.02), (cx - w * 0.06, y1 - h * 0.18), (x1 - w * 0.08, y0 + h * 0.20)], fill=fg, width=int(sw * 1.25), joint="curve")

    elif name == "alert":
        tri = [(cx, y0 + h * 0.06), (x1 - w * 0.04, y1 - h * 0.08), (x0 + w * 0.04, y1 - h * 0.08)]
        draw.polygon(tri, outline=fg, width=sw)
        draw.line([(cx, y0 + h * 0.36), (cx, y0 + h * 0.64)], fill=fg, width=sw)
        draw.ellipse([cx - sw // 2, y0 + h * 0.72, cx + sw // 2, y0 + h * 0.72 + sw], fill=fg)

    elif name == "clock":
        draw.ellipse([x0, y0, x1, y1], outline=fg, width=sw)
        draw.line([(cx, cy), (cx, y0 + h * 0.24)], fill=fg, width=sw)
        draw.line([(cx, cy), (x1 - w * 0.24, cy + h * 0.10)], fill=fg, width=sw)

    elif name == "dollar":
        draw.line([(cx, y0 + h * 0.02), (cx, y1 - h * 0.02)], fill=fg, width=sw)
        draw.arc([x0 + w * 0.18, y0 + h * 0.16, x1 - w * 0.18, cy + h * 0.04], 110, 340, fill=fg, width=sw)
        draw.arc([x0 + w * 0.18, cy - h * 0.04, x1 - w * 0.18, y1 - h * 0.16], 290, 160, fill=fg, width=sw)

    elif name == "database":
        eh = int(h * 0.24)
        draw.ellipse([x0 + w * 0.10, y0 + h * 0.04, x1 - w * 0.10, y0 + h * 0.04 + eh], outline=fg, width=sw)
        draw.line([(x0 + w * 0.10, y0 + h * 0.04 + eh // 2), (x0 + w * 0.10, y1 - h * 0.14)], fill=fg, width=sw)
        draw.line([(x1 - w * 0.10, y0 + h * 0.04 + eh // 2), (x1 - w * 0.10, y1 - h * 0.14)], fill=fg, width=sw)
        draw.arc([x0 + w * 0.10, cy - eh // 2, x1 - w * 0.10, cy + eh // 2], 0, 180, fill=fg, width=sw)
        draw.arc([x0 + w * 0.10, y1 - h * 0.14 - eh // 2, x1 - w * 0.10, y1 - h * 0.14 + eh // 2], 0, 180, fill=fg, width=sw)

    elif name == "gear":
        r_out = w * 0.44
        r_in = w * 0.30
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            x_a = cx + r_in * math.cos(rad)
            y_a = cy + r_in * math.sin(rad)
            x_b = cx + r_out * math.cos(rad)
            y_b = cy + r_out * math.sin(rad)
            draw.line([(x_a, y_a), (x_b, y_b)], fill=fg, width=int(sw * 1.3))
        draw.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], outline=fg, width=sw)
        draw.ellipse([cx - w * 0.12, cy - h * 0.12, cx + w * 0.12, cy + h * 0.12], fill=fg)

    elif name == "lightbulb":
        draw.ellipse([x0 + w * 0.18, y0 + h * 0.04, x1 - w * 0.18, y0 + h * 0.68], outline=fg, width=sw)
        draw.line([(cx - w * 0.14, y0 + h * 0.74), (cx + w * 0.14, y0 + h * 0.74)], fill=fg, width=sw)
        draw.line([(cx - w * 0.10, y0 + h * 0.88), (cx + w * 0.10, y0 + h * 0.88)], fill=fg, width=sw)

    elif name == "link":
        draw.rounded_rectangle([x0 + w * 0.04, cy - h * 0.16, cx + w * 0.10, cy + h * 0.16], radius=int(h * 0.16), outline=fg, width=sw)
        draw.rounded_rectangle([cx - w * 0.10, cy - h * 0.16, x1 - w * 0.04, cy + h * 0.16], radius=int(h * 0.16), outline=fg, width=sw)

    elif name == "document":
        draw.rounded_rectangle([x0 + w * 0.14, y0 + h * 0.04, x1 - w * 0.14, y1 - h * 0.04], radius=int(w * 0.08), outline=fg, width=sw)
        for frac in (0.34, 0.52, 0.70):
            py = int(y0 + h * frac)
            draw.line([(x0 + w * 0.28, py), (x1 - w * 0.28, py)], fill=fg, width=max(3, sw - 2))

    elif name == "award":
        draw.ellipse([x0 + w * 0.20, y0 + h * 0.04, x1 - w * 0.20, y0 + h * 0.64], outline=fg, width=sw)
        draw.line([(cx - w * 0.14, y0 + h * 0.60), (cx - w * 0.22, y1 - h * 0.04)], fill=fg, width=sw)
        draw.line([(cx + w * 0.14, y0 + h * 0.60), (cx + w * 0.22, y1 - h * 0.04)], fill=fg, width=sw)

    elif name == "compass":
        draw.ellipse([x0, y0, x1, y1], outline=fg, width=sw)
        needle = [(cx + w * 0.22, cy - h * 0.22), (cx + w * 0.06, cy + h * 0.06), (cx - w * 0.22, cy + h * 0.22), (cx - w * 0.06, cy - h * 0.06)]
        draw.polygon(needle, fill=fg)

    elif name == "code":
        draw.line([(x0 + w * 0.28, y0 + h * 0.22), (x0 + w * 0.04, cy), (x0 + w * 0.28, y1 - h * 0.22)], fill=fg, width=sw)
        draw.line([(x1 - w * 0.28, y0 + h * 0.22), (x1 - w * 0.04, cy), (x1 - w * 0.28, y1 - h * 0.22)], fill=fg, width=sw)
        draw.line([(cx + w * 0.08, y0 + h * 0.16), (cx - w * 0.08, y1 - h * 0.16)], fill=fg, width=sw)

    elif name == "server":
        draw.rounded_rectangle([x0 + w * 0.06, y0 + h * 0.12, x1 - w * 0.06, cy - h * 0.04], radius=int(w * 0.08), outline=fg, width=sw)
        draw.rounded_rectangle([x0 + w * 0.06, cy + h * 0.04, x1 - w * 0.06, y1 - h * 0.12], radius=int(w * 0.08), outline=fg, width=sw)
        draw.ellipse([x0 + w * 0.18, y0 + h * 0.26, x0 + w * 0.26, y0 + h * 0.34], fill=fg)
        draw.ellipse([x0 + w * 0.18, cy + h * 0.18, x0 + w * 0.26, cy + h * 0.26], fill=fg)

    elif name == "briefcase":
        draw.rounded_rectangle([x0 + w * 0.06, y0 + h * 0.26, x1 - w * 0.06, y1 - h * 0.10], radius=int(w * 0.08), outline=fg, width=sw)
        draw.arc([cx - w * 0.18, y0 + h * 0.08, cx + w * 0.18, y0 + h * 0.42], 180, 360, fill=fg, width=sw)
        draw.line([(x0 + w * 0.08, cy + h * 0.06), (x1 - w * 0.08, cy + h * 0.06)], fill=fg, width=max(3, sw - 2))

    elif name == "scale":
        draw.line([(cx, y0 + h * 0.10), (cx, y1 - h * 0.10)], fill=fg, width=sw)
        draw.line([(x0 + w * 0.12, y0 + h * 0.26), (x1 - w * 0.12, y0 + h * 0.26)], fill=fg, width=sw)
        draw.line([(cx - w * 0.24, y1 - h * 0.10), (cx + w * 0.24, y1 - h * 0.10)], fill=fg, width=sw)
        draw.arc([x0 + w * 0.04, y0 + h * 0.34, x0 + w * 0.38, y0 + h * 0.64], 0, 180, fill=fg, width=sw)
        draw.arc([x1 - w * 0.38, y0 + h * 0.34, x1 - w * 0.04, y0 + h * 0.64], 0, 180, fill=fg, width=sw)

    elif name == "eye":
        draw.arc([x0, y0 + h * 0.14, x1, y1 - h * 0.14], 180, 360, fill=fg, width=sw)
        draw.arc([x0, y0 + h * 0.14, x1, y1 - h * 0.14], 0, 180, fill=fg, width=sw)
        draw.ellipse([cx - w * 0.14, cy - h * 0.14, cx + w * 0.14, cy + h * 0.14], fill=fg)

    else:  # star fallback
        pts = []
        for i in range(10):
            angle = math.radians(-90 + i * 36)
            r = w * 0.48 if i % 2 == 0 else w * 0.21
            pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        draw.polygon(pts, fill=fg)

    img = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def prepare_aspect_image(
    image_path: str,
    target_w_in: float,
    target_h_in: float,
    dpi: int = 180,
    radius_px: int = 18,
    pad_bg_hex: Optional[str] = None,
) -> Optional[io.BytesIO]:
    """Fit a local image cleanly to target dimensions with rounded corners.
    Automatically switches from center-crop to aspect-preserving contain if cropping
    would clip >40% of the source subject (aspect ratio mismatch > 1.75x)."""
    if not image_path or not os.path.isfile(image_path):
        return None
    target_w = max(64, int(target_w_in * dpi))
    target_h = max(64, int(target_h_in * dpi))
    with Image.open(image_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
        src_ar = im.width / max(1, im.height)
        tgt_ar = target_w / max(1, target_h)
        mismatch = max(src_ar / tgt_ar, tgt_ar / src_ar)

        if mismatch > 1.75:
            # Preserve the entire illustration instead of brutally slicing off the subject
            contained = ImageOps.contain(im, (target_w, target_h), method=Image.Resampling.LANCZOS)
            bg_rgba = hex_to_rgba(pad_bg_hex, 255) if pad_bg_hex else (0, 0, 0, 0)
            fitted = Image.new("RGBA", (target_w, target_h), bg_rgba)
            ox = (target_w - contained.width) // 2
            oy = (target_h - contained.height) // 2
            fitted.paste(contained, (ox, oy), contained)
        else:
            fitted = ImageOps.fit(im, (target_w, target_h), method=Image.Resampling.LANCZOS)

        if radius_px > 0:
            mask = Image.new("L", (target_w, target_h), 0)
            mdraw = ImageDraw.Draw(mask)
            mdraw.rounded_rectangle([0, 0, target_w, target_h], radius=radius_px, fill=255)
            out = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            out.paste(fitted, (0, 0), mask)
            fitted = out
        buf = io.BytesIO()
        fitted.save(buf, format="PNG")
        buf.seek(0)
        return buf
