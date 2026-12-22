from regions import *
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from scipy.special import softmax

def fit(x,y):
    scaler=StandardScaler().fit(x)
    model=LogisticRegression(alpha=10.,class_weight='balanced',max_iter=1500).fit(scaler.transform(x),y)
    assert len(model.classes_)==9
    return dict(mu=scaler.mean_,sd=scaler.scale_,W=model.coef_,b=model.intercept_)
def score(params,x):
    return softmax(((x-params['mu'])/params['sd'])@params['W'].T+params['b'],axis=1)
def run():
    rows=read(H/'标签核查.csv')
    labels=np.load(PH/'normalized.npz')['classes']
    y=np.array([list(labels).index(r['原标签']) for r in rows])
    X=dict(np.load(H/'features.npz'))
    assert np.allclose(X['整图颜色'],np.load(PH/'normalized.npz')['color'])
    folds={}
    for r in read(PH/'splits.csv'):folds.setdefault(r['seed'],{})[r['id']]=int(r['test_fold'])
    folds['品牌']={r['id']:int(r['test_fold']) for r in read(PH/'brand_oof.csv')}
    metrics=[];detail=[];summary=[]
    cohorts={'全部69':np.arange(69),'配对66':np.array([i for i,r in enumerate(rows) if int(r['局部纳入'])]),
             '试色61':np.array([i for i,r in enumerate(rows) if int(r['局部纳入']) and r['类型'] in ('唇部','手臂试色')])}
    for cohort,idx in cohorts.items():
        assert len(idx)==int(cohort[-2:])
        methods=[m for m in X if m.startswith('整图') or len(idx)<69]
        for seed,fold in folds.items():
            f=np.array([fold[r['id']] for r in rows])
            scores={key:np.full((69,9),np.nan) for key in methods}
            for k in range(3):
                tr=idx[f[idx]!=k];te=idx[f[idx]==k]
                if seed=='品牌':assert not {rows[i]['品牌'] for i in tr}&{rows[i]['品牌'] for i in te}
                for key in methods:
                    scores[key][te]=score(fit(X[key][tr],y[tr]),X[key][te])
            for view in ('整图','局部'):
                if view+'颜色' in methods:
                    scores[view+'融合']=np.mean([scores[view+n] for n in ('颜色','ResNet18','MobileNetV3')],axis=0)
            for name,a in scores.items():
                assert np.isfinite(a[idx]).all()
                rank=(-a[idx]).argsort(1)
                hit=rank==y[idx,None]
                metrics.append(dict(范围=cohort,划分=seed,模型=name,样本=len(idx),正确=int(hit[:,0].sum()),前三正确=int(hit[:,:3].sum()),
                    Top1=hit[:,0].mean(),Top3=hit[:,:3].sum()/len(idx),MacroF1=f1_score(y[idx],rank[:,0],average='macro')))
                for i,order in zip(idx,rank):
                    detail.append(dict(范围=cohort,划分=seed,折=f[i],模型=name,id=rows[i]['id'],真值=labels[y[i]],首选=labels[order[0]],
                        前三='|'.join(labels[order[:3]]),**dict(zip(labels,a[i]))))
        for key in scores:
            rr=[r for r in metrics if r['范围']==cohort and r['模型']==key]
            assert len(rr)==4 and rr[-1]['划分']=='品牌'
            d=dict(范围=cohort,模型=key)
            for v in ['Top1','Top3','MacroF1']:
                vals=[r[v] for r in rr[:3]]
                d[v]=round(np.mean(vals),5);d['品牌'+v]=round(rr[-1][v],5)
            summary.append(d)
            if key in methods:
                np.savez(H/(cohort+key+'.npz'),classes=labels,**fit(X[key][idx],y[idx]))
    save('汇总.csv',summary);save('分轮结果.csv',metrics);save('折外预测.csv',detail)
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
