from noise6 import *
def mix(job):
 idx,z,split=job
 g=np.random.default_rng((135000 if split=='train' else 145000)+idx)
 v,sr=sf.read(io.BytesIO(z))
 assert sr==16000
 v=signal.fftconvolve(v,ir[idx%5])[:len(v)]
 a,b=(0,12) if split=='train' else (12,16)
 start=int(g.integers(a*16000,b*16000))
 tone=noise[int(g.random()>.15)][a*16000:b*16000]
 bg=np.resize(np.roll(tone,-start+a*16000),len(v))
 bg*=g.uniform(135,500)/bg.std()
 v*=bg.std()*10**(g.uniform(-5,12)/20)/max(v.std(),1e-8)
 return features(v+bg)
def tasks(split):
 i=0
 for b in pq.ParquetFile(W/(('full' if split=='train' else split)+'.parquet')).iter_batches(batch_size=64,columns=['audio','transcription']):
  for r in b.to_pylist():
   assert 'caca colombe' not in r['transcription'].lower()
   yield i,r['audio']['bytes'],split
   i+=1
if __name__=='__main__':
 noise=[read(next(R.glob(f'0{i}*/audio.wav'))) for i in [1,2]]
 ir=np.load('responses.npy')
 sets=[set(pq.read_table(W/(('full' if s=='train' else s)+'.parquet'),columns=['id'])['id'].to_pylist()) for s in ('train','validation','test')]
 assert all(not sets[i]&sets[j] for i,j in [(0,1),(0,2),(1,2)])
 with mp.get_context('fork').Pool(9) as pool:
  for split in ['validation','train']:
   r=list(pool.imap(mix,tasks(split),chunksize=4))
   print(split,len(r),sum(map(len,r)))
   np.savez(W/(split+'-mix8.npz'),X=np.concatenate(r),lengths=[len(x) for x in r])
