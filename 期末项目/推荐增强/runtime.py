"""Portable inference for the two frozen regression heads. No training code required."""
import sys,os,threading
from pathlib import Path
import numpy as np
from PIL import Image
from functools import lru_cache
from engine import VIS
from colour import describe
sys.path.insert(0,str(VIS/'deps'))
os.environ['TORCH_HOME']=str(VIS/'cache')
lock=threading.Lock()

@lru_cache(maxsize=1)
def network():
    import torch
    from torchvision import models
    torch.set_num_threads(4)
    return models.resnet18(weights='DEFAULT',progress=False).eval()

def color(im):
    a=np.asarray(im.resize((144,144),Image.Resampling.BILINEAR).convert('HSV'),float)/255
    h,s,v=a.reshape(-1,3).T
    h=(h+.5)%1-.5
    keep=(abs(h)<.14)&(s>.16)&(v>.18)
    if keep.sum()<20:keep=np.ones(len(h),bool)
    h,s,v=h[keep],s[keep],v[keep]
    return np.array([q for mask in (s>=0,s>=np.median(s)) for z in (h,s,v,s*v)
                     for q in np.quantile(z[mask],[.1,.25,.5,.75,.9])])

def locate(im):
    from portable_net import WEIGHTS,locate_cpu
    if WEIGHTS.is_file():
        with lock:
            return locate_cpu(im)
    return locate_torch(im)

def locate_torch(im):
    from scipy.ndimage import gaussian_filter
    import torch
    import torch.nn.functional as F
    with lock,torch.inference_mode():
        m=network()
        a=np.array(im.resize((320,320),Image.Resampling.BILINEAR))
        x=torch.tensor(a,dtype=torch.float32).permute(2,0,1)[None]/255
        x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
        one=m.layer1(m.maxpool(m.relu(m.bn1(m.conv1(x)))))
        two=m.layer2(one)
        three=m.layer3(two)
        feat=torch.cat((F.avg_pool2d(one,2),two,F.interpolate(three,size=(40,40),mode='bilinear',align_corners=False)),1)
        with np.load(VIS/'detector.npz') as d:
            heat=gaussian_filter(feat[0].permute(1,2,0).numpy()@d['w']+d['intercept'],1.6)
        y,x=np.unravel_index(heat.argmax(),heat.shape)
        return (float(x)+.5)*2.5,(float(y)+.5)*2.5

def analyze(im,point=None):
    x,y=point or locate(im)
    box=[max(0,x-14.5),max(0,y-7.5),min(100,x+14.5),min(100,y+7.5)]
    patch=im.crop(tuple(round(v*d/100) for v,d in zip(box,im.size*2)))
    z=color(patch.resize((224,224),Image.Resampling.BILINEAR))
    with np.load(VIS/'试色61局部颜色.npz') as d:
        logits=((z-d['mu'])/d['sd'])@d['W'].T+d['b']
        vals=np.exp(logits-logits.max())
        vals/=vals.sum()
        return {str(k):float(v) for k,v in zip(d['classes'],vals)},box,describe(im,box)
