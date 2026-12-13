# AGENTS.md

## Project Overview

Fan translation project for *Gochuumon wa Usagi Desu ka?? Wonderful Party!* (PS Vita, Title ID: `PCSG00786`).
The game uses M2's E-mote / PSB engine with MDF (Mersenne Twister encrypted Zlib) shell compression.

## Architecture

- **Game Archives**: `scenario_body.bin` + `scenario_info.psb.m`, `motion_body.bin` + `motion_info.psb.m`, `script_body.bin` + `script_info.psb.m`.
- **Tools**: FreeMote (`PsbDecompile` and `PsBuild`) in `workspace/tools/`.
- **Extraction**:
  - `workspace/extracted/scenario/` (501 AST JSONs) and `workspace/raw/scenario/` (pre-extracted slices).
  - `workspace/extracted/motion/` (36 decompiled motion PSBs) and `workspace/motion_templates/` (cropped sprite templates + `preview.html`).
- **Patches**: Semantic JSONs in `patches/{lang}/{scenario_id}.scn.json`, UI sprites + `manifest.json` in `patches/{lang}/motion/`.
- **Build Output**: Patched binaries in `workspace/build/{lang}/` (`patch_*`, `script_*`, and `--repatch` `rePatch/PCSG00786/`).

## Key Constants

- **Title ID**: `PCSG00786`
- **MDF Key**: `a23e898ef1032`
- **MDF Key Length**: `131`
- **Total Dialogues**: 17,569 lines
- **Total Choices**: 471 choices across 131 prompts
- **Scenelist Titles**: 1,012 translatable story titles

## Patch File Schema

Each scenario patch file is named `{scenario_id}.json` (e.g. `chiya_a08.txt.scn.json`):

```json
{
  "identity": "chiya_a08.txt.scn",
  "scenes": {
    "*dummy1": {
      "texts": {
        "0": {
          "speaker": "ココア",
          "original": "う～ん……。",
          "translation": "Hmm......",
          "status": "proofread"
        }
      },
      "select_prompt": {
        "speaker": "チノ",
        "original": "prompt text",
        "translation": "translated prompt",
        "status": "machine_translated"
      },
      "choices": {
        "*sel_0101": {
          "original": "choice text",
          "translation": "translated choice",
          "status": "proofread"
        }
      }
    }
  }
}
```

### Valid Status Values
- `untranslated`: Default, translation is empty or not yet reviewed.
- `machine_translated`: Translated via automated translation (MTL).
- `proofread`: Reviewed and verified by a human translator.

## Scenelist Patch (`scenelist.scn.json`)

Stores story chapter titles and choice mirrors:
- `titles`: Keyed by `storage#target` (e.g. `all_a01.txt#*branch_0101`).
- `choices`: Keyed by `storage#target` (e.g. `all_a01.txt#*sel_0101`).
Choice translations in scenario files are automatically synchronized into `scenelist` during `cli.py apply` and `cli.py build`.

## Speaker Glossary (`speakers.json`)

Stored at `patches/{lang}/speakers.json`:
- Contains all 48 unique character and NPC names in the game (e.g. `"ココア": "Cocoa"`, `"チノ": "Chino"`).
- Automatically translates nameplates in dialogue lines (`scene['texts']`) and choice prompts (`selectInfo`).
- Compound speakers (e.g. `"ココア＆チノ"`) are either mapped directly or automatically resolved via component lookup.

## Motion UI Textures (`patches/{lang}/motion/`)

- **Scope**: 21 translatable `RGBA4444_SW` atlases (`779` sprites across `20` PSBs; see `TRANSLATABLE_MOTION_TEXTURES` in `src/motion.py` and `workspace/motion_templates/index.html`).
- **Editing Rule**: Export templates via `motion-export`, then save edited cropped sprites at `patches/{lang}/motion/{psb_name}/{src_key}/{icon_id}.png` (e.g. `dialog.psb.m/tex/0006.png`). Widening/resizing sprites is safe: `cli.py build` repacks atlases automatically and scales `originX`/`originY` (`origins.json` can override `originX`, `originY`, or `anchor`: `center`/`start`/`end`/`custom`).
- **Multi-State Buttons**: Button states (`off`, `on`, `press`, `disable`) often map to separate `icon_id`s; inspect `state_groups.json` or `preview.html` so all states stay consistent.
- **Agent Progress Manifest**: `patches/{lang}/motion/manifest.json` tracks every sprite's `status` (`untranslated`, `translated`, `proofread`, `skip`), `original`, and `translation`. Always update `manifest.json` alongside PNG edits and verify with `validate`.

## CLI Commands

```bash
uv run python cli.py setup                 # Bootstrap tools, game binaries, raw slices, and motion templates
uv run python cli.py extract <lang>        # Extract or sync scenario patch templates
uv run python cli.py validate [lang]       # Validate scenario JSONs, motion PNGs, origins.json, and manifest.json
uv run python cli.py apply <lang>          # Overlay scenario patches onto staging workspace
uv run python cli.py build <lang> [--repatch] # Compile scenario + motion patches and pack release/rePatch zips
uv run python cli.py motion-export [--lang <lang>] # Export sprite PNGs, metadata, and HTML previews
uv run python cli.py motion-status <lang> [--priority high|medium|low] [--psb <name>] [--todo] [--sync] [--json]
uv run --extra ocr python cli.py motion-ocr [lang] [--psb <name>] [--priority high|medium|low] [--sprite <id>] [--image <path>] [--save] [--populate-manifest] [--json]
uv run python cli.py progress              # Recalculate scenario translation stats and update badges
uv run python cli.py list [lang]           # List per-scenario translation progress (interactive TUI/pager)
```

## Agent Guidelines

1. **Never commit game binaries or workspace files**: Only files in `patches/`, `badges/`, `src/`, or root docs should be committed.
2. **Preserve the `original` field**: The validator verifies that `original` matches the decompiled Japanese script.
3. **Keep `status` accurate**: When adding translations, mark them as `machine_translated` or `proofread`.
4. **Never edit `.resx.json` files directly**: FreeMote uses these sidecars for crypto keys and compression flags.
5. **Always validate before committing**: Run `python cli.py validate` to ensure zero syntax or schema regressions.
