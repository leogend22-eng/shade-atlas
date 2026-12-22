"""Constrained two-hop recommendation on the course graph."""
import csv,json,sys,math
from collections import defaultdict
from pathlib import Path
BASE=Path(__file__).resolve().parent
VIS=BASE.parent/'视觉优化'
sys.path.insert(0,str(VIS))
from regions import SRC,read,PH

def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def lid(n):return f'L{int(n):03}'
links=read(VIS/'标签核查.csv')
lookup={r['id']:r for r in links}
edges=defaultdict(dict)
for triple in load(SRC/'kg.json'):
    edges[triple['relation']][triple['head']]=triple['tail']
colors=sorted(set(edges['归属大类色系'].values()))
textures=sorted(set(edges['质地为'].values()))
graph=defaultdict(list)
sku={}
items={}
skip={'L001','L009','L031','L065'}
renamed={'L066':'花西子 C2157','L041':'NARS Afterglow 888 Dolce Vita','L014':'01 西柚珊瑚','L016':'W03','L011':'D05'}
for r in links:
    code,key=r['id'],r['商品']
    if code in skip:continue
    shade=edges['拥有细分类色号'][key]
    family=edges['归属大类色系'][shade]
    assert family==r['原标签']
    if code=='L003':shade,family='正橘 13','橘调色'
    if shade not in graph[family]:graph[family].append(shade)
    graph[shade].append(code)
    brand=edges['属于品牌'][key]
    display=renamed.get(code,key)
    if not display.lower().startswith(brand.lower()):display=brand+' '+display
    items[code]=dict(id=code,name=display,brand=brand,family=family,shade=shade,
        texture=edges['质地为'][key],image='/api/photo/'+code)
assert len(items)==65 and set(colors)=={r['family'] for r in items.values()}

def exclude(source):
    if source in ('L002','L041'):return {'L002','L041'}
    return {source}

def rank(scores,texture='',strict=False,method='D',source=None,limit=3,desc=None,beta=.20):
    if method not in list('ABCDEFGHI'):raise ValueError('未知方案')
    if method in 'FGHI':
        from colour import features
        if desc is None or not 0<=beta<=1:raise ValueError('缺少颜色特征或权重越界')
        catalog=features()['catalog']
    if texture and texture not in textures:raise ValueError('未知质地')
    if not scores or any(k not in colors or not math.isfinite(v) or v<0 for k,v in scores.items()):
        raise ValueError('无效色系分数')
    n={'A':1,'B':1,'C':3,'D':3,'E':9,'F':3,'G':3,'H':9,'I':9}[method]
    chosen=sorted(scores,key=lambda k:(-scores[k],k))[:n]
    choices={}
    for family in chosen:
        for shade in graph[family]:
            for code in graph[shade]:
                if code in exclude(source):continue
                p=items[code]
                assert p['family']==family and p['shade']==shade
                match=p['texture']==texture
                if texture and strict and not match:continue
                visual=float(scores[family])
                blend=bool(texture and not strict and method in 'BDEFGHI')
                delta=None;sim=None;basic=visual
                if method in 'FGHI':
                    delta=math.dist(desc['lab'],catalog[code]['lab'])
                    sim=math.exp(-delta/20)
                    if method=='I':basic=sim
                    elif method in 'GH':basic=(1-beta)*visual+beta*sim
                value=.75*basic+.25*int(match) if blend else basic
                choices[code]=dict(**p,visual=visual,value=value,match=match,delta=delta,similarity=sim,
                    path=[family,shade,p['name'],p['texture']])
    ordered=sorted(choices.values(),key=lambda x:(-x['value'],x['delta'] if method=='F' else 0,x['id']))
    return dict(method=method,count=len(ordered),families=chosen,results=ordered[:limit])

def oof():
    return {(r['划分'],r['id']):{k:float(r[k]) for k in colors} for r in read(VIS/'定位折外预测.csv')}
