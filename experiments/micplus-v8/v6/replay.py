from eval6 import *
def closed(job):
 name,num,phase,cutoff,adaptive=job
 model=V5/'caca_colombe_v5.tflite' if name=='v5' else Path(name+'.tflite')
 d=next(R.glob(f'{num:02}*'))
 x=read(d/'audio.wav')
 log=np.genfromtxt(d/'scores.csv',delimiter=',',names=True)
 first=int(np.flatnonzero(log['score']>=0)[0])
 pad=600+((4-first-phase)%3)
 blocks=x.reshape(-1,160)
 samples=np.concatenate((np.resize(x[:16000],pad*160),x))
 ft=features(samples)
 indices=np.arange(len(ft)//3)*3+4-pad
 levels=rms(x)
 armed=ready=0
 listen=np.ones(len(levels),bool)
 events=[]
 trials=json.load(open(d/'rejeu.json'))['trials']
 while True:
  if events:
   samples[pad*160:]=np.where(listen[:,None],blocks,0).ravel()
   ft=features(samples)
  v=runner(model)(ft)
  g=gate(levels,listen)[adaptive]
  valid=(indices>=ready)&(v>=cutoff-1e-5)&(g[indices.clip(0)]>=26)
  if not np.any(valid):break
  j=np.flatnonzero(valid)[0];t=int(indices[j])
  seq=log['sequence'][t]
  tr=next((k for k in trials if k['from_sequence']<=seq<=k['through_sequence']),None)
  events.append([tr['number'] if tr else 0,t,round(float(v[j]),1),int(g[t])])
  ready=t+800
  listen[t+1:t+160]=False
 peaks=[round(float(max(v[(log['sequence'][0]+indices>=k['from_sequence'])&(log['sequence'][0]+indices<=k['through_sequence'])])),1) for k in trials]
 return dict(model=name,session=num,phase=phase,cutoff=cutoff,adaptive=adaptive,events=events,peaks=peaks)
if __name__=='__main__':
 from itertools import product
 jobs=list(product(sys.argv[1:],[3,4],range(3),[248,252],[0,1]))
 with mp.get_context('fork').Pool(8) as pool:
  results=pool.map(closed,jobs)
 for n in sys.argv[1:]:
  Path(n+'-replay.json').write_text(json.dumps([r for r in results if r['model']==n],indent=1))
  for r in results:
   if r['model']==n and r['cutoff']==248 and r['adaptive']==1 and r['phase']==0:print(r)
