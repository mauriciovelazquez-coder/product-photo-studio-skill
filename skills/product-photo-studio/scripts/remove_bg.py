#!/usr/bin/env python3
"""Cross-platform background removal to transparent RGBA PNG (Apple Vision on macOS, rembg on Win/Linux)."""

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:
    pass


def trim_and_pad(rgba: Image.Image, trim: bool, padding: int) -> Image.Image:
    if not trim:
        return rgba
    alpha = rgba.getchannel("A")
    bbox = alpha.point(lambda a: 255 if a > 8 else 0).getbbox()
    if not bbox:
        raise RuntimeError("Resulting foreground mask is completely transparent.")
    cropped = rgba.crop(bbox)
    if padding <= 0:
        return cropped
    canvas = Image.new(
        "RGBA",
        (cropped.width + padding * 2, cropped.height + padding * 2),
        (0, 0, 0, 0),
    )
    canvas.paste(cropped, (padding, padding))
    return canvas


def run_vision(input_path: Path, output_path: Path, trim: bool, padding: int) -> dict:
    vision_bin = Path(__file__).resolve().parent / "remove_bg"
    if not vision_bin.exists() or not os.access(vision_bin, os.X_OK):
        raise FileNotFoundError(
            f"Compiled Apple Vision binary not found at {vision_bin}. "
            "Compile it with: swiftc -O remove_bg.swift -o remove_bg"
        )
    cmd = [str(vision_bin), str(input_path), str(output_path)]
    if trim:
        cmd.append("--trim")
    cmd.extend(["--padding", str(padding)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "Apple Vision remove_bg failed.")
    data = json.loads(proc.stdout.strip())
    data["engine"] = "vision"
    return data


def run_rembg(
    input_path: Path, output_path: Path, model: str, trim: bool, padding: int
) -> dict:
    try:
        from rembg import new_session, remove
    except ImportError as exc:
        raise RuntimeError(
            'rembg is not installed. Install it with: pip install "rembg[cpu]"'
        ) from exc

    with Image.open(input_path) as raw:
        img = ImageOps.exif_transpose(raw).convert("RGBA")

    session = new_session(model)
    cutout = remove(img, session=session).convert("RGBA")
    final_img = trim_and_pad(cutout, trim=trim, padding=padding)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(output_path, format="PNG", optimize=True)

    return {
        "input": str(input_path.resolve()),
        "output": str(output_path.resolve()),
        "width": final_img.width,
        "height": final_img.height,
        "trimmed": trim,
        "engine": f"rembg:{model}",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Remove image background into a transparent RGBA PNG (macOS Apple Vision or cross-platform rembg)."
    )
    parser.add_argument("input", help="Input product image path (.jpg, .png, .webp, .heic)")
    parser.add_argument("output_png", help="Destination transparent PNG path")
    parser.add_argument(
        "--engine",
        choices=["auto", "vision", "rembg"],
        default="auto",
        help="Segmentation backend (default: auto)",
    )
    parser.add_argument(
        "--model",
        default="isnet-general-use",
        help="rembg model name when using rembg (e.g. isnet-general-use, birefnet-general, u2net)",
    )
    parser.add_argument("--trim", action="store_true", help="Trim transparent margins")
    parser.add_argument(
        "--padding",
        type=int,
        default=None,
        help="Transparent padding in pixels when --trim is enabled (default: 24)",
    )
    args = parser.parse_args()

    in_path = Path(args.input).expanduser().resolve()
    out_path = Path(args.output_png).expanduser().resolve()
    if not in_path.exists():
        print(json.dumps({"error": f"Input file not found: {in_path}"}), file=sys.stderr)
        sys.exit(1)

    padding = args.padding if args.padding is not None else (24 if args.trim else 0)
    is_macos = platform.system() == "Darwin"
    vision_bin = Path(__file__).resolve().parent / "remove_bg"

    try:
        if args.engine == "vision":
            result = run_vision(in_path, out_path, args.trim, padding)
        elif args.engine == "rembg":
            result = run_rembg(in_path, out_path, args.model, args.trim, padding)
        else:
            if is_macos and vision_bin.exists() and os.access(vision_bin, os.X_OK):
                result = run_vision(in_path, out_path, args.trim, padding)
            else:
                try:
                    result = run_rembg(in_path, out_path, args.model, args.trim, padding)
                except RuntimeError as rembg_err:
                    if is_macos:
                        raise RuntimeError(
                            f"Neither compiled Apple Vision ({vision_bin.name}) nor rembg is ready. "
                            "Compile Apple Vision with `swiftc -O remove_bg.swift -o remove_bg` "
                            'or install rembg with `pip install "rembg[cpu]"`.'
                        ) from rembg_err
                    raise

        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
