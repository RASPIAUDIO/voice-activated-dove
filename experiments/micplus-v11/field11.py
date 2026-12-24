from make6 import *
import csv
M=48
NOISE=[read(next(R.glob(f'0{i}*/audio.wav')))[:12*16000] for i in [1,2]]
def variants(job):
 k,p,peak=job
 x=read(p);out=[]
 for i in range(M):
  g=np.random.default_rng(960000+1000*k+i)
  v=x.copy();speed=1.0
  if i:
   speed=g.uniform(.94,1.07)
   v=np.interp(np.linspace(0,len(v)-1,int(len(v)/speed)),np.arange(len(v)),v)
   v*=10**(g.uniform(-8,6)/20)
   if g.random()<.5:
    n=NOISE[int(g.random()<.6)];s=int(g.integers(0,len(n)-len(v)))
    v+=n[s:s+len(v)]*v.std()*10**(-g.uniform(5,25)/20)/n.std()
  pad=int(g.integers(200,400)) if i else 300
  f=features(np.concatenate((np.resize(v[:16000],pad*160),v)))
  n=len(v)//160
  # Anchor each view to the end of the rolling score peak, including the previous 120 ms.
  center=min(len(f),pad+round((peak+1)*3/speed)-2)
  ends=[center,center-6,center-12] if not i else [center-int(g.integers(0,3)),center-int(g.integers(3,8)),center-int(g.integers(8,15)),min(len(f),center+int(g.integers(1,11)))]
  assert min(ends)>=156
  for e in ends:out.append((f[e-156:e],k,i))
 return out
if __name__=='__main__':
 rows=[r for r in csv.DictReader(open('field-labels.csv',encoding='utf-8')) if r['label']=='no' and r['split']=='train']
 with mp.get_context('fork').Pool(12) as pool:res=[r for part in pool.map(variants,[(int(r['sequence']),r['path'],int(r['peak'])) for r in rows],chunksize=2) for r in part]
 X,clip,var=map(np.array,zip(*res))
 np.savez('field11.npz',X=X,clip=clip,variant=var)
 print('field',X.shape,len(set(clip.tolist())),'extraits')
