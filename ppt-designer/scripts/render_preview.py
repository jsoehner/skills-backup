#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "Pillow>=10.0.0",
# ]
# ///
"""Render a .pptx deck to per-slide PNGs and a visual QA contact sheet."""

import argparse
import glob
import math
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw


def render_preview(pptx_path: str, out_dir: str, dpi: int = 150, cols: int = 3) -> str:
    pptx_abs = os.path.abspath(pptx_path)
    out_abs = os.path.abspath(out_dir)
    os.makedirs(out_abs, exist_ok=True)

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    pdftoppm = shutil.which("pdftoppm")
    if not soffice or not pdftoppm:
        raise RuntimeError("Missing 'soffice' (LibreOffice) or 'pdftoppm' (poppler-utils) in PATH.")

    pdf_cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", out_abs, pptx_abs]
    subprocess.run(pdf_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    stem = os.path.splitext(os.path.basename(pptx_abs))[0]
    pdf_path = os.path.join(out_abs, f"{stem}.pdf")
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"Expected PDF not generated at {pdf_path}")

    prefix = os.path.join(out_abs, "slide")
    subprocess.run([pdftoppm, "-png", "-r", str(dpi), pdf_path, prefix], check=True)

    pngs = sorted(glob.glob(os.path.join(out_abs, "slide-*.png")))
    if not pngs:
        raise RuntimeError("pdftoppm produced no PNG files.")

    # Build contact sheet
    thumb_w = 640
    sample = Image.open(pngs[0])
    thumb_h = int(thumb_w * sample.height / sample.width)
    sample.close()

    pad = 24
    label_h = 28
    rows = math.ceil(len(pngs) / cols)
    sheet_w = cols * thumb_w + (cols + 1) * pad
    sheet_h = rows * (thumb_h + label_h) + (rows + 1) * pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (241, 245, 249))
    draw = ImageDraw.Draw(sheet)

    for idx, p in enumerate(pngs):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + label_h + pad)
        with Image.open(p) as im:
            im = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + thumb_w, y + thumb_h], outline=(148, 163, 184), width=2)
        draw.text((x + 6, y + thumb_h + 6), f"Slide {idx + 1}", fill=(30, 41, 59))

    sheet_path = os.path.join(out_abs, "contact_sheet.png")
    sheet.save(sheet_path)
    print(f"Rendered {len(pngs)} slide(s) -> {out_abs}")
    print(f"Contact sheet -> {sheet_path}")
    return sheet_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Render .pptx slides to PNGs and contact_sheet.png")
    parser.add_argument("pptx", help="Path to input .pptx")
    parser.add_argument("out_dir", help="Output directory for PNGs and contact_sheet.png")
    parser.add_argument("--dpi", type=int, default=150, help="Rasterization DPI (default: 150)")
    parser.add_argument("--cols", type=int, default=3, help="Columns in contact sheet (default: 3)")
    args = parser.parse_args()
    render_preview(args.pptx, args.out_dir, dpi=args.dpi, cols=args.cols)
    return 0


if __name__ == "__main__":
    sys.exit(main())
