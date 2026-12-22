"""Local-first course demo with explicit per-request cloud opt-in."""
import qwen
import batch69
import fusion69
from fastapi import Request, Response
from swatches import card
from starlette.middleware.trustedhost import TrustedHostMiddleware
import hashlib,io
from runtime import analyze
from colour import quality,features
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.responses import FileResponse
from PIL import Image,ImageOps,UnidentifiedImageError
from engine import *
app=FastAPI(title='色迹 · 口红色系检索')
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','[::1]'])

def credential(request):
    if request.headers.get('origin')!='http://'+request.headers.get('host',''):
        raise HTTPException(403,'请从本机页面发起请求')
    value=request.headers.get('authorization','')
    return value[7:] if value.startswith('Bearer ') else ''

@app.post('/api/test-key')
def test_key(request:Request):
    try:
        if qwen.call(credential(request),'仅输出 JSON 对象 {"ok":true}','测试连接').get('ok') is not True:
            raise qwen.Failure('返回格式异常')
        return {'message':'Qwen-Plus 连接成功'}
    except qwen.Failure as e:raise HTTPException(422,str(e)) from None
paths={r['id']:SRC/r['路径'].replace(chr(92),'/') for r in read(PH/'manifest.csv')}
photos={r['pixel_id']:r['id'] for r in read(PH/'manifest.csv')}
saved={r['id']:r for r in read(VIS/'定位折外预测.csv') if r['划分']=='42'}

@app.get('/')
def root():return FileResponse(BASE/'index.html')

@app.get('/api/photo/{code}')
def photo(code:str,query:bool=False):
    if code not in paths:raise HTTPException(404,'未知样本编号')
    if paths[code].is_file():
        return FileResponse(paths[code],media_type='image/jpeg')
    return Response(card(code,query),media_type='image/svg+xml')

@app.get('/api/results')
def metrics():return read(BASE/'推荐汇总.csv')

@app.get('/api/study')
def study():
    return FileResponse(batch69.OUT/'识别对比.html')

@app.get('/api/optimization')
def optimization():return FileResponse(fusion69.DIR/'优化报告.html')

def parse(text):
    text=text.strip()
    if not text:return '',False
    if any(t in text for t in ['不要','排除','不想','不喜欢','不能','不是','除了','别选','不需要']):
        raise HTTPException(422,'暂不处理否定偏好，请直接选择想要的质地。')
    hits=[k for k,words in {'哑光':['哑光','雾面','哑面'],'丝绒':['丝绒','绒感'],'水光镜面':['水光','镜面','水亮'],'奶油':['奶油']}.items() if any(w in text for w in words)]
    if len(hits)!=1:raise HTTPException(422,'请指定一种质地，例如“偏好哑光”或“必须是水光”。')
    return hits[0],any(x in text for x in ['必须','只要','限定','只接受','只选'])

