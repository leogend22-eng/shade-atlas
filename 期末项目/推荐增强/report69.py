"""Render an offline interactive report; no remote assets, pictures or cloud requests."""
import json
from batch69 import OUT,read
from engine import colors
rows=read(OUT/'逐图.csv')
assert len(rows)==69
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>色迹 · 69 张试色图实测</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:4vw;max-width:1160px;font:15px/1.65 "Microsoft YaHei",sans-serif;color:#35272a;background:#faf7f3}
h1,h2{font-family:serif;line-height:1.4;margin:14px 0}h1{font-size:clamp(24px,4vw,40px)}h2{font-size:22px}section{margin:26px 0;border:1px solid #e9ded8;border-radius:18px;padding:clamp(13px,2.6vw,28px);background:white}
small,p{color:#705e5d}b,.wine{color:#912a48}header{border-bottom:1px solid #dfd3cc;padding-bottom:12px;font-size:13px;letter-spacing:.13em}
label{display:inline-flex;align-items:center;flex-wrap:wrap;gap:5px;margin:4px 10px 4px 0}select{padding:7px;border:1px solid #d3c5bc;background:white;color:inherit;font:inherit;border-radius:8px;max-width:100%}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:10px;text-align:left;white-space:nowrap;border-bottom:1px solid #efe9e6}th{color:#675555;background:#fbf8f5;position:sticky;top:0}td small{display:block;font-size:11px}
.hit{color:#196958;font-weight:bold}.miss{color:#973451}.wrap{overflow:auto;max-height:580px}.line{display:grid;grid-template-columns:150px 1fr 124px;align-items:center;gap:14px;margin:14px 0;font-variant-numeric:tabular-nums}.track{display:flex;background:#f0ebea;height:20px;border-radius:4px;overflow:hidden}.track i{background:#903451}.track em{background:#e8b7a5}.hint{font-size:13px}.legend{display:inline-block;width:11px;height:11px;margin:0 5px 0 12px;background:#903451}.pill{background:#f9ecea;padding:3px 10px;border-radius:12px}summary{cursor:pointer;color:#903451}#n{display:block;margin:12px 0}
@media(max-width:630px){.line{grid-template-columns:1fr auto;gap:4px}.track{grid-area:2/1/3/3}td,th{padding:6px}body{font-size:14px}}
@media print{.wrap{overflow:visible;max-height:none}section{break-inside:avoid}tr{break-inside:avoid}body{padding:0}.track{print-color-adjust:exact}}
</style>
<header>色迹　 /　 视觉识别实验　 ·　 69 张图片　 /　 9 类　 /　 207 次千问调用</header>
<h1>融合改善了前三覆盖，首选仍难判断</h1>
<p>固定种子 42。纯本地和整图千问分别答对 22 张，但共同答对的只有 9 张。整图首选融合后，多找回了 5 张原本落在前三之外的图片。下列结果按原始色系标签计算，衡量色系识别，不代表商品推荐满意度。</p>
<section><h2>首选与前三覆盖</h2>
<label>样本范围<select id="scope"><option>全部 69 张</option><option>合格试色 61 张</option></select></label>
<span class="hint"><i class="legend"></i>首选正确<i class="legend" style="background:#e8b7a5"></i>第二、三名补回　　右侧为首选 / 前三</span>
<div id="plot"></div>
<details><summary>查看具体命中数与方法定义</summary>
<div id="counts"></div>
<p>本地用三折留出预测。整图千问独立判断九个色系，空答案按未命中计。首选融合把 25% 给千问第一名，其余 75% 沿用本地分数。软融合将千问前三名按 0.6、0.3、0.1 赋分，与本地各占一半。双视图将本地、整图千问、自动框千问三路平均，缺失时按先整图再选区的顺序回退。参考组每张附带同一训练折范围内的九宫格，作为额外对照。</p></details></section>
<section><h2>哪些照片改变了结论？</h2>
<label>与本地对比<select id="model"></select></label><label>原标签<select id="family"><option>全部</option></select></label>
<label>结果<select id="kind"><option>全部</option><option>首选挽回</option><option>首选退步</option><option>前三挽回</option><option>前三退步</option><option>双方首选都错</option><option>千问有弃答</option></select></label>
<output id="n"></output><div class="wrap"><table><thead><tr><th>编号</th><th>原标签</th><th>本地前三</th><th>对照前三</th><th>首选变化</th></tr></thead><tbody id="results"></tbody></table></div>
<small>绿色标出与原标签相同的预测。空答案显示为“未判定”。弃答筛选同时检查整图和自动框。</small></section>
<section><h2>实际使用时怎么选</h2>
<p>优先保留多个候选让用户确认。已有色系筛选器的用户可以先试整图软融合。只发送自动选区时，有 8 张千问无法判断。选区比整图少了周围的试色信息，也会放大定位误差。</p>
<p>两次调用的双视图方案比本地多答对 2 张。准确率差的配对重采样 95% 区间约为 −11.6 至 +17.4 个百分点。样本少，不能认定提升稳定。数据不含新品牌外部测试。</p>
<small>显示历史记录，不再发起调用。三组输入各 69 张，按请求用量估算约 ¥0.144。原始标签与图片存在已记录的争议，未根据本轮输出改标。</small></section>
<script>
const data=DATA69,colors=COLORS69,$=k=>document.getElementById(k)
const methods={'本地':'纯本地','千问整图':'纯千问 · 整图','整图首选融合25':'整图首选融合 25%','千问自动框':'千问 · 自动框','自动框首选融合25':'自动框首选融合 25%','整图前三软融合50':'整图前三软融合','双视图软融合':'双视图软融合','千问参考组':'千问 · 九宫格参考'}
for(const [k,v] of Object.entries(methods))if(k!=='本地')$('model').add(new Option(v,k))
for(const c of colors)$('family').add(new Option(c,c))
$('model').value='整图首选融合25'
function draw(){
const rows=data.filter(r=>!$('scope').selectedIndex||+r.试色纳入)
const hit=(r,k,n=1)=>r[k].split('|').slice(0,n).includes(r.原标签)
const pct=x=>(x/rows.length*100).toFixed(1)+'%'
let bars='',detail=''
for(const [k,v] of Object.entries(methods)){
 let a=rows.filter(r=>hit(r,k)).length,b=rows.filter(r=>hit(r,k,3)).length
 bars+='<div class="line"><span>'+v+'</span><div class="track"><i style="width:'+pct(a)+'"></i><em style="width:'+pct(b-a)+'"></em></div><span><b>'+pct(a)+'</b> / '+pct(b)+'</span></div>'
 detail+=v+'　'+a+' / '+b+' 张<br>'
}
$('plot').innerHTML=bars;$('counts').innerHTML=detail
let lines=[],k=$('model').value
for(let r of rows){
 let a=hit(r,'本地'),b=hit(r,k),x=hit(r,'本地',3),y=hit(r,k,3)
 if($('family').selectedIndex&&r.原标签!==$('family').value)continue
 if(![true,!a&&b,a&&!b,!x&&y,x&&!y,!a&&!b,r.整图状态==='弃答'||r.自动框状态==='弃答'][$('kind').selectedIndex])continue
 let pred=m=>r[m]?r[m].split('|').map(t=>t===r.原标签?'<strong class="hit">'+t+'</strong>':t).join(' · '):'未判定'
 lines.push('<tr><td>'+r.id+'<small>'+r.类型+'</small></td><td>'+r.原标签+'</td><td>'+pred('本地')+'</td><td>'+pred(k)+'</td><td>'+(a===b?(a?'均正确':'均未中'):b?'<b class="hit">挽回</b>':'<b>退步</b>')+'</td></tr>')
}
$('n').textContent='筛选出 '+lines.length+' / '+rows.length+' 张';$('results').innerHTML=lines.join('')
}
document.querySelectorAll('select').forEach(e=>e.onchange=draw);draw()
</script></html>"""
def js(obj):return json.dumps(obj,ensure_ascii=False).replace('<','\\u003c')
(OUT/'识别对比.html').write_text(html.replace('DATA69',js(rows)).replace('COLORS69',js(colors)),encoding='utf8')
