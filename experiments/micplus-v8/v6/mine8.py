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
net.load_weights('v7.weights.h5')

@tf.function(input_signature=[tf.TensorSpec([None,156,40],tf.uint8)],jit_compile=False)
def classify(x):
    return net(tf.cast(x,tf.float32)*(26/256),training=False)
for split in ['validation','train']:
    data=np.load('/dev/shm/colombe6/data/'+split+'-mix8.npz')
    clips=np.split(data['X'],np.cumsum(data['lengths'])[:-1])
    rng=np.random.default_rng(7468)
    rows=[]
    for base in range(0,len(clips),24):
        array=[]; positions=[]
        for i,x in enumerate(clips[base:base+24],base):
            # Also mine the transition between speech and quiet.
            y=np.pad(x,((0,max(0,177-len(x))),(0,0)))
            xx=np.lib.stride_tricks.sliding_window_view(y,156,axis=0)[::6].transpose(0,2,1)
            array.append(xx);positions.append(i)
        X=np.concatenate(array)
        scores=np.concatenate([classify(X[i:i+768]).numpy().ravel() for i in range(0,len(X),768)])
        idx=0
        for seq,i in zip(array,positions):
            v=scores[idx:idx+len(seq)];idx+=len(seq)
            sm=np.convolve(v,[.2,.6,.2],'same')
            for k in range(min(5,max(1,len(seq)//12))):
                j=np.argmax(sm)
                rows.append((seq[j],i,j,float(v[j])))
                sm[max(0,j-6):j+7]=-1
            if split=='train' and len(seq):
                for j in rng.choice(len(seq),size=3,replace=True):
                    rows.append((seq[j],i,j,float(v[j])))
        if base%600==0:print(split,base,len(clips))
    X,clip,step,s=map(np.array,zip(*rows))
    print(split,X.shape,'scores over .5',sum(s>.5),'over .85',sum(s>.85))
    np.savez('/dev/shm/colombe6/data/'+split+'-mined8.npz',X=X,clip=clip,step=step,s=s)
