from pathlib import Path
import numpy as np, os, json, hashlib, multiprocessing as mp
from scipy import signal
from scipy.io import wavfile
from pymicro_features import MicroFrontend
from functools import lru_cache
D=Path(os.environ['STORE'])
R=Path('../mictrials/docs/mic-plus-essais')
W=Path('/dev/shm/colombe6/data')
V5=Path('../kw/v5')
def read(p):
 sr,x=wavfile.read(p)
 assert sr==16000 and x.ndim==1 and x.dtype==np.int16,p
 return x.astype(float)
def features(x):
 front=MicroFrontend()
 b=np.clip(x,-32768,32767).astype('<i2').tobytes()
 vals=[front.process_samples(b[i:i+320]).features for i in range(0,len(b)-319,320)]
 return np.uint8(np.clip(np.rint(np.asarray(vals[2:])*256/26),0,255))
def path(r):
 if 'path' in r and r['path'].startswith('/data/store/'):return D/r['path'][12:]
 if 'path' in r:return Path(r['path'].replace('/dev/shm/',str(W)+'/'))
 return D/'v3/dot'/r['file']
@lru_cache(maxsize=2500)
def clean(p):
 x=read(p)
 ix=np.flatnonzero(abs(x)>.035*max(abs(x)))
 return x[max(0,ix[0]-450):ix[-1]+540]
def setup():
 global pools,irs,noises
 old=json.load(open(V5/'old.json'))+json.load(open(V5/'dot.json'))
 assert all(t['split']=='train' for t in old)
 data=[json.loads(l) for l in open('../kw/used.jsonl')]+[json.loads(l) for l in open(V5/'manifest.jsonl')]
 pools={}
 for split in ('train','val','test'):
  rows=old if split=='train' else [t for t in data if t['split']==split]
  for y in (0,1):
   paths=sorted(set(path(t) for t in rows if int(t['target'])==y and path(t).exists()))
   pools[split,y]=[p for p in paths if 2650<len(clean(p))<(25200 if y else 47000)]
   print(split,y,len(pools[split,y]),flush=True)
 sets=[set(hashlib.sha256(p.read_bytes()).digest() for y in (0,1) for p in pools[s,y]) for s in ('train','val','test')]
 assert all(not sets[i]&sets[j] for i,j in [(0,1),(0,2),(1,2)])
 noises=[read(next(R.glob(f'0{i}*/audio.wav'))) for i in [1,2]]
 # Regularized deconvolution of the five non-repeated quiet probes.
 q=next(R.glob('03*'));irs=[]
 for k in range(5,10):
  x=read(q/f'stimuli/{k:02}.wav'); y=read(q/f'mic/{k:02}.wav')
  lag=np.abs(signal.correlate(y,x,'valid')).argmax()
  Y=np.fft.rfft(y[lag-48:lag+len(x)-48],32768);X=np.fft.rfft(x,32768)
  h=np.fft.irfft(Y*X.conj()/(abs(X)**2+.002*np.max(abs(X)**2)))[:2250]
  h*=np.exp(-np.arange(len(h))/1600.)
  h/=np.linalg.norm(h)
  irs.append(h)
 np.save('responses.npy',irs)
def make(job):
 split,i=job
 seed={'train':600000,'val':700000,'test':800000}[split]+i
 g=np.random.default_rng(seed)
 y=int(i%2==0)
 n=48000
 water=int(g.random()<.78)
 a,b={'train':(0,12),'val':(12,16),'test':(16,20)}[split]
 start=int(g.integers(a*16000,b*16000-n+1))
 bg=noises[water][start:start+n].copy()
 bg*=g.uniform(115,540)/bg.std()
 bg+=g.normal(0,g.uniform(0,20),n)
 name='noise';snr=None;ir=-1;speed=1.;end=0
 if y or i%16!=15:
  p=g.choice(pools[split,y]);name=p.name;v=clean(p)
  speed=g.uniform(.86,1.18)
  L=min(21000 if y else 22800,int(len(v)/speed))
  v=np.interp(np.linspace(0,len(v)-1,L),np.arange(len(v)),v)
  ir=int(g.integers(0,5))
  h=irs[ir]
  if g.random()<.78:
   hh=np.interp(np.arange(0,len(h),g.uniform(.955,1.05)),np.arange(len(h)),h)
   v=signal.fftconvolve(v,hh)[:L+1000]
  else:
   hh=np.zeros(2000);hh[0]=1;ix=g.integers(32,2000,90)
   hh[ix]=g.normal(0,.15,len(ix))*np.exp(-ix/1300)
   v=signal.fftconvolve(v,hh)[:L+1000]
   ir=-2
  v=signal.sosfilt(signal.butter(2,[g.uniform(75,310),g.uniform(4100,7850)],fs=16000,btype='band',output='sos'),v)
  end=n-int(g.integers(40,2850));lo=end-L
  snr=float(g.uniform(-5,12) if split=='train' else [-4,0,4,8][(i//2)%4])
  v*=bg[lo:end].std()*10**(snr/20)/max(v[:L].std(),1e-8)
  bg[lo:lo+len(v)]+=v[:n-lo]
 x=np.clip(bg,-32768,32767).astype('<i2')
 record=dict(split=split,seed=seed,source=name,target=y,noise_session=water+1,offset=start,snr=snr,ir=ir,speed=speed,end=end)
 if i<8:wavfile.write(f'examples/{split}_{i:02}.wav',16000,x)
 return features(x),y,record,x
if __name__=='__main__':
 Path('examples').mkdir(exist_ok=True)
 setup()
 with mp.get_context('fork').Pool(10) as pool, open('manifest.jsonl','w') as f:
  for split,N in [('val',512),('train',10240),('test',768)]:
   res=list(pool.imap(make,[(split,i) for i in range(N)],chunksize=12))
   X,y,meta,audio=zip(*res)
   for r in meta:print(json.dumps(r),file=f)
   f.flush()
   a=np.array(X)
   np.savez(split+'6.npz',X=a[:,-156:] if split=='train' else a,y=y)
   if split!='train':np.save(split+'-audio.npy',audio)
   print(split,a.shape,sum(y),flush=True)
