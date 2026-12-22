"""Exploratory proxy only. No human satisfaction labels are assumed."""
from engine import *
from colour import features
from statistics import mean
from time import perf_counter_ns
def write(name,rows):
    with (BASE/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
def dcg(gs):return sum((2**g-1)/math.log2(i+2) for i,g in enumerate(gs[:3]))
def run():
    refs=read(BASE/'references.csv')
    scores=oof()
    out=[];summary=[];changes=[]
    assert len(set(r['query'] for r in refs))==27
    for split in ['42','2026','73','品牌']:
        for ref in refs:
            q=ref['query']
            gt={lid(n):g for k,g in [('强相关',2),('次相关',1)] for n in ref[k].split()}
            assert not set(gt)&exclude(q) and gt.keys()<=items.keys(),q
            for pref in ['',ref['偏好']]:
                gold={k:v for k,v in gt.items() if not pref or items[k]['texture']==pref}
                assert gold,(q,pref)
                rows={}
                for m in 'ABCDEFGHI':
                    t=perf_counter_ns()
                    res=rank(scores[split,q],pref,method=m,source=q,desc=features()['queries'][split+'_'+q])
                    ns=perf_counter_ns()-t
                    ids=[r['id'] for r in res['results']]
                    assert len(ids)==len(set(ids)) and not exclude(q)&set(ids)
                    gain=[gold.get(k,0) for k in ids]
                    hits=sum(g>0 for g in gain)
                    rows[m]=dict(split=split,query=q,texture=pref,method=m,truth=' '.join(gold),result=' '.join(ids),
                        candidates=res['count'],hit=int(hits>0),recall=hits/len(gold),ndcg=dcg(gain)/dcg(sorted(gold.values(),reverse=True)),microseconds=ns/1000)
                    out.append(rows[m])
                if not pref:
                    assert rows['A']['result']==rows['B']['result'] and rows['C']['result']==rows['D']['result']
                else:
                    changes.append(dict(split=split,query=q,B=rows['B']['hit'],D=rows['D']['hit'],delta=rows['D']['hit']-rows['B']['hit']))
    for s in ['分层三轮','品牌']:
        for pref in [True,False]:
            for m in 'ABCDEFGHI':
                rr=[r for r in out if (r['split']=='品牌')==(s=='品牌') and bool(r['texture'])==pref and r['method']==m]
                summary.append(dict(划分=s,有偏好=int(pref),方法=m,次数=len(rr),
                    **{k:round(mean(r[k] for r in rr),5) for k in ('hit','recall','ndcg','candidates')}))
    original=read(BASE.parent/'推荐系统/推荐逐条.csv')
    assert all(all(str(r[k])==o[k] for k in o if k!='microseconds') for r,o in zip([r for r in out if r['method'] in 'ABCDE'],original,strict=True))
    write('推荐逐条.csv',out);write('推荐汇总.csv',summary);write('挽回与退步.csv',changes)
    print('valid queries',len(out))
if __name__=='__main__':run()
