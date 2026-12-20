import os,argparse,json,sys
from pathlib import Path
import tensorflow as tf, numpy as np
from microwakeword import mixednet,utils
from microwakeword.layers.modes import Modes
D=Path(os.environ['STORE'])
tf.keras.utils.set_random_seed(147)
gpu=tf.config.list_physical_devices('GPU')[0]
tf.config.experimental.set_memory_growth(gpu,True)
print(tf.config.experimental.get_device_details(gpu))
parser=argparse.ArgumentParser()
mixednet.model_parameters(parser)
flags=parser.parse_args(['--pooled','1','--stride','3','--first_conv_filters','64','--first_conv_kernel_size','6','--pointwise_filters','64,64,80,80','--repeat_in_block','1,1,1,1','--mixconv_kernel_sizes','[5],[9],[11],[15]','--residual_connection','0,0,0,0'])
N=156
cfg={'stride':3,'spectrogram_length':N,'train_dir':'/dev/shm/colombe6'}
net=mixednet.model(flags,(N,40),None)
net.load_weights('../kw/v5/best.weights.h5')
print(net.count_params(),'parameters')
def load(p):
 with np.load(p) as d:return d['X'],d['y'].astype('float32')
x,y=load('train6.npz')
u,v=load('extra7.npz')
x=np.concatenate([x,u]);y=np.r_[y,v]
print('features',x.shape,y.sum(),x.mean(),x.max())
assert x.max()>100
base,by=map(np.concatenate,zip(*[load(D/f) for f in ('train.npz','v3/old.npz','v3/dot.npz','v3/room.npz','v4/mined.npz','v5/mix.npz')]))
dry=np.load(D/'v5/train-mined.npz')
wet=np.load('/dev/shm/colombe6/data/train-mined8.npz')
fr={k:np.concatenate([dry[k],wet[k]]) for k in ('X','s')}
hard=np.argsort(dry['s'])[-1700:]
orig=len(x)
X=np.concatenate((x,base,fr['X']))
Y=np.r_[y,by,np.zeros(len(fr['s']),dtype='float32')]
print('source totals',len(x),len(base),len(fr['s']))
p=np.flatnonzero(by)+orig
n=np.flatnonzero(1-by)+orig
bg=np.arange(orig+len(base),len(X))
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
rng=np.random.default_rng(8063)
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
 return dict(score=score,new=u,original=v,hard=f,wet=w)
def export(name):
 net.load_weights(name+'.weights.h5')
 utils.convert_model_saved(net,cfg,'stream6',Modes.STREAM_INTERNAL_STATE_INFERENCE)
 class Samples:
  def get_data(self,*args,**kwargs):return X[np.random.default_rng(7).choice(len(X),240)].astype('float32')*(26/256),None,None
 utils.convert_saved_model_to_tflite(cfg,Samples(),cfg['train_dir']+'/stream6','.',name+'.tflite',True)
 print('exported',name)
if len(sys.argv)>1:
 export(sys.argv[1]);sys.exit()
old=net.get_weights()
print('baseline',val())
opt=tf.keras.optimizers.AdamW(learning_rate=1.1e-4,weight_decay=.004,clipnorm=3.)
net.compile(optimizer=opt,loss='binary_crossentropy',jit_compile=False)
best=-1e9;log=[]
for epoch in range(8):
 net.reset_metrics()
 opt.learning_rate.assign(1.5e-5+.000115*(.5+.5*np.cos(np.pi*epoch/8)))
 for b in range(140):
  ii=np.r_[rng.choice(newpos,25),rng.choice(newneg,18),rng.choice(adpos,4),rng.choice(adneg,6),rng.choice(p,25),rng.choice(n,22),rng.choice(bg,7),rng.choice(hard,6),rng.choice(wetbg,10),rng.choice(wethard,5)]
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
  print(epoch,alpha,round(float(loss),4),m)
  if m['score']>best:
   best=m['score'];chosen=log[-1];net.save_weights('v8.weights.h5')
  if alpha==1. and epoch in (3,9):net.save_weights(f'v8epoch{epoch}.weights.h5')
 net.set_weights(raw)
 Path('validation8.json').write_text(json.dumps(dict(selected=chosen,runs=log),indent=1))
print('selected',chosen)
export('v8')
