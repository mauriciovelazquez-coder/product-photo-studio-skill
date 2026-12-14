# Product Photo Studio — Agent Skill (Bilingual · EN / ES)

[English](#english) | [Español](#español)

---

## English

A cross-platform **Agent Skill (`SKILL.md`)** for **Antigravity, Claude Code, Codex, and Cursor** that automates product photography end-to-end with **low token consumption**:

- **100% Local Transparent PNG Cutouts:** Uses **Apple Vision** on macOS (instant, zero model downloads) or **`rembg`** on Windows, Linux, and macOS.
- **Flexible Background Providers (User's Choice):**
  - **Local image (0 AI tokens):** Composite any existing backdrop locally with realistic soft drop shadows and color retouching.
  - **Gemini / Nano Banana (`--provider gemini`):** Photorealistic studio, marble, wood, lifestyle, or seasonal backdrops.
  - **OpenAI / ChatGPT (`--provider openai`):** Generate clean backdrops with `gpt-image-1`.
  - **Canva MCP:** Create editable branded backgrounds or ads when Canva MCP is connected.
- **Centralized Low-Token Orchestration:** Never spawns token-heavy agent swarms; batches local operations and reuses a single master backdrop across an entire product catalog.

### Features & Compatibility

| Capability | macOS | Windows / Linux | AI Tokens |
| --- | --- | --- | --- |
| Background removal (`remove_bg.py`) | Apple Vision (native) or `rembg` | `rembg` (CPU/GPU) | **0** |
| Local compositing & retouch (`compose_local.py`) | Python + Pillow | Python + Pillow | **0** |
| Aspect-ratio exports (`export_variants.py`) | Python + Pillow | Python + Pillow | **0** |
| AI backdrops (`generate_bg.py`) | Gemini / OpenAI / Canva | Gemini / OpenAI / Canva | Pay-per-image |

### Installation

#### Option 1 — CLI (`skills`)
```bash
npx skills add mauriciovelazquez-coder/product-photo-studio-skill
```

#### Option 2 — Manual Copy
Copy `skills/product-photo-studio/` into your agent's skills directory:
- **Antigravity (global):** `~/.gemini/config/skills/product-photo-studio/`
- **Workspace (Antigravity / Codex / generic):** `.agents/skills/product-photo-studio/`
- **Claude Code:** `~/.claude/skills/product-photo-studio/`

### Platform Setup

#### Common (All OS)
```bash
pip install -r requirements.txt
```

#### macOS (Recommended: Native Apple Vision, macOS 14+)
```bash
swiftc -O skills/product-photo-studio/scripts/remove_bg.swift \
  -o skills/product-photo-studio/scripts/remove_bg
chmod +x skills/product-photo-studio/scripts/remove_bg
```

#### Windows & Linux (or optional on macOS)
```bash
pip install "rembg[cpu]" pillow-heif
```

#### Optional AI Backdrop Keys
- **Gemini (Nano Banana):** set `GEMINI_API_KEY` (or install & configure `gemini-api` CLI).
- **OpenAI (ChatGPT Images):** set `OPENAI_API_KEY`.

### CLI Examples
```bash
# 1. Extract transparent PNG (auto-selects Apple Vision on macOS or rembg on Win/Linux)
python3 skills/product-photo-studio/scripts/remove_bg.py input.jpg transparent/item_transparent.png --trim --padding 24

# 2. Generate a shared backdrop with Gemini or OpenAI
python3 skills/product-photo-studio/scripts/generate_bg.py backgrounds/marble.png --provider gemini --preset lujo-marmol --aspect-ratio 1:1
python3 skills/product-photo-studio/scripts/generate_bg.py backgrounds/wood.png --provider openai --preset madera-calida --aspect-ratio 4:5

# 3. Composite & retouch locally (0 tokens)
python3 skills/product-photo-studio/scripts/compose_local.py transparent/item_transparent.png backgrounds/marble.png output/item_final.png --warmth 0.14 --contrast 1.06

# 4. Export social / ecommerce sizes
python3 skills/product-photo-studio/scripts/export_variants.py export output/item_final.png variantes/ --presets 1:1,4:5,9:16 --format jpg --mode cover
```

---

## Español

Un **Agent Skill (`SKILL.md`)** multiplataforma para **Antigravity, Claude Code, Codex y Cursor** que automatiza fotografía de producto con **mínimo consumo de tokens**:

- **PNG Transparente 100% Local:** usa **Apple Vision** en macOS (instantáneo, sin descargar modelos) o **`rembg`** en Windows, Linux y macOS.
- **Motor de Fondos a Elegir:**
  - **Imagen local propia (0 tokens IA):** montaje local con sombra suave y retoque de brillo, contraste, saturación y calidez.
  - **Gemini / Nano Banana (`--provider gemini`):** fondos fotorrealistas (estudio, mármol, madera, lifestyle, temporadas/Navidad o descripción libre).
  - **OpenAI / ChatGPT (`--provider openai`):** generación de fondos con `gpt-image-1`.
  - **Canva MCP:** fondos y anuncios editables de marca cuando el usuario tiene Canva conectado.
- **Orquestación centralizada sin `swarm`:** evita lanzar enjambres de agentes que multiplican tokens; procesa lotes en local y permite generar **1 solo fondo maestro** para todo un catálogo.

### Instalación

#### Opción 1 — CLI (`skills`)
```bash
npx skills add mauriciovelazquez-coder/product-photo-studio-skill
```

#### Opción 2 — Manual
Copia la carpeta `skills/product-photo-studio/` a tu ruta de skills:
- **Antigravity (global):** `~/.gemini/config/skills/product-photo-studio/`
- **Proyecto / Workspace:** `.agents/skills/product-photo-studio/`
- **Claude Code:** `~/.claude/skills/product-photo-studio/`

### Configuración por Sistema Operativo

#### Base (Todos)
```bash
pip install -r requirements.txt
```

#### macOS (Apple Vision nativo, macOS 14+)
```bash
swiftc -O skills/product-photo-studio/scripts/remove_bg.swift \
  -o skills/product-photo-studio/scripts/remove_bg
chmod +x skills/product-photo-studio/scripts/remove_bg
```

#### Windows y Linux (y opcional en macOS)
```bash
pip install "rembg[cpu]" pillow-heif
```

#### Claves opcionales para generación de fondos con IA
- **Gemini (Nano Banana):** define `GEMINI_API_KEY` (o instala y configura `gemini-api` CLI).
- **OpenAI (ChatGPT):** define `OPENAI_API_KEY`.
- **Claude / Claude Code:** ejecuta el skill como orquestador y utiliza el proveedor de fondos que elijas (Gemini, OpenAI, Canva o imagen local).

### License
MIT — see [LICENSE](./LICENSE).
