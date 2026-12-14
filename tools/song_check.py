#!/usr/bin/env python3
"""A song taken from SB1 / SB2 / SB3 against the original: the notes and their bends (vibratos, slides).

    python tools/song_check.py ORIG.txt REC.wav.log [REC_dsp.bin]

ORIG.txt = S-DSP log of the original driver (tools/sb2_song.py, tools/sb3_song.py: build/sb2|sb3/NAME.txt), REC.wav.log = tools/music_fit.py
rec's log of the game (its first registers: build/qa/musicfit.log_rec_dsp.bin). Per voice of the game: the original's voice it plays, notes
matched (the rest: SFX and jingles, or a wrong note), and for the notes that bend, the range (cents) and the pitch changes a second in
both: they must agree (on 2026-12-13 this found SB5 reading the vibrato's speed backwards: sb1_music.old_rate).
"""
import sys,collections,difflib,statistics as st,math
HZ=2048000
def notes(f,d=None):
    reg={i:d[i] if d else 0 for i in range(128)}; N=collections.defaultdict(list)
    for l in open(f):
        x=l.split()
        if x[0]!='W': continue
        c,r,v=int(x[1]),int(x[2],16),int(x[3],16)
        ch=reg[r]!=v; reg[r]=v
        if r==0x4C:
            for i in range(8):
                if v>>i&1: g=lambda o:reg[16*i+o]; N[i].append([c/HZ,g(4),g(2)|g(3)<<8,[],None,None])
        elif r<0x80 and r&15 in(2,3) and ch and N[r>>4]: N[r>>4][-1][3].append((c/HZ-N[r>>4][-1][0],reg[r&0xF0|2]|reg[r&0xF0|3]<<8))
        n=N[r>>4][-1] if r<0x80 and N[r>>4] else None      # let go: ADSR off (GAIN), or KOF
        if n and r&15==5 and not v&0x80 and n[5] is None: n[5]=c/HZ-n[0]
        if r==0x5C:
            for i in range(8):
                if v>>i&1 and N[i] and N[i][-1][5] is None: N[i][-1][5]=c/HZ-N[i][-1][0]
    for q in N.values():
        for a,b in zip(q,q[1:]): a[4]=b[0]-a[0]
    return N
def rng(n):
    L=min(n[4] or 9,n[5] or 9); v=[p for t,p in n[3] if .02<t<L-.01 and p>64]
    if not v or not n[2]: return 0,0
    c=[1200*math.log2(p/n[2]) for p in v]; c=[x for x in c if abs(x)<90]
    return (max(c)-min(c) if c else 0),len(c)/L
if len(sys.argv) < 3:
    sys.exit(__doc__)
A = notes(sys.argv[1])
B = notes(sys.argv[2], open(sys.argv[3], "rb").read() if len(sys.argv) > 3 else None)
k=lambda n: round(24*math.log2(max(n[2],1)/4096))
for vb in range(8):
    b=B[vb]
    if len(b)<3: continue
    best=None
    for va in range(8):
        a=A[va]
        if len(a)<3: continue
        sm=difflib.SequenceMatcher(None,[k(n) for n in a],[k(n) for n in b],autojunk=False); m=[(a[i+j],b[o+j]) for i,o,n in sm.get_matching_blocks() if n>2 or n>=len(b) for j in range(n)]
        if m and (best is None or len(m)>len(best[1])): best=(va,m)
    if not best: print(vb,'no match',len(b)); continue
    va,m=best; w=[(rng(p),rng(q),p,q) for p,q in m]; w=[x for x in w if x[0][0]>8 or x[1][0]>8]
    if w: print(f'game v{vb} = orig v{va}, {len(m)}/{len(b)} matched, {len(w)} bend: range orig {st.median(x[0][0] for x in w):.0f} game {st.median(x[1][0] for x in w):.0f} cents; changes/s {st.median(x[0][1] for x in w):.0f} vs {st.median(x[1][1] for x in w):.0f}')
    else: print(f'game v{vb} = orig v{va}, {len(m)}/{len(b)} matched, none bends')
