"""Catalog uses reviewed crop boxes. Query descriptors must use automatic or user boxes."""
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import json
from functools import lru_cache
HERE=Path(__file__).resolve().parent

def describe(im,box):
    """D65 sRGB to Lab. Use a robust center of chromatic pixels, excluding highlights."""
    rect=tuple(round(v*d/100) for v,d in zip(box,im.size*2))
    patch=im.crop(rect).resize((72,72),Image.Resampling.BILINEAR)
    p=np.asarray(patch,dtype=np.float64).reshape(-1,3)/255
    lo,hi=p.min(1),p.max(1)
    keep=(p[:,0]>=p[:,1]*1.06)&(p[:,0]>p[:,2]*.94)&(hi-lo>.075)&(hi>.14)&(lo<.87)
    v=p[keep] if keep.any() else p
    v=np.where(v<.04045,v/12.92,((v+.055)/1.055)**2.4)
    xyz=v@np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.072175],[.0193339,.119192,.9503041]]).T
    xyz/=np.array([.95047,1,1.08883])
    d=6/29
    x,y,z=np.where(xyz>d**3,np.cbrt(xyz),xyz/(3*d*d)+4/29).T
    lab=np.column_stack((116*y-16,500*(x-y),200*(y-z)))
    return dict(lab=np.median(lab,axis=0).round(4).tolist(),coverage=round(float(keep.mean()),5),
                contrast=round(float(np.std(p.mean(1))),5))

def quality(d):
    return d['coverage']>=.12 and d['contrast']>=.012

@lru_cache(maxsize=1)
def features():
    return json.loads((HERE/'colours.json').read_text(encoding='utf8'))

def build():
    from engine import read,PH,VIS,SRC,lookup,items
    out={'catalog':{},'queries':{}}
    boxes=read(VIS/'定位折外预测.csv')
    for row in read(PH/'manifest.csv'):
        code=row['id']
        with Image.open(SRC/row['路径'].replace(chr(92),'/')) as pic:
            im=ImageOps.exif_transpose(pic).convert('RGB')
        if code in items:
            out['catalog'][code]=describe(im,list(map(float,lookup[code]['区域百分比'].split())))
        for rec in boxes:
            if rec['id']==code:
                out['queries'][rec['划分']+'_'+code]=describe(im,list(map(float,rec['自动框百分比'].split())))
    assert len(out['catalog'])==65 and len(out['queries'])==276
    (HERE/'colours.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':build()
