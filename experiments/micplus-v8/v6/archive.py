from extra7 import *
import zipfile,io,soundfile as sf
def encode(job):
 tag,i=job
 f,y,metadata,audio=example(i) if tag=='adapt' else make(job)
 if tag=='train': f=f[-156:]
 assert np.array_equal(f,ref[tag][0][i]) and y==ref[tag][1][i]
 b=io.BytesIO()
 sf.write(b,audio,16000,format='FLAC',subtype='PCM_16')
 assert np.array_equal(sf.read(io.BytesIO(b.getvalue()),dtype='int16')[0],audio)
 return f"{tag}/{metadata['seed']}_{y}.flac",b.getvalue(),metadata
if __name__=='__main__':
 setup()
 ref={}
 for tag in ['train','adapt','val','test']:
  npz=np.load('extra7.npz' if tag=='adapt' else tag+'6.npz')
  ref[tag]=npz['X'],npz['y']
 with mp.get_context('fork').Pool(10) as pool, zipfile.ZipFile('../../outputs/Colombe-MICplus-FLAC.zip','w') as archive:
  with open('index.jsonl','w') as f:
   for tag,(x,y) in ref.items():
    for path,b,meta in pool.imap(encode,[(tag,i) for i in range(len(x))],chunksize=12):
     archive.writestr(path,b)
     print(json.dumps(dict(path=path,**meta)),file=f)
    print(tag,len(x),'verified')
  archive.write('index.jsonl',compress_type=8)
  archive.write('../NOTICE.md','NOTICE.md')
  archive.writestr('README.txt','Non-commercial research. See NOTICE.md. 16 kHz mono FLAC. Suffix 1 = Caca Colombe, 0 = negative. train + adapt for fitting, val for selection, test for evaluation. Same room and source pool across multiple variants. See companion report for attribution and limits. See NOTICE.md for source terms.')
