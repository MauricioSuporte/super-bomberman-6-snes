#!/usr/bin/env python3
"""assets/stages/sb6_3-N_*.png from SB6 Unity's Stage_3-N room 3 (the Bubble Chip's room, its own PedestalSB3), for 3-3 .. 3-5
(features/sb1_stages.py "sb6_3-N", features/world3.py SPECS). As tools/unity_stage32.py, for any room 3:

    python tools/unity_room3.py [3-3 3-4 3-5]

Room: Unity cells x X0..X0+16, y -7..5 = the 17 x 13 picture; SB5 column c = picture column c + 1, row r = Unity y 5 - r.
Pictures: _field = every animation's picture 0, cores 0; a<g>_<k> = animation g's picture k (ROOMS anims: Unity AnimatedTile
assets, by file name, with the pictures kept and SB5 frames each); c1..c5 the cores' (Unity's CoreMechanisms, 6 x 0.1 s);
open = World3GateOpenedSequence done (the pedestal's middle column a ladder); nocore = the cores gone; roof / roof_open = the
Bubble Chip (BG1) with / without its bubble; soft, burn (Unity's Destructible pictures). GRID: what world3 needs (SB5 cells).
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_stage31 as u31  # noqa: E402
import unity_stage32 as u32  # noqa: E402
import unity_tilemap as ut  # noqa: E402

OUT = u31.OUT
# per stage: Unity scene, room 3's left column (X0), its cores (world cells), its chip (BubbleChip prefab), animations
# [(asset file names, Unity pictures kept, SB5 frames a picture)], the soft block's tilemap sprite and burning pictures
ROOMS = {
    "3-3": dict(scene="Stage_3-3", x0=35, cores=[(49, 1), (39, -6)], chip=(47.5, -2.1),
                anims=[(("WaterMoveHorario.asset", "WaterMoveAntiHorario.asset"), (0, 3, 6, 9, 12), 2)],
                burn=(2, 3, 4, 5, 6), props=[("Sprites/StageAssets/World 3/3-3/Gayser.png", 37, 0),
                                             ("Sprites/StageAssets/World 3/3-3/Gayser.png", 37, -3)]),
    "3-4": dict(scene="Stage_3-4", x0=51, cores=[(62, 0), (56, -2)], chip=(59.5, -0.1),
                anims=[(("QuickSandUp.asset", "QuickSandDown.asset", "QuickSandLeft.asset", "QuickSandRigth.asset"),
                        (0, 1, 2, 3, 4, 5), 6),
                       (("WaterMoveAntiHorario.asset", "AnimatedTile.asset"), (0, 2, 4, 6), 8)],
                burn=(1, 2, 3, 4, 6)),
    "3-5": dict(scene="Stage_3-5", x0=51, cores=[(63, -4), (57, -6)], chip=(54.5, 3.9), anims=[], burn=(2, 4, 5, 7, 9),
                # (its IgluRoof prefabs: on the roof, BG1, over the bombers; asm/w3gim.asm makes one jump)
                roofs=[("Sprites/StageAssets/World 3/3-5/IgluRoof.png", 55.5, -3), ("Sprites/StageAssets/World 3/3-5/IgluRoof.png", 59.5, -1)]),
    # 3-6: Unity's Stage_3-6 room 3 (its factory, SB5's ZONE 3-12's; its 3 cores: 2 kept, world3's code has 2)
    "3-6": dict(scene="Stage_3-6", x0=51, cores=[(65, -3), (57, 1)], chip=(59.5, -2.1), anims=[], burn=(1, 2, 3, 4, 5)),
}
CHIP_DY = (("Chip", -0.11), ("Bubble", 0.1))


def box(r):
    return (r["x0"], -7, r["x0"] + 16, 5)


def maps_at(r, frames=None):
    return ut.tilemaps(r["scene"], frames=frames)


def anim_frames(r, g, k):
    """{asset: Unity picture} for animation g at its picture k (the others at 0)."""
    out = {a: 0 for names, _, _ in r["anims"] for a in names}
    names, keep, _ = r["anims"][g]
    for a in names:
        out[a] = keep[k]
    return out


def field(r, frames=None, core=0, opened=False):
    """The room's Ground, Water, Indestructibles (the pedestal's middle a ladder when opened) and cores (picture `core`, None
    = gone)."""
    b = box(r)
    m = maps_at(r, frames)
    img = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    for name in ("Ground", "Water", "Indestructibles"):
        cells = dict(m.get(name, {}))
        if opened and name == "Indestructibles":
            for xy, v in cells.items():
                png, nm, hf, vf, mat = v
                if nm in u32.SWAP:
                    cells[xy] = (png, u32.SWAP[nm], hf, vf, mat)
        img.alpha_composite(ut.render(cells, b))
    for png, x, y in r.get("props", ()):      # (prefabs drawn on the floor: 3-3's geysers, 16 x 16 at their cell)
        spr = Image.open(os.path.join(ut.UNITY, png)).convert("RGBA")
        img.alpha_composite(spr, (16 * (x - b[0]), 16 * (b[3] - y)))
    if core is not None:
        sheet = Image.open(os.path.join(ut.UNITY, u31.CORE_PNG)).convert("RGBA")
        spr = sheet.crop((16 * core, 0, 16 * core + 16, 24))
        for x, y in r["cores"]:
            img.alpha_composite(spr, (16 * (x - b[0]), 16 * (b[3] - y) + 16 - 24))
    return img


def roof(r, bubble):
    b = box(r)
    img = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 0))
    for name, dy in CHIP_DY if bubble else CHIP_DY[:1]:
        spr = Image.open(os.path.join(ut.UNITY, u31.END, name + ".png")).convert("RGBA")
        cx, cy = 16 * (r["chip"][0] - b[0]), 16 * (b[3] + 1 - r["chip"][1] - dy)
        img.alpha_composite(spr, (int(round(cx - spr.width / 2)), int(round(cy - spr.height / 2))))
    for png, x, y in r.get("roofs", ()):
        spr = Image.open(os.path.join(ut.UNITY, png)).convert("RGBA")
        cx, cy = 16 * (x - b[0]), 16 * (b[3] + 1 - y)
        img.alpha_composite(spr, (int(round(cx - spr.width / 2)), int(round(cy - spr.height / 2))))
    return img


def pedestal(r):
    """SB5 cells of the pedestal (PedestalSB3 tiles), its middle cell."""
    b = box(r)
    m = maps_at(r)
    cells = sorted((x - b[0] - 1, b[3] - y) for (x, y), v in m["Indestructibles"].items()
                   if "Pedestal" in v[1] and b[0] <= x <= b[2] and b[1] <= y <= b[3])
    if len(cells) != 9:
        raise SystemExit(f"{r['scene']}: the pedestal has {len(cells)} cells")
    return cells, cells[4]


def grid(r):
    """13 rows of 16 SB5 cells: '#' wall, 'o' Unity's destructible, '.' floor (the pedestal: walls)."""
    b = box(r)
    m = maps_at(r)
    rows = []
    for rr in range(13):
        row = ""
        for c in range(16):
            xy = (c + 1 + b[0], b[3] - rr)
            ind = m["Indestructibles"].get(xy)
            if ind and "WatterCicle" in ind[1]:
                row += "#"                  # solid rotors flank the current
                continue
            row += "#" if ind or rr in (0, 12) or c in (0, 15) else "o" if xy in m["Destructibles"] else "."
        rows.append(row)
    return rows


