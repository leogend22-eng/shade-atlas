"""Blind pooled relevance review, distinct from automatic reference scores."""
from engine import *
import random
from urllib.parse import quote
from benchmark import write
def run():
    rng=random.Random(42)
    queries=read(BASE/'references.csv')
    log=read(BASE/'推荐逐条.csv')
    paths={r['id']:'../../lipstick-kg/lipstick-kg/'+quote(r['路径'].replace(chr(92),'/')) for r in read(PH/'manifest.csv')}
    pool=[]
    for row in queries:
        q=row['query'];tex=row['偏好']
        included={k for r in log if r['query']==q and r['texture']==tex for k in r['result'].split()}
        others=sorted(set(items)-included-exclude(q))
        codes=sorted(included)+rng.sample(others,2)
        rng.shuffle(codes)
        for c in codes:
            assert c not in exclude(q)
            pool.append(dict(query=q,texture=tex,candidate=c,actual=items[c]['texture'],left=paths[q],right=paths[c]))
    write('盲评清单.csv',pool)
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>相似款独立评分</title>
<style>body{margin:3% auto;padding:14px;max-width:900px;background:#faf7f2;font:16px/1.7 sans-serif;color:#42282e}section{display:flex;gap:15px}article{flex:1;background:white;border-radius:15px;padding:14px;min-width:0}img{width:100%;height:clamp(180px,36vw,345px);object-fit:contain}button,input{font:inherit;padding:9px 12px;border:1px solid #cebfbd;border-radius:9px;background:white;margin:4px 0}button{cursor:pointer}button.on,button:hover{background:#87354e;color:white}p{color:#755f64}progress{width:100%;accent-color:#87354e}h1{font-size:25px;margin:0}b{color:#87354e}</style>
<h1>相似款独立评分</h1><p>看左侧试色，判断右侧商品是否符合颜色和质地需求。2 分表示相近且符合，1 分表示颜色相邻且符合，0 分表示不相关或质地不符。证据不足选“无法判断”。不显示算法、预测色系和排名。</p>
<label>匿名编号 <input id="reviewer" maxlength="20" value="R01"></label>　<span id="status"></span>
<progress id="progress"></progress><section><article>想找相似色 · 偏好 <b id="need"></b><img id="a" alt="查询图"></article><article>候选 · 质地 <b id="actual"></b><img id="b" alt="候选图"></article></section>
<p id="missing" hidden>缺少评审原图，当前题已暂停评分。请按根目录 README 补齐获授权的照片，或打开双击体验.html 浏览推荐。</p><div id="rates"></div><button id="back">上一条</button> <button id="next">下一条</button> <button id="blank">下一条未评</button> <button id="download">导出评分 CSV</button>
<p>在本机浏览器自动暂存，换评审人请改匿名编号。请定期导出，每位评审单独保存。没有上传功能。图像标有商品文字，评审仅隐藏算法信息。</p>
<script>const data=POOL, el=k=>document.getElementById(k);let n=0,rates={},name=''
function load(){name=el('reviewer').value.replace(/[^a-zA-Z0-9_-]/g,'')||'R01';el('reviewer').value=name;rates=JSON.parse(localStorage.getItem('lip_v2_350_'+name)||'{}');n=Math.max(0,data.findIndex((_,i)=>rates[i]===undefined));draw()}
function ready(){
 const images=[el('a'),el('b')]
 const ok=images.every(im=>im.complete&&im.naturalWidth)
 for(let b of el('rates').children)b.disabled=!ok
 for(let im of images)im.hidden=!im.naturalWidth
 el('missing').hidden=!images.some(im=>im.complete&&!im.naturalWidth)
}
for(let id of ['a','b'])el(id).onload=el(id).onerror=ready
function draw(){let row=data[n];el('a').src=row.left;el('b').src=row.right;ready();el('need').textContent=row.texture;el('actual').textContent=row.actual;el('status').textContent='第 '+(n+1)+' / '+data.length+' 条，已评 '+Object.keys(rates).length;el('progress').max=data.length;el('progress').value=Object.keys(rates).length;for(let b of el('rates').children)b.classList.toggle('on',b.value===rates[n])}
for(let [v,t] of [['0','0 不符'],['1','1 相邻'],['2','2 相近'],['NA','无法判断']]){let b=document.createElement('button');b.value=v;b.textContent=t;b.onclick=()=>{rates[n]=v;localStorage.setItem('lip_v2_350_'+name,JSON.stringify(rates));n=Math.min(data.length-1,n+1);draw()};el('rates').append(b)}
el('reviewer').onchange=load;el('next').onclick=()=>{n=Math.min(n+1,data.length-1);draw()};el('back').onclick=()=>{n=Math.max(0,n-1);draw()};el('blank').onclick=()=>{let i=data.findIndex((_,i)=>rates[i]===undefined);if(i>=0)n=i;draw()}
el('download').onclick=()=>{let csv=['reviewer,query,texture,candidate,grade',...data.map((r,i)=>[name,r.query,r.texture,r.candidate,rates[i]??''].join(','))].join('\\r\\n');let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\\uFEFF',csv],{type:'text/csv'}));a.download=name+'_ratings.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
load()</script></html>"""
    (BASE/'独立评分.html').write_text(html.replace('POOL',json.dumps(pool,ensure_ascii=False)),encoding='utf8')
    print(len(pool),'pairs',len(set(r['query'] for r in pool)),'queries')
if __name__=='__main__':run()
