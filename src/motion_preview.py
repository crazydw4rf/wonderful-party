import html
import os
from typing import Any, Dict, List
from urllib.parse import quote

from .constants import PATCHES_DIR
from .motion import _compute_updated_origin, get_png_dimensions, load_motion_manifest

_BASE_CSS = """
:root {
  color-scheme: dark;
  --bg: #14161a;
  --card: #1d2026;
  --border: #2e333d;
  --text: #e6e9ef;
  --muted: #9aa4b2;
  --accent: #6aa6ff;
  --patched: #4cc38a;
  --pivot: rgba(255, 92, 92, 0.78);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 24px;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.45;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
h1, h2, h3 { margin: 0 0 12px; font-weight: 600; }
.meta { color: var(--muted); font-size: 13px; margin-bottom: 20px; }
.badge {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  background: #282c34;
  border: 1px solid var(--border);
  margin-right: 4px;
}
.badge.high { border-color: #e06c75; color: #f49da3; }
.badge.medium { border-color: #e5c07b; color: #f3d79e; }
.badge.low { border-color: #61afef; color: #98cdf7; }
.badge.patched { border-color: var(--patched); color: var(--patched); }
.group-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 16px;
  margin-bottom: 32px;
}
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px;
}
.card-title { font-size: 14px; font-weight: 600; margin-bottom: 10px; word-break: break-word; }
.state-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.sprite-box {
  background: #181a1f;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 8px;
  min-width: 120px;
}
.sprite-box.is-patched { border-color: var(--patched); }
.thumb-wrap {
  position: relative;
  display: inline-block;
  background-image:
    linear-gradient(45deg, #252932 25%, transparent 25%),
    linear-gradient(-45deg, #252932 25%, transparent 25%),
    linear-gradient(45deg, transparent 75%, #252932 75%),
    linear-gradient(-45deg, transparent 75%, #252932 75%);
  background-size: 12px 12px;
  background-position: 0 0, 0 6px, 6px -6px, -6px 0;
  border: 1px solid #353b45;
  line-height: 0;
  margin: 6px 0;
}
.thumb-wrap img { display: block; max-width: 300px; height: auto; }
.pivot-dot {
  position: absolute;
  width: 7px;
  height: 7px;
  margin-left: -3px;
  margin-top: -3px;
  border-radius: 50%;
  background: var(--pivot);
  border: 1px solid #fff;
  pointer-events: none;
}
.small { font-size: 11px; color: var(--muted); }
table { width: 100%; border-collapse: collapse; margin-bottom: 24px; }
th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); font-size: 13px; }
th { color: var(--muted); font-weight: 600; }
"""


def _render_sprite_thumb(
    img_rel: str,
    width: int,
    height: int,
    ox: int,
    oy: int,
    label: str,
) -> str:
    px_pct = (ox / width * 100.0) if width > 0 else 50.0
    py_pct = (oy / height * 100.0) if height > 0 else 50.0
    img_url = quote(img_rel, safe="/")
    return (
        f"<div><div class='small'>{html.escape(label)}: {width}x{height} (origin {ox},{oy})</div>"
        f"<div class='thumb-wrap'>"
        f"<img src='{html.escape(img_url)}' alt='{html.escape(label)}'>"
        f"<span class='pivot-dot' style='left:{px_pct:.1f}%;top:{py_pct:.1f}%' title='origin ({ox},{oy})'></span>"
        f"</div></div>"
    )


