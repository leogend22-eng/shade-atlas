"""Local-only visual QC and weak-label manifest, frozen before model evaluation."""
from source import H,D,load
from PIL import Image,ImageOps
import csv,hashlib
# Fixed from product descriptions and inspection, never from model predictions.
S={0:('豆沙色','灰玫瑰木'),2:('红棕色','暖锈红'),3:('焦糖色','焦糖棕'),4:('红棕色','砖红'),5:('裸色系','柔米色'),6:('莓果色','深粉浆果'),7:('正红色','经典正红'),20:('豆沙色','玫瑰木'),34:('裸色系','柔和米色'),36:('西柚色','暖珊瑚近似'),37:('裸色系','棕裸色'),38:('正红色','中性深红'),39:('莓果色','洋红近似')}
# One region per original. Subject to background and makeup variation.
quad=(54,12,96,40)
J={
'000_14':('奶茶色',quad,'补训'),
'004_20':('焦糖色',quad,'补训'),
'014_74':('莓果色',quad,'补训'),
'014_80':('莓果色',quad,'留出'),
'027_11':('橘调色',(14,31,87,69),'补训'),
'028_18':('奶茶色',quad,'补训'),
'030_06':('橘调色',(64,49,80,61),'留出'),
'030_16':('焦糖色',(31,51,54,63),'留出'),
'031_15':('莓果色',(34,48,54,60),'补训'),
'048_10':('奶茶色',quad,'补训'),
'070_07':('奶茶色',quad,'留出'),
'070_12':('裸色系',quad,'补训'),
'070_15':('裸色系',quad,'留出'),
'070_29':('焦糖色',quad,'补训'),
'105_06':('奶茶色',(54,40,71,50),'留出'),
'105_17':('西柚色',(34,48,51,60),'补训'),
'106_19':('橘调色',quad,'补训'),
'107_11':('莓果色',(37,47,56,59),'留出'),
'113_19':('焦糖色',(19,38,79,72),'留出'),
'119_07':('豆沙色',quad,'补训'),
'120_07':('裸色系',(42,51,63,63),'补训'),
'126_20':('豆沙色',(32,37,57,49),'留出'),
'139_35':('西柚色',(32,46,53,58),'留出')}
def save(file,rows):
    with (H/file).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def cut(im,box):
    return im.crop(tuple(round(float(t)*d/100) for t,d in zip(box,im.size*2)))
def build():
    ps=load(D/'products.json');jp=load(D/'joocyee.json')['products']
    rows=[];hashes=set()
    for p in sorted(D.glob('*.jpg')):
        name=p.stem;i,j=map(int,name[1:].split('_'))
        if name[0]=='S':
            if i not in S:continue
            prod=ps[i]
            title=prod['title'];site='Lisa Eldridge';link='https://www.lisaeldridge.com/products/'+prod['handle']
            label,note=S[i]
            split='补训'
            box=(16,36,84,68) if i<8 else (16,34,84,65)
        else:
            if name[1:] not in J:continue
            prod=jp[i]
            candidates=[v for x in prod['images'][:j+1] for v in x['variant_ids']]
            v=next(v for v in prod['variants'] if v['id']==candidates[-1])
            site='JOOCYEE';title=prod['title']+' / '+v['title']
            note='官网变体名与相邻图目视核对'
            link='https://joocyee.com/products/'+prod['handle']+'?variant='+str(v['id'])
            label,box,split=J[name[1:]]
        box={'J030_06':(38,44,65,62),'J031_15':(43,45,63,55),'J105_17':(34,42,50,52),
             'J107_11':(39,46,62,55),'J120_07':(42,46,59,54),'J139_35':(28,46,58,59)}.get(name,box)
        im=ImageOps.exif_transpose(Image.open(p)).convert('RGB')
        if im.width<64 or im.height<64:raise ValueError(name)
        h=hashlib.sha256(im.tobytes()).hexdigest()
        assert h not in hashes
        hashes.add(h)
        url=prod['images'][j]['src']
        rows.append(dict(id=name,来源=site,产品=title,映射色系=label,依据=note,用途=split,框=' '.join(map(str,box)),页面=link,
            图片=url+('&' if '?' in url else '?')+'width=600',文件摘要=hashlib.sha256(p.read_bytes()).hexdigest(),
            像素摘要=h,许可='品牌官网公开展示，未核实再分发许可，仅本地研究'))
    for r in rows:
        assert all(r['用途']==a['用途'] for a in rows if a['产品']==r['产品'])
    save('外部试色清单.csv',rows)
    return rows
if __name__=='__main__':print(len(build()))
