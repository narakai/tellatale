"""Robots play five games with rpg/teller.json.   python3 rpg/lab/robots.py FIRSTSEED
Run from the root of the repository."""
import sys,time,collections; sys.path.insert(0,"rpg")
from play import *; from check import Robot; from exam import Judge
J=Judge(); t=time.time(); n=bad=clean=0; first=int(sys.argv[1]); T=Teller()
for i in range(first,first+5):
    T.rng=random.Random(i); g=Told(Robot("any",i),seed=i,teller=T).play(); w=0
    for m in g.told:
        if m.turn=="pick": continue
        n+=1; k=J(m,m.line)-{"new","loose"}
        if k: w+=1; print("  ",m.part,sorted(k),m.line)
    bad+=w; clean+=not w
print(f"RESULT {n} {bad} {clean} {time.time()-t:.0f}s")
