"""Additional closed-set photo-vs-poster ablation. No filenames, product lookup or course labels."""
import json,hashlib,threading,concurrent.futures,time
import batch69,qwen
from pathlib import Path
from engine import colors
H=Path(__file__).resolve().parent
P=H/'海报观测.jsonl'
common="""你是美妆编辑，为用户找相似唇色。判断口红本身，不把皮肤、牙齿、包装与背景当唇色。优先看上唇效果，其次手臂、膏体。多张拼图取主展示款或最突出的目标。按以下九类判定。裸色系包括接近原生唇色的自然淡粉、杏米、柔雾裸棕和裸玫瑰；只有灰奶咖与低饱和茶棕才选奶茶色。偏灰、干燥玫瑰或暗粉棕选豆沙色；鲜粉、冷玫红、梅紫、葡萄或浆果红选莓果色。正红色限没有明显橘、紫和棕调的鲜红或复古红。番茄红、暖红橙、南瓜、橙棕倾向橘调色；铁锈、砖红、深枫叶、棕红倾向红棕色；偏棕的摩卡、焦糖咖色才选焦糖色；仅明亮清浅的粉橙珊瑚才选西柚色。只返回 JSON，键 top3 是由最可能到次可能的三个不同的完整类别名称。如果完全看不到颜色应返回空数组。"""
rules={'颜色细分':'只根据图中可见的颜色判断，不利用海报文字、品牌、色号和产品记忆。','海报辅助':'可综合图片中清晰可见的色名说明、色号、产品知识与试色外观。如果文字不清楚不要编造。'}
def predict(job,key,numeric=True):
    mode,i,url=job
    prompt=common+rules[mode]
    if numeric:
        prompt=prompt.replace('三个不同的完整类别名称','三个不同的整数编号')+'编号表：'+','.join(f'{j+1}={k}' for j,k in enumerate(colors))+'。只能写整数，不能写色名。'
    usage={};status='成功';ans=[]
    body=[dict(type='image_url',image_url=dict(url=url)),dict(type='text',text='请输出 top3 JSON。')]
    try:
        a=qwen.call(key,prompt,body,True,usage).get('top3')
        if numeric and isinstance(a,list):
            a=[colors[int(z)-1] if str(z) in '123456789' and len(str(z))==1 else None for z in a]
        if not isinstance(a,list) or len(a) not in (0,3) or any(k not in colors for k in a) or len(set(a))!=len(a):
            status='格式异常'
        elif not a:status='弃答'
        else:ans=a
    except qwen.Failure as e:status=str(e)
    except Exception:status='接口异常'
    return dict(id=i,view=mode,top3=ans,status=status,usage=usage,model=qwen.VISION,
                fingerprint=hashlib.sha256((prompt+url).encode()).hexdigest(),utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
def rows(path=None):
    path=path or H/'编号观测.jsonl'
    return [json.loads(x) for x in path.read_text(encoding='utf8').splitlines()] if path.is_file() else []
def worker(key):
    try:
        imgs=[(i,u) for view,i,t,u in batch69.prepare() if view=='整图']
        assert len(imgs)==69
        done={(r['view'],r['id']) for r in rows() if r['status'] in ('成功','弃答')}
        cost=sum(r['usage'].get('estimate',.005) for r in rows())
        todo=[(mode,i,u) for mode in rules for i,u in imgs if (mode,i) not in done]
        failures=0
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for idx in range(0,len(todo),3):
                if cost>.5 or failures>=3 or cancel.is_set():break
                for r in pool.map(lambda job:predict(job,key),todo[idx:idx+3]):
                    with (H/'编号观测.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(r,ensure_ascii=False)+'\n')
                    cost+=r['usage'].get('estimate',.005)
                    failures=0 if r['status'] in ('成功','弃答') else failures+1
                cancel.wait(.45)
    finally:lock.release()

lock=threading.Lock()
cancel=threading.Event()
