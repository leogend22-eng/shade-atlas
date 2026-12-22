"""Train-fold-only local models. External labels are weak, all diagnostics exploratory."""
import sys,json
from external import H,D,cut,save,Image,ImageOps,hashlib,csv
sys.path.insert(0,str(H.parent))
from engine import read,PH,SRC,VIS,links,colors
from runtime import color
from assess69 import y,sw,ids,order,metrics,vec,blend,pairs,records,label
from threadpoolctl import threadpool_limits
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.special import softmax
import numpy as np

def features(im,box):
    crop=cut(im,box.split()).resize((224,224),Image.Resampling.BILINEAR)
    x=color(crop)
    # Quantiles of chromaticity, value and normalized saturation across central regions.
    pix=np.array(crop.resize((80,80)),float)/255
    r,g,b=pix.reshape(-1,3).T
    sat=(r-np.minimum(g,b))/(r+.01)
    keep=(sat>.14)&(r>.2)&(r>g)&(r>b*.92)
    if keep.sum()<30:keep=np.ones_like(keep,bool)
    feats=[]
    for mask in [keep,keep&(sat>=np.median(sat[keep]))]:
        for z in [r,g,b,g/(r+.03),b/(r+.03),(g-b)/(r-np.minimum(g,b)+.05),sat]:
            feats.extend(np.quantile(z[mask],[.15,.5,.85]))
    return np.concatenate([x,feats])
def build():
    manifest=read(PH/'manifest.csv')
    held=read(VIS/'定位折外预测.csv')
    x=np.zeros((69,82));a={s:np.zeros((69,82)) for s in ('42','2026','73','品牌')}
    for i,r in enumerate(manifest):
        assert ids[i]==r['id']
        with Image.open(SRC/r['路径'].replace(chr(92),'/')) as im:im=ImageOps.exif_transpose(im).convert('RGB')
        assert hashlib.sha256(im.tobytes()).hexdigest()==r['pixel_id']
        if sw[i]:x[i]=features(im,links[i]['区域百分比'])
        for row in held:
            if row['id']==r['id']:a[row['划分']][i]=features(im,row['自动框百分比'])
    seen={r['pixel_id'] for r in manifest}
    extra=[]
    for r in read(H/'外部试色清单.csv'):
        p=D/(r['id']+'.jpg')
        assert hashlib.sha256(p.read_bytes()).hexdigest()==r['文件摘要']
        with Image.open(p) as im:im=ImageOps.exif_transpose(im).convert('RGB')
        pix=hashlib.sha256(im.tobytes()).hexdigest()
        assert pix==r['像素摘要'] and pix not in seen
        seen.add(pix)
        extra.append(features(im,r['框']))
    np.savez_compressed(H/'训练特征.npz',x=x,extra=np.stack(extra),**a)

def fit(x,y,weights,kind):
    f={'原特征':slice(None,40),'归一色度':slice(40,None),'组合':slice(None)}[kind]
    sc=StandardScaler().fit(x[:,f],sample_weight=weights)
    model=LogisticRegression(alpha=10.,class_weight='balanced',max_iter=1500).fit(sc.transform(x[:,f]),y,sample_weight=weights)
    assert list(model.classes_)==list(range(9))
    return dict(mu=sc.mean_,sd=sc.scale_,w=model.coef_,b=model.intercept_,kind=kind)
def score(model,x):
    f={'原特征':slice(None,40),'归一色度':slice(40,None),'组合':slice(None)}[str(model['kind'])]
    return softmax(((x[:,f]-model['mu'])/model['sd'])@model['w'].T+model['b'],axis=1)
def run():
    data=np.load(H/'训练特征.npz')
    extra=read(H/'外部试色清单.csv')
    allx=np.vstack([data['x'],data['extra']])
    ally=np.r_[y,[colors.index(r['映射色系']) for r in extra]]
    held=read(VIS/'定位折外预测.csv')
    rr=[];pred={};test=[]
    for seed in ('42','2026','73','品牌','外部'):
        rows={r['id']:r for r in held if r['划分']==seed}
        outside=seed=='外部'
        if not outside:
            folds=np.array([int(rows[i]['折']) for i in ids])
            truth=y
            z=data[seed]
        else:
            trgt=[j for j,r in enumerate(extra) if r['用途']=='留出']
            z=data['extra'][trgt];truth=ally[np.array(trgt)+69]
        for kind in ('原特征','归一色度','组合'):
            for weight in (0,.35,1):
                name=kind+str(weight)
                out=np.zeros((len(z),9))
                for k in ([-1] if outside else [0,1,2]):
                    te=np.ones(len(z),bool) if outside else folds==k
                    sel=sw if outside else sw&~te
                    blocked=set(links[j]['品牌'] for j in np.where(te)[0]) if seed=='品牌' else set()
                    bank=[69+j for j,r in enumerate(extra) if weight and r['用途']=='补训' and not (r['来源']=='JOOCYEE' and '酵色' in blocked)]
                    train=np.array(list(np.where(sel)[0])+bank,dtype=int)
                    model=fit(allx[train],ally[train],np.where(train<69,1,weight),kind)
                    out[te]=score(model,z[te])
                    if outside and kind=='原特征' and weight==1:np.savez(H/'增量头.npz',**model)
                ranks=order(out)
                pred[seed+'_'+name]=out
                rr.append(dict(划分=seed,特征=kind,外部权重=weight,总数=len(z),首选=int((ranks[:,0]==truth).sum()),前三=int((ranks==truth[:,None]).any(1).sum())))
                if outside:
                    for i,j in enumerate(trgt):test.append(dict(id=extra[j]['id'],标签=label(truth[i]),模型=name,预测=label(ranks[i,0]),前三='|'.join(map(label,ranks[i]))))
    save('补训结果.csv',rr);save('外部核查.csv',test)
    np.savez_compressed(H/'局部预测.npz',**pred)
    for m in ('原特征','归一色度','组合'):
        for w in (0,.35,1):print(m,w,[(r['首选'],r['前三']) for r in rr if r['特征']==m and r['外部权重']==w])
if __name__=='__main__':
    if '--build' in sys.argv:build()
    with threadpool_limits(limits=1):run()
