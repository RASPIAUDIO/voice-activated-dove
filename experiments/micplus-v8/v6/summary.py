from pathlib import Path
import json,csv,hashlib
import numpy as np
models=['v5','v6','v6s','v7','v8']
def get(n,k):return json.loads(Path(n+'-'+k+'.json').read_text())
def data(n,k):return np.genfromtxt(n+'-'+k+'.csv',names=True,delimiter=',')
def scan(n,k,c,g='score'):
 d=data(n,k)
 t=d['target'].astype(bool);j=d[g]>=c
 return int((j&t).sum()),int((j&~t).sum())
def replay(n,c,s,p=0,a=1):
 return next(r for r in get(n,'replay') if (r['cutoff'],r['session'],r['phase'],r['adaptive'])==(c,s,p,a))
def table():
 m=[json.loads(line) for line in open('manifest.jsonl') if '"test"' in line]
 assert len(m)==768
 snr=np.array([r['snr'] or 0 for r in m])
 results=[]
 for n in models:
  if not Path(n+'-continuous.json').exists():continue
  for c in [248,252]:
   for a,g in enumerate(['fixed','adaptive']):
    raw,_=scan(n,'water',c);tp,fp=scan(n,'water',c,g)
    orig,ofp=scan(n,'original',c)
    _,fr=scan(n,'fr',c)
    events=get(n,'continuous')['events'][g+str(c)]
    h=replay(n,c,4,0,a)
    def hits(s,ids):
     obs=[i[0] for i in replay(n,c,s,0,a)['events']]
     return len(set(obs)&set(ids)),len(set(obs)-set(ids))
    q,qf=hits(3,[1,4,7,9]);t,tf=hits(4,[2,4])
    d=data(n,'water')
    row=dict(model=n,window=7 if n=='v6s' else 5,cutoff=c,gate=g,rawTP=raw,TP=tp,FP=fp,originalTP=orig,originalFP=ofp,dryFR=fr,continuousFP=len(events),quiet=q,quietFP=qf,tap=t,tapFP=tf,Henri=h['peaks'][3])
    for s in (-4,0,4,8):
     j=(snr==s)&(d['target']==1)
     assert j.sum()==96
     row['snr'+str(s)]=int(sum(j&(d[g]>=c)))
    results.append(row)
 return results
if __name__=='__main__':
 results=table()
 with open('summary.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=results[0])
  w.writeheader();w.writerows(results)
 for r in results:
  if r['gate']=='adaptive':print(*r.values())
 for p in Path('.').glob('dry-*/wake.tflite'):
  assert p.read_bytes() in (p.parent/'dove.bin').read_bytes()
  print(p,hashlib.sha256(p.read_bytes()).hexdigest())
