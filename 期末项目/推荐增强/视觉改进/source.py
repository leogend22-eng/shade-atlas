from pathlib import Path
import urllib.request as net
from concurrent.futures import ThreadPoolExecutor
import json,re,time,html,sys,hashlib,io
from PIL import Image
H=Path(__file__).resolve().parent
D=H/'本机素材'
D.mkdir(exist_ok=True)
def get(url):
    if not url.startswith(('https://www.lisaeldridge.com/','https://cdn.shopify.com/','https://joocyee.com/')):raise ValueError(url)
    with net.urlopen(net.Request(url,headers={'User-Agent':'LipColor-CourseProject/1.0'}),timeout=15) as res:
        return res.read(12000000)
def collect(item):
    i,p=item
    if p['product_type'] not in ('Velveteen Liquid Lip','Velvet','Luxuriously Lucent','Insanely Saturated','Rouge Experience Lipstick','Baume Embrace','Gloss Embrace','Velatura Balm'):return
    path=D/f'M{i:03}.json'
    if path.exists():return
    try:
        time.sleep(.45)
        url='https://www.lisaeldridge.com/products/'+p['handle']
        a=get(url).decode()
        match=re.search(r'<meta name="description" content="([^"]+)"',a)
        desc=html.unescape(match[1]) if match else ''
        imgs=[]
        for img in re.findall('<img [^>]*>',a.replace('\n',' ')):
            alt=re.search(r'\balt="([^"]*)"',img)
            if not alt:continue
            for j,im in enumerate(p['images']):
                if im['src'].split('?')[0].split('/')[-1] in img and alt[1]:
                    imgs.append((j,html.unescape(alt[1])))
        path.write_text(json.dumps(dict(i=i,url=url,desc=desc,title=p['title'],imgs=dict(imgs)),ensure_ascii=False),encoding='utf8')
    except Exception as e:print('page',i,str(e)[:60],flush=True)
def load(path):return json.loads(path.read_text(encoding='utf8'))
def media(item):
    i,p=item
    path=D/f'M{i:03}.json'
    if not path.exists():return
    r=load(path)
    if r.get('media'):return
    try:
        time.sleep(.45)
        imgs=json.loads(get(r['url']+'.js'))['media']
        r['imgs']={str(j):a.get('alt') or '' for j,im in enumerate(p['images']) for a in imgs if a.get('src','').split('?')[0]==im['src'].split('?')[0]}
        r['media']=True
        path.write_text(json.dumps(r,ensure_ascii=False),encoding='utf8')
    except Exception as ex: print(i,str(ex)[:40])
def show():
    for path in sorted(D.glob('M*.json')):
        r=load(path);p=ps[r['i']]
        seen=[j for j,alt in r['imgs'].items() if re.search('close.?up|on lips|applied to lips|lip shot',alt,re.I)]
        print(r['i'],r['title'].split(' (')[0],','.join(seen[:4]) or '-',r['desc'][:175])
def download(row):
    i,j=row;path=D/f'S{i:03}_{j}.jpg'
    if path.exists():return
    url=ps[i]['images'][j]['src']
    try:
        time.sleep(.45)
        data=get(url+('&' if '?' in url else '?')+'width=600')
        im=Image.open(io.BytesIO(data));im.verify()
        path.write_bytes(data)
    except Exception as e: print('img',i,j,str(e)[:55],flush=True)
if __name__=='__main__':
    if not (D/'products.json').exists():(D/'products.json').write_bytes(get('https://www.lisaeldridge.com/collections/lips/products.json?limit=250'))
    ps=load(D/'products.json')
    if sys.argv[1]=='show':show()
    if sys.argv[1]=='pages':
        with ThreadPoolExecutor(3) as pool:list(pool.map(collect,enumerate(ps)))
    if sys.argv[1]=='media':
        with ThreadPoolExecutor(3) as pool:list(pool.map(media,enumerate(ps)))
    if sys.argv[1]=='pics':
        with ThreadPoolExecutor(3) as pool:list(pool.map(download,load(H/'图片位置.json')))
