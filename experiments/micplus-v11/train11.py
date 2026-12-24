import os,argparse,json,sys
from pathlib import Path
import tensorflow as tf, numpy as np
from microwakeword import mixednet,utils
from microwakeword.layers.modes import Modes
D=Path(os.environ['STORE'])
tag=os.environ.get('TAG','v11')
tf.keras.utils.set_random_seed(1843)
gpu=tf.config.list_physical_devices('GPU')[0]
tf.config.experimental.set_memory_growth(gpu,True)
print(tf.config.experimental.get_device_details(gpu))
parser=argparse.ArgumentParser()
mixednet.model_parameters(parser)
flags=parser.parse_args(['--pooled','1','--stride','3','--first_conv_filters','64','--first_conv_kernel_size','6','--pointwise_filters','64,64,80,80','--repeat_in_block','1,1,1,1','--mixconv_kernel_sizes','[5],[9],[11],[15]','--residual_connection','0,0,0,0'])
N=156
cfg={'stride':3,'spectrogram_length':N,'train_dir':str(Path('conversion11').resolve())}
Path(cfg['train_dir']).mkdir(exist_ok=True)
net=mixednet.model(flags,(N,40),None)
net.load_weights('v8.weights.h5')
def load(p):
 with np.load(p) as d:return d['X'],d['y'].astype('float32')
x,y=load('train6.npz')
u,v=load('extra7.npz')
x=np.concatenate([x,u]);y=np.r_[y,v]
base,by=map(np.concatenate,zip(*[load(D/f) for f in ('train.npz','v3/old.npz','v3/dot.npz','v3/room.npz','v4/mined.npz','v5/mix.npz')]))
dry=np.load(D/'v5/train-mined.npz')
wet=np.load('/dev/shm/colombe6/data/train-mined8.npz')
fd=np.load('field11.npz')
held=[int(s) for s in os.environ.get('HOLDOUT','').split(',') if s]
keep=~np.isin(fd['clip'],held)
FX=fd['X'][keep]
fr={k:np.concatenate([dry[k],wet[k]]) for k in ('X','s')}
hard=np.argsort(dry['s'])[-1700:]
orig=len(x)
X=np.concatenate((x,base,fr['X'],FX))
Y=np.r_[y,by,np.zeros(len(fr['s'])+len(FX),dtype='float32')]
print('source totals',len(x),len(base),len(fr['s']),'field',len(FX),'held out',held)
p=np.flatnonzero(by)+orig
n=np.flatnonzero(1-by)+orig
bg=np.arange(orig+len(base),orig+len(base)+len(fr['s']))
field=np.arange(len(X)-len(FX),len(X))
hard=hard+orig+len(base)
wetbg=bg[len(dry['s']):]
wethard=wetbg[np.argsort(wet['s'])[-2200:]]
bg=bg[:len(dry['s'])]
newpos=np.flatnonzero(y[:-len(u)]);newneg=np.flatnonzero(1-y[:-len(u)])
adpos=np.flatnonzero(v)+len(x)-len(u);adneg=np.flatnonzero(1-v)+len(x)-len(u)
vu,vy=load('val6.npz')
cu,cy=load(D/'val.npz')
nf=np.load(D/'v5/validation-mined.npz')['X']
wn=np.load('/dev/shm/colombe6/data/validation-mined8.npz')['X']
raw0=fd['variant']==0
rng=np.random.default_rng(8724)
@tf.function(input_signature=[tf.TensorSpec([None,156,40],tf.uint8)])
def infer(b):
 return net(tf.cast(b,tf.float32)*(26/256),training=False)
