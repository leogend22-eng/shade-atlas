from source import *
which={0:[13,14],4:[19,20],14:[73,74,79,80],20:[16,17],27:[10,11],28:[17,18],30:[5,6,15,16],31:[14,15],48:[9,10,11],70:[6,7,8,11,12,14,15,28,29],105:[5,6,11,12,16,17],106:[18,19],107:[10,11],113:[18,19],119:[5,6,7],120:[6,7,10,11],126:[6,7,8,18,19,20,21,22],139:[34,35]}
def fetch(row):
    i,j=row
    p=items[i]
    if j>=len(p['images']):return
    file=D/f'J{i:03}_{j:02}.jpg'
    if file.exists():return
    src=p['images'][j]['src']
    try:
        time.sleep(.65)
        data=get(src+('&' if '?' in src else '?')+'width=600')
        im=Image.open(io.BytesIO(data));im.verify()
        file.write_bytes(data)
    except Exception as ex:print(i,j,str(ex)[:50],flush=True)
if __name__=='__main__':
    if not (D/'joocyee.json').exists():(D/'joocyee.json').write_bytes(get('https://joocyee.com/products.json?limit=250'))
    items=load(D/'joocyee.json')['products']
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,[(i,j) for i in which for j in which[i]]))
