"""Offline use of frozen observations. Stable class order throughout."""
from train import *
from engine import oof
from collections import Counter
from pool69 import evidence

def readcloud(path):
    rs=[json.loads(l) for l in (H/path).read_text(encoding='utf8').splitlines()]
    assert len(rs)==138 and len(set((r['view'],r['id']) for r in rs))==138
    assert all(set(r['usage'])=={'input','output','estimate'} and set(r['top3'])<=set(colors) for r in rs)
    return rs
def data():
    a=readcloud('海报观测.jsonl');b=readcloud('编号观测.jsonl')
    fees=[];z={}
    for name,rows in [('原提示',records()),('色名',a),('编号',b)]:
        for view in (['整图'] if name=='原提示' else ['颜色细分','海报辅助']):
            sub={r['id']:r for r in rows if r['view']==view}
            key=name+view
            z[key]=vec([sub[i] for i in ids])
            if name!='原提示':
                stats=Counter(r['status'] for r in sub.values())
                fees.append(dict(方案=key,调用数=len(sub),成功=stats['成功'],弃答=stats['弃答'],格式异常=stats['格式异常'],
                   输入=sum(r['usage']['input'] for r in sub.values()),输出=sum(r['usage']['output'] for r in sub.values()),
                   估算元=round(sum(r['usage']['estimate'] for r in sub.values()),6)))
    save('千问用量.csv',fees)
    return z
def norm(x):return x/np.maximum(x.sum(1,keepdims=True),1.e-10)
def run():
    cloud=data()
    local=np.load(H/'局部预测.npz')
    o=cloud['原提示整图'];a=cloud['编号颜色细分'];b=cloud['编号海报辅助']
    ensemble=norm(o+a+b)
    outputs=[];tags=[];diff=[];details=[];profile=[];cal={}
    def fit_bias(mask):
        return np.sqrt(norm((np.bincount(y[mask],minlength=9)+1)[None])/norm((ensemble[mask].sum(0)+1)[None]))[0]
    cal['new']=dict(zip(colors,fit_bias(np.ones(len(y),bool)).tolist()))
    for seed in ('42','2026','73','品牌'):
        source={r['id']:r for r in read(VIS/'定位折外预测.csv') if r['划分']==seed}
        f=np.array([int(source[i]['折']) for i in ids])
        z=np.array([[float(source[i][k]) for k in colors] for i in ids])
        more=local[seed+'_原特征1'];mix=local[seed+'_组合1']
        prior=np.array([np.bincount(y[f!=k],minlength=9)+1 for k in f])
        prior=norm(prior)
        methods={'本地':z,**cloud,'原先整图软融合':blend(z,o,.5),'补训':more,'补训与本地平均':(more+z)*.5,
            '细分融合':blend(z,a,.5),'海报融合':blend(z,b,.5),'补训海报融合':blend(more,b,.5),
            '色度补训海报融合':blend(mix,b,.5),'三提示投票':ensemble,
            '三提示加本地':blend(z,ensemble,.5),'三提示加补训':blend(more,ensemble,.5)}
        for name,x in [('本地',z),('补训',more),('原提示',o),('颜色细分',a),('海报',b),('三提示',ensemble)]:
            methods[name+'先验修正']=norm(x*prior)
            if name in ['本地','补训']:continue
            # Training-fold-only soft frequency correction. This may overcorrect rare classes.
            dist=np.array([x[f!=k].sum(0)+1 for k in f])
            corr=norm(x*np.sqrt(prior/norm(dist)))
            methods[name+'频率校正']=corr
            methods[name+'频率校正加本地']=blend(z,corr,.5)
            methods[name+'先验融合']=norm(blend(z,x,.50)*prior)
        for name,x in [('海报',b),('颜色细分',a),('原提示',o)]:
            e=evidence(x,y,f)
            methods[name+'校准']=e
            methods[name+'校准加本地']=blend(z,e,.5)
        if seed=='42':
            for i,k in enumerate(ids):cal[k]=dict(zip(colors,fit_bias(f!=f[i]).tolist()))
        # Anchor first to calibrated consensus, let local evidence contribute to two alternatives.
        top=methods['三提示频率校正']
        soft=blend(z,top,.50)
        anchored=soft.copy()
        for i,v in enumerate(top):
            if v.sum()>0:anchored[i,np.argmax(v)]=max(soft[i])+.001
        methods['共识首选局部备选']=norm(anchored)
        methods['海报弱融合']=blend(z,b,.25)
        for m,p in methods.items():
            r=order(p)
            for mask,desc in [(np.ones(69,bool),'全部69'),(sw,'试色61')]:
                outputs.append(dict(划分=seed,范围=desc,**metrics(m,r,mask)))
            if seed=='42':
                diff.append(pairs(order(z),r,m,'本地'))
                for i,k in enumerate(colors):
                    mask=y==i
                    profile.append(dict(方法=m,标签=k,样本=mask.sum(),首选正确=int((r[mask,0]==i).sum()),前三覆盖=int((r[mask]==i).any(1).sum())))
        for i,code in enumerate(ids):
            row=dict(划分=seed,id=code,标签=label(y[i]))
            for m,p in methods.items():row[m]='|'.join(label(j) for j in order(p)[i] if j!=-1)
            details.append(row)
    for m in methods:
        g=[r for r in outputs if r['方法']==m and r['范围']=='全部69']
        assert len(g)==4
        hit=sum(r['首选正确'] for r in g[:3]);top=sum(r['前三正确'] for r in g[:3])
        tags.append(dict(方法=m,首选42=g[0]['首选正确'],首选2026=g[1]['首选正确'],首选73=g[2]['首选正确'],
            平均首选=round(hit/207,5),平均前三=round(top/207,5),平均F1=round(np.mean([r['MacroF1'] for r in g[:3]]),5),
            品牌首选=g[3]['首选正确'],品牌前三=g[3]['前三正确']))
    (H/'偏差系数.json').write_text(json.dumps(cal,ensure_ascii=False),encoding='utf8')
    for name,t in [('融合汇总',tags),('融合逐图',details),('配对比较',diff),('各类',profile),('融合全表',outputs)]:save(name+'.csv',t)
if __name__=='__main__':run()
