from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    pg=b.new_context(viewport={'width':393,'height':660},has_touch=True,is_mobile=True).new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if '시작' in o[1]][0];pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    st=lambda:pg.evaluate("document.querySelector('.score-scroll').scrollTop")
    tap=lambda n:pg.evaluate(f"document.querySelector('.bar-targets button[data-bar=\"{n}\"]').click()")
    pg.evaluate("document.querySelector('.bar-targets button[data-bar=\"30\"]').scrollIntoView({block:'center'})");pg.wait_for_timeout(500)
    a=st();tap(30);pg.wait_for_timeout(600);b1=st();tap(31);pg.wait_for_timeout(1200);c=st()
    print('idle select: before',a,'after first tap',b1,'after second',c)
    pg.evaluate("document.getElementById('rangeListen').click()");pg.wait_for_timeout(3000);d=st()
    pg.evaluate("document.querySelector('.bar-targets button[data-bar=\"40\"]').scrollIntoView({block:'center'})");pg.wait_for_timeout(300);e=st()
    tap(40);pg.wait_for_timeout(300);tap(41);pg.wait_for_timeout(1500);f=st()
    print('listening: playing at',d,'scrolled to 40 ->',e,'after selecting 40-41 ->',f,'tick',pg.evaluate("window.liveTelemetry.cursorSamples.at(-1)?.tick"),'errors',errs)
    b.close()
