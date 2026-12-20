from make6 import *
import io, soundfile as sf, pyarrow.parquet as pq
def process(z):
 x,sr=sf.read(io.BytesIO(z))
 assert sr==16000 and x.ndim==1
 x*=9500/max(np.max(abs(x)),1e-6)
 x=signal.lfilter([.982,-.982],[1,-.982],x)
 x=np.trunc(x/16)*16
 return features(x),len(x),np.sqrt(np.mean((x[:len(x)//160*160].reshape(-1,160)/16)**2,axis=1))
def rows():
 for b in pq.ParquetFile(W/'test.parquet').iter_batches(batch_size=32,columns=['audio','transcription']):
  for r in b.to_pylist():
   assert 'caca colombe' not in r['transcription'].lower()
   yield r['audio']['bytes']
if __name__=='__main__':
 with mp.get_context('fork').Pool(8) as pool:
  r=list(pool.imap(process,rows(),chunksize=2))
 x,l,rms=zip(*r)
 print('FLEURS test',len(l),sum(l)/16000)
 np.savez(W/'fr6.npz',X=np.concatenate(x),lengths=[len(a) for a in x],rms=np.concatenate(rms),seconds=sum(l)/16000)
