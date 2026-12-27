import json,sys,os
S=json.load(open(os.path.dirname(os.path.abspath(__file__))+"/../pacote/simbolos.json"))["simbolos"]
for l in sys.stdin: print("   "+"".join({"<sp>":" ","<bos>":"","<eos>":""}.get(S[int(i)][:-2],S[int(i)][:-2]) for i in l.split()[1:]) if l[0]=="#" else l.strip())