def calc(x):
 return np.concatenate([infer(b).numpy().reshape(-1) for b in np.array_split(x,1+len(x)//600)])
def val():
 a=np.max([calc(vu[:,i:i+156]) for i in [125,132,137,142]],0)
 b=np.max([calc(cu[:,i:i+156]) for i in range(0,55,9)],0)
 c=calc(nf)
 def metrics(a,y):
  pos=a[y>0];neg=a[y==0]
  return [round(float(v),5) for v in [(pos>.97).mean(),(neg>.97).mean(),np.log(pos+1e-5).mean(),np.log(1-neg+1e-5).mean()]]
 u,v=metrics(a,vy),metrics(b,cy)
 f=float(np.mean(np.sort(c)[-24:]))
 w=float(np.mean(np.sort(calc(wn))[-24:]))
 score=-.5*w+u[0]+.32*u[2]+1.3*u[3]+1.2*v[0]+.22*v[2]+4*v[3]-.6*f-2.0*(u[1]+v[1])
 s=calc(fd['X'][raw0]);c0=fd['clip'][raw0]
 per=np.array([s[c0==k].max() for k in np.unique(c0)])
 return dict(score=score,new=u,original=v,hard=f,wet=w,field_over97=int((per>.97).sum()),field_max=float(np.median(per)))
def export(name):
 net.load_weights(name+'.weights.h5')
 utils.convert_model_saved(net,cfg,'stream6',Modes.STREAM_INTERNAL_STATE_INFERENCE)
 class Samples:
  def get_data(self,*args,**kwargs):return X[np.random.default_rng(7).choice(len(X),240)].astype('float32')*(26/256),None,None
 utils.convert_saved_model_to_tflite(cfg,Samples(),cfg['train_dir']+'/stream6','.',name+'.tflite',True)
 print('exported',name)
# Parts du lot de 128 : nouveaux +/-, adaptation +/-, anciens +/-, parole, parole difficile, parole+eau, difficile+eau, terrain.
MIX=[int(k) for k in os.environ.get('MIX','26,16,4,6,26,20,6,5,8,5,6').split(',')];assert sum(MIX)==128
old=net.get_weights()
ref=val();print('baseline',ref,flush=True)
opt=tf.keras.optimizers.AdamW(learning_rate=6e-5,weight_decay=.004,clipnorm=3.)
net.compile(optimizer=opt,loss='binary_crossentropy',jit_compile=False)
best=-1e9;log=[];chosen=None;saved=[]
EPOCHS=int(os.environ.get('EPOCHS','4'))
for epoch in range(EPOCHS):
 opt.learning_rate.assign(8e-6+float(os.environ.get('LR','3e-5'))*(.5+.5*np.cos(np.pi*epoch/EPOCHS)))
 for b in range(120):
  ii=np.r_[tuple(rng.choice(g,k) for g,k in zip((newpos,newneg,adpos,adneg,p,n,bg,hard,wetbg,wethard,field),MIX))]
  a=X[ii].astype('float32')*(26/256)
  if rng.random()<.66:
   ix=np.arange(128)[:,None]
   a[ix,rng.integers(0,N-7,(128,1))+np.arange(6),:]=0
   a[ix,:,rng.integers(0,38,(128,1))+np.arange(2)]=0
  loss=net.train_on_batch(a,Y[ii])
 raw=net.get_weights()
 for alpha in (.5,.8,1.0):
  net.set_weights([w*(1-alpha)+a*alpha for w,a in zip(old,raw)])
  m=val();log.append(dict(epoch=epoch,alpha=alpha,**m))
  print(epoch,alpha,round(float(loss),4),m,flush=True)
  ok= m['new'][0]>=ref['new'][0]-.006 and m['original'][0]>=ref['original'][0] and m['hard']<=ref['hard']+.015 and m['wet']<=ref['wet'] and m['new'][1]<=ref['new'][1] and m['original'][1]<=ref['original'][1]
  m['ok']=bool(ok)
  if ok and m['score']>best:
   best=m['score'];chosen=log[-1];net.save_weights(tag+'-float-candidate.weights.h5')
  if alpha>=.5:
   name=f'{tag}-e{epoch}-a{int(alpha*10)}';net.save_weights(name+'.weights.h5');saved.append(name)
 net.set_weights(raw)
 Path(f'validation-{tag}.json').write_text(json.dumps(dict(selected=chosen,runs=log),indent=1))
print('selected',chosen)
for name in saved:
 if not os.environ.get('ONLY') or name.endswith(os.environ['ONLY']):export(name)
