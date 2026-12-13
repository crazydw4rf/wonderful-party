import json
import os
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from .constants import MOTION_EXTRACTED_DIR, MOTION_TEMPLATES_DIR
from .motion import (
    MOTION_STATUS_UNTRANSLATED,
    TRANSLATABLE_MOTION_TEXTURES,
    find_source_key_for_texture,
    get_motion_manifest_path,
    load_motion_manifest,
    sync_motion_manifest,
)

_PRIMARY_DET_PARAMS = {
    "Global.log_level": "error",
    "Det.box_thresh": 0.45,
    "Det.thresh": 0.25,
    "Det.unclip_ratio": 1.25,
}
_FALLBACK_DET_PARAMS = {
    "Global.log_level": "error",
    "Det.box_thresh": 0.30,
    "Det.thresh": 0.20,
    "Det.unclip_ratio": 1.35,
}


def _import_ocr_deps():
    try:
        import numpy as np
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
    except ImportError as exc:
        raise RuntimeError(
            "RapidOCR dependencies are not installed. "
            "Run with: uv run --extra ocr python cli.py motion-ocr ..."
        ) from exc
    return np, RapidOCR, LangRec, ModelType, OCRVersion


def _is_uniform_image(im_rgba: Image.Image, np: Any) -> bool:
    arr = np.array(im_rgba)
    vis = arr[arr[:, :, 3] > 16][:, :3]
    if vis.size == 0:
        return True
    return float(np.std(vis)) < 3.0


def _overlap_metrics(a: List[int], b: List[int]) -> Tuple[float, float]:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix1 - ix0) * max(0, iy1 - iy0)
    if inter == 0:
        return 0.0, 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    union = area_a + area_b - inter
    return (inter / union if union > 0 else 0.0), (inter / min(area_a, area_b))


def _dedupe_detections(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ordered = sorted(
        items,
        key=lambda r: (len(r["text"]), r["confidence"]),
        reverse=True,
    )
    kept: List[Dict[str, Any]] = []
    for cand in ordered:
        duplicate = False
        for prev in kept:
            iou, contain = _overlap_metrics(cand["bbox"], prev["bbox"])
            if iou > 0.35 or contain > 0.70:
                duplicate = True
                break
        if not duplicate:
            kept.append(cand)
    kept.sort(key=lambda r: (r["bbox"][0], r["bbox"][1]))
    return kept


class MotionOCR:
    def __init__(self) -> None:
        np, RapidOCR, LangRec, ModelType, OCRVersion = _import_ocr_deps()
        self._np = np
        rec_params = {
            "Rec.ocr_version": OCRVersion.PPOCRV4,
            "Rec.lang_type": LangRec.JAPAN,
            "Rec.model_type": ModelType.MOBILE,
        }
        self._primary = RapidOCR(params={**_PRIMARY_DET_PARAMS, **rec_params})
        self._fallback: Optional[Any] = None
        self._fallback_params = {**_FALLBACK_DET_PARAMS, **rec_params}
        self._rapidocr_cls = RapidOCR

    def _get_fallback(self) -> Any:
        if self._fallback is None:
            self._fallback = self._rapidocr_cls(params=self._fallback_params)
        return self._fallback

    def _run_crop(
        self,
        engine: Any,
        im_rgba: Image.Image,
        scale: float = 1.5,
        pad: int = 20,
        bg: Tuple[int, int, int] = (200, 200, 200),
    ) -> List[Dict[str, Any]]:
        w, h = im_rgba.size
        canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), bg + (255,))
        canvas.paste(im_rgba, (pad, pad), im_rgba)
        if scale != 1.0:
            canvas = canvas.resize(
                (max(1, int(canvas.width * scale)), max(1, int(canvas.height * scale))),
                Image.Resampling.BICUBIC,
            )
        res = engine(self._np.array(canvas.convert("RGB")))
        out: List[Dict[str, Any]] = []
        if not res or res.boxes is None:
            return out
        for box, txt, score in zip(res.boxes, res.txts, res.scores):
            xs = [max(0, min(w, (pt[0] / scale) - pad)) for pt in box]
            ys = [max(0, min(h, (pt[1] / scale) - pad)) for pt in box]
            x0, y0, x1, y1 = round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))
            out.append(
                {
                    "text": str(txt),
                    "confidence": round(float(score), 3),
                    "bbox": [x0, y0, x1, y1],
                    "center": [round((x0 + x1) / 2.0), round((y0 + y1) / 2.0)],
                    "size": [x1 - x0, y1 - y0],
                }
            )
        return out

    def _detect_tiled(self, engine: Any, im: Image.Image, scale: float = 1.5) -> List[Dict[str, Any]]:
        w, h = im.size
        win, step = 420, 320
        raw: List[Dict[str, Any]] = []
        x = 0
        while x < w:
            x1 = min(w, x + win)
            crop = im.crop((x, 0, x1, h))
            for item in self._run_crop(engine, crop, scale=scale, pad=20):
                bx = item["bbox"]
                shifted = [bx[0] + x, bx[1], bx[2] + x, bx[3]]
                raw.append(
                    {
                        "text": item["text"],
                        "confidence": item["confidence"],
                        "bbox": shifted,
                        "center": [round((shifted[0] + shifted[2]) / 2.0), round((shifted[1] + shifted[3]) / 2.0)],
                        "size": [shifted[2] - shifted[0], shifted[3] - shifted[1]],
                    }
                )
            if x1 == w:
                break
            x += step
        return _dedupe_detections(raw)

    def detect_image(self, path: str) -> Dict[str, Any]:
        with Image.open(path) as raw_im:
            im = raw_im.convert("RGBA")
        w, h = im.size
        if _is_uniform_image(im, self._np):
            return {"path": path, "width": w, "height": h, "detections": []}

        is_wide_bar = w > 600 and (w / max(1, h)) >= 6.0
        if is_wide_bar:
            detections = self._detect_tiled(self._primary, im, scale=1.5)
            if not detections:
                detections = self._detect_tiled(self._get_fallback(), im, scale=1.0)
        else:
            detections = self._run_crop(self._primary, im, scale=1.5, pad=20)
            detections = _dedupe_detections(detections)

        return {
            "path": path,
            "width": w,
            "height": h,
            "detections": detections,
        }


