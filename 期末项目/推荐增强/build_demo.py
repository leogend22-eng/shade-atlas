"""Export actual default ranking results as a self-contained offline walkthrough."""
import json
from pathlib import Path
from app import recommend
from swatches import swatch

here = Path(__file__).resolve().parent
samples = ['L030','L019','L058','L040']
textures = ['','丝绒','哑光','奶油','水光镜面']
data = {}
for sample in samples:
    records = {}
    for cloud in ['', 'replay']:
        for texture in textures:
            for strict in (False,True):
                r = recommend(None, file=None, sample=sample, texture=texture,
                    cloud=cloud, consent=False, strict=strict, text='', method='G', override='', point='')
                cards = [dict(color=swatch(p['id']), name=p['name'], texture=p['texture'],
                              path=p['path'], distance=round(p['delta'],1)) for p in r['results']]
                records['|'.join([cloud,texture,str(int(strict))])] = dict(
                    count=r['count'], scores=sorted(r['scores'].items(),key=lambda x:-x[1])[:3], cards=cards)
    data[sample] = dict(color=swatch(sample,True), records=records)
payload = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
html = (here/'demo.template').read_text('utf8').replace('/*DATA*/',payload)
(here.parents[1]/'双击体验.html').write_text(html,'utf8')
print('Offline cases:',sum(len(v['records']) for v in data.values()))

