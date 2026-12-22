"""Write the interactive offline course comparison from cross-validation tables."""
from external import H,save
import json,csv,numpy as np
def load(name):
    with (H/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
names=['本地','原提示整图','编号颜色细分','编号海报辅助','三提示投票','三提示频率校正','共识首选局部备选','补训','原提示校准加本地']
details=load('融合逐图.csv')
selected=[{k:r[k] for k in ['划分','id','标签']+names} for r in details]
assert len(selected)==276 and len(set((r['id'],r['划分']) for r in selected))==276
def hit(k,n):
    return np.array([r['标签'] in r[k].split('|')[:n] for r in selected],float).reshape(4,69)
summary=[]
for method in names:
    for n in [1,3]:
        a=hit(method,n)[:3].mean(0)
        d=a-hit('本地',n)[:3].mean(0)
        lo,hi=np.quantile(np.random.default_rng(42).choice(d,(20000,69)).mean(1),[.025,.975])
        summary.append(dict(方法=method,前几=n,平均=round(a.mean(),5),对本地差值=round(d.mean(),5),下限=round(lo,5),上限=round(hi,5)))
save('按图配对.csv',summary)
doc="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>色迹 · 三提示识别实验</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#faf7f5;color:#342729;font:15px/1.75 'Microsoft YaHei',sans-serif;max-width:1110px;padding:4vw}
header{font-weight:bold;color:#923651;letter-spacing:2px;border-bottom:1px solid #decfcd;padding-bottom:10px}
h1,h2{font-family:serif;line-height:1.35}h1{font-size:clamp(24px,4vw,40px)}h2{font-size:22px}p,small{color:#735957}b{color:#8c2242}
section{border:1px solid #eadfd9;background:white;border-radius:16px;margin:21px 0;padding:clamp(14px,2vw,26px)}
.row{display:grid;grid-template-columns:160px 1fr 125px;gap:12px;align-items:center;margin:10px 0;font-variant-numeric:tabular-nums}
.track{display:flex;background:#f4f0ed;border-radius:5px;overflow:hidden;height:19px}i,em{background:#96334e}em{background:#ebb7a0}
select{font:inherit;color:inherit;padding:6px;max-width:100%;background:white;border:1px solid #caafaa;border-radius:8px;margin:4px 6px 4px 0}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:8px 9px;white-space:nowrap;border-bottom:1px solid #ecdfdb}th{position:sticky;top:0;background:#fbf1ea}
.wrap{overflow:auto;max-height:530px}strong{color:#046351}output{display:block;margin:9px 0}
@media(max-width:620px){.row{grid-template-columns:1fr auto;gap:3px}.track{grid-area:2/1/3/3}}
</style>
<header>色迹　 /　 视觉识别改进　 ·　 离线分析</header>
<h1>让三次判断选出首选色系，用局部颜色补足备选</h1>
<p>三轮分层三折，首选命中率由 <b>28.99% 提高到 40.10%</b>，前三覆盖由 62.80% 提高到 70.05%。按品牌留出时，首选为 37.68%。同一批 69 张图多次用于筛选方法，还需要新样本验证。实用模式会拒绝低质量输入，下面的离线实验保留全部图片。</p>
<section><h2>九种方法在同一批图上的表现</h2>
<select id="scope" aria-label="评测划分"><option>三轮平均</option><option>42</option><option>2026</option><option>73</option><option>品牌</option></select>
<small>深红为首选命中，浅色为第二、三名补回。右侧依次为首选及前三覆盖率。</small>
<div id="bars"></div>
<p>三提示方案复用原整图预测，再加入颜色细分、海报辅助两次独立请求。海报辅助允许使用图片上已有的色名和商品知识。模型并没有三份独立的训练数据。仅原提示的训练折校准加本地方案在前三覆盖上更好，首选命中较少。</p></section>
<section><h2>逐张检查原标签和候选</h2>
<select id="split" aria-label="明细划分"><option>42</option><option>2026</option><option>73</option><option>品牌</option></select>
<select id="method" aria-label="对照方法"></select>
<select id="family" aria-label="原色系"><option>全部色系</option></select>
<select id="kind" aria-label="首选变化"><option>全部结果</option><option>挽回</option><option>退步</option><option>均错</option><option>均对</option></select>
<output id="counts"></output>
<div class="wrap"><table><thead><tr><th>样本</th><th>原标签</th><th>本地前三</th><th>对照前三</th><th>首选变化</th></tr></thead><tbody id="list"></tbody></table></div>
<p>绿色标出原标签。L065 没有可见试色，三次弃答后使用本地预测，种子 42 中恰好命中。不能把它算成千问独立答对。</p></section>
<section><h2>为什么没有直接换掉本地模型？</h2>
<p>从两个官网选出 57 张图片。按品牌的产品描述与照片做九类近似映射，47 张用于补训，另 10 张仅用于检查。等权加入 47 张后，原特征的三轮首选从 60/207 降至 49/207，前三从 130/207 增至 139/207。十张外部图的人工框首选从 1/10 增至 3/10，前三从 5/10 增至 8/10。这一小组无法衡量真实上传的自动定位效果。</p>
<p>原始 69 张的三次留出不等于 207 个独立样本。新方法在此批图片上做过探索与选择，不能保证适用于其他品牌或私人照片。网页只读取归档结果，不调用云端。</p></section>
<script>
const data=RECORDS,methods=METHODS,$=k=>document.getElementById(k)
const show={'本地':'纯本地','原提示整图':'千问原提示','编号颜色细分':'千问颜色细分','编号海报辅助':'千问海报辅助','三提示投票':'三提示投票','三提示频率校正':'三提示校正','共识首选局部备选':'三提示＋本地备选','补训':'外部等权补训','原提示校准加本地':'原提示校准＋本地'}
for (let m of methods.slice(1))$('method').add(new Option(show[m],m))
$('method').value='共识首选局部备选'
for (let c of new Set(data.map(d=>d.标签)))$('family').add(new Option(c,c))
const ok=(d,m,n=1)=>d[m].split('|').slice(0,n).includes(d.标签)
function draw(){
const g=data.filter(d=>$('scope').selectedIndex?d.划分===$('scope').value:d.划分!=='品牌'),pct=n=>(n/g.length*100).toFixed(2)+'%'
$('bars').innerHTML=methods.map(m=>{let a=g.filter(d=>ok(d,m)).length,b=g.filter(d=>ok(d,m,3)).length
return '<div class="row"><span>'+show[m]+'</span><div class="track"><i style="width:'+pct(a)+'"></i><em style="width:'+pct(b-a)+'"></em></div><span><b>'+pct(a)+'</b> / '+pct(b)+'</span></div>'}).join('')
let m=$('method').value,lines=[],count=0
for(let d of data){
if(d.划分!==$('split').value||($('family').selectedIndex&&$('family').value!==d.标签))continue
let a=ok(d,'本地'),b=ok(d,m),change=a===b?(a?'均对':'均错'):a?'退步':'挽回'
if($('kind').selectedIndex&&change!==$('kind').value)continue
let pred=k=>d[k].split('|').map(t=>t===d.标签?'<strong>'+t+'</strong>':t).join(' · ')||'未判定'
count+=Number(b)
lines.push('<tr><td>'+d.id+'</td><td>'+d.标签+'</td><td>'+pred('本地')+'</td><td>'+pred(m)+'</td><td>'+change+'</td></tr>')
}
$('counts').textContent='当前 '+lines.length+' 张，对照首选命中 '+count+' 张';$('list').innerHTML=lines.join('')
}
document.querySelectorAll('select').forEach(s=>s.onchange=draw);draw()
</script></html>"""
(H/'优化报告.html').write_text(doc.replace('RECORDS',json.dumps(selected,ensure_ascii=False)).replace('METHODS',json.dumps(names,ensure_ascii=False)),encoding='utf8')
