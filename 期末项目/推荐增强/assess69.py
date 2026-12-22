"""Offline comparison only. Never calls a cloud API or changes training labels."""
from collections import Counter
import csv, json
import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import f1_score
from sklearn.linear_model import LogisticRegression
from engine import read, VIS, colors, links
from batch69 import OUT,records
N=69
ids=[r['id'] for r in links]
y=np.array([colors.index(r['原标签']) for r in links])
assert ids==['L%03d'%i for i in range(1,70)]
sw=np.array([bool(int(r['局部纳入'])) and r['类型'] in ('唇部','手臂试色') for r in links])
assert sw.sum()==61
def save(name,rows):
    with (OUT/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def label(i):return colors[i] if i>=0 else '未判定'
def names(order):return '|'.join(label(i) for i in order if i>=0)
def order(s):
    o=np.argsort(-s,axis=1,kind='stable')[:,:3]
    o[s.sum(1)==0]=-1
    return o
def vec(rows,weights=(.6,.3,.1)):
    scores=np.zeros((N,len(colors)))
    for i,r in enumerate(rows):
        for name,w in zip(r['top3'],weights):scores[i,colors.index(name)]=w
    return scores
def blend(local,x,a=.25):
    return np.where(x.sum(1,keepdims=True)>0,(1-a)*local+a*x,local)
def metrics(method,pred,mask):
    o=pred[mask];truth=y[mask]
    a=int((o[:,0]==truth).sum());b=int((o==truth[:,None]).any(1).sum())
    return dict(方法=method,总数=len(o),有效首选=int((o[:,0]>=0).sum()),首选正确=a,前三正确=b,
        Top1=round(a/len(o),5),Top3=round(b/len(o),5),
        MacroF1=round(f1_score(truth,o[:,0],labels=list(range(9)),average='macro',zero_division=0),5))
def calibrate(x,fold):
    # Fit only from out-of-the-box full image Qwen rank features, never local OOF features.
    p=np.zeros_like(x)
    for k in np.unique(fold):
        tr=(fold!=k)&(x.sum(1)>0);te=(fold==k)&(x.sum(1)>0)
        model=LogisticRegression(alpha=1.0,class_weight='balanced',max_iter=1500).fit(x[tr],y[tr])
        assert len(model.classes_)==len(colors)
        p[te]=model.predict_proba(x[te])
    return p
def pairs(a,b,method,reference):
    d=(b[:,0]==y).astype(int)-(a[:,0]==y).astype(int)
    plus=int((d>0).sum());minus=int((d<0).sum())
    boots=np.random.default_rng(42).choice(d,(20000,N),replace=True).mean(1)
    lo,hi=np.quantile(boots,[.025,.975])
    return dict(基准=reference,对照=method,新增正确=plus,由对转错=minus,净增=plus-minus,
        正确率差=round(d.mean(),5),下限=round(lo,5),上限=round(hi,5),
        McNemar双侧p=round(binomtest(plus,plus+minus).pvalue,6) if plus+minus else 1)
def run():
    log=records()
    last={(r['view'],r['id']):r for r in log}
    if len(last) not in (138,207):raise RuntimeError(f'待齐全后运行，当前 {len(last)}/207')
    full,patch=([last[v,j] for j in ids] for v in ('整图','自动框'))
    for r in last.values():
        assert not r['top3'] or (len(set(r['top3']))==3 and set(r['top3'])<=set(colors))
    q=vec(full);c=vec(patch);hard=vec(full,[1]);chard=vec(patch,[1])
    localrows=read(VIS/'定位折外预测.csv')
    summary=[];detail=[];group=[];pair=[];scan=[];mistakes=[]
    for seed in ['42','2026','73','品牌']:
        table={r['id']:r for r in localrows if r['划分']==seed}
        assert len(table)==69 and all(table[j]['真值']==label(y[i]) for i,j in enumerate(ids))
        z=np.array([[float(table[j][k]) for k in colors] for j in ids])
        assert np.allclose(z.sum(1),1)
        f=np.array([int(table[j]['折']) for j in ids])
        if seed=='品牌':
            for k in set(f):assert not ({r['品牌'] for i,r in enumerate(links) if f[i]==k}&{r['品牌'] for i,r in enumerate(links) if f[i]!=k})
        assert all(names(o)==table[j]['前三'] for o,j in zip(order(z),ids))
        calibrated=calibrate(q,f)
        methods={'本地':z,'千问整图':q,'整图首选融合25':blend(z,hard),
                 '整图前三软融合50':blend(z,q,.50),'千问整图校准':calibrated,
                 '校准后融合50':blend(z,calibrated,.5)}
        # Correct systematic label bias using only the training fold of each split.
        from pool69 import evidence
        e=evidence(q,y,f)
        methods['训练折校正']=e
        methods['训练折校正融合']=blend(z,e,.5)
        if seed=='42':
            # The crop is derived using exactly this split. Never use it for brand hold-out.
            methods.update({'千问自动框':c,'自动框首选融合25':blend(z,chard),
                '双视图软融合':blend(blend(z,q,.50),c,1/3)})
            if len(last)==207:
                ref=vec([last['参考组',j] for j in ids])
                methods.update({'千问参考组':ref,'参考组融合':blend(z,ref,.50)})
        pred={name:order(scores) for name,scores in methods.items()}
        for m,o in pred.items():
            for cohort,mask in [('全部69',np.ones(N,bool)),('试色61',sw)]:
                summary.append(dict(划分=seed,范围=cohort,**metrics(m,o,mask)))
            if seed!='42':continue
            for base in ('本地','千问整图'):
                if base!=m:pair.append(pairs(pred[base],o,m,base))
            for i,k in enumerate(colors):
                mask=y==i
                values=metrics(m,o,mask)
                values.pop('MacroF1')
                group.append(dict(原标签=k,预测为该类=int((o[:,0]==i).sum()),**values))
        for typ,x in [('首选',hard),('前三',q)]:
            for a in np.arange(0,1,.05):
                p=order(blend(z,x,a))
                scan.append(dict(划分=seed,千问权重=round(a,2),**metrics(typ,p,np.ones(N,bool))))
        if seed=='42':
            for i,j in enumerate(ids):
                row=dict(id=j,原标签=label(y[i]),类型=links[i]['类型'],试色纳入=int(sw[i]),
                    整图状态=full[i]['status'],自动框状态=patch[i]['status'])
                for m,o in pred.items():row[m]=names(o[i])
                if len(last)==207:row['参考组状态']=last['参考组',j]['status']
                detail.append(row)
                for m in ('千问整图','整图首选融合25','整图前三软融合50','千问自动框'):
                    a,b=pred['本地'][i,0],pred[m][i,0]
                    if (a==y[i])!=(b==y[i]):mistakes.append(dict(id=j,真值=label(y[i]),本地=label(a),对照=m,预测=label(b),变化='挽回' if b==y[i] else '退步'))
    means=[]
    for m in dict.fromkeys(r['方法'] for r in summary):
        rows=[r for r in summary if r['范围']=='全部69' and r['划分']!='品牌' and r['方法']==m]
        if len(rows)!=3:continue
        a,b=[sum(r[key] for r in rows) for key in ('首选正确','前三正确')]
        means.append(dict(方法=m,首选总命中=a,前三总命中=b,独立图数=N,划分数=3,首选均值=round(a/(N*3),5),前三均值=round(b/(N*3),5)))
    for name,data in [('准确率',summary),('逐图',detail),('逐类',group),('配对比较',pair),('权重敏感性',scan),('改变命中',mistakes),('三轮均值',means)]:save(name,data)
    cost=[]
    for view in sorted({r['view'] for r in log}):
        rows=[r for r in log if r['view']==view]
        cost.append(dict(输入方式=view,调用=len(rows),状态=dict(Counter(r['status'] for r in rows)),
            输入Token=sum(r['usage'].get('input',0) for r in rows),输出Token=sum(r['usage'].get('output',0) for r in rows),
            无计费用量=sum('estimate' not in r['usage'] for r in rows),估算元=round(sum(r['usage'].get('estimate',0) for r in rows),7)))
    save('用量',cost)
    for r in summary:
        if r['划分']=='42' and r['范围']=='全部69':print(r['方法'],r['首选正确'],r['前三正确'],r['MacroF1'])
    print(cost)
if __name__=='__main__':run()
