import json
import os
from typing import List, Tuple

from .constants import (
    MOTION_EXTRACTED_DIR,
    PATCHES_DIR,
    SCENALIST_FILENAME,
    SCENARIO_EXTRACTED_DIR,
    SPEAKERS_FILENAME,
    SUPPORTED_LANGUAGES,
    VALID_STATUSES,
)
from .motion import (
    MOTION_STATUS_PROOFREAD,
    MOTION_STATUS_SKIP,
    MOTION_STATUS_TRANSLATED,
    MOTION_STATUS_UNTRANSLATED,
    TRANSLATABLE_MOTION_TEXTURES,
    VALID_MOTION_STATUSES,
    get_motion_manifest_path,
    get_patched_motion_psbs,
    get_png_dimensions,
)


def validate_language_patches(lang: str) -> Tuple[bool, List[str]]:
    lang_dir = os.path.join(PATCHES_DIR, lang)
    if not os.path.exists(lang_dir):
        return False, [f"Language directory '{lang_dir}' does not exist."]

    errors: List[str] = []
    files = sorted(os.listdir(lang_dir))

    for fname in files:
        if not fname.endswith(".json"):
            continue

        fpath = os.path.join(lang_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as pf:
                data = json.load(pf)
        except json.JSONDecodeError as e:
            errors.append(f"{fname}: Invalid JSON syntax - {e}")
            continue

        if fname == SPEAKERS_FILENAME:
            if not isinstance(data, dict):
                errors.append(f"{fname}: Root must be a dictionary")
            continue

        identity = data.get("identity")
        if not identity:
            errors.append(f"{fname}: Missing 'identity' field")
            continue

        if fname in ("scenelist.scn.json", f"{SCENALIST_FILENAME[:-7]}.json"):
            for key, t_info in data.get("titles", {}).items():
                status = t_info.get("status")
                if status not in VALID_STATUSES:
                    errors.append(f"{fname} title '{key}': Invalid status '{status}'")
            for key, c_info in data.get("choices", {}).items():
                status = c_info.get("status")
                if status not in VALID_STATUSES:
                    errors.append(f"{fname} choice '{key}': Invalid status '{status}'")
            continue

        # Check against base scenario if available
        base_json_path = os.path.join(SCENARIO_EXTRACTED_DIR, f"{identity}.m.json")
        base_data = None
        if os.path.exists(base_json_path):
            with open(base_json_path, "r", encoding="utf-8") as bf:
                base_data = json.load(bf)
            base_scenes = {s.get("label"): s for s in base_data.get("scenes", [])}
        else:
            base_scenes = {}

        scenes = data.get("scenes", {})
        if not isinstance(scenes, dict):
            errors.append(f"{fname}: 'scenes' must be a dictionary")
            continue

        for label, scene in scenes.items():
            base_scene = base_scenes.get(label) if base_scenes else None

            # Validate texts
            texts = scene.get("texts", {})
            for idx_str, t_entry in texts.items():
                status = t_entry.get("status")
                if status not in VALID_STATUSES:
                    errors.append(f"{fname} [{label}] text '{idx_str}': Invalid status '{status}'")

                if base_scene and "texts" in base_scene:
                    try:
                        t_idx = int(idx_str)
                        if t_idx < len(base_scene["texts"]):
                            expected_orig = base_scene["texts"][t_idx][2] or ""
                            actual_orig = t_entry.get("original", "")
                            if expected_orig != actual_orig:
                                errors.append(
                                    f"{fname} [{label}] text '{idx_str}': Original text mismatch. "
                                    f"Expected: {repr(expected_orig[:30])}, Got: {repr(actual_orig[:30])}"
                                )
                    except ValueError:
                        errors.append(f"{fname} [{label}]: Text index '{idx_str}' is not an integer")

            # Validate prompt
            prompt = scene.get("select_prompt")
            if prompt:
                status = prompt.get("status")
                if status not in VALID_STATUSES:
                    errors.append(f"{fname} [{label}] select_prompt: Invalid status '{status}'")

            # Validate choices
            choices = scene.get("choices", {})
            for target, c_entry in choices.items():
                status = c_entry.get("status")
                if status not in VALID_STATUSES:
                    errors.append(f"{fname} [{label}] choice '{target}': Invalid status '{status}'")

    # Validate motion texture overrides if present
    for psb_name, patch_info in get_patched_motion_psbs(lang).items():
        for png_path in patch_info["atlases"]:
            tex_name = os.path.basename(png_path)
            dims = get_png_dimensions(png_path)
            if dims is None:
                errors.append(f"motion/{psb_name}/{tex_name}: Not a valid PNG image")
                continue

            expected_dims = None
            meta = TRANSLATABLE_MOTION_TEXTURES.get((psb_name, tex_name))
            if meta:
                expected_dims = meta["size"]
            else:
                orig_png = os.path.join(MOTION_EXTRACTED_DIR, psb_name, tex_name)
                if os.path.exists(orig_png):
                    expected_dims = get_png_dimensions(orig_png)

            if expected_dims and dims != expected_dims:
                errors.append(
                    f"motion/{psb_name}/{tex_name}: Dimensions {dims[0]}x{dims[1]} "
                    f"do not match expected {expected_dims[0]}x{expected_dims[1]}"
                )

        sprite_groups = patch_info["sprite_groups"]
        if not sprite_groups:
            continue

        base_motion_json = os.path.join(MOTION_EXTRACTED_DIR, f"{psb_name}.json")
        psb_sources = None
        if os.path.exists(base_motion_json):
            with open(base_motion_json, "r", encoding="utf-8") as mf:
                psb_sources = json.load(mf).get("source", {})

        for src_key, grp in sprite_groups.items():
            if psb_sources is not None and src_key not in psb_sources:
                errors.append(f"motion/{psb_name}/{src_key}: Unknown source key")
                continue

            valid_icons = psb_sources[src_key].get("icon", {}) if psb_sources is not None else None
            for icon_id, sprite_path in grp["sprites"].items():
                if get_png_dimensions(sprite_path) is None:
                    errors.append(f"motion/{psb_name}/{src_key}/{icon_id}.png: Not a valid PNG image")
                if valid_icons is not None and icon_id not in valid_icons:
                    errors.append(f"motion/{psb_name}/{src_key}/{icon_id}.png: Unknown sprite id '{icon_id}'")

            if grp["origins_path"]:
                try:
                    with open(grp["origins_path"], "r", encoding="utf-8") as of:
                        origins_data = json.load(of)
                    if not isinstance(origins_data, dict):
                        errors.append(f"motion/{psb_name}/{src_key}/origins.json: Root must be a dictionary")
                    else:
                        valid_anchors = {"center", "start", "end", "custom"}
                        for icon_id, ov in origins_data.items():
                            if not isinstance(ov, dict):
                                errors.append(f"motion/{psb_name}/{src_key}/origins.json [{icon_id}]: Entry must be a dictionary")
                                continue
                            for axis_key in ("originX", "originY"):
                                if axis_key in ov and not isinstance(ov[axis_key], int):
                                    errors.append(f"motion/{psb_name}/{src_key}/origins.json [{icon_id}]: '{axis_key}' must be an integer")
                            if "anchor" in ov:
                                anchor = ov["anchor"]
                                if not isinstance(anchor, dict):
                                    errors.append(f"motion/{psb_name}/{src_key}/origins.json [{icon_id}]: 'anchor' must be a dictionary")
                                else:
                                    for axis in ("x", "y"):
                                        if axis in anchor and anchor[axis] not in valid_anchors:
                                            errors.append(
                                                f"motion/{psb_name}/{src_key}/origins.json [{icon_id}]: "
                                                f"anchor.{axis} '{anchor[axis]}' must be one of {sorted(valid_anchors)}"
                                            )
                except json.JSONDecodeError as e:
                    errors.append(f"motion/{psb_name}/{src_key}/origins.json: Invalid JSON - {e}")

    # Validate motion manifest if present
    manifest_path = get_motion_manifest_path(lang)
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as mf:
                manifest = json.load(mf)
            if not isinstance(manifest, dict) or not isinstance(manifest.get("psbs"), dict):
                errors.append("motion/manifest.json: Must be an object containing a 'psbs' dictionary")
            else:
                patched_map = get_patched_motion_psbs(lang)
                for psb_name, psb_val in manifest["psbs"].items():
                    sources = psb_val.get("sources", {}) if isinstance(psb_val, dict) else {}
                    for src_key, icons in sources.items():
                        if not isinstance(icons, dict):
                            errors.append(f"motion/manifest.json [{psb_name}/{src_key}]: Must be a dictionary")
                            continue
                        patched_sprites = (
                            patched_map.get(psb_name, {})
                            .get("sprite_groups", {})
                            .get(src_key, {})
                            .get("sprites", {})
                        )
                        for icon_id, entry in icons.items():
                            status = entry.get("status") if isinstance(entry, dict) else None
                            if status not in VALID_MOTION_STATUSES:
                                errors.append(
                                    f"motion/manifest.json [{psb_name}/{src_key}/{icon_id}]: Invalid status '{status}'"
                                )
                                continue
                            has_png = icon_id in patched_sprites
                            if status in (MOTION_STATUS_TRANSLATED, MOTION_STATUS_PROOFREAD) and not has_png:
                                errors.append(
                                    f"motion/manifest.json [{psb_name}/{src_key}/{icon_id}]: "
                                    f"Status is '{status}' but PNG is missing"
                                )
                            elif status in (MOTION_STATUS_SKIP, MOTION_STATUS_UNTRANSLATED) and has_png:
                                errors.append(
                                    f"motion/manifest.json [{psb_name}/{src_key}/{icon_id}]: "
                                    f"PNG exists on disk but manifest status is '{status}'"
                                )
                for psb_name, patch_info in patched_map.items():
                    psb_sources = manifest["psbs"].get(psb_name, {}).get("sources", {})
                    for src_key, grp in patch_info["sprite_groups"].items():
                        src_entries = psb_sources.get(src_key, {})
                        for icon_id in grp["sprites"]:
                            if icon_id not in src_entries:
                                errors.append(
                                    f"motion/{psb_name}/{src_key}/{icon_id}.png: Missing entry in motion/manifest.json"
                                )
        except json.JSONDecodeError as e:
            errors.append(f"motion/manifest.json: Invalid JSON - {e}")

    is_valid = len(errors) == 0
    return is_valid, errors


def validate_all(lang: str = None) -> bool:
    targets = [lang] if lang else list(SUPPORTED_LANGUAGES.keys())
    all_ok = True

    for l in targets:
        print(f"Validating patches for language '{l}'...")
        is_ok, errs = validate_language_patches(l)
        if not is_ok:
            all_ok = False
            print(f"FAILED validation for '{l}' with {len(errs)} error(s):")
            for err in errs[:20]:
                print(f"  - {err}")
            if len(errs) > 20:
                print(f"  ... and {len(errs) - 20} more errors.")
        else:
            print(f"PASSED validation for '{l}'.")

    return all_ok
