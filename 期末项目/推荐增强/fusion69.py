"""Optional 3-prompt inference. Archived mode never transmits photos."""
from engine import BASE,colors,load
import batch69,qwen,json
from 视觉改进 import posters
from functools import lru_cache
DIR=BASE/'视觉改进'

@lru_cache(maxsize=1)
def info():
    bias=load(DIR/'偏差系数.json')
    rows=batch69.records()+posters.rows()
    stored={(r['view'],r['id']):r for r in rows}
    return bias,stored

def fuse(sample,s,obs):
    weights=info()[0].get(sample,info()[0]['new'])
    counts={c:0. for c in colors}
    for r in obs:
        for c,w in zip(r['top3'],(.6,.3,.1)):counts[c]+=w
    if not sum(counts.values()):return dict(s)
    v={c:counts[c]*weights[c] for c in colors}
    total=sum(v.values())
    winner=max(v,key=v.get)
    scores={c:.5*(s[c]+v[c]/total) for c in colors}
    scores[winner]=max(scores.values())+.001
    return {c:p/sum(scores.values()) for c,p in scores.items()}

def apply(sample,s,usage,key=None,uri=None):
    modes=['整图','颜色细分','海报辅助']
    if key is None:
        obs=[info()[1][m,sample] for m in modes]
    else:
        if not key or not uri:raise qwen.Failure('缺少密钥或图片')
        obs=[]
        for mode in modes:
            item=batch69.predict((mode,'','',uri),key) if mode=='整图' else posters.predict((mode,'',uri),key)
            obs.append(item)
            tokens=[r['usage'] for r in obs]
            if all('estimate' in t for t in tokens):
                usage.update({k:sum(t[k] for t in tokens) for k in ('input','output','estimate')})
            else:usage.clear()
            if item['status'] not in ('成功','弃答'):
                raise qwen.Failure('第'+str(len(obs))+'次请求未完成，'+item['status'])
    picks=[r['top3'][0] if r['top3'] else '弃答' for r in obs]
    notes=['三次首选（原提示 / 颜色细分 / 海报辅助）为 '+' / '.join(picks)]
    if not any(r['top3'] for r in obs):notes.append('均未判定，使用本地结果')
    else:notes.append('按训练折校正首选，本地颜色参与备选排序')
    return fuse(sample,s,obs),notes
