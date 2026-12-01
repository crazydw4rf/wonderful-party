from typing import Dict, List, Optional, Tuple

from PIL import Image


def read_png_rgba(path: str) -> Tuple[int, int, bytearray]:
    """Read a PNG image into (width, height, RGBA bytearray)."""
    with Image.open(path) as img:
        rgba_img = img.convert("RGBA")
        width, height = rgba_img.size
        return width, height, bytearray(rgba_img.tobytes())


def write_png_rgba(path: str, width: int, height: int, rgba: bytes | bytearray) -> None:
    """Write an 8-bit RGBA PNG file."""
    expected = width * height * 4
    if len(rgba) != expected:
        raise ValueError(f"RGBA buffer length {len(rgba)} does not match {width}x{height} ({expected})")
    img = Image.frombytes("RGBA", (width, height), bytes(rgba))
    img.save(path, format="PNG", compress_level=6)


def crop_rgba(
    rgba: bytearray | bytes, src_w: int, left: int, top: int, width: int, height: int
) -> bytearray:
    """Crop a rectangular RGBA region."""
    out = bytearray(width * height * 4)
    src = memoryview(rgba)
    src_stride = src_w * 4
    dst_stride = width * 4
    for y in range(height):
        s_off = (top + y) * src_stride + left * 4
        d_off = y * dst_stride
        out[d_off : d_off + dst_stride] = src[s_off : s_off + dst_stride]
    return out


def paste_rgba(
    dst: bytearray,
    dst_w: int,
    src: bytearray | bytes,
    src_w: int,
    src_h: int,
    left: int,
    top: int,
) -> None:
    """Copy an RGBA sprite buffer into dst at (left, top)."""
    dst_stride = dst_w * 4
    src_stride = src_w * 4
    src_mv = memoryview(src)
    for y in range(src_h):
        d_off = (top + y) * dst_stride + left * 4
        s_off = y * src_stride
        dst[d_off : d_off + src_stride] = src_mv[s_off : s_off + src_stride]


def _pack_maxrects(
    sprites: List[Tuple[str, int, int]],
    atlas_w: int,
    atlas_h: int,
    padding: int,
    heuristic: str = "bssf",
) -> Optional[Dict[str, Tuple[int, int]]]:
    free_rects: List[Tuple[int, int, int, int]] = [
        (padding, padding, atlas_w - padding, atlas_h - padding)
    ]
    placements: Dict[str, Tuple[int, int]] = {}

    for name, sw, sh in sprites:
        rw = sw + padding
        rh = sh + padding
        best_score = None
        best_pos = None

        for fx, fy, fw, fh in free_rects:
            if rw <= fw and rh <= fh:
                if heuristic == "bl":
                    score = (fy, fx, fw - rw, fh - rh)
                elif heuristic == "blsf":
                    score = (max(fw - rw, fh - rh), min(fw - rw, fh - rh), fy, fx)
                elif heuristic == "baf":
                    score = (fw * fh - rw * rh, min(fw - rw, fh - rh), fy, fx)
                else:
                    short_side = min(fw - rw, fh - rh)
                    long_side = max(fw - rw, fh - rh)
                    score = (short_side, long_side, fy, fx)
                if best_score is None or score < best_score:
                    best_score = score
                    best_pos = (fx, fy)

        if best_pos is None:
            return None

        px, py = best_pos
        placements[name] = (px, py)
        px2, py2 = px + rw, py + rh

        next_free: List[Tuple[int, int, int, int]] = []
        for fx, fy, fw, fh in free_rects:
            fx2, fy2 = fx + fw, fy + fh
            if px >= fx2 or px2 <= fx or py >= fy2 or py2 <= fy:
                next_free.append((fx, fy, fw, fh))
                continue
            if px > fx:
                next_free.append((fx, fy, px - fx, fh))
            if px2 < fx2:
                next_free.append((px2, fy, fx2 - px2, fh))
            if py > fy:
                next_free.append((fx, fy, fw, py - fy))
            if py2 < fy2:
                next_free.append((fx, py2, fw, fy2 - py2))

        # Prune rects fully contained inside another free rect
        pruned: List[Tuple[int, int, int, int]] = []
        for i, (ax, ay, aw, ah) in enumerate(next_free):
            ax2, ay2 = ax + aw, ay + ah
            contained = False
            for j, (bx, by, bw, bh) in enumerate(next_free):
                if i != j and bx <= ax and by <= ay and ax2 <= bx + bw and ay2 <= by + bh:
                    contained = True
                    break
            if not contained:
                pruned.append((ax, ay, aw, ah))
        free_rects = pruned

    return placements


def pack_sprites_atlas(
    sprites: List[Tuple[str, int, int]],
    initial_size: Tuple[int, int],
    max_size: Tuple[int, int] = (2048, 2048),
    padding: int = 2,
) -> Tuple[int, int, Dict[str, Tuple[int, int]]]:
    """Pack named (width, height) sprites into a power-of-2 atlas using MaxRects BSSF."""
    orderings = [
        sorted(sprites, key=lambda item: (-(item[1] * item[2]), -max(item[1], item[2]), item[0])),
        sorted(sprites, key=lambda item: (-max(item[1], item[2]), -(item[1] * item[2]), item[0])),
        sorted(sprites, key=lambda item: (-item[2], -item[1], item[0])),
        sorted(sprites, key=lambda item: (-item[1], -item[2], item[0])),
    ]

    candidates: List[Tuple[int, int]] = [initial_size]
    w, h = initial_size
    while w < max_size[0] or h < max_size[1]:
        if w <= h and w < max_size[0]:
            w = min(w * 2, max_size[0])
        elif h < max_size[1]:
            h = min(h * 2, max_size[1])
        else:
            w = min(w * 2, max_size[0])
        if (w, h) not in candidates:
            candidates.append((w, h))

    paddings = [padding] if padding <= 1 else [padding, 1]
    for atlas_w, atlas_h in candidates:
        for pad in paddings:
            for heuristic in ("bssf", "blsf", "bl", "baf"):
                for ordered in orderings:
                    placements = _pack_maxrects(ordered, atlas_w, atlas_h, pad, heuristic)
                    if placements is not None:
                        return atlas_w, atlas_h, placements

    raise RuntimeError(f"Sprites exceed maximum atlas capacity {max_size[0]}x{max_size[1]}")
