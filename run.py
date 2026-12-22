"""Run the local server from the repository root."""
from pathlib import Path
import argparse, sys, threading, time, webbrowser, socket
from urllib.request import build_opener, ProxyHandler

appdir = Path(__file__).resolve().parent/'期末项目'/'推荐增强'


def open_when_ready():
    http = build_opener(ProxyHandler({}))
    for _ in range(100):
        try:
            with http.open(url, timeout=1) as res:
                if '色迹'.encode() in res.read():
                    webbrowser.open(url)
                    return
        except OSError:
            pass
        time.sleep(.3)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--auto-port',action='store_true')
    args=parser.parse_args()
    if not 1 <= args.port <= 65535:parser.error('端口范围 1 到 65535')
    for port in range(args.port,min(65536,args.port+(20 if args.auto_port else 1))):
        with socket.socket() as probe:
            try:
                probe.bind(('127.0.0.1',port))
            except OSError:
                continue
            break
    else:
        sys.exit('端口被占用，请使用 python run.py --port 8888')
    url=f'http://127.0.0.1:{port}/'
    if args.open:
        threading.Thread(target=open_when_ready, daemon=True).start()
    print('色迹  '+url+'   按 Ctrl+C 停止', flush=True)
    import uvicorn
    sys.path.insert(0,str(appdir))
    uvicorn.run('app:app',host='127.0.0.1',port=port)
