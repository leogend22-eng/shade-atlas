"""Offline browser integration. Replace the entire outbound HTTP transport."""
import io,json,threading,time,secrets,sys,base64
from unittest.mock import patch
import uvicorn
from app import app,BASE
from PIL import Image
import qwen
sys.path.insert(0,str(BASE.parent/'推荐系统/.test_deps'))
from playwright.sync_api import sync_playwright

key=secrets.token_hex(20)
calls=[]
def fake(req,timeout):
    assert req.full_url==qwen.URL and req.get_header('Authorization')=='Bearer '+key
    payload=json.loads(req.data)
    assert key not in str(payload)
    calls.append(payload['model'])
    content=payload['messages'][1]['content']
    if content=='测试连接':obj={'ok':True}
    elif 'top3 JSON' in str(content):
        assert payload['model']==qwen.VISION and '异常测试' not in str(content)
        obj={'top3':[1,2,3] if '编号表' in str(payload) else ['西柚色','奶茶色','橘调色']}
    elif '错误测试' in str(content):raise TimeoutError(key)
    elif '异常测试' in str(content):obj={'texture':'<script>'}
    else:
        vision=isinstance(content,list)
        if vision:
            src=content[0]['image_url']['url']
            im=Image.open(io.BytesIO(base64.b64decode(src.split(',')[1])))
            assert im.format=='JPEG' and max(im.size)<=512 and not im.getexif()
        else:assert 'data:image' not in str(payload)
        obj=dict(texture='奶油',avoid=['哑光'],scene='通勤',skin='',strict=True,
                 family='正红色' if vision else '')
    return io.BytesIO(json.dumps({'usage':{'prompt_tokens':500,'completion_tokens':80},
        'choices':[{'message':{'content':json.dumps(obj)}}]}).encode())

def run():
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=18768,log_level='error'))
    t=threading.Thread(target=server.run,daemon=True)
    t.start()
    try:
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':390,'height':844})
            page.set_default_timeout(7000)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('http://127.0.0.1:18768/')
            page.wait_for_selector('#cards h3')
            page.click('#replay')
            page.locator('#aiInfo').filter(has_text='未请求云端').wait_for()
            assert not calls
            # No user consent, no cloud request. No real credentials are used.
            root='http://127.0.0.1:18768'
            assert page.request.post(root+'/api/test-key',headers={'Origin':'https://example.org'}).status==403
            assert page.request.post(root+'/api/recommend',form={'sample':'L058','cloud':'vision'},
                                     headers={'Origin':root}).status==422
            assert page.request.post(root+'/api/test-key',headers={'Origin':root}).status==422
            assert not calls
            page.click('#settings')
            page.fill('#secret',key)
            page.click('#probe')
            page.get_by_text('Qwen-Plus 连接成功').wait_for()
            page.click('#enable')
            assert not page.input_value('#secret')
            assert page.evaluate('document.documentElement.scrollWidth<=390')
            page.select_option('#method','H')
            page.wait_for_selector('#cards h3')
            assert calls==[qwen.TEXT]
            page.fill('#words','通勤只要奶油，不喜欢哑光')
            page.click('#runAI')
            page.locator('#aiInfo').filter(has_text='限定奶油').wait_for()
            assert page.is_checked('#strict')
            assert all('奶油' in row for row in page.locator('#cards section').all_text_contents())
            page.check('#visionAI')
            page.once('dialog',lambda d:d.dismiss())
            page.click('#runAI')
            assert len(calls)==2
            page.once('dialog',lambda d:d.accept())
            page.click('#runAI')
            page.locator('#aiInfo').filter(has_text='选区判断为正红色').wait_for()
            assert '0.001300' in page.inner_text('#aiInfo')
            before=page.inner_text('#bars')
            page.click('#compareAI')
            assert '千问融合' in page.inner_text('#mode') and page.inner_text('#bars')!=before
            page.click('#compareAI')
            assert page.inner_text('#bars')==before and len(calls)==3
            assert calls[-1]==qwen.VISION
            page.uncheck('#visionAI')
            for text,notice in [('异常测试','无法验证'),('错误测试','网络异常')]:
                page.fill('#words',text)
                page.click('#runAI')
                page.locator('#aiInfo').filter(has_text=notice).wait_for()
                assert key not in page.content() and page.locator('#cards h3').count()>0
            assert page.evaluate('!localStorage.length && !sessionStorage.length')
            page.once('dialog',lambda d:d.dismiss())
            page.click('#fullAI')
            assert len(calls)==5
            page.once('dialog',lambda d:d.accept())
            page.click('#fullAI')
            page.locator('#aiInfo').filter(has_text='整图前三为西柚色').wait_for()
            page.click('#compareAI')
            assert '50%' in page.inner_text('#aiInfo')
            page.click('#compareAI')
            page.once('dialog',lambda d:d.dismiss())
            page.click('#tripleAI')
            assert len(calls)==6
            page.once('dialog',lambda d:d.accept())
            page.click('#tripleAI')
            page.locator('#aiInfo').filter(has_text='三次首选').wait_for()
            assert '0.003900' in page.inner_text('#aiInfo')
            page.click('#settings')
            page.click('#local')
            assert page.is_hidden('#cloudTools') and page.evaluate("sessionKey===''")
            page.reload()
            page.wait_for_selector('#cards h3')
            assert len(calls)==9 and not errors,errors
            page.goto(root+'/api/study')
            page.wait_for_selector('#results tr')
            assert page.locator('#results tr').count()==69
            page.select_option('#kind',label='前三挽回')
            assert page.locator('#results tr').count()==5
            page.select_option('#kind',label='全部')
            page.select_option('#scope',index=1)
            assert page.locator('#results tr').count()==61
            page.goto(root+'/api/optimization')
            page.wait_for_selector('#list tr')
            assert page.locator('#list tr').count()==69
            assert '40.10%' in page.inner_text('#bars')
            page.select_option('#kind',label='挽回')
            assert page.locator('#list tr').count()==18
            page.select_option('#scope',label='品牌')
            assert '37.68%' in page.inner_text('#bars')
            assert page.evaluate('document.documentElement.scrollWidth<=390')
            assert not errors,errors
            browser.close()
            print('offline cloud workflow OK',calls)
    finally:
        server.should_exit=True
        t.join(5)

if __name__=='__main__':
    with patch('qwen.build_opener') as opener:
        opener.return_value.open.side_effect=fake
        run()
