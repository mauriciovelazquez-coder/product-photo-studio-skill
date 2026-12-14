#!/usr/bin/env python3
"""Inspect transparent PNGs and export ecommerce/social media size variants."""

import argparse
import json
import sys
from pathlib import Path
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:
    pass

PRESET_SIZES = {
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "2000:2000": (2000, 2000),
}


def parse_bg(bg_str: str):
    val = bg_str.strip().lower()
    if val == "transparent":
        return (0, 0, 0, 0)
    if val.startswith("#"):
        hex_code = val[1:]
        if len(hex_code) == 3:
            hex_code = "".join(c * 2 for c in hex_code)
        if len(hex_code) == 6:
            r = int(hex_code[0:2], 16)
            g = int(hex_code[2:4], 16)
            b = int(hex_code[4:6], 16)
            return (r, g, b, 255)
        if len(hex_code) == 8:
            r = int(hex_code[0:2], 16)
            g = int(hex_code[2:4], 16)
            b = int(hex_code[4:6], 16)
            a = int(hex_code[6:8], 16)
            return (r, g, b, a)
    raise ValueError(f"Invalid background color: {bg_str}")


def cmd_inspect(image_path: str) -> None:
    p = Path(image_path).expanduser()
    if not p.exists():
        print(json.dumps({"error": f"File not found: {image_path}"}), file=sys.stderr)
        sys.exit(1)

    with Image.open(p) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        w, h = img.size
        mode = img.mode
        has_alpha = mode in ("RGBA", "LA") or (mode == "P" and "transparency" in img.info)
        transparent_pct = 0.0
        opaque_bbox = None

        if has_alpha:
            rgba = img.convert("RGBA")
            alpha = rgba.getchannel("A")
            hist = alpha.histogram()
            total = w * h
            transparent_pixels = sum(hist[:13])
            transparent_pct = round((transparent_pixels / total) * 100.0, 2) if total else 0.0
            opaque_bbox = alpha.point(lambda a: 255 if a > 8 else 0).getbbox()

        print(
            json.dumps(
                {
                    "path": str(p.resolve()),
                    "width": w,
                    "height": h,
                    "mode": mode,
                    "has_transparency": has_alpha and transparent_pct > 0,
                    "transparent_percent": transparent_pct,
                    "opaque_bbox": list(opaque_bbox) if opaque_bbox else None,
                },
                ensure_ascii=False,
            )
        )


def cmd_export(args) -> None:
    in_path = Path(args.input).expanduser()
    if not in_path.exists():
        print(json.dumps({"error": f"File not found: {args.input}"}), file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    fmt = args.format.lower()
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt not in ("png", "jpg", "webp"):
        print(json.dumps({"error": f"Unsupported format: {args.format}"}), file=sys.stderr)
        sys.exit(1)

    bg_rgba = parse_bg(args.bg)
    if fmt == "jpg" and bg_rgba[3] < 255:
        bg_rgba = (255, 255, 255, 255)

    preset_list = [s.strip() for s in args.presets.split(",") if s.strip()]
    results = []

    with Image.open(in_path) as raw_img:
        src = ImageOps.exif_transpose(raw_img).convert("RGBA")
        stem = in_path.stem

        for preset in preset_list:
            if preset not in PRESET_SIZES:
                print(json.dumps({"error": f"Unknown preset: {preset}"}), file=sys.stderr)
                sys.exit(1)

            target_w, target_h = PRESET_SIZES[preset]
            safe_preset = preset.replace(":", "x")
            out_file = out_dir / f"{stem}_{safe_preset}.{fmt}"

            if args.mode == "cover":
                canvas = ImageOps.fit(src, (target_w, target_h), method=Image.Resampling.LANCZOS)
                if fmt == "jpg" or bg_rgba[3] == 255:
                    bg_layer = Image.new("RGBA", (target_w, target_h), bg_rgba)
                    bg_layer.alpha_composite(canvas)
                    canvas = bg_layer
            else:
                fitted = ImageOps.contain(src, (target_w, target_h), method=Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (target_w, target_h), bg_rgba)
                offset_x = (target_w - fitted.width) // 2
                offset_y = (target_h - fitted.height) // 2
                canvas.alpha_composite(fitted, (offset_x, offset_y))

            if fmt == "jpg":
                canvas.convert("RGB").save(out_file, format="JPEG", quality=args.quality, optimize=True)
            elif fmt == "webp":
                canvas.save(out_file, format="WEBP", quality=args.quality, lossless=(bg_rgba[3] == 0))
            else:
                canvas.save(out_file, format="PNG", optimize=True)

            results.append(
                {
                    "preset": preset,
                    "path": str(out_file.resolve()),
                    "width": target_w,
                    "height": target_h,
                    "format": fmt,
                }
            )

    print(json.dumps({"exported": results}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and export product photo variants.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="Inspect dimensions and alpha transparency.")
    p_inspect.add_argument("image_path")

    p_export = sub.add_parser("export", help="Export ecommerce/social media sizes.")
    p_export.add_argument("input")
    p_export.add_argument("output_dir")
    p_export.add_argument("--presets", default="1:1,4:5,9:16,16:9")
    p_export.add_argument("--format", default="png")
    p_export.add_argument("--quality", type=int, default=90)
    p_export.add_argument("--mode", choices=["contain", "cover"], default="contain")
    p_export.add_argument("--bg", default="transparent")

    args = parser.parse_args()
    if args.command == "inspect":
        cmd_inspect(args.image_path)
    elif args.command == "export":
        cmd_export(args)


if __name__ == "__main__":
    main()
