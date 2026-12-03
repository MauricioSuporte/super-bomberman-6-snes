"""assets/world2/door24.png from SB6 Unity's Stage_2-4: the exit's 3 x 2 cells (Indestructibles (-9..-7, 18) = BigLigthRigth's
first picture, DoorDOwn's, BigLigthRigth flipped; (-9..-7, 17) = 2-4Tiles 41, Ground 42, 41 flipped) with the gate's shutter
sprite (2-4Tiles 50-53, 66-69: Gate/Open's AnimatedSpriteRenderer) over the middle bottom cell, 8 pictures of 48 x 32;
20 colors made 15 (grays a step apart, two of the four teal shades). features/world2.py _stage24 puts it in BG palette 7.
Usage: python tools/unity_gate24.py"""
import re, glob, os
from PIL import Image
import numpy as np
A = os.path.join(os.path.expanduser('~'), 'source', 'repos', 'Super-Bomberman-6-Unity', 'Assets', 'Sprites', 'Tiles', '2-4') + os.sep
def sheet(png):
    t = open(A + png + '.meta', encoding='utf-8').read()
    im = Image.open(A + png).convert('RGBA'); H = im.size[1]; out = {}
    for b in t.split('\n    - serializedVersion:'):
        n = re.search(r'name: (\S+)', b); r = re.search(r'x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)', b)
        if n and r:
            x, y, w, h = [int(float(v)) for v in r.groups()]
            out[n.group(1)] = im.crop((x, H - y - h, x + w, H - y))
    return out
T = sheet('2-4Tiles.png'); AT = sheet('2-4AnimatedTile.png')
fl = lambda im: im.transpose(Image.FLIP_LEFT_RIGHT)
pics = ['2-4Tiles_%d' % n for n in (50, 51, 52, 53, 66, 67, 68, 69)]
out = Image.new('RGBA', (48, 32 * 8))
for k, p in enumerate(pics):
    o = Image.new('RGBA', (48, 32))
    o.paste(AT['2-4AnimatedTile_3'], (0, 0)); o.paste(AT['2-4AnimatedTile_18'], (16, 0)); o.paste(fl(AT['2-4AnimatedTile_3']), (32, 0))
    o.paste(T['2-4Tiles_41'], (0, 16)); o.paste(T['2-4Tiles_42'], (16, 16)); o.paste(fl(T['2-4Tiles_41']), (32, 16))
    o.alpha_composite(T[p], (16, 16))
    out.paste(o, (0, 32 * k))
# --- quantize to 15 colors (+ none): merge the least used into the nearest, weighted
from collections import Counter
px = np.array(out)[..., :3].astype(int) >> 3
cnt = Counter(map(tuple, px.reshape(-1, 3)))
cols = dict(cnt)
mp = {c: c for c in cols}
for c, d in (((5, 5, 5), (4, 4, 4)), ((4, 6, 7), (4, 4, 4)), ((25, 30, 31), (31, 31, 31)), ((2, 6, 4), (6, 12, 10)),
             ((12, 23, 22), (8, 17, 15))):      # (grays a step apart; the teal accents keep two shades)
    cols[d] += cols.pop(c)
    for k, v in mp.items():
        if v == c: mp[k] = d
q = np.array([[mp[tuple(p)] for p in row] for row in px], np.uint8)
# the side columns closed into pillars (the owner's call: Unity's are pieces of a wall that goes on left / right): the
# bottom cell's cylinder (x 0-8) goes up through the top cell (no cut light, no vents ending at the edge), the outer
# edge outlined in black; the right column = the left one flipped
for k in range(8):
    y0 = 32 * k
    side = q[y0:y0 + 32, 0:16]
    for y in range(17):
        side[y, 0:9] = side[19 + (y + 8 - 17 % 8) % 8, 0:9]
    side[:, 0] = 0
    q[y0:y0 + 32, 32:48] = side[:, ::-1]
im = Image.fromarray((q.astype(np.uint8) << 3) | (q >> 2), 'RGB')
im.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'world2', 'door24.png'))
