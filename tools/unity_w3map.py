#!/usr/bin/env python3
"""SB6 Unity's WorldMap World 3 (Scenes/WorldMap.unity, GameplayRoot/Stage/World3) -> assets/world_map for the world map's
ZONE3 (tools/sb6/features/world_map.py build_zone3).

    python tools/unity_w3map.py [UNITY_ASSETS]

Writes zone3_stars.png (256 x 224: BackgroundWorldMap.png's part under the camera, repeated by the map's BG2 as it
scrolls), zone3_planet<n>.png (planet n's frames side by side, in the order its AnimatedSpriteRenderer plays them, cut
to whole 8 x 8 tiles), zone3_star.png (StartWorldMap.png's 4 passing stars, 8 x 8 each) and zone3_map.json (each
planet's screen centre, frame time, its WorldMapFloatingSprite cycle; the background's scroll and the passing stars').
"""
import json
import os
import re
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

W3 = "Sprites/Tiles/WorldMap/World3"
OUT = os.path.join(ROOT, "assets", "world_map")
# the camera on World 3 (its root at (39.5, -0.5)): screen centre (128, 112) = the root
CENTER = (128, 112)


def _scene(unity):
    text = open(os.path.join(unity, "Scenes", "WorldMap.unity"), encoding="utf-8").read()
    docs = re.split(r"\n--- !u!(\d+) &(-?\d+)[^\n]*\n", text)
    objs = {docs[i + 1]: (docs[i], docs[i + 2]) for i in range(1, len(docs), 3)}
    names = {k: re.search(r"m_Name: ?(.*)", b).group(1) for k, (t, b) in objs.items() if t == "1" and "m_Name" in b}
    return objs, names


def _frames(unity, png):
    """{internal id: (name index, rect x y w h)} of a sliced sprite sheet."""
    t = open(os.path.join(unity, png + ".meta"), encoding="utf-8").read()
    out = {}
    for b in t.split("\n    - serializedVersion:"):
        n = re.search(r"\n      name: (\S+)", b)
        r = re.search(r"x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)", b)
        i = re.search(r"internalID: (-?\d+)", b)
        if n and r and i:
            out[i.group(1)] = (int(n.group(1).split("_")[-1]), tuple(int(float(v)) for v in r.groups()))
    return out


def main(unity=ut.UNITY):
    objs, names = _scene(unity)
    pos, comps = {}, {}
    for k, (t, b) in objs.items():
        if t == "4" and "m_GameObject" in b and "m_LocalPosition" in b:
            go = re.search(r"m_GameObject: \{fileID: (-?\d+)", b).group(1)
            p = re.search(r"m_LocalPosition: \{x: ([^,]+), y: ([^,]+)", b)
            pos[names.get(go)] = (float(p.group(1)), float(p.group(2)))
        if t == "114" and "m_GameObject" in b:
            go = re.search(r"m_GameObject: \{fileID: (-?\d+)", b).group(1)
            comps.setdefault(names.get(go), []).append(b)
    info = {"planets": []}
    for n in range(1, 7):
        name = f"World3-{n}"
        png = f"{W3}/{name}.png"
        frames = _frames(unity, png)
        anim = next(b for b in comps[name] if "animationSprite" in b)
        flo = next(b for b in comps[name] if "verticalAmplitudePixels" in b)
        seq = re.search(r"animationSprite:\n((?:  - .*\n)*)", anim).group(1)
        order = [frames[i] for i in re.findall(r"fileID: (-?\d+)", seq)]
        sheet = Image.open(os.path.join(unity, png)).convert("RGBA")
        w, h = order[0][1][2], order[0][1][3]
        tw, th = (w + 7) // 8 * 8, (h + 7) // 8 * 8
        uniq = []
        for idx, _ in order:
            if idx not in uniq:
                uniq.append(idx)
        strip = Image.new("RGBA", (tw * len(uniq), th), (0, 0, 0, 0))
        for k, idx in enumerate(uniq):
            x, y, fw, fh = next(r for i, r in frames.values() if i == idx)
            cell = sheet.crop((x, sheet.height - y - fh, x + fw, sheet.height - y))
            strip.alpha_composite(cell, (tw * k + (tw - fw) // 2, th - fh))     # (bottom-aligned, centred)
        strip.save(os.path.join(OUT, f"zone3_planet{n}.png"))
        lx, ly = pos[name]
        g = lambda key: float(re.search(key + r": (\S+)", flo).group(1))       # noqa: E731
        info["planets"].append(dict(
            stage=n, w=tw, h=th, center=[CENTER[0] + round(16 * lx), CENTER[1] - round(16 * ly)],
            seq=[uniq.index(i) for i, _ in order], time=float(re.search(r"animationTime: (\S+)", anim).group(1)),
            amp=int(g("verticalAmplitudePixels")), cycle=g("cycleDurationSeconds"), offset=g("cycleOffset")))
    bg = next(b for b in comps["World3Background"] if "scrollSpeedUnitsPerSecond" in b)
    info["scroll"] = dict(speed=16 * float(re.search(r"scrollSpeedUnitsPerSecond: (\S+)", bg).group(1)),
                          direction=int(re.search(r"direction: (\d+)", bg).group(1)))   # 2 = LeftToRight
    ps = next(b for b in comps["PassingStars"] if "speedMultiplier" in b)
    info["stars"] = dict(mult=float(re.search(r"speedMultiplier: (\S+)", ps).group(1)),
                         every=[float(v) for v in re.search(r"spawnIntervalSeconds: \{x: (\S+), y: (\S+)\}", ps).groups()])
    # the background: its centre at (39, -1) = 8 px left of / 8 px under the root's
    sky = Image.open(os.path.join(unity, f"{W3}/BackgroundWorldMap.png")).convert("RGBA")
    sx0 = sky.width // 2 - CENTER[0] - 8
    sy0 = sky.height // 2 - CENTER[1] - 8
    sky.crop((sx0, sy0, sx0 + 256, sy0 + 224)).save(os.path.join(OUT, "zone3_stars.png"))
    st = Image.open(os.path.join(unity, f"{W3}/StartWorldMap.png")).convert("RGBA")
    out = Image.new("RGBA", (32, 8), (0, 0, 0, 0))
    for k in range(4):
        out.alpha_composite(st.crop((7 * k, 0, 7 * k + 7, 7)), (8 * k, 0))
    out.save(os.path.join(OUT, "zone3_star.png"))
    json.dump(info, open(os.path.join(OUT, "zone3_map.json"), "w"), indent=1)
    print(json.dumps(info))


if __name__ == "__main__":
    main(*sys.argv[1:])
