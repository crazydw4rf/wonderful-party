import json
import os
import shutil
import struct
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    MOTION_EXTRACTED_DIR,
    MOTION_TEMPLATES_DIR,
    PATCHES_DIR,
)
from .png_utils import (
    crop_rgba,
    pack_sprites_atlas,
    paste_rgba,
    read_png_rgba,
    write_png_rgba,
)

# Classified motion textures containing Japanese UI text suitable for translation.
# Keyed by (psb_name, texture_filename) -> metadata.
TRANSLATABLE_MOTION_TEXTURES: Dict[Tuple[str, str], Dict[str, Any]] = {
    # High priority: core menus, dialogs, and gameplay HUD
    ("dialog.psb.m", "tex-texture.png"): {
        "priority": "high",
        "size": (1024, 512),
        "description": "Confirmation dialogs (Yes/No/Next, Select/Confirm/Back)",
    },
    ("saveload.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (2048, 1024),
        "description": "Save/Load/Quick Save/Quick Load headers, Cleared stamp, button prompts",
    },
    ("backlog.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (2048, 1024),
        "description": "Backlog screen controls (Page Switch, Select, Jump, Play, Back)",
    },
    ("option.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (2048, 1024),
        "description": "Options menu tabs, settings labels, volume/speed controls, character voice names",
    },
    ("command.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (2048, 2048),
        "description": "Pause/Command menu, route/chapter/ending labels, parameter headers, tooltips",
    },
    ("gamemode.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (2048, 1024),
        "description": "Mode select menu (New Game, Load, CG/Scene Gallery, Sound, Option + descriptions)",
    },
    ("parameter.psb.m", "tex#014-texture.png"): {
        "priority": "high",
        "size": (2048, 1024),
        "description": "Parameter screen (Friendship, Fame, Total Customers, character & chapter labels)",
    },
    ("emotion.psb.m", "tex#000-texture.png"): {
        "priority": "high",
        "size": (512, 512),
        "description": "In-game stat popups (Friendship UP/WUP, Affection UP/WUP, Fame UP/DOWN)",
    },

    # Medium priority: route selection, shop mini-game, and gallery modes
    ("moveselect.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "Map move screen (Moves Left, location names, character names)",
    },
    ("moveselect.psb.m", "tex#025-texture.png"): {
        "priority": "medium",
        "size": (1024, 256),
        "description": "Map move header and button bar (Move, Select, Confirm, Command)",
    },
    ("party.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "Flyer / Pajama Party partner selection headers and prompts",
    },
    ("partystart.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "Event start banners (Flyer Distribution Start, Pajama Party Start)",
    },
    ("kigae.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 1024),
        "description": "Costume selection screen (outfit names, rank, prompt, button bar)",
    },
    ("shop.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 1024),
        "description": "Cafe mini-game HUD (Hint, Back, Miss, Served, Fame, Income, Hours)",
    },
    ("game_telop.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 1024),
        "description": "Cafe mini-game banners (Open, Close, Fail, Rabbit House, Press Circle)",
    },
    ("game_telop2.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "Cafe mini-game banners (Game Clear, Game Over, Open, Close)",
    },
    ("sales.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 1024),
        "description": "Daily cafe results (Today's Results, Next, Customers, Success/Fail, Income, Grade)",
    },
    ("sales2.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 1024),
        "description": "Daily cafe results with Fame UP!/DOWN! badges",
    },
    ("cgmode.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "CG & Scene Gallery tabs, Unlock Rate, character filters, button prompts",
    },
    ("musicmode.psb.m", "tex#000-texture.png"): {
        "priority": "medium",
        "size": (2048, 2048),
        "description": "Sound mode header, track titles, and playback button prompts",
    },

    # Low priority: optional disclaimer/credits
    ("logo.psb.m", "tex#000-texture.png"): {
        "priority": "low",
        "size": (2048, 2048),
        "description": "Boot fiction disclaimer text under Warning header",
    },
}


def get_png_dimensions(png_path: str) -> Optional[Tuple[int, int]]:
    try:
        with open(png_path, "rb") as f:
            header = f.read(24)
        if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            return None
        return struct.unpack(">II", header[16:24])
    except OSError:
        return None


