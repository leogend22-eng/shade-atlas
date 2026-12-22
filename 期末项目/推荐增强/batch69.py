"""Opt-in study on exactly the 69 frozen course photos. No credential persistence."""
import concurrent.futures as cf
import json,hashlib,threading,time,base64
from PIL import Image,ImageOps
from engine import BASE,PH,SRC,VIS,read,colors
import qwen

OUT=BASE/'评测69'
LOG=OUT/'观测.jsonl'
lock=threading.Lock()
stop=threading.Event()
state={'running':False,'notice':'尚未启动'}
prompt="""你是彩妆试色分类员。仅按主要试色的可见颜色分类。优先看唇部或手臂试色，其次看膏体；多色图看主展示色。忽略文字、品牌、外壳、肤色和背景。类别：正红色（鲜明中性红）、橘调色（明显橙红）、西柚色（清浅珊瑚粉橘）、红棕色（偏深棕红）、焦糖色（暖黄橙棕）、奶茶色（柔和米棕）、豆沙色（低饱和玫瑰粉棕）、莓果色（偏紫或冷调浆果红）、裸色系（近自然肤唇色）。只返回JSON对象，键 top3 的值是按可能性降序排列的三个不同类别全名。完全没有可判断的颜色才返回空数组。不要写解释。"""
def records():
    if not LOG.exists():return []
    return [json.loads(x) for x in LOG.read_text(encoding='utf8').splitlines() if x.strip()]

def prepare():
    manifest=read(PH/'manifest.csv')
    boxes={r['id']:list(map(float,r['自动框百分比'].split())) for r in read(VIS/'定位折外预测.csv') if r['划分']=='42'}
    if [r['id'] for r in manifest]!=[f'L{i:03}' for i in range(1,70)]:raise ValueError('清单异常')
    jobs=[]
    for r in manifest:
        p=(SRC/r['路径'].replace(chr(92),'/')).resolve()
        if not p.is_relative_to((SRC/'few_shot_cls/lip_fewshot').resolve()):raise ValueError('图片范围异常')
        with Image.open(p) as raw:
            im=ImageOps.exif_transpose(raw).convert('RGB')
        if hashlib.sha256(im.tobytes()).hexdigest()!=r['pixel_id']:raise ValueError('图像版本变化')
        for view,box in [('整图',[0,0,100,100]),('自动框',boxes[r['id']])]:
            uri=qwen.crop_url(im,box)
            sha=hashlib.sha256(base64.b64decode(uri.split(',')[1])).hexdigest()
            tag=hashlib.sha256((qwen.VISION+prompt+sha).encode()).hexdigest()
            jobs.append((view,r['id'],tag,uri))
    return sorted(jobs,key=lambda x:(x[0]!='整图',x[1]))

def reference_jobs(jobs):
    from engine import links,exclude
    import math
    # Two training examples per class closest to other training colors within that class.
    from colour import describe
    fold={r['id']:r['折'] for r in read(VIS/'定位折外预测.csv') if r['划分']=='42'}
    paths={r['id']:SRC/r['路径'].replace(chr(92),'/') for r in read(PH/'manifest.csv')}
    exemplars={}
    for r in links:
        if r['类型'] not in ('唇部','手臂试色') or not int(r['局部纳入']):continue
        code=r['id']
        with Image.open(paths[code]) as raw:im=ImageOps.exif_transpose(raw).convert('RGB')
        box=list(map(float,r['区域百分比'].split()))
        lab=describe(im,box)['lab']
        region=im.crop(tuple(round(n*d/100) for n,d in zip(box,im.size*2)))
        region=ImageOps.fit(region,(158,76),method=Image.Resampling.LANCZOS)
        exemplars[code]=(r['原标签'],lab,region)
    result=[];manifest={}
    for view,code,_,uri in jobs:
        if view!='整图':continue
        grid=Image.new('RGB',(504,504),'white')
        manifest[code]={}
        for i,name in enumerate(colors):
            bank=[k for k,(v,_,_) in exemplars.items() if k not in exclude(code) and fold[k]!=fold[code] and v==name]
            chosen=sorted(bank,key=lambda k:(sum(math.dist(exemplars[k][1],exemplars[j][1]) for j in bank),k))[:2]
            assert len(chosen)==2
            manifest[code][name]=chosen
            for b,k in enumerate(chosen):grid.paste(exemplars[k][2],(i%3*168+5,i//3*168+5+b*82))
        ref=qwen.crop_url(grid,[0,0,100,100])
        tag=hashlib.sha256((qwen.VISION+prompt+refprompt+ref+uri).encode()).hexdigest()
        result.append(('参考组',code,tag,(ref,uri)))
    (OUT/'参考图编号.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=1),encoding='utf8')
    return result

refprompt='第一张图为九宫格训练参考，每格有同类上下两张试色。从左到右逐行依次为'+'、'.join(colors)+'。请依据九宫格示例修正颜色边界，只分类第二张图，勿输出参考图的类别列表。'
def predict(job,key):
    view,code,tag,uri=job
    tokens={};start=time.monotonic();status='成功';ans=[]
    content=[{'type':'image_url','image_url':{'url':uri}},{'type':'text','text':'请输出 top3 JSON。'}]
    if view=='参考组':
        content=[{'type':'image_url','image_url':{'url':x}} for x in uri]+[{'type':'text','text':refprompt}]
    try:
        a=qwen.call(key,prompt,content,True,tokens).get('top3')
        if not isinstance(a,list) or len(a) not in (0,3) or any(t not in colors for t in a) or len(set(a))!=len(a):
            status='格式不符'
        elif not a:status='弃答'
        else:ans=a
    except qwen.Failure as e:status=str(e)
    except Exception:status='传输异常'
    return dict(id=code,view=view,tag=tag,model=qwen.VISION,top3=ans,status=status,
                usage=tokens,seconds=round(time.monotonic()-start,3),utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))

def worker(key,refs=False):
    try:
        jobs=prepare()
        OUT.mkdir(exist_ok=True)
        if refs:jobs=reference_jobs(jobs)
        prev=records()
        valid={r['tag'] for r in prev if r['status'] in ('成功','弃答')}&{j[2] for j in jobs}
        todo=[j for j in jobs if j[2] not in valid]
        cost=sum(r['usage'].get('estimate',.005) for r in prev)
        note='已完成';errors=0
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            while todo and not stop.is_set():
                if cost>=.72:note='累计估价达到保护线';break
                group=todo[:3];todo=todo[3:]
                for row in pool.map(lambda job:predict(job,key),group):
                    with LOG.open('a',encoding='utf8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
                    cost+=row['usage'].get('estimate',.005)
                    if row['status'] in ('成功','弃答'):
                        valid.add(row['tag']);errors=0
                    else:errors+=1
                    with lock:state.update(done=len(valid),estimate=round(cost,6),notice=row['status'])
                if errors>=3:note='连续失败，暂停。'+row['status'];break
                if todo:stop.wait(.35)
        with lock:state.update(notice='已停止' if stop.is_set() else note,done=len(valid))
    except Exception as e:
        with lock:state.update(notice='检查图片、目录或记录失败 '+type(e).__name__)
    finally:
        with lock:state.update(running=False)

