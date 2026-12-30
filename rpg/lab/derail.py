"""Which places go wrong most, and the letter where a sentence leaves the track.   .venv/bin/python rpg/lab/derail.py RUN (after --exam RUN)
Run from the root of the repository."""
import sys; sys.path.insert(0,"rpg")
from learn import *; from exam import papers, Judge
from difflib import SequenceMatcher
n=sys.argv[1]; S=papers(); J=Judge(); told=json.loads((RUNS/f"{n}.said.json").read_text())
c=collections.Counter(); tot=collections.Counter(); ex=[]
for p in("every turn","whole tales"):
  for g,a in zip(S[p],told[p]):
    for m,t in zip(g,a):
      if m.turn=="pick": continue
      b=(m.part,m.turn,m.label); tot[b]+=1
      if J(m,t)-{"new","loose"}:
        c[b]+=1
        # how long does it follow a right line?
        full=[m.fill(l) for l in m.lines]+[m.fill(x+" "+l) for x in m.memories for l in m.lines]
        k=max(len(os.path.commonprefix([t,f])) for f in full); ex.append((k,t))
print("most lost:",[(b,f"{c[b]}/{tot[b]}") for b,_ in c.most_common(14)])
for k,t in random.Random(4).sample(ex,16): print("  ",t[:k]+"[]"+t[k:])
