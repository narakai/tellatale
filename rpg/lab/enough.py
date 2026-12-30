"""Do the cards held up decide everything he may say?   python3 rpg/lab/enough.py SEED
Run from the root of the repository."""
import sys,random,collections; sys.path.insert(0,"rpg")
from tale import *; from exam import papers
seen={}; bad=collections.Counter(); n=0; few=collections.Counter(); size=collections.Counter(); L=[0,0]
src=[m for r in [random.Random(int(sys.argv[1]))] for _ in range(4000) for m in conversation(r)]
if sys.argv[1]=="1": src+=[m for g in papers().values() for x in g for m in x]
ex={}
for m in src:
    if m.turn=="pick": continue
    n+=1; c,h,t=turn(m); size[len(c)]+=1; L[0]+=len(m.line); L[1]+=len(t)-1
    assert decode(t[:-1])==m.raw and said(m,t[:-1])==m.line and set(t)<=set(SYMBOLS),(t,m.raw)
    if len(m.lines)<2: few[m.part,m.turn,m.label]+=1
    k=(h,mind(m)); v=(frozenset(m.lines),frozenset(m.memories))
    o=seen.setdefault(k,(v,m))
    if o[0]!=v:
        bad[m.part,m.turn,m.label]+=1; ex.setdefault((m.part,m.turn),(sorted(o[1].cards^m.cards),sorted(o[0][0]^v[0])[:2],sorted(o[0][1]^v[1])[:2]))
print(n,"turns,",len(seen),"situations; not decided:",bad.most_common(6),"one line only:",few.most_common(5),"cards %.1f max %d of %d"%(sum(k*v for k,v in size.items())/n,max(size),len(CARDS)),"letters %.0f -> %.0f"%(L[0]/n,L[1]/n))
for k,v in list(ex.items())[:4]: print("  ",k,*v)
