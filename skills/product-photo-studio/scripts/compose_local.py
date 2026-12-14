#!/usr/bin/env python3
"""Composite a transparent product PNG onto a background image locally (zero AI tokens)."""

import argparse
import json
import sys
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:
    pass


def parse_offset(val: str) -> tuple[int, int]:
    parts = [p.strip() for p in val.split(",")]
    if len(parts) != 2:
        raise ValueError(f"--shadow-offset must use 'x,y' format, got: {val}")
    return int(parts[0]), int(parts[1])


def apply_retouch(
    fg: Image.Image,
    brightness: float,
    contrast: float,
    saturation: float,
    warmth: float,
) -> Image.Image:
    rgba = fg.convert("RGBA")
    alpha = rgba.getchannel("A")
    rgb = rgba.convert("RGB")

    if brightness != 1.0:
        rgb = ImageEnhance.Brightness(rgb).enhance(brightness)
    if contrast != 1.0:
        rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    if saturation != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(saturation)

    if warmth != 0.0:
        w = max(-1.0, min(1.0, warmth))
        r, g, b = rgb.split()
        r = r.point(lambda v: max(0, min(255, int(round(v * (1.0 + 0.08 * w))))))
        g = g.point(lambda v: max(0, min(255, int(round(v * (1.0 + 0.02 * w))))))
        b = b.point(lambda v: max(0, min(255, int(round(v * (1.0 - 0.08 * w))))))
        rgb = Image.merge("RGB", (r, g, b))

    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Composite a transparent PNG onto a background image with soft shadow and local retouching."
    )
    parser.add_argument("transparent_png")
    parser.add_argument("background_image")
    parser.add_argument("output_path")
    parser.add_argument("--scale", type=float, default=0.72)
    parser.add_argument("--shadow-opacity", type=float, default=0.35)
    parser.add_argument("--shadow-blur", type=float, default=24.0)
    parser.add_argument("--shadow-offset", default="0,18")
    parser.add_argument("--brightness", type=float, default=1.0)
    parser.add_argument("--contrast", type=float, default=1.05)
    parser.add_argument("--saturation", type=float, default=1.05)
    parser.add_argument("--warmth", type=float, default=0.0)

    args = parser.parse_args()

    fg_path = Path(args.transparent_png).expanduser()
    bg_path = Path(args.background_image).expanduser()
    out_path = Path(args.output_path).expanduser()

    if not fg_path.exists():
        print(json.dumps({"error": f"Transparent PNG not found: {fg_path}"}), file=sys.stderr)
        sys.exit(1)
    if not bg_path.exists():
        print(json.dumps({"error": f"Background image not found: {bg_path}"}), file=sys.stderr)
        sys.exit(1)

    off_x, off_y = parse_offset(args.shadow_offset)
    scale = max(0.05, min(1.0, args.scale))
    shadow_opacity = max(0.0, min(1.0, args.shadow_opacity))

    with Image.open(bg_path) as bg_raw, Image.open(fg_path) as fg_raw:
        bg = ImageOps.exif_transpose(bg_raw).convert("RGBA")
        fg = ImageOps.exif_transpose(fg_raw).convert("RGBA")

        bg_w, bg_h = bg.size
        max_w = max(1, int(round(bg_w * scale)))
        max_h = max(1, int(round(bg_h * scale)))

        fg_scaled = ImageOps.contain(fg, (max_w, max_h), method=Image.Resampling.LANCZOS)
        fg_retouched = apply_retouch(
            fg_scaled,
            brightness=args.brightness,
            contrast=args.contrast,
            saturation=args.saturation,
            warmth=args.warmth,
        )

        fg_w, fg_h = fg_retouched.size
        pos_x = (bg_w - fg_w) // 2
        pos_y = (bg_h - fg_h) // 2

        canvas = bg.copy()

        if shadow_opacity > 0:
            fg_alpha = fg_retouched.getchannel("A")
            shadow_alpha = fg_alpha.point(lambda a: int(round(a * shadow_opacity)))
            shadow_fg = Image.new("RGBA", (fg_w, fg_h), (0, 0, 0, 0))
            shadow_fg.putalpha(shadow_alpha)

            shadow_layer = Image.new("RGBA", (bg_w, bg_h), (0, 0, 0, 0))
            shadow_layer.paste(shadow_fg, (pos_x + off_x, pos_y + off_y))
            if args.shadow_blur > 0:
                shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=args.shadow_blur))
            canvas = Image.alpha_composite(canvas, shadow_layer)

        fg_layer = Image.new("RGBA", (bg_w, bg_h), (0, 0, 0, 0))
        fg_layer.paste(fg_retouched, (pos_x, pos_y))
        canvas = Image.alpha_composite(canvas, fg_layer)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        ext = out_path.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            canvas.convert("RGB").save(out_path, format="JPEG", quality=92, optimize=True)
        elif ext == ".webp":
            canvas.save(out_path, format="WEBP", quality=92)
        else:
            canvas.save(out_path, format="PNG", optimize=True)

        print(
            json.dumps(
                {
                    "output": str(out_path.resolve()),
                    "width": bg_w,
                    "height": bg_h,
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
