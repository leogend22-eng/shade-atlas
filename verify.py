from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'期末项目/推荐增强'))
from app import paths
from check_api import main
from runtime import locate
from PIL import Image,ImageOps
import csv, time
main()
expected={r['样本']:(float(r['原x']),float(r['原y'])) for r in csv.DictReader((root/'定位复核.csv').open(encoding='utf-8-sig'))}
count=0
start=time.monotonic()
for code,p in paths.items():
    if not p.exists():continue
    with Image.open(p) as im:
        center=locate(ImageOps.exif_transpose(im).convert('RGB'))
    assert center==expected[code], (code,center,expected[code])
    count+=1
if (root/'含原图请勿公开.txt').exists():assert count==69
print('Local inference checks:',count,'elapsed:',round(time.monotonic()-start,2))
