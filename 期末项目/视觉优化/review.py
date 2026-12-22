from regions import *
from urllib.parse import quote
import json
rows=read(H/'标签核查.csv')
answers=read(H/'定位折外预测.csv')
inputs=read(PH/'manifest.csv')
for r,p in zip(rows,inputs):
    r['url']='../../lipstick-kg/lipstick-kg/'+quote(p['路径'].replace(chr(92),'/'))
    r['pred']=[{k:t[k] for k in ['划分','自动框百分比','首选','前三']} for t in answers if t['id']==r['id']]
    assert len(r['pred'])==4 and r['id']==p['id']
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>试色图核查 · 69 款</title>
<style>
*{box-sizing:border-box}body{background:#f7f5ef;color:#33272a;font:15px/1.6 'Microsoft Yahei',sans-serif;margin:auto;max-width:1440px;padding:4%}h1{font:600 36px serif}main{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(285px,1fr))}article{background:white;padding:16px;border:1px solid #e8e3de;border-radius:15px}figure{position:relative;margin:0;line-height:0}img{width:100%;border-radius:6px}i{position:absolute;border:2px solid #44fddb;box-shadow:0 0 0 1px #2348}i.box{border:2px dashed #ffeb43}small{color:#83646a}b{color:#963b52}nav{position:sticky;top:0;background:#f7f5effa;z-index:4;padding:13px 0;display:flex;gap:9px;align-items:center;flex-wrap:wrap}input,select{border:1px solid #ddd2ca;border-radius:9px;background:white;padding:10px}h3{margin:7px 0}p{margin:5px 0}a{color:inherit}</style>
<small>视觉识别实验　/　逐图复核</small><h1>试色图与原始标签</h1>
<p>青色实线为人工框，黄色虚线为该轮自动定位。点击图片打开原图。前三名来自留出预测，商品标签未在此页改写。</p>
<nav><input id="q" placeholder="编号、品牌或色系"><select id="seed"><option>42</option><option>2026</option><option>73</option><option>品牌</option></select>
<select id="filter"><option>全部图像</option><option>需核查</option><option>排除局部实验</option><option>前三未命中</option><option>只看实际试色</option></select><b id="count"></b></nav><main></main>
<script>let data=DATA;
let box=(s,c)=>{if(!s)return '';let [x,y,w,h]=s.split(' ').map(Number);return '<i class="'+c+'" style="left:'+x+'%;top:'+y+'%;width:'+(w-x)+'%;height:'+(h-y)+'%"></i>'}
function draw(){let cards=[];for(let r of data){let t=r.pred.find(p=>p.划分===document.querySelector('#seed').value), test=document.querySelector('#filter').selectedIndex;
if(![true,!r.复核.startsWith('未见明显'),!+r.局部纳入,!t.前三.split('|').includes(r.原标签),+r.局部纳入&&['唇部','手臂试色'].includes(r.类型)][test])continue;
if(![r.id,r.品牌,r.商品,r.原标签].join(' ').toLowerCase().includes(document.querySelector('#q').value.toLowerCase()))continue;
cards.push(`<article><figure><a href="${r.url}" target="_blank"><img loading="lazy" src="${r.url}">${box(r.区域百分比,'')}${box(t.自动框百分比,'box')}</a></figure><small>${r.id}　${r.类型}　${+r.局部纳入?'':'排除局部实验'}</small><h3>${r.商品}</h3><b>${r.原标签} · ${r.细分色}</b><p>预测　${t.前三.replaceAll('|',' / ')}</p><small>${r.复核}</small></article>`)}
document.querySelector('main').innerHTML=cards.join('');document.querySelector('#count').textContent=cards.length+' / 69'}
document.querySelector('nav').oninput=draw;draw()</script></html>"""
(H/'试色核查.html').write_text(html.replace('DATA',json.dumps(rows,ensure_ascii=False)),encoding='utf8')
