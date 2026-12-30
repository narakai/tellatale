"""One choice, looked at closely.   .venv/bin/python rpg/lab/one.py RUN suspect listen (after --exam RUN)
Run from the root of the repository."""
import sys; sys.path.insert(0,"rpg")
from learn import *; from exam import papers, Judge; import world as W
S=papers(); J=Judge(); n,part,label=sys.argv[1:4]; told=json.loads((RUNS/f"{n}.said.json").read_text()); c=collections.Counter()
for p in("every turn","whole tales"):
  for g,a in zip(S[p],told[p]):
    for m,t in zip(g,a):
      if m.part==part and m.label==label and m.turn=="well":
        k=J(m,t)-{"new","loose"}; c["knows" in m.cards,tuple(sorted(k))]+=1
        if k and c["n"]<9: c["n"]+=1; print(sorted(k),"knows" in m.cards,[x for x in m.cards if x in W.SECRETS],"|",t,"| should:",m.line)
print(c)
