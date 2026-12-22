"""No network use. Check row provenance, splits, replay and costs."""
from train import *
import fusion69,posters
from engine import oof
from evaluate_new import readcloud
from collections import Counter
from pathlib import Path
def audit():
    x=read(H/'外部试色清单.csv')
    assert Counter(r['用途'] for r in x)=={'补训':47,'留出':10}
    assert len(set(r['像素摘要'] for r in x))==57
    assert not ({r['像素摘要'] for r in x}&{r['pixel_id'] for r in read(PH/'manifest.csv')})
    assert len({r['产品'] for r in x})==36
    assert not ({r['产品'] for r in x if r['用途']=='留出'}&{r['产品'] for r in x if r['用途']=='补训'})
    assert len({r['映射色系'] for r in x if r['用途']=='补训'})==9
    log=readcloud('海报观测.jsonl')+readcloud('编号观测.jsonl')
    assert len(log)==276 and len({r['fingerprint'] for r in log})==276
    assert all(set(r)=={'id','view','top3','status','usage','model','fingerprint','utc'} for r in log)
    for r in log:
        assert r['id'] in ids and r['model']=='qwen3-vl-plus'
        assert (r['status']=='成功' and len(set(r['top3']))==3) or (r['status'] in ('弃答','格式异常') and not r['top3'])
    cost=sum(r['usage']['estimate'] for r in log)
    assert abs(cost-.206214)<1e-7
    pred=oof()
    table=read(H/'融合逐图.csv')
    assert len(table)==276
    for seed in ('42','73','2026','品牌'):
        rows=[v for v in table if v['划分']==seed]
        assert [r['id'] for r in rows]==ids
        for i,r in enumerate(rows):
            assert r['标签']==links[i]['原标签']
            if seed=='42':
                key=r['id'];s,_=fusion69.apply(key,pred['42',key],{})
                assert '|'.join(sorted(s,key=s.get,reverse=True)[:3])==r['共识首选局部备选']
        for rec in read(H/'融合全表.csv'):
            if rec['划分']!=seed or rec['范围']!='全部69':continue
            for k,n in [('首选正确',1),('前三正确',3)]:
                assert sum(r['标签'] in r[rec['方法']].split('|')[:n] for r in rows)==int(rec[k])
    print('57 samples, 276 API records, 69 replays, all splits OK')
if __name__=='__main__':audit()
