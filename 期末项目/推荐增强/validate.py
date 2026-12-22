"""Fixed-dataset diagnostics. Never treat 3 runs of one query as independent samples."""
from benchmark import *
from app import parse,HTTPException
from colour import describe,quality
from PIL import Image
import numpy as np
from collections import Counter
def compare():
    rr=read(BASE/'推荐逐条.csv')
    idx={(r['split'],r['query'],r['texture'],r['method']):r for r in rr}
    assert len(rr)==len(idx)==1944
    report=[];cases=[]
    for pref in (True,False):
        for x,y in [('D','F'),('D','G'),('G','H'),('G','I'),('B','G')]:
            deltas=[]
            for q in read(BASE/'references.csv'):
                code=q['query'];t=q['偏好'] if pref else ''
                values=[]
                for s in ['42','2026','73']:
                    a,b=idx[s,code,t,x],idx[s,code,t,y]
                    change=int(b['hit'])-int(a['hit'])
                    if change:
                        cases.append(dict(查询=code,偏好=t,划分=s,旧=x,新=y,变化=change,原结果=a['result'],新结果=b['result'],参考=b['truth']))
                    values.append([change,float(b['ndcg'])-float(a['ndcg'])])
                deltas.append(values)
            # Paired resampling of 27 queries; diagnostic interval conditional on this reference set.
            d=np.array(deltas)
            rng=np.random.default_rng(701)
            sample=d.mean(1)[rng.integers(0,len(d),(5000,len(d)))].mean(1)
            lo,hi=np.quantile(sample,[.025,.975],axis=0)
            report.append(dict(有偏好=int(pref),旧=x,新=y,挽回=int((d[:,:,0]>0).sum()),退步=int((d[:,:,0]<0).sum()),
              Hit差=round(d[:,:,0].mean(),5),Hit下限=round(lo[0],5),Hit上限=round(hi[0],5),
              NDCG差=round(d[:,:,1].mean(),5),NDCG下限=round(lo[1],5),NDCG上限=round(hi[1],5)))
    write('配对比较.csv',report);write('逐题变化.csv',cases)

def sweep():
    scores=oof();out=[]
    for method in 'GH':
        for beta in [0,.10,.20,.35,.50,.75,1.]:
            for seeds in [('42','2026','73'),('品牌',)]:
                totals=[]
                for ref in read(BASE/'references.csv'):
                    q=ref['query'];t=ref['偏好']
                    gold={lid(n):g for k,g in [('强相关',2),('次相关',1)] for n in ref[k].split() if items[lid(n)]['texture']==t}
                    for s in seeds:
                        group=rank(scores[s,q],t,method=method,source=q,desc=features()['queries'][s+'_'+q],beta=beta)
                        gain=[gold.get(r['id'],0) for r in group['results']]
                        totals.append([int(any(gain)),dcg(gain)/dcg(sorted(gold.values(),reverse=True))])
                out.append(dict(方法=method,权重=beta,划分='品牌' if len(seeds)==1 else '分层三轮',
                                Hit=round(mean(r[0] for r in totals),5),NDCG=round(mean(r[1] for r in totals),5)))
    write('颜色权重.csv',out)

def controls():
    # Verify against the flattened product table, independent of graph traversal.
    rows=[];count=0;negative=0
    for c in colors:
        for t in textures:
            possible={k for k,p in items.items() if p['family']==c and p['texture']==t}
            rows.append(dict(色系=c,质地=t,可用=len(possible),预期无解=int(not possible)))
            for source in [None,*sorted(possible)]:
                expect=possible-exclude(source)
                for method in 'ABCDEFGHI':
                    desc=features()['queries']['42_L058']
                    res=rank({c:1.},t,True,method,source,limit=100,desc=desc)
                    assert {p['id'] for p in res['results']}==expect
                    count+=1;negative+=int(not expect)
    write('无匹配检查.csv',rows)
    for s in ['不要哑光','镜面或奶油','教育','只要丝绒不要水光']:
        try:parse(s)
        except HTTPException as ex:assert ex.status_code==422
        else:raise AssertionError(s)
    for c in ['white','black','red','gray']:
        assert not quality(describe(Image.new('RGB',(120,120),c),[5,5,95,95]))
    print('hard checks',count,'empty incl. exclusions',negative,'empty combinations',sum(r['预期无解'] for r in rows))
    print('low signal',Counter(k.split('_')[1] for k,r in features()['queries'].items() if not quality(r)))
if __name__=='__main__':compare();sweep();controls()
