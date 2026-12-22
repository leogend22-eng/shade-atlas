"""ResNet18 mid-layer region detector, then local color regression. Test images never use manual boxes."""
from transfer import *
from evaluate import fit,score,threadpool_limits,f1_score
from scipy.ndimage import gaussian_filter

@torch.inference_mode()
def maps(images,m=None):
    if m is None:m=net('ResNet18')
    a=np.stack([np.array(im.resize((320,320),Image.Resampling.BILINEAR)) for im in images])
    x=torch.tensor(a,dtype=torch.float32).permute(0,3,1,2)/255
    x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    result=[]
    for t in x.split(6):
        one=m.layer1(m.maxpool(m.relu(m.bn1(m.conv1(t)))))
        two=m.layer2(one)
        three=m.layer3(two)
        result.append(torch.cat((torch.nn.functional.avg_pool2d(one,2),two,
            torch.nn.functional.interpolate(three,size=(40,40),mode='bilinear',align_corners=False)),1))
    return torch.cat(result).permute(0,2,3,1).numpy()

def detect_params(features,target):
    # Fixed ridge penalty, subsample alternating grid cells to reduce memory.
    a=features[:,::2,::2].reshape(-1,features.shape[-1]).astype(float)
    b=target[:,::2,::2].reshape(-1)
    mu=a.mean(0);sd=a.std(0)+.01
    a=(a-mu)/sd
    w=np.linalg.solve(a.T@a+len(b)*.1*np.eye(a.shape[1]),a.T@(b-b.mean()))
    return dict(w=w/sd,intercept=b.mean()-mu@(w/sd))

def region(params,feat,im):
    heat=gaussian_filter(feat@params['w']+params['intercept'],1.6)
    y,x=np.unravel_index(heat.argmax(),heat.shape)
    # Use a compact horizontal window covering the most likely lip region.
    x=(x+.5)/40;y=(y+.5)/40
    box=[max(0,x-.145),max(0,y-.075),min(1,x+.145),min(1,y+.075)]
    patch=im.crop(tuple(round(v*d) for v,d in zip(box,im.size*2)))
    return color(patch.resize((224,224),Image.Resampling.BILINEAR)),box

def evaluate():
    images,rows=prepare()
    idx=np.array([i for i,r in enumerate(rows) if int(r['局部纳入']) and r['类型'] in ('唇部','手臂试色')])
    feat=maps(images)
    masks=np.zeros((69,40,40))
    gy,gx=(np.mgrid[:40,:40]+.5)/40
    for i in idx:
        l,t,r,b=np.array(rows[i]['区域百分比'].split(),float)/100
        masks[i]=(gx>=l)&(gx<=r)&(gy>=t)&(gy<=b)
    a=np.load(PH/'normalized.npz')
    y,cn=a['labels'],a['classes']
    z=np.load(H/'features.npz')['局部颜色']
    folds={}
    for r in read(PH/'splits.csv'):folds.setdefault(r['seed'],{})[r['id']]=int(r['test_fold'])
    folds['品牌']={r['id']:int(r['test_fold']) for r in read(PH/'brand_oof.csv')}
    detail=[];result=[]
    for seed,d in folds.items():
        f=np.array([d[r['id']] for r in rows])
        pred=np.zeros((69,9));center=np.zeros(69)
        for k in range(3):
            tr=idx[f[idx]!=k];te=np.flatnonzero(f==k)
            detector=detect_params(feat[tr],masks[tr])
            head=fit(z[tr],y[tr])
            for i in te:
                v,box=region(detector,feat[i],images[i])
                pred[i]=score(head,v[None])[0]
                rank=(-pred[i]).argsort()
                if i in idx:
                    l,t,r,b=np.array(rows[i]['区域百分比'].split(),float)/100
                    center[i]=l<=(box[0]+box[2])/2<=r and t<=(box[1]+box[3])/2<=b
                detail.append(dict(id=rows[i]['id'],划分=seed,折=k,自动框百分比=' '.join(str(round(100*v,2)) for v in box),
                   真值=cn[y[i]],首选=cn[rank[0]],前三='|'.join(cn[rank[:3]]),**dict(zip(cn,pred[i]))))
        for a in [idx,np.arange(69)]:
            rank=(-pred[a]).argsort(1)
            hit=rank==y[a,None]
            result.append(dict(划分=seed,总数=len(a),首选命中=int(hit[:,0].sum()),前三命中=int(hit[:,:3].sum()),
                Top1=hit[:,0].mean(),Top3=hit[:,:3].sum()/len(a),MacroF1=f1_score(y[a],rank[:,0],average='macro'),
                框中心命中数_共61=int(center[idx].sum())))
    save('定位结果.csv',result);save('定位折外预测.csv',detail)
    np.savez(H/'detector.npz',**detect_params(feat[idx],masks[idx]))

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):
        if len(sys.argv)==1:evaluate()
        else:
            pics=[ImageOps.exif_transpose(Image.open(p)).convert('RGB') for p in sys.argv[1:]]
            head=dict(np.load(H/'试色61局部颜色.npz'))
            for path,im,feat in zip(sys.argv[1:],pics,maps(pics)):
                z,box=region(np.load(H/'detector.npz'),feat,im)
                scores=score(head,z[None])[0]
                print(path,'自动框',box,'候选',[(str(head['classes'][i]),round(float(scores[i]),4)) for i in (-scores).argsort()[:3]])