@app.post('/api/recommend')
def recommend(request:Request,file:UploadFile|None=File(None),sample:str=Form(''),texture:str=Form(''),
              cloud:str=Form(''),consent:bool=Form(False),
              strict:bool=Form(False),text:str=Form(''),method:str=Form('G'),override:str=Form(''),point:str=Form('')):
    if cloud not in ('','text','vision','full','triple','replay') or len(text)>160:raise HTTPException(422,'请检查输入条件')
    if cloud in ('full','triple','replay') and text.strip():raise HTTPException(422,'整图分类不解析文字，请用质地按钮。')
    if cloud in ('vision','full','triple') and (not consent or override):
        raise HTTPException(422,'请取消手选色系并确认发送裁剪图')
    if not cloud and text.strip():
        pref,hard=parse(text)
        if texture and pref!=texture:raise HTTPException(422,'文字和选项中的质地不一致。')
        texture=pref;strict=strict or hard
    if texture and texture not in textures or method not in list('ABCDEFGHI') or override and override not in colors:
        raise HTTPException(422,'请检查筛选选项。')
    if file:
        raw=file.file.read(12*1024*1024+1)
        if len(raw)>12*1024*1024:raise HTTPException(413,'图片请小于 12 MB。')
        try:
            opened=Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP'])
            if not (32<=min(opened.size) and max(opened.size)<=10000 and opened.width*opened.height<=20000000):
                raise HTTPException(422,'请使用短边至少32像素且不超过2000万像素的图片。')
            im=ImageOps.exif_transpose(opened).convert('RGB')
        except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
            raise HTTPException(422,'无法读取，请上传有效的 JPG、PNG 或 WebP。')
        sample=photos.get(hashlib.sha256(im.tobytes()).hexdigest(),'')
    elif sample not in saved:raise HTTPException(422,'请先上传图片或选择示例。')
    center=False
    if point:
        try:
            x,y=map(float,point.split(','))
            if not (0<=x<=100 and 0<=y<=100):raise ValueError
        except ValueError:raise HTTPException(422,'选区坐标无效')
        if not file:
            if not paths[sample].is_file():raise HTTPException(404,'缺少本地原图，无法手动选区。')
            im=ImageOps.exif_transpose(Image.open(paths[sample])).convert('RGB')
        s,box,desc=analyze(im,(x,y))
    elif sample:
        row=saved[sample]
        s={k:float(row[k]) for k in colors}
        box=list(map(float,row['自动框百分比'].split()))
        desc=features()['queries']['42_'+sample]
    else:
        try:
            s,box,desc=analyze(im)
        except (ImportError, OSError, RuntimeError, EOFError):
            center=True
            s,box,desc=analyze(im,(50,50))
    warning='当前使用中心区域取色，请点击唇部校正白框。' if center else ''
    if not quality(desc) or sample=='L065':
        if not override:raise HTTPException(422,'缺少有效试色，请点击图片中的唇色区域，或手动指定色系。')
        if method in 'FGHI':method='D'
        warning='色块质量不足，已改用手选色系，不计算局部色差。'
    elif sample in skip:warning='原图商品身份存疑，请复核色系。'
    elif max(s.values())<.25 and not override:warning='候选分数接近，请检查白框位置或手动确认色系。'
    actual={override:1.} if override else s
    notes=[];prefs=None;usage={};mixed=None
    if cloud=='replay':
        if not sample or override or point:raise HTTPException(422,'仅可回放未修改的课程原图，请恢复自动定位和自动色系。')
        actual,notes=fusion69.apply(sample,s,usage)
        s=actual
        notes.insert(0,'课程回放 · 未请求云端')
    elif cloud:
        key=credential(request)
        try:
            image=None
            if cloud in ('vision','full','triple'):
                if not file:
                    if not paths[sample].is_file():raise qwen.Failure('缺少本地原图')
                    im=ImageOps.exif_transpose(Image.open(paths[sample])).convert('RGB')
                image=qwen.crop_url(im,box if cloud=='vision' else [0,0,100,100])
            if cloud=='triple':
                actual,notes=fusion69.apply(sample,s,usage,key,image)
                s=actual
                prefs=dict(family='',texture='',skin='',scene='',avoid=[],strict=False)
            elif cloud=='full':
                obs=batch69.predict(('整图','','',image),key)
                usage=obs['usage']
                if obs['status'] not in ('成功','弃答'):raise qwen.Failure(obs['status'])
                choices=obs['top3']
                prefs=dict(family=choices[0] if choices else '',texture='',skin='',scene='',avoid=[],strict=False)
            else:prefs=qwen.interpret(key,text.strip(),image,usage)
            if strict and texture and (prefs['texture'] not in ('',texture) or texture in prefs['avoid']):
                raise HTTPException(422,'文字偏好与锁定质地冲突，请调整后重试。')
            texture=prefs['texture'] or texture
            if texture in prefs['avoid']:texture=''
            strict=strict or prefs['strict']
            if cloud=='full' and prefs['family']:
                prior=dict(zip(choices,[.6,.3,.1]))
                mixed={k:.5*v+.5*prior.get(k,0) for k,v in s.items()}
                notes.extend(['整图前三为'+'、'.join(choices),'仅供参考，颜色排序沿用本地分数'])
            elif prefs['family']:
                mixed={k:.75*v+.25*(k==prefs['family']) for k,v in s.items()}
                notes.append('选区判断为'+prefs['family'])
            elif image and cloud!='triple':notes.append('图片判断不确定，沿用本地色系')
            if texture:notes.append(('限定' if strict else '偏好')+texture)
        except qwen.Failure as e:
            notes=['千问不可用（'+str(e)+'），已回退本地']
            if text.strip():
                try:
                    t,hard=parse(text)
                    if not (strict and texture and texture!=t):texture=t;strict=strict or hard
                    else:notes.append('已保留锁定质地')
                except HTTPException:notes.append('文字未应用，请手选条件')
    r=rank(actual,texture,strict,method,sample,desc=desc,limit=100 if prefs else 3)
    if mixed:
        alt=rank(mixed,texture,strict,method,sample,desc=desc,limit=100)
        desc_mode='整图前三软融合，千问占 50%' if cloud=='full' else '实验融合，千问占 25%'
        alt.update(scores=mixed,notes=[n for n in notes if not n.startswith('仅供参考')]+[desc_mode]+qwen.refine(alt,prefs))
        r['alternate']=alt
        notes.append('仅供参考，颜色排序沿用本地分数')
    if prefs:notes.extend(qwen.refine(r,prefs))
    if prefs and not notes:notes.append('没有识别出可用条件，沿用本地排序')
    r.update(cloud=cloud if prefs else '',notes=notes,usage=usage)
    return dict(**r,swatch=bool(sample and not file and not paths[sample].is_file()),
                source=sample,scores=s,box=box,texture=texture,strict=strict,override=override,
                mode='三提示 · 历史回放' if cloud=='replay' else '三提示 · 实时融合' if cloud=='triple' and prefs else '手动选区 · 演示模型' if point else '折外预测 · 排除原商品' if sample else '中心取色 · 可点击调整' if center else '本地模型 · 自动定位',
                warning=warning)

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8765)
