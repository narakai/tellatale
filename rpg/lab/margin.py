"""Slips against variety for noise,margin settings.   .venv/bin/python rpg/lab/margin.py RUN 0.35,0 0.35,0.8
Run from the root of the repository."""
import sys; sys.path.insert(0,"rpg")
from learn import *; from exam import papers, Judge
S=papers(); J=Judge(); n=sys.argv[1]; memo={}
def wrong(m,t):
    k=(id(m),t)
    if k not in memo: memo[k]=bool(J(m,t)-{"new","loose"})
    return memo[k]
# variety: the same turn asked 24 times, how many of its ways does he use?
opening=[m for g in S["every turn"] for m in g if m.turn=="say" and len(m.lines)==9 and not m.memories][:60]
opening+=[m for g in S["whole tales"] for m in g if m.turn in("well","badly") and len(m.lines)==2 and "{truth}" not in m.raw][:60]
for spec in sys.argv[2:]:
    w,mg=spec.split(","); w=float(w); mg=float(mg) or None; c=[];e=[]
    for seed in (1,2):
        a=teller(n,seed,w,margin=mg)(S["whole tales"])
        bad=[[wrong(m,t) for m,t in zip(g,x) if m.turn!="pick"] for g,x in zip(S["whole tales"],a)]
        c.append(sum(not any(b) for b in bad)/len(bad)); e.append(sum(map(sum,bad))/sum(map(len,bad)))
    a=teller(n,5,w,margin=mg)([[m]*24 for m in opening]); H=[];H2=[]
    for m,t in zip(opening,a):
        k=collections.Counter(x for x in t if not wrong(m,x)); z=sum(k.values()) or 1
        eff=math.exp(-sum(v/z*math.log(v/z) for v in k.values())); (H if len(m.lines)==9 else H2).append(eff)
    print(f"{n} noise {w} margin {mg}: clean {sum(c)/2:.0%} wrong {sum(e)/2:.2%} | ways used: of 8 beginnings {sum(H)/max(1,len(H)):.1f}, of 2 outcomes {sum(H2)/max(1,len(H2)):.2f}",flush=True)
