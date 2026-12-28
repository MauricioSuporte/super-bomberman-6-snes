#!/usr/bin/env python3
"""Render the tilemaps of an SB6 Unity scene (Assets/Scenes/<scene>.unity) as PNGs, 16 pixels a cell, and list what each
cell holds (texture, sprite name, flips), so that a stage can be redrawn for the SNES.

    python tools/unity_tilemap.py Stage_2-6 [OUT_DIR] [UNITY_ASSETS]

Writes <OUT_DIR>/<scene>_<tilemap object>.png (one per tilemap, cell (x, y) of Unity at column x - xmin, row ymax - y),
<OUT_DIR>/<scene>.png (all of them, in the scene's order) and <OUT_DIR>/<scene>.txt (cells).
Library: tilemaps(scene) -> {name: {(x, y): (png path, sprite name, hflip, vflip)}}, sprite(png, name) -> RGBA image.
"""
import functools
import os
import re
import sys

from PIL import Image

UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")


@functools.lru_cache(None)
def guid_paths(unity=UNITY):
    out = {}
    for root, _, files in os.walk(unity):
        for f in files:
            if f.endswith(".meta"):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.startswith("guid:"):
                            out[line.split()[1]] = p[:-5]
                            break
    return out


@functools.lru_cache(None)
def sprite_rects(png):
    """{internalID: (name, (x, y, w, h))}, also {name: same} for a texture's .meta (rect y from the bottom)."""
    t = open(png + ".meta", encoding="utf-8").read().replace("\r", "")
    out = {}
    for b in t.split("\n    - serializedVersion:"):
        n = re.search(r"\n\s*name: (.+)", b)
        r = re.search(r"x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)", b)
        i = re.search(r"internalID: (-?\d+)", b)
        if n and r and i:
            v = (n.group(1).strip(), tuple(int(round(float(x))) for x in r.groups()))
            out[int(i.group(1))] = v
            out[v[0]] = v
    if not out or ("spriteMode: 1" in t and 21300000 not in out):     # a single sprite texture (fileID 21300000)
        im = Image.open(png)
        nm = os.path.splitext(os.path.basename(png))[0]
        out[21300000] = (nm, (0, 0, im.width, im.height))
        out.setdefault(nm, out[21300000])
    return out


@functools.lru_cache(None)
def _texture(png):
    return Image.open(png).convert("RGBA")


def sprite(png, name):
    nm, (x, y, w, h) = sprite_rects(png)[name]
    im = _texture(png)
    return im.crop((x, im.height - y - h, x + w, im.height - y))


@functools.lru_cache(None)
def animated(guid, unity=UNITY):
    """An AnimatedTile asset's sprites [(fileID, texture guid)...] (None for another tile asset)."""
    path = guid_paths(unity).get(guid)
    if not path or not path.endswith(".asset"):
        return None
    t = open(path, encoding="utf-8").read()
    if "m_AnimatedSprites:" not in t:
        return None
    a = t.split("m_AnimatedSprites:")[1].split("m_MinSpeed")[0]
    return [(int(m.group(1)), m.group(2)) for m in re.finditer(r"fileID: (-?\d+), guid: ([0-9a-f]+)", a)] or None


def _docs(text):
    return re.split(r"\n--- !u!(\d+) &(-?\d+)[^\n]*\n", text)


ASSETS = {}            # tilemaps' side output: {tilemap name: {(x, y): its tile asset's file name}}


