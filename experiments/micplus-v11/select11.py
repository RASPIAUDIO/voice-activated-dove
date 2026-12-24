from eval6 import *
def features(x):
 front=MicroFrontend()
 b=np.clip(x,-32768,32767).astype('<i2').tobytes()
 vals=[front.process_samples(b[i:i+320]).features for i in range(0,len(b)-319,320)]
 ints=np.rint(np.asarray(vals[2:])*25.6).astype(np.int32)
 return np.uint8(np.clip((ints*256+333)//666,0,255))
def wavft(r):
 x=read(r['path'])
 return [features(np.concatenate([np.resize(x[:16000],pad*160),x])) for pad in (602,603,604)]
def batchval(job):
 model,t,ids=job
 run=runner(model)
 return [round(float(run(np.pad(sets[t][0][i],((165,45),(0,0))))[55:].max()),1) for i in ids]
def peaks(job):
 model,j=job
 return [round(float(runner(model)(v)[-100:].max()),1) for v in allft[j]]
if __name__=='__main__':
 split=sys.argv[1]
 sub=[r for r in csv.DictReader(open('field-labels.csv')) if split=='all' or r['split']==split]
 allft=[wavft(r) for r in sub]
 sets={}
 if split=='val':
  for t,p in [('wet','val6.npz'),('orig',D/'val.npz')]:
   s=np.load(p);sets[t]=(s['X'],s['y'])
 results=[]
 with mp.get_context('fork').Pool(10) as pool:
  for model in sys.argv[2:]:
   vals=pool.map(peaks,[(model,j) for j in range(len(sub))])
   d=dict(name=model)
   mx=np.max(vals,axis=1)
   d.update(n252=int(sum(mx>=252)),n220=int(sum(mx>=220)),pmax=float(mx.max()),avg=round(float(mx.mean()),1))
   for t,(x,y) in sets.items():
    jobs=[(model,t,ids) for ids in np.array_split(np.arange(len(x)),20)]
    scores=np.concatenate(pool.map(batchval,jobs))
    d[t]=[int(sum((scores>=c)&(y==k))) for c,k in [(252,1),(252,0),(220,0)]]
   print(d,flush=True)
   results.append(d)
   with open(Path(model).stem+'-'+split+'-field.csv','w') as f:
    w=csv.writer(f);w.writerow(['sequence','split','kind','board_mean','phase0','phase1','phase2','maximum'])
    for r,v in zip(sub,vals):w.writerow([r['sequence'],r['split'],r['kind'],r['mean'],*v,max(v)])
   Path(split+'11.json').write_text(json.dumps(results,indent=2))
