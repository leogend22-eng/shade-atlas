"""Optional image-based exploratory controls. Local files only. Train on hand-selected training regions."""
from assess69 import *
from engine import SRC,PH
from PIL import Image,ImageOps
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from colour import describe
from pool69 import evidence

def extract(im,box):
    rect=tuple(round(d*float(v)/100) for d,v in zip(im.size*2,box.split()))
    roi=im.crop(rect).resize((96,96),Image.Resampling.BILINEAR)
    h,s,v=(np.array(roi.convert('HSV'),float).reshape(-1,3)/255).T
    h=(h+.5)%1-.5
    mask=(abs(h)<.14)&(s>.12)&(v>.17)
    h,s,v=h[mask],s[mask],v[mask]
    hist=np.histogramdd((h,s,v),bins=(10,5,4),range=[(-.14,.14),(.12,1),(.17,1)],weights=s**2)[0]
    lab=describe(im,list(map(float,box.split())))['lab']
    return lab,np.sqrt(hist.ravel()/max(hist.sum(),.001))

def run():
    refs={r['id']:r for r in records() if r['view']=='整图'}
    q=vec([refs[k] for k in ids])
    m=read(PH/'manifest.csv')
    source=read(VIS/'定位折外预测.csv')
    manual={};auto={}
    for i,r in enumerate(m):
        assert ids[i]==r['id']
        with Image.open(SRC/r['路径'].replace(chr(92),'/')) as raw:im=ImageOps.exif_transpose(raw).convert('RGB')
        if sw[i]:manual[i]=extract(im,links[i]['区域百分比'])
        for row in source:
            if row['id']==ids[i]:auto[row['划分'],i]=extract(im,row['自动框百分比'])
    result=[]
    for seed in ('42','2026','73','品牌'):
        rows={r['id']:r for r in source if r['划分']==seed}
        fold=np.array([int(rows[k]['折']) for k in ids])
        z=np.array([[float(rows[k][c]) for c in colors] for k in ids])
        lab=np.zeros_like(z);hist=np.zeros_like(z)
        for k in range(3):
            tr=np.where((fold!=k)&sw)[0];te=np.where(fold==k)[0]
            for j,pr in enumerate([lab,hist]):
                x=np.array([manual[i][j] for i in tr])
                test=np.array([auto[seed,i][j] for i in te])
                if j==0:
                    scaler=StandardScaler().fit(x)
                    x,test=scaler.transform(x),scaler.transform(test)
                model=LogisticRegression(alpha=1 if j==0 else .1,class_weight='balanced',max_iter=1500).fit(x,y[tr])
                assert len(model.classes_)==9
                pr[te]=model.predict_proba(test)
        local=(z+lab+hist)/3
        e=evidence(q,y,fold)
        for name,p in [('本地原版',z),('Lab中位数',lab),('HSV直方图',hist),('三种本地平均',local),
            ('本地平均加千问',blend(local,q,.5)),('本地平均加校正千问',blend(local,e,.5))]:
            result.append(dict(划分=seed,**metrics(name,order(p),np.ones(69,bool))))
    save('本地颜色消融',result)
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
