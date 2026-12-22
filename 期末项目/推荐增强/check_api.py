"""Cross-check the local HTTP service against saved out-of-fold rankings."""
from engine import BASE,read,exclude
from urllib.request import build_opener,ProxyHandler
from urllib.parse import urlencode
from urllib.error import HTTPError
import uvicorn,threading,time,json,socket

def main():
    from app import app,paths
    http=build_opener(ProxyHandler({}))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        root='http://127.0.0.1:%d/api/'%sock.getsockname()[1]
        def post(**params):
            with http.open(root+'recommend',urlencode(params).encode(),timeout=15) as r:
                return json.load(r)
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        t=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        t.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.05)
            assert server.started
            checked=0
            for r in read(BASE/'推荐逐条.csv'):
                if r['split']!='42':continue
                q=r['query']
                a=post(sample=q,texture=r['texture'],method=r['method'])
                result=[i['id'] for i in a['results']]
                assert a['method']==r['method'] and a['count']==int(r['candidates'])
                assert result==r['result'].split() and not set(result)&exclude(q),r
                checked+=1
            assert checked==486
            print('rankings checked:',checked)
            blocked=[]
            for q,path in sorted(paths.items()):
                if path.exists():
                    with http.open(root+'photo/'+q,timeout=15) as res:
                        assert res.read()==path.read_bytes()
                else:
                    for query in ('','?query=true'):
                        with http.open(root+'photo/'+q+query,timeout=15) as res:
                            assert res.headers.get_content_type()=='image/svg+xml'
                            assert q.encode() in res.read()
                try:post(sample=q)
                except HTTPError as e:
                    assert e.code==422 and '缺少有效试色' in json.load(e)['detail']
                    blocked.append(q)
                    fallback=post(sample=q,override='正红色')
                    assert fallback['method']=='D' and fallback['warning']
                    assert all(x['family']=='正红色' for x in fallback['results'])
            print('images on disk:',sum(p.exists() for p in paths.values()),'manual confirmation:',blocked)
        finally:
            server.should_exit=True
            t.join(5)

if __name__=='__main__':main()