def generate_psb_preview(
    psb_out_dir: str,
    psb_name: str,
    tex_name: str,
    src_key: str,
    meta: Dict[str, Any],
    manifest: Dict[str, Any],
    state_groups: List[Dict[str, Any]],
    lang: str = "en",
) -> int:
    """Write preview.html for a single PSB and return the number of patched sprites."""
    patch_sprite_dir = os.path.join(PATCHES_DIR, lang, "motion", psb_name, src_key)
    lang_manifest = load_motion_manifest(lang) or {}
    manifest_icons = (
        lang_manifest.get("psbs", {})
        .get(psb_name, {})
        .get("sources", {})
        .get(src_key, {})
    )
    patched_ids = set()
    cards_html: List[str] = []

    for grp in state_groups:
        obj_name = grp["object"]
        layer_name = grp["layer"]
        states: Dict[str, List[str]] = grp["states"]
        boxes: List[str] = []

        for state_name, icon_ids in states.items():
            for icon_id in icon_ids:
                info = manifest.get(icon_id)
                if not info:
                    continue
                orig_rel = f"{src_key}/{icon_id}.png"
                patch_file = os.path.join(patch_sprite_dir, f"{icon_id}.png")
                is_patched = os.path.exists(patch_file)
                if is_patched:
                    patched_ids.add(icon_id)

                m_entry = manifest_icons.get(icon_id, {})
                m_status = m_entry.get("status", "")
                m_orig = m_entry.get("original", "")
                m_trans = m_entry.get("translation", "")
                status_badge = (
                    f" <span class='badge'>{html.escape(m_status)}</span>" if m_status else ""
                )
                text_line = ""
                if m_orig or m_trans:
                    text_line = (
                        f"<div class='small'>{html.escape(m_orig)} -> "
                        f"<strong>{html.escape(m_trans)}</strong></div>"
                    )

                inner = [
                    f"<div><span class='badge'>{html.escape(state_name)}</span>"
                    f"<strong>{html.escape(icon_id)}.png</strong>"
                    + status_badge
                    + (" <span class='badge patched'>patched</span>" if is_patched else "")
                    + "</div>",
                    text_line,
                    f"<div class='small'>anchor: {info['anchor']['x']} / {info['anchor']['y']}</div>",
                    _render_sprite_thumb(
                        orig_rel,
                        info["width"],
                        info["height"],
                        info["originX"],
                        info["originY"],
                        "orig",
                    ),
                ]

                if is_patched:
                    p_dims = get_png_dimensions(patch_file)
                    if p_dims:
                        pw, ph = p_dims
                        pox = _compute_updated_origin(
                            info["originX"], info["width"], pw, anchor=info["anchor"]["x"]
                        )
                        poy = _compute_updated_origin(
                            info["originY"], info["height"], ph, anchor=info["anchor"]["y"]
                        )
                        patch_rel = os.path.relpath(patch_file, psb_out_dir).replace(os.sep, "/")
                        inner.append(_render_sprite_thumb(patch_rel, pw, ph, pox, poy, f"patch ({lang})"))

                cls = "sprite-box is-patched" if is_patched else "sprite-box"
                boxes.append(f"<div class='{cls}'>{''.join(inner)}</div>")

        if boxes:
            cards_html.append(
                f"<div class='card'>"
                f"<div class='card-title'>{html.escape(obj_name)} / <span class='small'>{html.escape(layer_name)}</span></div>"
                f"<div class='state-row'>{''.join(boxes)}</div>"
                f"</div>"
            )

    doc = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{html.escape(psb_name)} - Motion Preview</title>"
        f"<style>{_BASE_CSS}</style></head><body>"
        f"<p><a href='../../index.html'>Back to Motion Index</a></p>"
        f"<h1>{html.escape(psb_name)} <span class='badge {meta['priority']}'>{meta['priority']}</span></h1>"
        f"<div class='meta'>{html.escape(meta['description'])} | texture: {html.escape(tex_name)} ({html.escape(src_key)}) | "
        f"{len(manifest)} sprites | {len(state_groups)} object/layer groups | "
        f"{len(patched_ids)} patched ({html.escape(lang)})</div>"
        f"<div class='group-grid'>{''.join(cards_html)}</div>"
        "</body></html>"
    )
    with open(os.path.join(psb_out_dir, "preview.html"), "w", encoding="utf-8") as f:
        f.write(doc)

    return len(patched_ids)


def generate_root_index(out_dir: str, entries: List[Dict[str, Any]], lang: str = "en") -> None:
    """Write workspace/motion_templates/index.html linking all PSB contact sheets."""
    rows: List[str] = []
    for item in entries:
        rows.append(
            "<tr>"
            f"<td><span class='badge {item['priority']}'>{item['priority']}</span></td>"
            f"<td><a href='{html.escape(quote(item['rel_preview'], safe='/'))}'>{html.escape(item['psb_name'])}</a></td>"
            f"<td>{html.escape(item['src_key'])}</td>"
            f"<td>{item['sprite_count']}</td>"
            f"<td>{item['group_count']}</td>"
            f"<td>{item['patched_count']}</td>"
            f"<td class='small'>{html.escape(item['description'])}</td>"
            "</tr>"
        )

    doc = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Wonderful Party - Motion UI Templates</title>"
        f"<style>{_BASE_CSS}</style></head><body>"
        "<h1>Motion UI Texture Templates</h1>"
        f"<div class='meta'>Preview language overlay: <strong>{html.escape(lang)}</strong> | "
        f"Atlases: {len(entries)}</div>"
        "<table><thead><tr>"
        "<th>Priority</th><th>PSB</th><th>Source</th><th>Sprites</th><th>Groups</th>"
        f"<th>Patched ({html.escape(lang)})</th><th>Description</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
        "</body></html>"
    )
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
