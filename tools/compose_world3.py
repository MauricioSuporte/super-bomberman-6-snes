"""Six original World 3 scores. Run this file, then midi_song.py w33m ... w38m.
Each line pairs an eight-bar progression with eight melodic gestures in scale
degrees. The second statement answers the first, the bridge changes register
and the reprise hands the last two beats to the pickup. Times in sixteenths.
"""
from pathlib import Path
import struct
from compose_ach import DIV, OUT_DIR, track_bytes

# Tonic, scale, tempo, harmony A/B, melody A/B, accent grid, ostinato, bass, kick, backbeat.
DOR = (0,2,3,5,7,9,10)
MIN = (0,2,3,5,7,8,10)
MAJ = (0,2,4,5,7,9,11)
SCORES = {
 3: ("Glass Current", 62, DOR, 108, "14731425", "63452741",
     "3565 219 7532 35 3568 965 4234 25",
     "8653 579 9865 42 4687 532 6542 31",
     (0,3,6,10,14), (0,2,4,1,3,2), (0,7,10), (0,10), (4,12)),
 4: ("Sirocco Steps", 64, (0,1,4,5,7,8,10), 126, "12145241", "46215421",
     "123521 421 1356 543 513521 642 4654 321",
     "6845 864 6421 351 5675 453 2412 31",
     (0,2,3,6,10,12), (0,2,1,2,0,3), (0,3,8,11,14), (0,6,10), (3,8,12)),
 5: ("Lantern Snow", 60, MAJ, 116, "16453245", "63254125",
     "9535 618 6875 24 3579 862 4386 75",
     "6389 753 4686 524 6812 953 6243 25",
     (0,4,6,9,12), (4,2,1,0,1,2), (0,6,12), (0,8), (4,12)),
 6: ("Relay Rush", 60, MIN, 142, "11741625", "36374521",
     "151327 513 75732 454 135875 863 4234 52",
     "3578 365 8321 752 4564 572 2346 531",
     (0,2,5,7,10,14), (0,0,2,1,2,3), (0,3,6,8,11,14), (0,3,8,10), (4,12)),
 7: ("Pink Mischief", 65, (0,2,4,5,7,9,10), 148, "17411542", "63472541",
     "35876 535 4864 31 13587 952 6453 246",
     "68653 753 4689 875 24642 579 8654 31",
     (0,3,5,8,11,14), (1,2,3,2,4,2), (0,4,7,10,12), (0,7,8,14), (4,12)),
 8: ("Crown of Rime", 62, (0,2,3,5,7,8,11), 156, "16154625", "36451251",
     "81758 631 8135 752 46864 863 2467 575",
     "5378 968 6842 759 8315 642 7572 318",
     (0,2,6,8,12,14), (0,2,4,2,1,2), (0,2,6,8,12), (0,2,8,12), (4,10,14)),
}

def score(stage):
    title, key, scale, bpm, a, b, verse, middle, times, pattern, low, kick, rim = SCORES[stage]
    def tone(d):
        octave, i = divmod(d-1, 7)
        return key + 12*octave + scale[i]
    tracks = [[] for _ in range(5)]
    for bar in range(32):
        part, j = divmod(bar, 8)
        root = int((b if part == 2 else a)[j])
        def add(tr, t, dur, pitch, vel):
            assert 0 <= t < t+dur <= 16 and 24 <= pitch <= 95
            tracks[tr].append((16*bar+t, dur, pitch, vel))
        phrase = list(map(int, (middle if part == 2 else verse).split()[j]))
        if part == 1 and j % 2:
            phrase = phrase[:-1] + [root+2, root]
        if part == 3 and j in (2, 5):
            phrase = [d+2 for d in phrase[::-1]]
        if j == 7:
            phrase = [5, 2, 3, 2] if part == 1 else phrase
        if bar == 31:
            phrase = [5, 3, 2, 7]
        onsets = list(times[:len(phrase)])
        if len(phrase) <= 3:
            onsets = [0,6,10][:len(phrase)]
        if part == 2 and len(phrase) <= 4:
            onsets = [2,5,8,12][:len(phrase)]
        if part == 1 and j in (0,4):
            onsets[0] = 1
        for i,(t,d) in enumerate(zip(onsets,phrase)):
            end = (onsets+[14 if j%2 and onsets[-1]<12 else 16])[i+1]
            gate = .75 if stage in (4,6,7) else .25
            add(0,t,max(.75,end-t-gate),tone(d), (102,81,93,87,94,78)[i] - (7 if part==2 else 0))
        # Interlocking offbeats. The bridge thins the motor rhythm under the answer.
        arpgrid = ((0,3,6,8,11,14),(2,5,7,10,13,15),(0,2,6,8,10,14),
                   (2,4,6,10,12,14),(2,4,7,10,12,15),(0,3,6,8,11,14))[stage-3]
        chord = [tone(root+n)-12 for n in (0,2,4,7,9)]
        for i,t in enumerate(arpgrid):
            if part==2 and i%2==0 or j==7 and i>3: continue
            ix = pattern[5-i if part==1 else i]
            add(1,t,1 if t==15 else 1.5,chord[ix],(68,62,83,71,64,78)[i])
        guide = chord[1] + (12 if chord[1] < 55 else 0)
        if j%2 or part==2:
            add(2,0,7.5,guide,80)
            add(2,8,5.5,chord[2],74)
            add(2,14,1.75,chord[3],69)
        elif part or j:
            add(2,0,14,guide,76)
        bass = tone(root)-24
        if bass>45: bass-=12
        for i,t in enumerate(low):
            if part==2 and i%2: continue
            off = (0,7,12,0,7,12)[i]
            if i==len(low)-1 and j in (3,7): off=7
            add(3,t,min((low+(16,))[i+1]-t-0.25,4.5),bass+off,98 if i==0 else 84)
        for t in kick:
            if part!=2 or t in (0,8): add(4,t,1,36,98 if t==0 else 78)
        for t in rim:
            if stage!=5 or part!=0 or j%2: add(4,t,1,37,82 if t>=8 else 73)
        if j in (3,7):
            for t in ((13,15) if j==7 else (15,)):
                if t not in rim: add(4,t,1,37,62 if t==13 else 74)
    return title,bpm,tracks

def write(stage):
    title,bpm,tracks=score(stage)
    chunks=[track_bytes([(0,b'\xff\x03'+bytes([len(title)])+title.encode()),
                         (0,b'\xff\x51\x03'+round(60e6/bpm).to_bytes(3,'big')),
                         (0,b'\xff\x06\x05Start'),(128*DIV,b'\xff\x06\x03End')])]
    for notes,ch,prog in zip(tracks,(0,1,2,3,9),(73,12,89,33,0)):
        ev=[(0,bytes([192+ch,prog])),(0,bytes([176+ch,7,100]))]
        for t,d,n,v in notes:
            ev += [(int(t*24),bytes([144+ch,n,v])),(int((t+d)*24)-2,bytes([128+ch,n,0]))]
        chunks.append(track_bytes(ev))
    Path(OUT_DIR).mkdir(exist_ok=True,parents=True)
    Path(OUT_DIR,f'w3{stage}.mid').write_bytes(b'MThd'+struct.pack('>IHHH',6,1,len(chunks),DIV)+b''.join(chunks))

if __name__=='__main__':
    for stage in SCORES: write(stage)
