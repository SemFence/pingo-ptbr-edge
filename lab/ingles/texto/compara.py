"""C text front end x tiny-voca annotations, on the test split (F2)."""
import json,subprocess,collections,sys,os
H=os.path.dirname(os.path.abspath(__file__)); S=json.load(open(H+"/../pacote/simbolos.json"))["simbolos"]; b=[x.split("|")[0] for x in S]
R=[json.loads(l) for l in open(H+"/../dados/annotations/v4/test.jsonl")]; R=[r for r in R if r["id"].endswith("F2")]
o=subprocess.run([sys.argv[1]],input="\n".join(r["text"].replace("\n"," ") for r in R),capture_output=True,text=True).stdout.split("\n"); G=[];
for l in o:
    if l[:1]=="#": G[-1]+=[b[int(i)] for i in l.split()[1:]]
    elif l: G.append([])
assert len(G)==len(R),(len(G),len(R)); skip={"<bos>","<eos>","<sp>"}; e=n=ex=0; C=collections.Counter()
def al(a,c):
    D=[[0]*(len(c)+1) for _ in range(len(a)+1)]
    for i in range(len(a)+1):
        for j in range(len(c)+1): D[i][j]=i+j if not i or not j else min(D[i-1][j-1]+(a[i-1]!=c[j-1]),D[i-1][j]+1,D[i][j-1]+1)
    i,j=len(a),len(c)
    while i or j:
        if i and j and D[i][j]==D[i-1][j-1]+(a[i-1]!=c[j-1]):
            if a[i-1]!=c[j-1]: C[(a[i-1],c[j-1])]+=1
            i-=1;j-=1
        elif i and D[i][j]==D[i-1][j]+1: C[(a[i-1],"-")]+=1;i-=1
        else: C[("-",c[j-1])]+=1;j-=1
    return D[-1][-1]
for r,g in zip(R,G):
    a=[x for x in r["symbols"].split(" ") if x not in skip and x[0].isalpha()]; c=[x for x in g if x not in skip and x[0].isalpha()]; d=al(a,c); e+=d;n+=len(a);ex+=d==0
print(f"{len(R)} frases | sons diferentes {100*e/n:.2f}% | frases identicas {100*ex/len(R):.0f}% | (anotado, nosso):",C.most_common(14))
