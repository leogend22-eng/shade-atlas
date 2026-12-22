"""Score one or more completed independent CSV exports without mixing in proxy grades."""
from benchmark import *
from itertools import combinations
from collections import Counter

def agreement(exports):
    """Compare the same image pairs, excluding NA only for the two raters involved."""
    out=[]
    for a,b in combinations(exports,2):
        def index(rows):
            return {(r['query'],r['texture'],r['candidate']):r['grade'] for r in rows}
        left,right=index(a),index(b)
        assert left.keys()==right.keys()
        pairs=[(int(v),int(right[k])) for k,v in left.items() if 'NA' not in (v,right[k])]
        n=len(pairs)
        x,y=Counter(i for i,j in pairs),Counter(j for i,j in pairs)
        observed=sum(abs(i-j) for i,j in pairs)
        expected=sum(abs(i-j)*x[i]*y[j] for i in x for j in y)
        out.append(dict(reviewer1=a[0]['reviewer'],reviewer2=b[0]['reviewer'],
                        comparable=n,excluded_na=len(left)-n,
                        exact=round(sum(i==j for i,j in pairs)/n,5) if n else 'NA',
                        extreme=sum(abs(i-j)==2 for i,j in pairs),
                        linear_kappa=round(1-observed*n/expected,5) if expected else 'NA'))
    return out
def evaluate_file(rows):
    reviewers={r['reviewer'] for r in rows}
    if len(reviewers)!=1:raise ValueError('每个文件必须只含一位评审')
    person=reviewers.pop()
    if not person.isascii() or not person.replace('_','').replace('-','').isalnum() or person[0] in '-=':
        raise ValueError('评审编号应以字母或数字开头')
    pool=read(BASE/'盲评清单.csv')
    key=lambda r:(r['query'],r['texture'],r['candidate'])
    if len(rows)!=len(pool) or set(map(key,rows))!=set(map(key,pool)):
        raise ValueError('导出内容与当前清单不匹配，检查是否缺行、重复或更换了题库')
    if any(r['grade'] not in ('0','1','2','NA') for r in rows):
        raise ValueError('请完成全部题目，不确定的可选无法判断')
    by={}
    for r in rows:by.setdefault((r['query'],r['texture']),{})[r['candidate']]=r['grade']
    raw=[];excluded=[]
    for pair,grades in by.items():
        if 'NA' in grades.values() or not any(int(x)>0 for x in grades.values()):
            excluded.append(pair)
    for r in read(BASE/'推荐逐条.csv'):
        pair=r['query'],r['texture']
        if not pair[1] or pair in excluded:continue
        grades=by[pair]
        vals=[int(grades[i]) for i in r['result'].split()]
        truth=sorted(map(int,grades.values()),reverse=True)
        raw.append(dict(reviewer=person,query=pair[0],split=r['split'],method=r['method'],
                        hit=int(any(vals)),pool_recall=sum(x>0 for x in vals)/sum(x>0 for x in truth),
                        ndcg=dcg(vals)/dcg(truth)))
    if not raw:raise ValueError('没有完整且包含正例的查询，请先复核无法判断项和无匹配组')
    result=[]
    for scope in ('分层三轮','品牌'):
        for method in 'ABCDEFGHI':
            group=[r for r in raw if r['method']==method and (r['split']=='品牌')==(scope=='品牌')]
            result.append(dict(reviewer=person,scope=scope,method=method,queries=len(by)-len(excluded),excluded=len(excluded),
                          **{k:round(mean(x[k] for x in group),5) for k in ('hit','pool_recall','ndcg')}))
    return raw,result

if __name__=='__main__':
    if not sys.argv[1:]:raise SystemExit('用法：python score_ratings.py R01_ratings.csv [R02_ratings.csv ...]')
    all_rows=[];summary=[];seen=set();exports=[]
    for filename in sys.argv[1:]:
        records=read(filename)
        raw,s=evaluate_file(records)
        exports.append(records)
        if s[0]['reviewer'] in seen:raise ValueError('评审编号重复')
        seen.add(s[0]['reviewer']);all_rows.extend(raw);summary.extend(s)
    write('独立评价逐条.csv',all_rows);write('独立评价汇总.csv',summary)
    if len(exports)>1:write('评审一致性.csv',agreement(exports))
