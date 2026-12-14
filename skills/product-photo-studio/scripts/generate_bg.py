#!/usr/bin/env python3
"""Generate an empty commercial product photography backdrop using Gemini (Nano Banana) or OpenAI (ChatGPT)."""

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PRESETS = {
    "estudio-blanco": (
        "Pure seamless #FFFFFF cyclorama studio surface and backdrop, crisp softbox lighting, "
        "subtle soft floor horizon gradient, spotless commercial ecommerce stage."
    ),
    "estudio-gris": (
        "Smooth matte warm-grey seamless studio tabletop and backdrop, soft diffused 45-degree side lighting, "
        "minimal modern editorial look."
    ),
    "estudio-podio": (
        "Smooth matte pastel sage-and-cream geometric cylindrical plinth in the lower center against a matching "
        "softly lit minimalist seamless backdrop, diffused softbox highlights."
    ),
    "lujo-marmol": (
        "Polished white Carrara marble tabletop with subtle warm grey veining, soft natural window light casting "
        "gentle caustics, subtle brushed brass accent softly blurred in the far background."
    ),
    "lujo-terciopelo": (
        "Draped deep emerald and charcoal velvet fabric with soft sculptural folds, dramatic warm champagne-gold "
        "rim lighting and moody luxury studio background."
    ),
    "madera-calida": (
        "Natural honey-oak artisan wood tabletop with visible grain, warm golden-hour directional sunlight from "
        "the side, softly blurred warm neutral studio background."
    ),
    "lino-artesanal": (
        "Natural cream woven linen fabric and pale limestone surface, soft diffused daylight, warm editorial tones."
    ),
    "lifestyle-escritorio": (
        "Sleek modern natural wood desk surface with soft morning window light, subtle out-of-focus indoor plant "
        "leaves in the far corner, cozy contemporary studio vibe."
    ),
    "lifestyle-hogar": (
        "Clean coffee table in a bright sunlit living space, softly blurred cozy home interior in the background, "
        "natural warm daylight."
    ),
    "navidad-bokeh": (
        "Rich dark walnut wood tabletop in the lower two-thirds, softly blurred Christmas tree with warm golden "
        "fairy lights creating creamy circular bokeh behind, subtle pine needles and brass holiday accents on "
        "far side corners, warm tungsten lighting from the upper left."
    ),
    "navidad-minimal": (
        "Matte warm-cream ceramic plinth against a soft crimson-and-ivory studio backdrop, subtle gold ribbon "
        "accent and clean evergreen sprig near the outer edge, diffused studio lighting."
    ),
    "navidad-nieve": (
        "Lightly frosted natural stone ledge next to a softly lit winter window, delicate frosted evergreen "
        "branches and subtle snow dusting in the far background, balanced cool daylight and warm indoor glow."
    ),
    "san-valentin": (
        "Soft blush-cream stone tabletop, subtle out-of-focus fresh roses and warm golden morning light in the "
        "background, airy romantic editorial palette."
    ),
    "verano-exterior": (
        "Sunlit warm travertine stone surface, crisp natural summer sunlight with soft palm-leaf dappled shadow "
        "and bright airy coastal background."
    ),
    "otono-calido": (
        "Warm terracotta and aged wood surface, subtle blurred autumn foliage and soft amber afternoon sunlight, "
        "rich earthy tones."
    ),
}

OPENAI_SIZES = {
    "1:1": "1024x1024",
    "4:5": "1024x1536",
    "9:16": "1024x1536",
    "16:9": "1536x1024",
}


def build_prompt(preset: str | None, prompt: str | None) -> str:
    preset_key = (preset or "").strip()
    preset_desc = PRESETS.get(preset_key, "") if preset_key and preset_key != "custom" else ""
    custom_desc = (prompt or "").strip()

    if preset_key and preset_key != "custom" and not preset_desc:
        raise ValueError(
            f"Unknown preset '{preset_key}'. Available: {', '.join(sorted(PRESETS))}"
        )
    if not preset_desc and not custom_desc:
        raise ValueError("Provide --preset and/or --prompt to describe the background.")

    scene = ". ".join(p for p in (preset_desc, custom_desc) if p)
    return (
        "Empty commercial product photography backdrop, NO product in the center, completely uncluttered "
        f"smooth center area ready to place a product. {scene}. Photorealistic studio lighting, "
        "85mm f/2.8 shallow depth of field, ultra high quality."
    )


def find_gemini_cli() -> str | None:
    found = shutil.which("gemini-api")
    if found:
        return found
    candidate = Path.home() / ".local" / "bin" / "gemini-api"
    if candidate.exists() and os.access(candidate, os.X_OK):
        return str(candidate)
    return None


