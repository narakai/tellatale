"""What if only word pairs of the corpus were allowed?   .venv/bin/python rpg/lab/pairs.py RUN SEED
Run from the root of the repository."""
import sys; sys.path.insert(0,"rpg")
import learn; from learn import *; from exam import papers, examine as ex
import tale, people as P, world as W
from tale import *; from game import PEOPLE, everything, ways
TOK=re.compile(r"  ?[a-z](?![a-zI'])(?<=  .)|(?<![a-zI' ]) [a-z](?= |[.,?!]|$)|[a-zI']+|[.,?!]")
def toks(l):
    # tokens of a coded line: ('@w' for a name, words, marks)
    out=[]; i=0
    while i<len(l):
        if l[i]==" " and (i==0 or l[i-1]==" "): out.append("@"+l[i+1:i+2]); i+=2; continue
        if l[i]==" ": i+=1; continue
        m=re.match(r"[a-zI']+",l[i:])
        t=m[0] if m else l[i]; out.append(t); i+=len(t)
    return out
truth=[*ways(W.KNOWN),*(x for y in W.TRUTH.values() for x in ways(y))]
full=[]; starts=set()
for part,t,_,_,lines,_ in everything():
    for l in lines:
        for x in ([l.replace("{truth}",k) for k in truth] if "{truth}" in l else [l]):
            full.append(code(x))
            if t=="say": starts.add(toks(code(x))[0])
mem=[code(x) for t in [*W.MEMORIES.values(),*P.MEMORIES.values()]+[" | ".join(p.memory) for p in PEOPLE.values()] for x in ways(t)]
follow=collections.defaultdict(set)
def key(ts):  # what is remembered: the last word, with the mark after it
    return tuple(ts[-2:]) if ts and ts[-1] in ".,?!" else tuple(ts[-1:])
for l in full+mem:
    ts=toks(l)
    for i in range(len(ts)+1): follow[key(ts[:i])].add(ts[i] if i<len(ts) else "\n")
for l in mem:
    follow[key(toks(l))]|=starts; follow[key(toks(l))].discard("\n")
for l in full:
    follow[key(toks(l))].add("\n")
n=sum(map(len,follow.values())); print(len(follow),"contexts,",n,"pairs, one way only:",sum(len(v)==1 for v in follow.values()))
class Pairs(Speller):
    memo={}
    def allowed(self,text):
        if text in self.memo: return self.memo[text]
        base=super().allowed(text)
        # split into finished tokens and the open one
        m=re.search(r"[a-zI']*$",text); name=re.search(r"(^| ) .$",text)
        if name: done,open_=toks(text),""; space=False
        else: open_=m[0]; done=toks(text[:len(text)-len(open_)].rstrip(" ") if not text.endswith("  ") else text[:-2])
        ok=set()
        nxt=follow.get(key(done),set())
        if name:
            nx=follow.get(key(done),set())
            ok={x for x in nx if x in ".,?!\n"}|({" "} if any(x not in ".,?!\n" for x in nx) else set())|({"'"} if any(x[0]=="'" for x in nx) else set())
        elif text=="" :
            ok={x[0] if x[0]!="@" else " " for x in nxt}
        elif text.endswith("  ") or text==" ":
            ok={x[1] for x in nxt if x[0]=="@"}
        elif open_:
            ok={x[len(open_)] for x in nxt if x.startswith(open_) and len(x)>len(open_)}
            if open_ in nxt:
                nx=follow.get((open_,),set())
                ok|={x for x in nx if x in ".,?!\n"}|({" "} if any(x not in ".,?!\n" for x in nx) else set())
        elif text.endswith(" "):
            ok={x[0] if x[0]!="@" else " " for x in nxt if x not in ".,?!\n"}
        else: # after a mark
            ok=({"\n"} if "\n" in nxt else set())|({" "} if nxt-{"\n"} else set())|{x for x in nxt if x in ".,?!"}
        r=frozenset(ok)&base or base
        self.memo[text]=r; return r
p=Pairs()
S=papers()
bad=0
for g in S.values():
    for x in g:
        for m in x:
            if m.turn!="pick":
                t=code(m.raw)+"\n"
                for i in range(len(t)):
                    if t[i] not in p.allowed(t[:i]): bad+=1; print(repr(t[:i]),repr(t[i]),p.allowed(t[:i])) if bad<5 else None
print("right letters refused:",bad)

for how,sp in (("words",None),("pairs",p)):
    for k,v in ex(teller(sys.argv[1],int(sys.argv[2]),speller=sp),S).items():
        print(sys.argv[1],how,k,{a:f"{v.get(a,0):.1%}" for a in("right","loose","who","fact","memory","muddle","too long","new","clean tales")},v["worst"])
