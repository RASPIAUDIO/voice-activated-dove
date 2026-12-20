from eval6 import *
import noise6 as fr
def prepare():
 rng=np.random.default_rng(81459)
 tap=read(next(R.glob('02*/audio.wav')))[16*16000:20*16000]
 tap=tap/tap.std()*320
 ir=np.load('responses.npy')
 signals=[]
 for i,rec in enumerate(fr.rows()):
  v,hz=fr.sf.read(fr.io.BytesIO(rec)); assert hz==16000
  v=signal.fftconvolve(v,ir[i%5])[:len(v)]
  v=v*320*10**(rng.uniform(-4,12)/20)/max(v.std(),1e-8)
  signals.append(v.astype('float32'))
 full=np.concatenate(signals)
 n=len(full)//160*160
 pcm=np.clip(full[:n]+np.resize(tap,n),-32768,32767).astype('<i2')
 del full, signals
 print('seconds',n/16000,flush=True)
 a,b=gate(rms(pcm))
 front=MicroFrontend()
 def chunk(x):
  data=x.tobytes()
  vals=[front.process_samples(data[i:i+320]).features for i in range(0,len(data),320)]
  return np.uint8(np.clip(np.rint(np.asarray([q for q in vals if len(q)])*256/26),0,255))
 ft=np.concatenate([chunk(pcm[i:i+1600000]) for i in range(0,len(pcm),1600000)])
 assert len(ft)==n//160-2,(len(ft),n)
 np.savez(W/'cont.npz',f=ft,a=a,b=b)
def evaluate(name):
 data=np.load(W/'cont.npz');x,a,b=[data[k] for k in ('f','a','b')]
 model=V5/'caca_colombe_v5.tflite' if name=='v5' else Path(name+'.tflite')
 scores=runner(model)(x)
 ix=np.arange(len(scores))*3+4
 # Count crossings with an 8s refractory period. Do not mask the background after a hit.
 result={}
 for tag,gateval in [('score',np.ones(len(a))*110),('fixed',a),('adaptive',b)]:
  for cutoff in (248,252):
   events=[]
   for i in np.flatnonzero((scores>=cutoff-1e-5)&(gateval[ix]>=26)&(ix>150)):
    if not events or ix[i]>=events[-1][0]+800:
     events.append([int(ix[i]),round(float(scores[i]),1),int(gateval[ix[i]])])
   result[tag+str(cutoff)]=events
 print(name,{k:len(v) for k,v in result.items()},flush=True)
 Path(name+'-continuous.json').write_text(json.dumps(dict(seconds=len(a)/100,events=result),indent=2))
if __name__=='__main__':
 if 'prep' in sys.argv:prepare()
 with mp.get_context('fork').Pool(3) as pool:pool.map(evaluate,[s for s in sys.argv[1:] if s!='prep'])
