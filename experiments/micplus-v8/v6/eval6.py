from make6 import *
import csv,sys
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import tensorflow as tf
def runner(model):
 m=tf.lite.Interpreter(model_path=str(model),num_threads=1,experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES)
 m.allocate_tensors()
 a,b=m.get_input_details()[0],m.get_output_details()[0]
 assert list(a['shape'])==[1,3,40] and b['quantization']==(1/256,0) and a['quantization'][1]==-128
 def run(x):
  z=(x.astype(np.int16)-128).astype('int8')
  t=[]
  for row in z[:len(z)//3*3].reshape(-1,1,3,40):
   m.set_tensor(a['index'],row);m.invoke();t.append(int(m.get_tensor(b['index'])[0,0]))
  return np.convolve(np.array(t),np.ones(int(os.getenv('DOVE_WINDOW','5')))/int(os.getenv('DOVE_WINDOW','5')),'full')[:len(t)]
 return run
def gate(level,listen=None):
 if listen is None:listen=np.ones(len(level),bool)
 # Initialize from one second of room tone to approximate an already-running board.
 noise=float(np.median(level[:100]));hi=False;A=[];B=[]
 for rms,ok in zip(level,listen):
  if ok:
   noise+=.08*(rms-noise) if rms<noise else .004*min(rms-noise,noise+1)
   hi=noise>=(9 if hi else 12)
  A.append(ok and rms>=max(12,3*noise))
  B.append(ok and rms>=max(12,(1.55 if hi else 3)*noise))
 return [np.convolve(np.array(r,int),np.ones(110,int),'full')[:len(r)] for r in (A,B)]
def rms(x):
 return np.sqrt(np.mean((x.reshape(-1,160).astype(float)/16)**2,axis=1))
def field(model,name):
 rows=[];detail=[]
 for num in range(1,5):
  d=next(R.glob(f'{num:02}*'))
  x=read(d/'audio.wav')
  log=np.genfromtxt(d/'scores.csv',delimiter=',',names=True)
  assert len(log)*160==len(x) and np.all(np.diff(log['sequence'])==1)
  listen=log['listening'].astype(bool)
  valid=np.flatnonzero(log['score']>=0)
  first=int(valid[0])
  assert np.all(np.diff(valid)==3)
  a,b=gate(rms(x),listen)
  trials=json.load(open(d/'rejeu.json'))['trials'] if num>=3 else [dict(number=0,from_sequence=log['sequence'][0],through_sequence=log['sequence'][-1],text='ambient',target=False,voice='-')]
  # Keep the actual inference phase. Reconstruct exact V5 decisions separately using board logs.
  for phase in ([-1] if name=='board' else [0,1,2]):
   if name=='board':
    indices=valid;v=log['mean_score'][indices];acts=log['active_frames']
   else:
    # Frontend produces its first frame at block 2, the first score at block 4.
    pad=600+((4-first-phase)%3)
    y=x.reshape(-1,160).copy();y[~listen]=0
    xx=np.concatenate((np.resize(x[:16000],pad*160),y.ravel()))
    pred=runner(model)(features(xx))
    ix=np.arange(len(pred))*3+4-pad
    v=pred[ix>=0];indices=ix[ix>=0];acts=a
    assert (indices[0]-first-phase)%3==0
   for trial in trials:
    sel=(log['sequence'][indices]>=trial['from_sequence'])&(log['sequence'][indices]<=trial['through_sequence'])
    at=indices[sel];z=v[sel];j=np.argmax(z)
    row=dict(model=name,session=num,phase=phase,trial=trial['number'],speaker=trial['voice'],text=trial['text'],target=int(trial['target']),peak=round(float(z[j]),1),act=int(acts[at[j]]),adapt=int(b[at[j]]))
    for cutoff in [248,252]:
     for k,h in [('fixed',acts),('adaptive',b)]:
      ok=(z>=cutoff-1e-5)&(h[at]>=26)&listen[at]
      row[f'{k}{cutoff}']=int(np.any(ok))
    rows.append(row)
   if phase in (0,-1):
    for i,sc in zip(indices,v):
     detail.append([name,num,int(i),round(float(sc),1),int(acts[i]),int(b[i]),int(listen[i])])
  if num>=3:print(name,num,[(r['trial'],r['peak'],r['act'],r['adapt'],r['adaptive248']) for r in rows if r['session']==num and r['phase']<=0])
 with open(name+'-trials.csv','w',newline='') as h:
  w=csv.DictWriter(h,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 with open(name+'-stream.csv','w',newline='') as h:
  w=csv.writer(h);w.writerow(['model','session','block','mean','active','adaptive','listening']);w.writerows(detail)
def batch(job):
 tag,order,ids=job
 run=runner(model)
 result=[]
 for i in ids:
  raw=sets[tag][0][i]
  # Silent lead-in to isolate clips. 450 ms tail to capture the end of the phrase.
  x=np.pad(raw,((165,45),(0,0)))
  z=run(x)
  v=z[55:]
  row=[int(i),int(sets[tag][1][i]),round(float(v.max()),1)]
  if tag=='water':
   a,b=gate(np.pad(rms(audio[i]),(0,53)))
   for g in [a,b]:

    row.append(round(float(np.max(v[g[4+np.arange(len(v))*3]>=26],initial=0)),1))
  result.append(row)
 return tag,order,result
if __name__=='__main__':
 name=sys.argv[1]
 model=V5/'caca_colombe_v5.tflite' if name=='v5' else Path(name+'.tflite')
 if name=='v5' and os.getenv('DOVE_WINDOW','5')=='5':field(None,'board')
 field(model,name)
 if 'short' in sys.argv:sys.exit()
 f=np.load(W/'fr6.npz')
 sets={'fr':(np.split(f['X'],np.cumsum(f['lengths'])[:-1]),np.zeros(len(f['lengths'])))}
 for tag,p in [('original',D/'test.npz'),('water','test6.npz')]:
  s=np.load(p);sets[tag]=(s['X'],s['y'])
 audio=np.load('test-audio.npy')
 jobs=[(tag,j,ids) for tag,(x,_) in sets.items() for j,ids in enumerate(np.array_split(np.arange(len(x)),32))]
 with mp.get_context('fork').Pool(8) as pool:
  records=list(pool.imap(batch,jobs))
 for tag in sets:
  r=np.array([row for a,_,rr in records if tag==a for row in rr])
  np.savetxt(name+'-'+tag+'.csv',r,fmt='%.1f',delimiter=',',header='id,target,score'+(',fixed,adaptive' if tag=='water' else ''),comments='')
  print(tag,len(r),int(sum(r[:,1])),[(c,[(int(sum((r[:,k]>=c)&(r[:,1]>0))),int(sum((r[:,k]>=c)&(r[:,1]==0)))) for k in range(2,r.shape[1])]) for c in [248,252]])
