from pathlib import Path
from PIL import Image
from urllib.request import Request,urlopen
from urllib.parse import quote
import csv,hashlib,io,time
H=Path(__file__).resolve().parent
def run():
    rows=list(csv.DictReader((H/'sources.csv').open(encoding='utf8')))
    for r in rows:
        name=r['file']
        key=hashlib.md5(name.encode(),usedforsecurity=False).hexdigest()
        url='https://upload.wikimedia.org/wikipedia/commons/'+key[0]+'/'+key[:2]+'/'+quote(name,safe='()')
        r['source']='https://commons.wikimedia.org/wiki/File:'+quote(name,safe='()')
        r.update(url=url,status='pending',sha256='',size='')
        p=H/(r['id']+'.jpg')
        try:
            if p.exists():data=p.read_bytes()
            else:
                with urlopen(Request(url,headers={'User-Agent':'CourseShadeStudy/1.0 (local educational validation)'}),timeout=12) as resp:
                    data=resp.read(16000000)
                time.sleep(1)
            im=Image.open(io.BytesIO(data));im.verify()
            if not p.exists():p.write_bytes(data)
            r.update(status='original',sha256=hashlib.sha256(data).hexdigest(),size=str(im.size))
        except Exception as exc:r['status']=str(exc)
        print(r['id'],r['status'],r['size'],flush=True)
    with (H/'来源与授权.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':run()