def find_source_key_for_texture(
    psb_data: Dict[str, Any], resx_data: Dict[str, Any], tex_filename: str
) -> Optional[str]:
    """Find the PSB `source` key (e.g. 'tex' or 'tex#000') linked to tex_filename."""
    res_id = None
    for rid, rpath in resx_data.get("Resources", {}).items():
        if rpath.endswith(f"/{tex_filename}") or rpath == tex_filename:
            res_id = f"#resource#{rid}"
            break
    if not res_id:
        return None

    for src_key, src_val in psb_data.get("source", {}).items():
        if isinstance(src_val, dict) and src_val.get("texture", {}).get("pixel") == res_id:
            return src_key
    return None


def find_texture_filename_for_source_key(
    psb_data: Dict[str, Any], resx_data: Dict[str, Any], src_key: str
) -> Optional[str]:
    """Find the texture PNG filename linked to a PSB `source` key."""
    src_val = psb_data.get("source", {}).get(src_key)
    if not isinstance(src_val, dict):
        return None
    pixel = src_val.get("texture", {}).get("pixel", "")
    if not pixel.startswith("#resource#"):
        return None
    rid = pixel[len("#resource#") :]
    rpath = resx_data.get("Resources", {}).get(rid)
    return os.path.basename(rpath) if rpath else None


def collect_icon_usages(psb_data: Dict[str, Any], src_key: str) -> Dict[str, List[Dict[str, Any]]]:
    """Collect (object, state, layer, coord) references for every icon under `src_key`."""
    usages: Dict[str, List[Dict[str, Any]]] = {}
    seen: Dict[str, set] = {}

    def walk_layers(layers: Any, obj_name: str, state_name: str, parent_label: str = "") -> None:
        if not isinstance(layers, list):
            return
        for layer in layers:
            if not isinstance(layer, dict):
                continue
            label = layer.get("label") or parent_label
            for frame in layer.get("frameList", []):
                if not isinstance(frame, dict):
                    continue
                content = frame.get("content")
                if isinstance(content, dict) and content.get("src") == src_key and "icon" in content:
                    icon_id = str(content["icon"])
                    coord = content.get("coord")
                    coord_key = tuple(coord) if isinstance(coord, list) else None
                    sig = (obj_name, state_name, label, coord_key)
                    if sig not in seen.setdefault(icon_id, set()):
                        seen[icon_id].add(sig)
                        entry: Dict[str, Any] = {
                            "object": obj_name,
                            "state": state_name,
                            "layer": label,
                        }
                        if coord is not None:
                            entry["coord"] = coord
                        usages.setdefault(icon_id, []).append(entry)
            walk_layers(layer.get("children"), obj_name, state_name, label)

    for obj_name, obj_val in psb_data.get("object", {}).items():
        if not isinstance(obj_val, dict):
            continue
        for state_name, state_val in obj_val.get("motion", {}).items():
            if not isinstance(state_val, dict):
                continue
            walk_layers(state_val.get("layer"), obj_name, state_name)

    return usages