def kind(px):
    """Where a tile starts: by hue (blue, green / yellow, the rest)."""
    import numpy as np
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    return int(np.argmax([(b > g + 16).sum(), ((g > b + 16) | (r > b + 40)).sum(), len(px) / 3]))


def soft_pics(r):
    m = maps_at(r)
    b = box(r)
    v = next(v for xy, v in sorted(m["Destructibles"].items(), key=lambda e: "Destructible" not in e[1][1])
             if b[0] <= xy[0] <= b[2] and b[1] <= xy[1] <= b[3])
    png, nm = v[0], v[1]
    # the floor under it: the Ground cell found most often in the room
    cnt = {}
    for xy, g in m["Ground"].items():
        if b[0] <= xy[0] <= b[2] and b[1] <= xy[1] <= b[3]:
            cnt[g[:2]] = cnt.get(g[:2], 0) + 1
    fpng, fnm = max(cnt, key=cnt.get)
    fl = ut.sprite(fpng, fnm)
    soft = fl.copy()
    soft.alpha_composite(ut.sprite(png, nm))
    base = nm.rsplit("_", 1)[0]
    burns = []
    for k in r["burn"]:
        bb = fl.copy()
        bb.alpha_composite(ut.sprite(png, f"{base}_{k}"))
        burns.append(bb)
    return soft, burns