def run_motion_ocr(
    lang: Optional[str] = None,
    priority: Optional[str] = None,
    psb: Optional[str] = None,
    sprite: Optional[str] = None,
    image_path: Optional[str] = None,
    save: bool = False,
    populate_manifest: bool = False,
    as_json: bool = False,
) -> Dict[str, Any]:
    engine = MotionOCR()

    if image_path:
        result = engine.detect_image(image_path)
        if as_json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"{result['path']} ({result['width']}x{result['height']}):")
            if not result["detections"]:
                print("  (no text detected)")
            for d in result["detections"]:
                print(
                    f"  {d['text']!r} conf={d['confidence']:.2f} "
                    f"bbox={d['bbox']} center={d['center']} size={d['size']}"
                )
        return result

    if not os.path.exists(MOTION_TEMPLATES_DIR):
        raise FileNotFoundError(
            f"Motion templates directory '{MOTION_TEMPLATES_DIR}' not found. Run 'motion-export' first."
        )

    manifest = None
    manifest_path = None
    if populate_manifest:
        if not lang:
            raise ValueError("--populate-manifest requires a target language (e.g. 'en' or 'id').")
        if load_motion_manifest(lang) is None:
            sync_motion_manifest(lang)
        manifest = load_motion_manifest(lang)
        manifest_path = get_motion_manifest_path(lang)

    results: Dict[str, Any] = {}
    manifest_updates = 0

    for (psb_name, tex_name), meta in TRANSLATABLE_MOTION_TEXTURES.items():
        if psb and psb_name != psb:
            continue
        if priority and meta["priority"] != priority:
            continue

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

        sprite_dir = os.path.join(MOTION_TEMPLATES_DIR, meta["priority"], psb_name, src_key)
        if not os.path.isdir(sprite_dir):
            continue

        psb_bucket = results.setdefault(psb_name, {})
        src_bucket = psb_bucket.setdefault(src_key, {})

        png_files = sorted(f for f in os.listdir(sprite_dir) if f.endswith(".png"))
        for fname in png_files:
            icon_id = fname[:-4]
            if sprite and icon_id != sprite:
                continue
            full_path = os.path.join(sprite_dir, fname)
            det = engine.detect_image(full_path)
            src_bucket[icon_id] = {
                "width": det["width"],
                "height": det["height"],
                "detections": det["detections"],
            }

            if manifest is not None and det["detections"]:
                m_entry = (
                    manifest.get("psbs", {})
                    .get(psb_name, {})
                    .get("sources", {})
                    .get(src_key, {})
                    .get(icon_id)
                )
                if (
                    isinstance(m_entry, dict)
                    and m_entry.get("status") == MOTION_STATUS_UNTRANSLATED
                    and not m_entry.get("original")
                ):
                    m_entry["original"] = " / ".join(d["text"] for d in det["detections"])
                    manifest_updates += 1

        if save and src_bucket:
            with open(os.path.join(sprite_dir, "ocr.json"), "w", encoding="utf-8") as of:
                json.dump(src_bucket, of, indent=2, ensure_ascii=False)

    if manifest is not None and manifest_path and manifest_updates > 0:
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2, ensure_ascii=False)

    if as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for psb_name, sources in results.items():
            for src_key, icons in sources.items():
                print(f"=== {psb_name}/{src_key} ({len(icons)} sprite(s)) ===")
                for icon_id, info in icons.items():
                    if not info["detections"]:
                        print(f"  {icon_id}.png ({info['width']}x{info['height']}): [no text]")
                    else:
                        summary = ", ".join(
                            f"{d['text']!r}@{d['bbox']}({d['confidence']:.2f})"
                            for d in info["detections"]
                        )
                        print(f"  {icon_id}.png ({info['width']}x{info['height']}): {summary}")
        if populate_manifest:
            print(f"Updated {manifest_updates} untranslated original field(s) in '{manifest_path}'.")

    return results
