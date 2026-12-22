"""CPU inference for the frozen ResNet18 stem and first three residual stages."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
from numpy.lib.stride_tricks import sliding_window_view

ROOT = Path(__file__).resolve().parent.parent/'视觉优化'
WEIGHTS = ROOT/'resnet18_stage3.npz'

@lru_cache(maxsize=1)
def parameters():
    with np.load(WEIGHTS,allow_pickle=False) as z:
        return dict(z)

def conv(x,name,stride=1):
    weights=parameters()
    w=weights[name]
    k=w.shape[0]
    if k==1:
        return x[::stride,::stride]@w[0,0]+weights[name+'_bias']
    pad=k//2
    padded=np.pad(x,((pad,pad),(pad,pad),(0,0)))
    patches=sliding_window_view(padded,(k,k),axis=(0,1))[::stride,::stride]
    cols=np.ascontiguousarray(patches.transpose(0,1,3,4,2)).reshape(-1,np.prod(w.shape[:3]))
    return (cols@w.reshape(-1,w.shape[-1])+weights[name+'_bias']).reshape(*patches.shape[:2],-1)

def relu(x):
    return np.maximum(x,0,out=x)

def stage(x,n):
    for j in range(2):
        key=f'layer{n}.{j}.'
        stride=2 if n>1 and not j else 1
        skip=x if stride==1 else conv(x,key+'skip',stride)
        x=relu(conv(relu(conv(x,key+'1',stride)),key+'2')+skip)
    return x

def locate_cpu(im):
    x=np.asarray(im.resize((320,320),Image.Resampling.BILINEAR),dtype=np.float32)/255
    x=(x-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    x=relu(conv(x,'stem',2))
    x=sliding_window_view(np.pad(x,((1,1),(1,1),(0,0))),(3,3),axis=(0,1))[::2,::2].max(axis=(-2,-1))
    a=stage(x,1)
    b=stage(a,2)
    c=stage(b,3)
    # Match bilinear interpolation with align_corners=False.
    q=np.clip((np.arange(40,dtype=np.float32)+.5)/2-.5,0,19)
    i=q.astype(int)
    f=(q-i).astype(np.float32)[:,None]
    j=np.minimum(19,i+1)
    c=c[:,i]*(1-f)+c[:,j]*f
    c=c[i]*(1-f[:,None])+c[j]*f[:,None]
    feat=np.concatenate([a.reshape(40,2,40,2,64).mean(axis=(1,3)),b,c],axis=2)
    with np.load(ROOT/'detector.npz',allow_pickle=False) as detector:
        heat=feat@detector['w']+detector['intercept']
    # Equivalent to a reflected separable Gaussian, sigma=1.6 and radius=6.
    kernel=np.exp(-.5*(np.arange(-6,7)/1.6)**2)
    kernel/=kernel.sum()
    for axis in (0,1):
        padding=[(0,0),(0,0)]
        padding[axis]=(6,6)
        heat=sliding_window_view(np.pad(heat,padding,mode='symmetric'),13,axis=axis)@kernel
    y,x=np.unravel_index(heat.argmax(),heat.shape)
    return (float(x)+.5)*2.5,(float(y)+.5)*2.5

