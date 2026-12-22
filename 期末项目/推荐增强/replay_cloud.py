"""Replay only the four recorded live observations. No API or credentials."""
from engine import BASE,VIS,read,rank,oof
from colour import features
from benchmark import write

def run():
    # Fixed display order. Empty string denotes abstention, not a network error.
    live={'L058':'奶茶色','L019':'','L030':'正红色','L040':''}
    truth={r['id']:r['真值'] for r in read(VIS/'定位折外预测.csv')}
    scores=oof()
    rows=[]
    for q,answer in live.items():
        s=scores['42',q]
        row={'样图':q,'课程原标签':truth[q],'千问实测':answer or '不确定'}
        for mode,beta in [('本地',0),('融合',.25)]:
            x={k:(1-beta)*v+beta*(k==answer) for k,v in s.items()} if answer else s
            result=rank(x,method='G',source=q,desc=features()['queries']['42_'+q])
            row[mode+'首选']=max(x,key=x.get)
            row[mode+'前三覆盖']=int(truth[q] in result['families'])
            row[mode+'候选数']=result['count']
            row[mode+'商品']=' / '.join(p['name'] for p in result['results'])
        rows.append(row)
    write('千问四图复算.csv',rows)
    print('Top1',*[sum(r[m+'首选']==r['课程原标签'] for r in rows) for m in ['本地','融合']])
    print('Top3',*[sum(r[m+'前三覆盖'] for r in rows) for m in ['本地','融合']])
if __name__=='__main__':run()
