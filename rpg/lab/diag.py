"""Where the mistakes are: by cards, place in the tale, part.   .venv/bin/python rpg/lab/diag.py RUN (after --exam RUN)
Run from the root of the repository."""
import sys; sys.path.insert(0,"rpg")
from learn import *
from exam import papers, Judge
name=sys.argv[1]
tell=teller(name); b=tell.batch
sheets=papers(); judge=Judge()
said=json.loads((RUNS/f"{name}.said.json").read_text())
rows=[]
for paper in ("every turn","whole tales"):
    for g,a in zip(sheets[paper],said[paper]):
        for i,(m,t) in enumerate(zip(g,a)):
            if m.turn=="pick": continue
            rows.append((paper,i,m,not (judge(m,t)-{"new","loose"})))
def by(title,key,rs=rows):
    c=collections.defaultdict(lambda:[0,0])
    for r in rs:
        k=key(r); c[k][0]+=r[3]; c[k][1]+=1
    print(title,"  ".join(f"{k}:{x/n:.0%}({n})" for k,(x,n) in sorted(c.items(),key=lambda z:str(z[0]).zfill(3)) if n>=20))
by("cards on  ",lambda r:len(mind(r[2]))//3*3)
by("place in tale",lambda r:r[1]//5*5,[r for r in rows if r[0]=="whole tales"])
by("turn      ",lambda r:r[2].turn)
by("letters   ",lambda r:len(r[2].line)//15*15)
by("part      ",lambda r:r[2].part)
by("memory    ",lambda r:any(r[2].line.startswith(r[2].fill(x)+" ") for x in r[2].memories))
K=torch.tensor([[float(c in mind(m)) for c in CARDS] for _,_,m,_ in rows])
for n,t in (("gate",b.gs),("cand",b.cs)):
    s=K@t; print(n,"sum clipped",f"{(s.abs()>127).float().mean():.1%}","typical",f"{s.abs().mean():.0f}", "entry",f"{t.abs().mean():.0f}")
    gist_in=None
clip=((K@b.gs).abs()>127).float().mean(1)+((K@b.cs).abs()>127).float().mean(1)
ok=torch.tensor([r[3] for r in rows]).float()
q=clip.argsort(); n=len(q)//4
print("right by clipping, least to most:",[f"{ok[q[i*n:(i+1)*n]].mean():.0%}" for i in range(4)])
# corpus share of each part
rng=random.Random(5); c=collections.Counter(); 
for _ in range(1500):
    for m in conversation(rng): c[m.part]+=len(m.line)
T=sum(c.values()); print("share of the letters:", ", ".join(f"{k} {v/T:.1%}" for k,v in c.most_common()))
# the smooth twin: train vs test bits
