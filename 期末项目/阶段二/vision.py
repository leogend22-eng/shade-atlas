"""Nine-class closed-set experiment. Run with the phase-one environment."""
from pathlib import Path
import csv, json, hashlib, sys, os
os.environ.setdefault('OMP_NUM_THREADS','4')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from PIL import Image,ImageOps
import torch
from torch import nn
import torch.nn.functional as F
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import f1_score,confusion_matrix
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
SRC=HERE.parents[1]/'lipstick-kg/lipstick-kg'
sys.path.insert(0,str(SRC/'few_shot_cls'))
from model import FewShotModel
from resnet12 import ResidualBlock
torch.set_num_threads(4)
torch.use_deterministic_algorithms(True)
SEEDS=[42,2026,73]
K=9

def write(name,rows):
    with (HERE/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def rgb(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert('RGB')

def tensor(im):
    a=np.array(im.resize((48,48),Image.Resampling.BILINEAR),dtype=np.float32)
    return torch.from_numpy((a/255.-.5)/.25).permute(2,0,1).contiguous()

def color(im):
    # Hue relative to red, saturation and value. Suppress white/grey text and borders.
    a=np.asarray(im.resize((144,144),Image.Resampling.BILINEAR).convert('HSV'),float)/255
    h,s,v=a.reshape(-1,3).T
    h=(h+.5)%1-.5
    keep=(abs(h)<.14)&(s>.16)&(v>.18)
    if keep.sum()<20:keep=np.ones(len(h),bool)
    h,s,v=h[keep],s[keep],v[keep]
    f=[]
    for mask in [s>=0,s>=np.median(s)]:
        for z in (h,s,v,s*v):
            f.extend(np.quantile(z[mask],[.1,.25,.5,.75,.9]))
    return np.asarray(f)

def prepare():
    rows=list(csv.DictReader((HERE.parent/'阶段一/图像商品映射.csv').open(encoding='utf-8-sig')))
    labels=sorted({r['视觉标签'] for r in rows})
    cn=[next(r['图谱色系'] for r in rows if r['视觉标签']==k) for k in labels]
    assert len(rows)==len(set(r['商品'] for r in rows))==69 and len(set(cn))==K
    pics=[];manifest=[];ys=[]
    for i,r in enumerate(rows):
        p=SRC/Path(r['图片路径'].replace(chr(92),'/'))
        im=rgb(p);pics.append(im)
        y=labels.index(p.parent.name);ys.append(y)
        assert cn[y]==r['图谱色系']
        manifest.append(dict(id='L%03d'%(i+1),商品=r['商品'],路径=r['图片路径'],类别=y,色系=cn[y],宽=im.width,高=im.height,
                             pixel_id=hashlib.sha256(im.tobytes()).hexdigest()))
    assert len({r['pixel_id'] for r in manifest})==69
    write('manifest.csv',manifest)
    x=torch.stack([tensor(im) for im in pics]); z=np.stack([color(im) for im in pics])
    np.savez_compressed(HERE/'normalized.npz',images=x.numpy(),color=z,labels=ys,classes=cn)
    return x,z,torch.tensor(ys),cn

def network():
    # Use the original residual blocks, narrowing channels and adding actual pooling.
    layers=[nn.Conv2d(3,8,3,padding=1),nn.BatchNorm2d(8),nn.LeakyReLU(.1)]
    for a,b in [(8,8),(8,16),(16,32),(32,64)]:
        layers.extend([ResidualBlock(a,b),nn.AvgPool2d(2)])
    layers.extend([nn.AdaptiveAvgPool2d(1),nn.Flatten()])
    return FewShotModel(nn.Sequential(*layers),feat_dim=64)

def train(x,y,seed):
    torch.manual_seed(seed)
    m=network()
    opt=torch.optim.AdamW(m.parameters(),lr=.002)
    eye=torch.eye(len(y),dtype=torch.bool)
    mask=(y[:,None]==torch.arange(K))[None,:,:] & ~eye[:,:,None]
    assert mask.any(1).all()
    history=[]
    for epoch in range(32):
        m.train()
        aug=torch.where(torch.rand(len(x),1,1,1)<.5,x.flip(3),x)
        emb=m.extract(aug)
        # Each training query is removed from its own support statistics and prototype.
        supports=emb.expand(len(y),-1,-1)[~eye].reshape(len(y),len(y)-1,-1)
        mu=supports.mean(1,keepdim=True)
        sd=supports.std(1,keepdim=True)+1e-6
        cal=(emb.unsqueeze(0)-mu)/sd*m.cal_scale+m.cal_shift
        w=m.proto_weight_net(cal).squeeze(-1).unsqueeze(2).masked_fill(~mask,-torch.inf)
        proto=torch.bmm(w.softmax(1).transpose(1,2),cal)
        logits=6*F.cosine_similarity(cal[eye][:,None,:],proto,dim=2)
        loss=F.cross_entropy(logits,y,weight=1/y.bincount().float().sqrt())
        opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(m.parameters(),2);opt.step()
        history.append(float(loss.detach()))
    m.eval()
    with torch.no_grad():
        raw=m.extract(x)
        s,_=m.calibrate(raw,raw)
        proto=m.compute_prototypes(s,y,K)
    return m,raw,proto,history

def scores(m,raw,proto,q):
    _,cal=m.calibrate(raw,q)
    return 6*F.cosine_similarity(cal[:,None,:],proto[None,:,:],dim=2)

def old_rule(m,raw,y,q):
    # Reproduce the former single-query decision on the same retrained embeddings.
    s,t=m.calibrate(raw,q)
    mu=(s.sum(0)+t)/(len(s)+1)
    centered=F.normalize(s[None,:,:]-mu[:,None,:],dim=2)
    p=torch.stack([centered[:,y==k].mean(1) for k in range(K)],dim=1)
    return 6*F.cosine_similarity((t-mu)[:,None,:],p,dim=2)

def fit(x,z,y,seed):
    m,raw,proto,hist=train(x,y,seed)
    scale=StandardScaler().fit(z)
    lr=LogisticRegression(C=.1,class_weight='balanced',max_iter=1000).fit(scale.transform(z),y.numpy())
    return m,raw,proto,hist,scale.mean_,scale.scale_,lr.coef_,lr.intercept_

def predict(fitdata,x,z,y=None):
    m,raw,proto,_,mean,sd,W,b=fitdata
    with torch.no_grad():
        q=m.extract(x)
        vis=scores(m,raw,proto,q).numpy()
        col=((z-mean)/sd)@W.T+b
        post=lambda a:torch.as_tensor(a).softmax(1).numpy()
        d={'原型修正版':post(vis),'颜色回归':post(col),'融合':.5*post(vis)+.5*post(col)}
        if y is not None:d['旧决策规则']=post(old_rule(m,raw,y,q))
        return d

def experiment():
    x,z,y,cn=prepare()
    rows=[];stats=[];losses=[];folds=[]
    for seed in SEEDS:
        groups={}
        for fold,(tr,te) in enumerate(StratifiedKFold(3,shuffle=True,random_state=seed).split(z,y.numpy())):
            assert not set(tr)&set(te) and len(set(y[te].tolist()))==K
            folds.extend(dict(seed=seed,test_fold=fold,id='L%03d'%(i+1)) for i in te)
            model=fit(x[tr],z[tr],y[tr],seed+fold)
            losses.append([seed,fold,model[3]])
            for name,a in predict(model,x[te],z[te],y[tr]).items():
                groups.setdefault(name,np.zeros((len(y),K)))[te]=a
                for i,s in zip(te,a):
                    order=np.argsort(-s)
                    rows.append(dict(seed=seed,fold=fold,id='L%03d'%(i+1),方法=name,真值=cn[y[i]],预测=cn[order[0]],前三='|'.join(cn[k] for k in order[:3]),**dict(zip(cn,s))))
            print('done',seed,fold,flush=True)
        for name,a in groups.items():
            order=np.argsort(-a,axis=1)
            hit=(order==y.numpy()[:,None])
            stats.append(dict(seed=seed,方法=name,命中=int(hit[:,0].sum()),Top1=hit[:,0].mean(),Top3=hit[:,:3].any(1).mean(),MacroF1=f1_score(y.numpy(),order[:,0],average='macro')))
            print(stats[-1],flush=True)
        write('splits.csv',folds);write('oof.csv',rows);write('metrics.csv',stats)
    m,raw,proto,hist,mean,sd,W,b=fit(x,z,y,42)
    losses.append([42,'all',hist])
    (HERE/'loss.json').write_text(json.dumps(losses))
    torch.save(dict(state=m.state_dict(),support=raw,prototypes=proto,classes=cn),HERE/'vision.pt')
    np.savez(HERE/'color.npz',mean=mean,sd=sd,W=W,b=b)

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):experiment()