def tilemaps(scene, unity=UNITY, frame=0, frames=None):
    """{tilemap name: {(x, y): (png, sprite name, hflip, vflip, matrix)}}; an AnimatedTile's cells show its sprite
    `frame` (modulo its count), or frames[its asset's file name] when given."""
    text = open(os.path.join(unity, "Scenes", scene + ".unity"), encoding="utf-8").read().replace("\r", "")
    parts = _docs(text)
    docs = {parts[k + 1]: (parts[k], parts[k + 2]) for k in range(1, len(parts) - 2, 3)}
    names = {}
    for fid, (cls, body) in docs.items():
        if cls == "1":
            m = re.search(r"m_Name: (.*)", body)
            names[fid] = m.group(1).strip() if m else fid
    paths = guid_paths(unity)
    out = {}
    order = []
    for fid, (cls, body) in docs.items():
        if cls != "1839735485":                         # Tilemap
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body).group(1)
        name = names.get(go, go)
        sprites = []
        sa = body.split("m_TileSpriteArray:")[1].split("m_TileMatrixArray:")[0]
        for m in re.finditer(r"m_Data: \{fileID: (-?\d+)(?:, guid: ([0-9a-f]+))?", sa):
            sprites.append((int(m.group(1)), m.group(2)))
        mats = []
        ma = body.split("m_TileMatrixArray:")[1].split("m_TileColorArray:")[0]
        for m in re.finditer(r"e00: (\S+)\s+e01: (\S+)\s+e02: \S+\s+e03: \S+\s+e10: (\S+)\s+e11: (\S+)", ma):
            mats.append(tuple(float(v) for v in m.groups()))
        assets = []
        ta = body.split("m_TileAssetArray:")[1].split("m_TileSpriteArray:")[0]
        for m in re.finditer(r"m_Data: \{fileID: (-?\d+)(?:, guid: ([0-9a-f]+))?", ta):
            assets.append(m.group(2))
        cells, an = {}, ASSETS.setdefault(name, {})
        if "m_TileChunks:" in body:
            # New Unity scenes store row-major cells in 16x16 chunks.
            chunks = re.split(r"m_ChunkCoord: \{x: (-?\d+), y: (-?\d+), z: (-?\d+)\}", body)
            parts = []
            for k in range(1, len(chunks), 4):
                cx, cy, cz = map(int, chunks[k:k+3])
                def position(match):
                    i = int(match[1])
                    return ("first: {x: %d, y: %d, z: %d} second:" %
                            (16*cx+i%16, 16*cy+i//16, cz))
                parts.append(re.sub(r"m_LocalIndex: (\d+)\s+m_Tile:", position, chunks[k+3]))
            tl = "\n".join(parts)
        else:
            tl = body.split("m_Tiles:")[1].split("m_AnimatedTiles:")[0]
        for m in re.finditer(r"first: \{x: (-?\d+), y: (-?\d+), z: (-?\d+)\}\s+second:\s+serializedVersion: 2\s+"
                             r"m_TileIndex: (\d+)\s+m_TileSpriteIndex: (\d+)\s+m_TileMatrixIndex: (\d+)", tl):
            x, y, z, ti, si, mi = (int(v) for v in m.groups())
            if ti < len(assets) and assets[ti]:
                an[(x, y)] = os.path.basename(paths.get(assets[ti], ""))
            anim = animated(assets[ti], unity) if ti < len(assets) and assets[ti] else None
            if anim:
                fr = (frames or {}).get(os.path.basename(paths.get(assets[ti], "")), frame)
                sid, guid = anim[fr % len(anim)]            # an AnimatedTile: its sprite `frame`
            elif si >= len(sprites) or sprites[si][1] is None:
                continue
            else:
                sid, guid = sprites[si]
            png = paths.get(guid)
            if not png or not png.lower().endswith(".png"):
                continue
            rects = sprite_rects(png)
            if sid not in rects:
                continue
            e00, e01, e10, e11 = mats[mi] if mi < len(mats) else (1, 0, 0, 1)
            cells[(x, y)] = (png, rects[sid][0], e00 < 0, e11 < 0, (e00, e01, e10, e11))
        out[name] = cells
        order.append(name)
    return out


def render(cells, box=None):
    if box is None:
        xs = [x for x, _ in cells]
        ys = [y for _, y in cells]
        box = (min(xs), min(ys), max(xs), max(ys))
    x0, y0, x1, y1 = box
    img = Image.new("RGBA", (16 * (x1 - x0 + 1), 16 * (y1 - y0 + 1)), (0, 0, 0, 0))
    for (x, y), (png, nm, hf, vf, mat) in cells.items():
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        s = sprite(png, nm)
        e00, e01, e10, e11 = mat
        if abs(e01) > 0.5:                              # a quarter turn
            s = s.transpose(Image.ROTATE_90 if e10 > 0 else Image.ROTATE_270)
        else:
            if hf:
                s = s.transpose(Image.FLIP_LEFT_RIGHT)
            if vf:
                s = s.transpose(Image.FLIP_TOP_BOTTOM)
        px, py = 16 * (x - x0) + 8 - s.width // 2, 16 * (y1 - y) + 8 - s.height // 2
        img.alpha_composite(s, (px, py)) if px >= 0 and py >= 0 else img.paste(s, (px, py), s)
    return img


def main():
    scene = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "."
    unity = sys.argv[3] if len(sys.argv) > 3 else UNITY
    os.makedirs(out, exist_ok=True)
    maps = tilemaps(scene, unity)
    allc = [xy for c in maps.values() for xy in c]
    box = (min(x for x, _ in allc), min(y for _, y in allc), max(x for x, _ in allc), max(y for _, y in allc))
    whole = Image.new("RGBA", render({}, box).size if False else (16 * (box[2] - box[0] + 1), 16 * (box[3] - box[1] + 1)), (0, 0, 0, 255))
    lines = [f"box x {box[0]}..{box[2]}, y {box[1]}..{box[3]}"]
    for name, cells in maps.items():
        if not cells:
            continue
        im = render(cells, box)
        im.save(os.path.join(out, f"{scene}_{name}.png"))
        whole.alpha_composite(im)
        lines.append(f"== {name}: {len(cells)} cells")
        for (x, y), (png, nm, hf, vf, _) in sorted(cells.items(), key=lambda c: (-c[0][1], c[0][0])):
            lines.append(f"{x} {y} {os.path.basename(png)} {nm}{' h' if hf else ''}{' v' if vf else ''}")
    whole.save(os.path.join(out, f"{scene}.png"))
    open(os.path.join(out, f"{scene}.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(lines[0], *[ln for ln in lines if ln.startswith("==")], sep="\n")


if __name__ == "__main__":
    main()
