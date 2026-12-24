"""Run from experiments/micplus-v11 on Linux, Python 3.12, pymicro-features 2.0.2, TF 2.19, numpy 2.0.2. Pass the repository root at 4778f6c."""
import os,sys,hashlib,csv,wave
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import numpy as np
from pymicro_features import MicroFrontend
import tensorflow as tf

def peak(buf,data):
 m=tf.lite.Interpreter(model_content=buf,num_threads=1,experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES)
 m.allocate_tensors()
 a,b=m.get_input_details()[0],m.get_output_details()[0]
 assert list(a['shape'])==[1,3,40] and a['dtype']==np.int8 and a['quantization'][1]==-128
 assert b['dtype']==np.uint8 and b['quantization']==(1/256,0)
 t=[]
 for v in data[:len(data)//3*3].reshape(-1,1,3,40):
  m.set_tensor(a['index'],v)
  m.invoke()
  t.append(int(m.get_tensor(b['index'])[0,0]))
 return np.convolve(t,np.ones(5,dtype=int),'valid')[-100:].max()/5
def front(raw):
 f=MicroFrontend()
 u=[f.process_samples(raw[i:i+320]).features for i in range(0,len(raw),320)][2:]
 ints=np.rint(np.array(u)*25.6).astype(int)
 return (np.clip((ints*256+333)//666,0,255)-128).astype('int8')
def job(r):
 file=Path(sys.argv[1])/Path(r['path']).relative_to('field')
 assert hashlib.sha256(file.read_bytes()).hexdigest()==r['sha256']
 with wave.open(str(file)) as w:pcm=w.readframes(48000)
 out=[]
 for pad in [602,302,152]:
  for ph in range(3):
   raw=(pcm[:32000]*7)[:(pad+ph)*320]+pcm
   ft=front(raw)
   out.append([r['sequence'],r['kind'],pad,ph,*[peak(m,ft) for m in models]])
 return out
if __name__=='__main__':
 import multiprocessing as mp
 models=[Path(s).read_bytes() for s in ['../micplus-v8/wake.tflite','wake.tflite']]
 subset=[r for r in csv.DictReader(open('field-labels.csv')) if r['split']=='test']
 with mp.get_context('fork').Pool(6) as pool:out=[r for block in pool.map(job,subset) for r in block]
 with open('replayed.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(['sequence','kind','warmup','offset','v8','v11']);w.writerows(out)
 for pad in [602,302,152]:
  for j,name in [(4,'v8'),(5,'v11')]:
   d=[r for r in out if r[2]==pad]
   print(pad,name,len(set(r[0] for r in d if r[j]>=252)),max(r[j] for r in d))