def http_json(url: str, payload: dict, headers: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {err.code} from {url}: {detail[:500]}") from err


def extract_b64_from_gemini(data: dict) -> bytes | None:
    outputs = data.get("outputs") or []
    for item in outputs:
        if isinstance(item, dict) and item.get("type") == "image" and item.get("data"):
            return base64.b64decode(item["data"])
    # Fallback scan for inline_data or b64 fields
    stack = [data]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            if "data" in cur and isinstance(cur["data"], str) and len(cur["data"]) > 256:
                mime = str(cur.get("mime_type") or cur.get("mimeType") or "")
                if "image" in mime or cur.get("type") == "image":
                    return base64.b64decode(cur["data"])
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return None


def generate_gemini(
    out_path: Path, full_prompt: str, aspect_ratio: str, model: str
) -> dict:
    cli = find_gemini_cli()
    if cli and not os.environ.get("GEMINI_API_KEY"):
        proc = subprocess.run(
            [
                cli,
                "image",
                full_prompt,
                "-m",
                model,
                "--aspect-ratio",
                aspect_ratio,
                "--output-mime-type",
                "image/png",
                "--out",
                str(out_path),
                "-o",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "gemini-api failed")
        actual = out_path
        try:
            meta = json.loads(proc.stdout.strip())
            if meta.get("path"):
                actual = Path(meta["path"])
        except json.JSONDecodeError:
            pass
        return {"provider": "gemini", "via": "gemini-api-cli", "model": model, "output": str(actual.resolve())}

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set (and gemini-api CLI was not used). "
            "Export GEMINI_API_KEY or configure gemini-api CLI."
        )

    url = "https://generativelanguage.googleapis.com/v1beta/interactions"
    payload = {
        "model": model,
        "input": full_prompt,
        "response_format": {
            "type": "image",
            "aspect_ratio": aspect_ratio,
            "mime_type": "image/png",
        },
        "stream": False,
    }
    resp = http_json(
        url,
        payload,
        {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )
    raw_bytes = extract_b64_from_gemini(resp)
    if not raw_bytes:
        raise RuntimeError("Gemini API response did not contain image bytes.")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw_bytes)
    return {"provider": "gemini", "via": "interactions-http", "model": model, "output": str(out_path.resolve())}


def generate_openai(
    out_path: Path, full_prompt: str, aspect_ratio: str, model: str
) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    size = OPENAI_SIZES.get(aspect_ratio, "1024x1024")
    url = "https://api.openai.com/v1/images/generations"
    payload = {
        "model": model,
        "prompt": full_prompt,
        "size": size,
        "n": 1,
    }
    resp = http_json(
        url,
        payload,
        {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    items = resp.get("data") or []
    if not items:
        raise RuntimeError("OpenAI response did not include image data.")
    b64 = items[0].get("b64_json")
    if b64:
        raw_bytes = base64.b64decode(b64)
    elif items[0].get("url"):
        with urllib.request.urlopen(items[0]["url"], timeout=60) as r:
            raw_bytes = r.read()
    else:
        raise RuntimeError("OpenAI response missing b64_json/url.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw_bytes)
    return {"provider": "openai", "via": "images-http", "model": model, "size": size, "output": str(out_path.resolve())}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate an empty product photography backdrop with Gemini (Nano Banana) or OpenAI (ChatGPT)."
    )
    parser.add_argument("output_png", help="Destination PNG path")
    parser.add_argument("--provider", choices=["gemini", "openai"], default="gemini")
    parser.add_argument("--preset", default=None, help=f"Optional preset key ({', '.join(sorted(PRESETS))})")
    parser.add_argument("--prompt", default=None, help="Custom background description (EN or ES)")
    parser.add_argument("--aspect-ratio", choices=["1:1", "4:5", "9:16", "16:9"], default="1:1")
    parser.add_argument("--model", default=None, help="Override provider model ID")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved config without making an API call")
    args = parser.parse_args()

    try:
        full_prompt = build_prompt(args.preset, args.prompt)
        out_path = Path(args.output_png).expanduser().resolve()
        model = args.model or ("gemini-nano-banana-3" if args.provider == "gemini" else "gpt-image-1")

        if args.dry_run:
            preview = {
                "dry_run": True,
                "provider": args.provider,
                "model": model,
                "aspect_ratio": args.aspect_ratio,
                "output": str(out_path),
                "prompt": full_prompt,
            }
            if args.provider == "openai":
                preview["size"] = OPENAI_SIZES.get(args.aspect_ratio, "1024x1024")
            print(json.dumps(preview, ensure_ascii=False, indent=2))
            return

        if args.provider == "gemini":
            res = generate_gemini(out_path, full_prompt, args.aspect_ratio, model)
        else:
            res = generate_openai(out_path, full_prompt, args.aspect_ratio, model)

        print(json.dumps(res, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
