"""Verify the experiment without any remote operation."""
from batch69 import *
from engine import links,exclude
from collections import Counter
from pathlib import Path
def check(images=False):
    log=records()
    assert len(log)==207 and len({r['tag'] for r in log})==207
    assert len({(r['view'],r['id']) for r in log})==207
    assert all(set(r)=={'view','id','model','status','seconds','tag','top3','usage','utc'} for r in log)
    assert all(r['status'] in ('成功','弃答') and r['model']==qwen.VISION for r in log)
    assert all(set(r['usage'])=={'input','output','estimate'} for r in log)
    assert not any('sk-' in json.dumps(r) for r in log)
    byid={r['id']:r for r in links}
    folds={r['id']:r['折'] for r in read(VIS/'定位折外预测.csv') if r['划分']=='42'}
    groups=json.loads((OUT/'参考图编号.json').read_text(encoding='utf8'))
    assert groups.keys()==folds.keys()==byid.keys()
    for i,g in groups.items():
        assert set(g)==set(colors)
        for c,ex in g.items():
            assert len(set(ex))==len(ex)==2
            assert all(folds[i]!=folds[j] and j not in exclude(i) and byid[j]['原标签']==c for j in ex)
    rows=read(OUT/'逐图.csv')
    assert len(rows)==69
    for method in ['本地','千问整图','整图首选融合25','自动框首选融合25','双视图软融合','整图前三软融合50']:
        v=next(r for r in read(OUT/'准确率.csv') if r['范围']=='全部69' and r['划分']=='42' and r['方法']==method)
        for k,n in [('首选正确',1),('前三正确',3)]:
            assert int(v[k])==sum(r['原标签'] in r[method].split('|')[:n] for r in rows)
    if images:
        jobs=prepare()
        mapped={j[:3] for j in jobs+reference_jobs(jobs)}
        assert mapped=={(r['view'],r['id'],r['tag']) for r in log}
    print('207 records; 1242 train-only references; counts OK; image fingerprints:',images)
if __name__=='__main__':
    import sys
    check('--images' in sys.argv)
