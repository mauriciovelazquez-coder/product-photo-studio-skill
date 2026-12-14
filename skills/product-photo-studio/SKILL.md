---
name: product-photo-studio
description: >-
  Cross-platform, low-token product photography skill (EN/ES): extracts true transparent PNG cutouts locally (Apple Vision on macOS, rembg on Windows/Linux), places products onto user-chosen backgrounds via local 0-token compositing or selectable AI providers (Gemini / Nano Banana, OpenAI / ChatGPT, or Canva MCP), retouches photos while preserving product identity, and exports ecommerce/social sizes. Activate when the user asks to remove backgrounds, save transparent PNGs, generate product backdrops, or retouch product photos.
---

# Product Photo Studio (EN / ES)

Cross-platform workflow for product photography: **1) local transparent PNG cutout (0 AI tokens)**, **2) background generation or local compositing with user-selected provider (Local, Gemini/Nano Banana, OpenAI/ChatGPT, or Canva)**, **3) retouching**, and **4) visual QA & multi-size export**.

## Orchestration & Token-Saving Rules / Reglas de Orquestación

- **Never use `swarm` / Prohibido usar `swarm`:** Do not spawn multi-agent swarms or concurrent per-image subagent fans; they multiply token spend unnecessarily.
- **Centralized orchestration / Orquestación centralizada:** Run local batch steps (`remove_bg.py`, `compose_local.py`, `export_variants.py`) sequentially from one shell command or workflow script.
- **Shared master backdrop / Fondo único compartido:** When processing multiple products for one campaign, generate **1 single empty backdrop** and composite + retouch every transparent PNG locally with `scripts/compose_local.py` (0 AI tokens per product).
- **Local pre-crop trick / Pre-recorte local:** If a light-colored product sits on white paper or a white table over a darker desk/floor, crop tightly inside the white surface (and fix rotation first) before calling `scripts/remove_bg.py` so segmentation isolates the product cleanly with 0 AI tokens.

---

## Step 0 — Inspect, Choose Background & Provider / Inspeccionar y Elegir Motor

1. Inspect source images (convert `.heic` on macOS with `sips -s format jpeg` or read directly via Python `pillow-heif`). Note exact product silhouette, colors, materials, logos, and label text.
2. **Never assume a seasonal theme (like Christmas) unless asked.** Ask the user (or follow their prompt) for:
   - **Background style:** choose from [references/background-presets.md](./references/background-presets.md), provide any custom description, or supply a local background image.
   - **Background provider (user's choice):**
     - **`local`** (0 tokens): use an existing local background image (or 1 shared backdrop) via `scripts/compose_local.py`.
     - **`gemini`** (Nano Banana): via `scripts/generate_bg.py --provider gemini` (or the host's native Gemini image tool).
     - **`openai`** (ChatGPT `gpt-image-1`): via `scripts/generate_bg.py --provider openai`.
     - **`canva`** (Canva MCP): via `generate-image` or `create-design` + `export-design` when Canva tools are connected.
   *(Note: Agents such as Claude / Claude Code run this skill as the orchestrator and invoke whichever image provider the user selects.)*

---

## Step 1 — Extract Transparent PNG Locally / Extraer PNG Transparente (0 Tokens)

Run the cross-platform extractor (`--engine auto` selects native Apple Vision on macOS if compiled, or `rembg` on Windows/Linux/macOS):

```bash
python3 scripts/remove_bg.py "<input_image>" "<output_dir>/transparent/<name>_transparent.png" --trim --padding 24
```

- First-time macOS compile (optional, fastest):
  ```bash
  swiftc -O scripts/remove_bg.swift -o scripts/remove_bg && chmod +x scripts/remove_bg
  ```
- Windows / Linux (or optional on macOS): `pip install "rembg[cpu]" pillow-heif` (supports `--engine rembg --model birefnet-general` for complex edges).

Verify transparency:
```bash
python3 scripts/export_variants.py inspect "<output_dir>/transparent/<name>_transparent.png"
```
Inspect the cutout visually to verify zero leftover table/paper edges and intact product details.

---

## Step 2 — Obtain or Apply Background + Retouch / Fondo y Retoque

### Option A — Shared Empty Backdrop + Local Retouch (Recommended for Batches)
1. Generate **one** empty backdrop using the user's selected provider:
   - **Gemini (Nano Banana):**
     ```bash
     python3 scripts/generate_bg.py "<output_dir>/backgrounds/backdrop.png" \
       --provider gemini --preset "<preset_or_custom>" --prompt "<details>" --aspect-ratio 1:1
     ```
   - **OpenAI (ChatGPT):**
     ```bash
     python3 scripts/generate_bg.py "<output_dir>/backgrounds/backdrop.png" \
       --provider openai --preset "<preset_or_custom>" --prompt "<details>" --aspect-ratio 1:1
     ```
   - **Canva MCP:** Call `generate-image` (or `create-design` + `export-design`) to create an uncluttered backdrop and save it to `<output_dir>/backgrounds/backdrop.png`.
   - **Local image:** Use the user's provided backdrop file directly.
2. Composite & retouch every transparent PNG locally (0 AI tokens):
   ```bash
   python3 scripts/compose_local.py \
     "<output_dir>/transparent/<name>_transparent.png" \
     "<output_dir>/backgrounds/backdrop.png" \
     "<output_dir>/output/<name>_final.png" \
     --scale 0.76 --shadow-opacity 0.42 --shadow-blur 24 --shadow-offset 0,18 \
     --brightness 1.0 --contrast 1.06 --saturation 1.06 --warmth 0.14
   ```

### Option B — Full AI Scene Relighting (Single Hero Shots)
When the user asks for full 3D relighting/reflections on an individual product, pass the original photo as reference to the host's image editor (or Canva's `canva-product-ad` workflow) using the chosen preset + the **Product Fidelity Lock** from [references/background-presets.md](./references/background-presets.md).

---

## Step 3 — Visual QA & Optional Multi-Size Export / Verificación y Exportación

1. Visually inspect both `<name>_transparent.png` and `<name>_final.png` against the original photo: verify crisp edges, legible text/logos, realistic contact shadow, and balanced color/warmth.
2. If the user needs ecommerce/social crops (`1:1`, `4:5`, `9:16`, `16:9`, `2000:2000`):
   ```bash
   python3 scripts/export_variants.py export "<output_dir>/output/<name>_final.png" "<output_dir>/variantes" \
     --presets 1:1,4:5,9:16 --format jpg --quality 92 --mode cover
   ```
3. Deliver clickable links/paths to both the **transparent PNG** and the **final retouched photo(s)**.
