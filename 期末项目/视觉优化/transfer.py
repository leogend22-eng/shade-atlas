"""Frozen ImageNet features. No product, label, ID or path enters image encoding."""
from regions import *
import sys,os
sys.path.insert(0,str(H/'deps'))
sys.path.insert(1,str(PH))
os.environ['TORCH_HOME']=str(H/'cache')
import torch,torchvision as tv
from vision import color
torch.set_num_threads(4)

def net(name):
    if name=='ResNet18':
        m=tv.models.resnet18(weights='DEFAULT',progress=False)
        m.fc=torch.nn.Identity()
    else:
        assert name=='MobileNetV3'
        m=tv.models.mobilenet_v3_small(weights='DEFAULT',progress=False)
        m.classifier=torch.nn.Identity()
    return m.eval()

@torch.inference_mode()
def embed(m,images):
    arr=np.stack([np.asarray(im.resize((224,224),Image.Resampling.BILINEAR)) for im in images])
    x=torch.tensor(arr,dtype=torch.float32).permute(0,3,1,2)/255
    x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    return torch.cat([m(t) for t in x.split(12)]).numpy()

if __name__=='__main__':
    full,rows=prepare()
    crop=np.load(H/'regions.npz')
    boxes={k:Image.fromarray(im) for k,im in zip(crop['ids'],crop['images'])}
    pics=full+[boxes[r['id']] for r in rows if r['id'] in boxes]
    out={}
    for name in ('ResNet18','MobileNetV3','颜色'):
        a=embed(net(name),pics) if name!='颜色' else np.stack([color(im) for im in pics])
        out['整图'+name]=a[:69]
        roi=np.full_like(a[:69],np.nan)
        roi[[r['id'] in boxes for r in rows]]=a[69:]
        out['局部'+name]=roi
        print(name,a.shape,flush=True)
    np.savez(H/'features.npz',**out)
