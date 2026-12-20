from make6 import *
import make6 as m
def example(i):
 g=np.random.default_rng(900000+i)
 k=g.choice([7,9] if i%2==0 else [5,6,8])
 y=int(i%2==0)
 d=next(R.glob('03*'))
 s=read(d/f'stimuli/{k:02}.wav')
 x=read(d/f'mic/{k:02}.wav')
 lag=np.abs(signal.correlate(x,s,'valid')).argmax()
 ix=np.flatnonzero(abs(s)>.032*max(abs(s)))
 v=x[lag+max(0,ix[0]-450):lag+ix[-1]+920]
 speed=g.uniform(.81,1.31)
 L=min(22000,int(len(v)/speed))
 v=np.interp(np.linspace(0,len(v)-1,L),np.arange(len(v)),v)
 v=signal.sosfilt(signal.butter(2,[g.uniform(60,300),g.uniform(4500,7850)],fs=16000,btype='band',output='sos'),v)
 n=48000
 water=int(g.random()<.85)
 start=int(g.integers(0,9*16000))
 bg=m.noises[water][start:start+n].copy()
 bg*=g.uniform(125,530)/bg.std()
 end=n-int(g.integers(80,3600));lo=end-L
 snr=float(g.uniform(-6,10))
 v*=bg[lo:end].std()*10**(snr/20)/max(v.std(),1e-8)
 bg[lo:end]+=v
 x=np.clip(bg,-32768,32767).astype('<i2')
 record=dict(split='adapt',seed=900000+i,source=f'03-mic-{k:02}',target=y,noise_session=water+1,offset=start,snr=snr,speed=speed,end=end)
 return features(x)[-156:],y,record,x
if __name__=='__main__':
 setup()
 with mp.get_context('fork').Pool(10) as pool, open('adapt.jsonl','w') as f:
  a=list(pool.imap(example,range(2048),chunksize=12))
  X,y,meta,audio=zip(*a)
  for r in meta:print(json.dumps(r),file=f)
  np.savez('extra7.npz',X=X,y=y)
  print('done',len(X))