def reef_tiles(pics, limit=158):
    """Share similar still reef tiles, preserving the animated cells and pedestal."""
    import numpy as np
    a = np.array([np.asarray(p.convert("RGB")) for p in pics])
    tiles = a.reshape(len(a),26,8,34,8,3).transpose(0,1,3,2,4,5)
    still = (tiles == tiles[:1]).all(axis=(0,3,4,5))
    still[16:22,22:28] = False
    u, inv, counts = np.unique(tiles[0,still].reshape(-1,192), axis=0,
                               return_inverse=True, return_counts=True)
    rgb = u.astype(np.float32)
    # Perceptual cost of replacing every occurrence of one tile.
    norm = (rgb*rgb).sum(1)
    cost = np.maximum(0, norm[:,None]+norm-2*(rgb@rgb.T))
    np.fill_diagonal(cost, np.inf)
    ids = np.arange(len(u))
    for _ in range(len(u)-limit):
        i,j = np.unravel_index(np.argmin(cost*counts[:,None]),cost.shape)
        counts[j] += counts[i]
        ids[ids == i] = j
        cost[i,:] = cost[:,i] = np.inf
    tiles[:,still] = u[ids[inv]].reshape(-1,8,8,3)
    return [Image.fromarray(pic) for pic in a]


def build(name):
    import numpy as np
    r = ROOMS[name]
    pics, names = [field(r)], ["field"]
    groups = []
    for g, (_, keep, _) in enumerate(r["anims"]):
        groups.append(list(range(len(pics), len(pics) + len(keep) - 1)))
        for k in range(1, len(keep)):
            pics.append(field(r, anim_frames(r, g, k)))
            names.append(f"a{g + 1}_{k}")
    groups.append(list(range(len(pics), len(pics) + u31.CORE_FRAMES - 1)))
    for k in range(1, u31.CORE_FRAMES):
        pics.append(field(r, core=k))
        names.append(f"c{k}")
    pics += [field(r, opened=True), field(r, core=None)]
    names += ["open", "nocore"]
    base = np.array(pics[0])
    taken = set()                       # an 8 x 8 tile is in one animation: the cores first, then the others
    for g in groups[::-1]:
        for ty in range(26):
            for tx in range(34):
                y, x = 8 * ty, 8 * tx
                if not any((np.array(pics[i].crop((x, y, x + 8, y + 8))) != base[y:y + 8, x:x + 8]).any() for i in g):
                    continue
                if (tx, ty) in taken:
                    for i in g:
                        pics[i].paste(pics[0].crop((x, y, x + 8, y + 8)), (x, y))
                taken.add((tx, ty))
    soft, burns = soft_pics(r)
    roofs = [roof(r, True), roof(r, False)]
    raw, gone = base[..., :3], np.array(pics[-1])[..., :3]
    pics, soft, roofs = u31.palettes(pics, soft, roofs, kind=kind, quant=u32.quant)
    pics = reef_tiles(pics) if name == "3-3" else u31.merge(pics, u32.MERGE)
    if name == "3-3":
        # The small, bright spray must not be merged into the common sand.
        for png, x, y in r["props"]:
            spray = Image.open(os.path.join(ut.UNITY, png)).convert("RGBA")
            for pic in pics:
                pic.paste(spray, (16*(x-r["x0"]), 16*(5-y)), spray)
    done, out = np.array(pics[0].convert("RGB")), np.array(pics[-1].convert("RGB"))
    for ty in range(26):                # the floor under a gone core: the same floor's colors elsewhere
        for tx in range(34):
            s = np.s_[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]
            if not (gone[s] != raw[s]).any():
                continue
            same = [q for q in (np.s_[8 * rr:8 * rr + 8, 8 * c:8 * c + 8] for rr in range(26) for c in range(34))
                    if (raw[q] == gone[s]).all()]
            if same:
                out[s] = done[same[len(same) // 2]]
    pics[-1] = Image.fromarray(out)
    pre = f"sb6_{name}_"
    for nm, img in zip(names, pics):
        img.convert("RGB").save(os.path.join(OUT, pre + nm + ("_field" if nm != "field" else "") + ".png"))
    soft.convert("RGB").save(os.path.join(OUT, pre + "soft.png"))
    roofs[0].save(os.path.join(OUT, pre + "roof.png"))
    roofs[1].save(os.path.join(OUT, pre + "roof_open.png"))
    burn = Image.new("RGB", (80, 16))
    for k, bb in enumerate(burns):
        burn.paste(bb.convert("RGB"), (16 * k, 0))
    burn.save(os.path.join(OUT, pre + "burn.png"))
    print(name, "pedestal", pedestal(r)[1], "cores", [(x - r["x0"] - 1, 5 - y) for x, y in r["cores"]])
    print("\n".join(grid(r)))


if __name__ == "__main__":
    for n in sys.argv[1:] or ROOMS:
        build(n)
