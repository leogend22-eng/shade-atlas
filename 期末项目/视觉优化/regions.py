"""Manual image-content review. Box coordinates are percentages of the EXIF-corrected frame."""
from pathlib import Path
from PIL import Image,ImageOps
import csv, hashlib, numpy as np
H=Path(__file__).resolve().parent
PH=H.parent/'阶段二'
SRC=H.parents[1]/'lipstick-kg/lipstick-kg'
def read(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(name,data):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0]);w.writeheader();w.writerows(data)
boxes=[
(30,44,44,87),(49,36,77,54),(10,55,49,81),(3,72,44,93),(15,33,54,61),
(10,26,60,57),(59,40,87,54),(31,28,90,69),(57,5,94,24),(9,77,49,93),
(16,29,52,47),(16,41,80,71),(54,8,96,32),(37,12,64,26),(19,18,65,59),
(14,34,74,72),(52,21,94,39),(55,26,95,55),(19,28,78,66),(10,25,91,73),
(53,72,95,96),(40,47,48,85),(59,26,88,38),(46,5,54,26),(26,56,73,85),
(54,63,96,87),(10,30,64,57),(62,37,85,51),(6,63,44,78),(10,30,88,65),
(3,51,45,77),(20,59,78,87),(18,34,64,57),(15,34,49,61),(15,34,51,60),
(11,26,60,57),(59,40,85,53),(37,21,95,72),(5,80,46,96),(9,29,91,69),
(36,18,81,43),(14,10,41,32),(3,11,46,38),(14,34,53,62),(60,14,93,33),
(10,52,38,66),(10,57,55,77),(10,30,62,54),(32,30,87,68),(54,63,96,91),
(27,21,89,56),(14,20,83,65),(44,7,52,27),(12,27,59,56),(60,38,84,51),
(10,13,36,28),(18,34,73,59),(5,16,46,39),(77,7,84,30),(10,25,89,69),
(5,54,43,68),(5,4,46,26),(19,34,65,55),(16,27,82,68),None,
(11,28,52,54),(10,37,38,54),(6,33,29,43),(58,8,83,20)]
proxy={1,22,24,53,59}
exclude={31,65}
issues={
1:'只有液体产品，细分浅奶茶与豆沙边界待核，无法确认商品名',
3:'图示13正橘色与豆沙色明显冲突，橘调候选，暂不改标',
4:'图示274羊绒奶茶，奶茶与豆沙边界待核',
7:'520图偏亮粉，细分粉豆沙需核实',9:'三色拼图，仅选第一行205；图文甜辣橘棕，豆沙归类存疑',
10:'图示奶茶描述，豆沙与奶茶边界待核',
11:'图示D05，表中DO5疑似字母O与数字0混用',
14:'图示01，表中西游珊瑚疑似西柚珊瑚笔误',16:'图示W03，表中W3，编号格式待统一',
20:'图示683 Cafe Mocha，登记MAC mocha，版本需核实',
22:'仅透明管，裸粉可见，型号无法从图中确认',23:'多位置试色，选右上手臂色带，未见色号',
24:'仅膏体，未见色号',25:'图示葡萄调，裸色与莓果边界待核',
31:'图片明确标注NARS Pin Up，与登记Morocco不符，排除局部实验',
32:'图示12透光桃茶，橘调与粉调边界待核',
35:'图示R608焦糖红棕，橘调与红棕待核',
38:'图示08焦糖奶茶，橘调与奶茶待核',39:'图示405，选左下唇部',
41:'图示NARS 888 DV水光玫瑰，登记名称不够具体，莓果与豆沙边界待核',
45:'图示306番茄红，与莓果分类存疑',46:'图示333，莓果与暖红边界待核',
47:'图示N37仙锋红，梅子色描述需核实',48:'图示L103红颜玉，画面偏暖，莓果标签待核',
51:'图示Dragon Girl，画面偏玫红，正红边界待核',53:'仅膏体，未见132字样，画面偏粉',
56:'图示103杏桃冻干，正红分类存疑',59:'仅膏体，未见58字样，偏深红棕',
61:'图中未确认MAC Marrakesh，需来源核验',63:'图示28野玫瑰，画面偏粉，红棕分类存疑',
65:'仅见SHELLWE MAKEUP包装，未见可用唇色或H16，商品与标签待核',
66:'图示C2157，登记C2517，编号冲突，颜色保留供敏感性分析',
67:'图示620，橘棕与红棕边界待核',69:'未见507编号，红棕与奶茶边界待核'}

def prepare():
    rows=read(PH/'manifest.csv')
    products={r['商品']:r for r in read(H.parent/'阶段一/商品底表.csv')}
    review=[];rois=[];full=[]
    assert len(rows)==len(boxes)==69
    for i,(r,box) in enumerate(zip(rows,boxes),1):
        p=products[r['商品']]
        im=ImageOps.exif_transpose(Image.open(SRC/r['路径'].replace(chr(92),'/'))).convert('RGB')
        assert hashlib.sha256(im.tobytes()).hexdigest()==r['pixel_id'] and p['大类']==r['色系']
        assert r['id']=='L%03d'%i
        full.append(im)
        if box:
            l,t,u,b=box
            assert 0<=l<u<=100 and 0<=t<b<=100
            crop=im.crop(tuple(round(v*d/100) for v,d in zip(box,im.size*2)))
            rois.append(np.array(crop.resize((224,224),Image.Resampling.BILINEAR)))
        kind='无可用色块' if not box else '包装内颜色或膏体' if i in proxy else '手臂试色' if i==23 else '唇部'
        review.append(dict(id=r['id'],商品=r['商品'],品牌=p['品牌'],细分色=p['细分色'],原标签=r['色系'],类型=kind,
            区域百分比=' '.join(map(str,box or [])),局部纳入=int(i not in exclude|{66}),
            复核=issues.get(i,'未见明显冲突，保留原标，未独立确认商品身份')))
    save('标签核查.csv',review)
    np.savez_compressed(H/'regions.npz',images=np.stack(rois),ids=[r['id'] for r in review if r['区域百分比']])
    return full,review
if __name__=='__main__':prepare()