def build_state_groups(usages: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Group icon IDs by (object, layer) across interaction states."""
    grouped: Dict[Tuple[str, str], Dict[str, List[str]]] = {}
    for icon_id, refs in sorted(usages.items()):
        for ref in refs:
            key = (ref["object"], ref["layer"])
            states = grouped.setdefault(key, {})
            icon_list = states.setdefault(ref["state"], [])
            if icon_id not in icon_list:
                icon_list.append(icon_id)

    result: List[Dict[str, Any]] = []
    for (obj_name, layer_label), states in sorted(grouped.items()):
        all_icons = sorted({iid for iids in states.values() for iid in iids})
        result.append(
            {
                "object": obj_name,
                "layer": layer_label,
                "states": states,
                "icons": all_icons,
            }
        )
    return result


def infer_anchor_mode(origin: int, dim: int) -> str:
    if dim <= 0:
        return "custom"
    if abs(origin - dim / 2.0) <= 1.5:
        return "center"
    if abs(origin) <= 1.5:
        return "start"
    if abs(origin - dim) <= 1.5:
        return "end"
    return "custom"


def export_motion_templates(out_dir: str = MOTION_TEMPLATES_DIR, lang: str = "en") -> int:
    """Export classified atlases, cropped sprites, metadata, and HTML previews."""
    if not os.path.exists(MOTION_EXTRACTED_DIR):
        raise FileNotFoundError(
            f"Extracted motion directory '{MOTION_EXTRACTED_DIR}' does not exist. Run 'setup' first."
        )

    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)

    from .motion_preview import generate_psb_preview, generate_root_index

    exported_sprites = 0
    exported_atlases = 0
    preview_entries: List[Dict[str, Any]] = []

    for (psb_name, tex_name), meta in TRANSLATABLE_MOTION_TEXTURES.items():
        src_tex = os.path.join(MOTION_EXTRACTED_DIR, psb_name, tex_name)
        src_json = os.path.join(MOTION_EXTRACTED_DIR, f"{psb_name}.json")
        src_resx = os.path.join(MOTION_EXTRACTED_DIR, f"{psb_name}.resx.json")
        if not (os.path.exists(src_tex) and os.path.exists(src_json) and os.path.exists(src_resx)):
            continue

        psb_out_dir = os.path.join(out_dir, meta["priority"], psb_name)
        os.makedirs(psb_out_dir, exist_ok=True)
        shutil.copy2(src_tex, os.path.join(psb_out_dir, tex_name))
        exported_atlases += 1

        with open(src_json, "r", encoding="utf-8") as jf:
            psb_data = json.load(jf)
        with open(src_resx, "r", encoding="utf-8") as rf:
            resx_data = json.load(rf)

        src_key = find_source_key_for_texture(psb_data, resx_data, tex_name)
        if not src_key:
            continue

        icons = psb_data.get("source", {}).get(src_key, {}).get("icon", {})
        if not icons:
            continue

        usages = collect_icon_usages(psb_data, src_key)
        state_groups = build_state_groups(usages)

        atlas_w, _, atlas_rgba = read_png_rgba(src_tex)
        sprite_out_dir = os.path.join(psb_out_dir, src_key)
        os.makedirs(sprite_out_dir, exist_ok=True)

        manifest: Dict[str, Any] = {}
        for icon_id, ic in sorted(icons.items()):
            iw, ih = ic["width"], ic["height"]
            il, it = ic["left"], ic["top"]
            ox = ic.get("originX", iw // 2)
            oy = ic.get("originY", ih // 2)
            sprite_rgba = crop_rgba(atlas_rgba, atlas_w, il, it, iw, ih)
            write_png_rgba(os.path.join(sprite_out_dir, f"{icon_id}.png"), iw, ih, sprite_rgba)
            manifest[icon_id] = {
                "width": iw,
                "height": ih,
                "left": il,
                "top": it,
                "originX": ox,
                "originY": oy,
                "anchor": {
                    "x": infer_anchor_mode(ox, iw),
                    "y": infer_anchor_mode(oy, ih),
                },
                "usages": usages.get(icon_id, []),
            }
            exported_sprites += 1

        with open(os.path.join(sprite_out_dir, "sprites.json"), "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2, ensure_ascii=False)

        with open(os.path.join(sprite_out_dir, "state_groups.json"), "w", encoding="utf-8") as sf:
            json.dump(state_groups, sf, indent=2, ensure_ascii=False)

        patched_count = generate_psb_preview(
            psb_out_dir=psb_out_dir,
            psb_name=psb_name,
            tex_name=tex_name,
            src_key=src_key,
            meta=meta,
            manifest=manifest,
            state_groups=state_groups,
            lang=lang,
        )
        preview_entries.append(
            {
                "psb_name": psb_name,
                "tex_name": tex_name,
                "src_key": src_key,
                "priority": meta["priority"],
                "description": meta["description"],
                "sprite_count": len(manifest),
                "group_count": len(state_groups),
                "patched_count": patched_count,
                "rel_preview": f"{meta['priority']}/{psb_name}/preview.html",
            }
        )

    if preview_entries:
        generate_root_index(out_dir, preview_entries, lang=lang)

    print(
        f"Exported {exported_atlases} motion atlases ({exported_sprites} individual sprites) "
        f"into '{out_dir}'."
    )
    return exported_sprites


def get_patched_motion_psbs(lang: str) -> Dict[str, Dict[str, Any]]:
    """Collect full-atlas PNGs and sprite-level overrides under patches/{lang}/motion/."""
    motion_patch_dir = os.path.join(PATCHES_DIR, lang, "motion")
    if not os.path.exists(motion_patch_dir):
        return {}

    patched: Dict[str, Dict[str, Any]] = {}
    for psb_name in sorted(os.listdir(motion_patch_dir)):
        psb_dir = os.path.join(motion_patch_dir, psb_name)
        if not os.path.isdir(psb_dir):
            continue

        atlases: List[str] = []
        sprite_groups: Dict[str, Dict[str, Any]] = {}

        for entry in sorted(os.listdir(psb_dir)):
            full = os.path.join(psb_dir, entry)
            if os.path.isfile(full) and entry.lower().endswith(".png"):
                atlases.append(full)
            elif os.path.isdir(full):
                sprites: Dict[str, str] = {}
                for fname in sorted(os.listdir(full)):
                    if fname.lower().endswith(".png"):
                        sprites[fname[:-4]] = os.path.join(full, fname)
                origins_path = os.path.join(full, "origins.json")
                if sprites:
                    sprite_groups[entry] = {
                        "sprites": sprites,
                        "origins_path": origins_path if os.path.exists(origins_path) else None,
                    }

        if atlases or sprite_groups:
            patched[psb_name] = {
                "atlases": atlases,
                "sprite_groups": sprite_groups,
            }

    return patched


def _compute_updated_origin(
    old_origin: int,
    old_dim: int,
    new_dim: int,
    anchor: Optional[str] = None,
) -> int:
    if new_dim == old_dim:
        return old_origin
    mode = anchor or infer_anchor_mode(old_origin, old_dim)
    if mode == "center":
        return round(new_dim / 2.0)
    if mode == "end":
        return new_dim - (old_dim - old_origin)
    return old_origin


def repack_motion_atlas(
    psb_data: Dict[str, Any],
    src_key: str,
    atlas_png_path: str,
    sprite_overrides: Dict[str, str],
    origins_override: Optional[Dict[str, Dict[str, int]]] = None,
) -> None:
    """Apply cropped sprite overrides to an atlas PNG and update PSB icon coordinates."""
    icons = psb_data.get("source", {}).get(src_key, {}).get("icon", {})
    if not icons:
        raise ValueError(f"Source key '{src_key}' has no 'icon' map")

    orig_w, orig_h, orig_rgba = read_png_rgba(atlas_png_path)
    origins_override = origins_override or {}

    sprite_buffers: Dict[str, Tuple[int, int, bytearray]] = {}
    size_changed = False

    for icon_id, ic in icons.items():
        old_w, old_h = ic["width"], ic["height"]
        if icon_id in sprite_overrides:
            sw, sh, srgba = read_png_rgba(sprite_overrides[icon_id])
            if (sw, sh) != (old_w, old_h):
                size_changed = True
            sprite_buffers[icon_id] = (sw, sh, srgba)
        else:
            cropped = crop_rgba(orig_rgba, orig_w, ic["left"], ic["top"], old_w, old_h)
            sprite_buffers[icon_id] = (old_w, old_h, cropped)

    if not size_changed:
        for icon_id in sprite_overrides:
            if icon_id not in icons:
                continue
            ic = icons[icon_id]
            sw, sh, srgba = sprite_buffers[icon_id]
            paste_rgba(orig_rgba, orig_w, srgba, sw, sh, ic["left"], ic["top"])
            if icon_id in origins_override:
                ov = origins_override[icon_id]
                if "originX" in ov:
                    ic["originX"] = int(ov["originX"])
                if "originY" in ov:
                    ic["originY"] = int(ov["originY"])
        write_png_rgba(atlas_png_path, orig_w, orig_h, orig_rgba)
        return

    # Repack all sprites cleanly so resized labels never overlap neighbors
    sprite_dims = [(iid, buf[0], buf[1]) for iid, buf in sprite_buffers.items()]
    new_w, new_h, placements = pack_sprites_atlas(
        sprite_dims,
        initial_size=(orig_w, orig_h),
        max_size=(4096, 4096),
        padding=2,
    )

    new_rgba = bytearray(new_w * new_h * 4)
    for icon_id, ic in icons.items():
        sw, sh, srgba = sprite_buffers[icon_id]
        px, py = placements[icon_id]
        paste_rgba(new_rgba, new_w, srgba, sw, sh, px, py)

        old_w, old_h = ic["width"], ic["height"]
        ov = origins_override.get(icon_id, {})
        anchor_ov = ov.get("anchor") if isinstance(ov.get("anchor"), dict) else {}

        ic["left"] = px
        ic["top"] = py
        ic["width"] = sw
        ic["height"] = sh
        ic["originX"] = _compute_updated_origin(
            ic.get("originX", old_w // 2), old_w, sw, anchor=anchor_ov.get("x")
        )
        ic["originY"] = _compute_updated_origin(
            ic.get("originY", old_h // 2), old_h, sh, anchor=anchor_ov.get("y")
        )

        if "originX" in ov:
            ic["originX"] = int(ov["originX"])
        if "originY" in ov:
            ic["originY"] = int(ov["originY"])

    tex_meta = psb_data["source"][src_key].get("texture")
    if isinstance(tex_meta, dict):
        tex_meta["width"] = new_w
        tex_meta["height"] = new_h

    write_png_rgba(atlas_png_path, new_w, new_h, new_rgba)


MOTION_STATUS_UNTRANSLATED = "untranslated"
MOTION_STATUS_TRANSLATED = "translated"
MOTION_STATUS_PROOFREAD = "proofread"
MOTION_STATUS_SKIP = "skip"
VALID_MOTION_STATUSES = {
    MOTION_STATUS_UNTRANSLATED,
    MOTION_STATUS_TRANSLATED,
    MOTION_STATUS_PROOFREAD,
    MOTION_STATUS_SKIP,
}


def get_motion_manifest_path(lang: str) -> str:
    return os.path.join(PATCHES_DIR, lang, "motion", "manifest.json")


def load_motion_manifest(lang: str) -> Optional[Dict[str, Any]]:
    path = get_motion_manifest_path(lang)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def sync_motion_manifest(lang: str) -> str:
    """Create or update patches/{lang}/motion/manifest.json without losing existing progress."""
    if not os.path.exists(MOTION_EXTRACTED_DIR):
        raise FileNotFoundError(
            f"Extracted motion directory '{MOTION_EXTRACTED_DIR}' does not exist. Run 'setup' first."
        )

    manifest_path = get_motion_manifest_path(lang)
    existing = load_motion_manifest(lang) or {}
    existing_psbs = existing.get("psbs", {}) if isinstance(existing, dict) else {}

    psbs_out: Dict[str, Any] = {}
    for (psb_name, tex_name), meta in TRANSLATABLE_MOTION_TEXTURES.items():
        src_json = os.path.join(MOTION_EXTRACTED_DIR, f"{psb_name}.json")
        src_resx = os.path.join(MOTION_EXTRACTED_DIR, f"{psb_name}.resx.json")
        if not (os.path.exists(src_json) and os.path.exists(src_resx)):
            continue

        with open(src_json, "r", encoding="utf-8") as jf:
            psb_data = json.load(jf)
        with open(src_resx, "r", encoding="utf-8") as rf:
            resx_data = json.load(rf)

        src_key = find_source_key_for_texture(psb_data, resx_data, tex_name)
        if not src_key:
            continue

        icons = psb_data.get("source", {}).get(src_key, {}).get("icon", {})
        if not icons:
            continue

        usages = collect_icon_usages(psb_data, src_key)
        prev_sources = existing_psbs.get(psb_name, {}).get("sources", {})
        prev_icons = prev_sources.get(src_key, {})

        psb_entry = psbs_out.setdefault(
            psb_name,
            {"priority": meta["priority"], "sources": {}},
        )
        src_entries: Dict[str, Any] = {}

        for icon_id in sorted(icons.keys()):
            prev = prev_icons.get(icon_id, {})
            refs = usages.get(icon_id, [])
            objects = sorted({r["object"] for r in refs})
            layers = sorted({r["layer"] for r in refs if r.get("layer")})
            states = sorted({r["state"] for r in refs})

            src_entries[icon_id] = {
                "status": prev.get("status", MOTION_STATUS_UNTRANSLATED),
                "original": prev.get("original", ""),
                "translation": prev.get("translation", ""),
                "objects": objects,
                "layers": layers,
                "states": states,
            }

        psb_entry["sources"][src_key] = src_entries

    manifest = {
        "version": 1,
        "language": lang,
        "psbs": psbs_out,
    }
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return manifest_path


def summarize_motion_manifest(
    lang: str,
    priority: Optional[str] = None,
    psb: Optional[str] = None,
    todo_only: bool = False,
) -> Dict[str, Any]:
    manifest = load_motion_manifest(lang)
    if manifest is None:
        raise FileNotFoundError(
            f"Motion manifest not found at '{get_motion_manifest_path(lang)}'. Run 'motion-status {lang} --sync'."
        )

    counts = {s: 0 for s in VALID_MOTION_STATUSES}
    total = 0
    items: List[Dict[str, Any]] = []

    for psb_name, psb_val in manifest.get("psbs", {}).items():
        if psb and psb_name != psb:
            continue
        psb_prio = psb_val.get("priority", "")
        if priority and psb_prio != priority:
            continue

        for src_key, icons in psb_val.get("sources", {}).items():
            for icon_id, entry in icons.items():
                status = entry.get("status", MOTION_STATUS_UNTRANSLATED)
                total += 1
                counts[status] = counts.get(status, 0) + 1
                if todo_only and status != MOTION_STATUS_UNTRANSLATED:
                    continue
                items.append(
                    {
                        "psb": psb_name,
                        "priority": psb_prio,
                        "src_key": src_key,
                        "icon_id": icon_id,
                        "status": status,
                        "original": entry.get("original", ""),
                        "translation": entry.get("translation", ""),
                        "objects": entry.get("objects", []),
                        "layers": entry.get("layers", []),
                        "states": entry.get("states", []),
                        "patch_path": f"patches/{lang}/motion/{psb_name}/{src_key}/{icon_id}.png",
                    }
                )

    return {
        "language": lang,
        "total": total,
        "counts": counts,
        "items": items,
    }


def print_motion_status(
    lang: str,
    priority: Optional[str] = None,
    psb: Optional[str] = None,
    todo_only: bool = False,
    as_json: bool = False,
    sync: bool = False,
) -> None:
    if sync or load_motion_manifest(lang) is None:
        sync_motion_manifest(lang)

    summary = summarize_motion_manifest(lang, priority=priority, psb=psb, todo_only=todo_only)
    if as_json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return

    c = summary["counts"]
    print(
        f"Motion UI status for '{lang}': total={summary['total']} "
        f"(translated={c.get(MOTION_STATUS_TRANSLATED, 0)}, "
        f"proofread={c.get(MOTION_STATUS_PROOFREAD, 0)}, "
        f"skip={c.get(MOTION_STATUS_SKIP, 0)}, "
        f"untranslated={c.get(MOTION_STATUS_UNTRANSLATED, 0)})"
    )
    for item in summary["items"]:
        objs = ",".join(item["objects"])
        states = ",".join(item["states"])
        orig = f" orig={item['original']!r}" if item["original"] else ""
        trans = f" trans={item['translation']!r}" if item["translation"] else ""
        print(
            f"  [{item['priority']}] {item['psb']}/{item['src_key']}/{item['icon_id']}.png "
            f"[{item['status']}] obj=[{objs}] states=[{states}]{orig}{trans}"
        )
