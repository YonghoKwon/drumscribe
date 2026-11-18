from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    pg=b.new_context(viewport={'width':393,'height':660},has_touch=True,is_mobile=True).new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if '시작' in o[1]][0];pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    tap=lambda n:pg.evaluate(f"document.querySelector('.bar-targets button[data-bar=\"{n}\"]').click()")
    tick=lambda:pg.evaluate("window.liveTelemetry.cursorSamples.at(-1)?.tick")
    for mode in ('rangeClear','loopToggle'):
        tap(30);pg.wait_for_timeout(200);tap(31);pg.wait_for_timeout(200)
        if mode=='rangeClear': pg.evaluate("document.getElementById('rangeListen').click()")
        else: pg.evaluate("document.getElementById('rangeListen').click()")
        pg.wait_for_timeout(3000);t1=tick()
        pg.evaluate(f"document.getElementById('{mode}').click()");pg.wait_for_timeout(2500)
        print(mode,'looping tick',round(t1,1),'-> after reset tick',round(tick(),1),'loop',pg.evaluate("liveLoop.checked"),'scrollTop',pg.evaluate("document.querySelector('.score-scroll').scrollTop"),'label',pg.evaluate("rangeClear.textContent"))
        pg.evaluate("document.getElementById('quickPlay')?.click()") if False else None
        pg.evaluate("(document.getElementById('liveStop')||{}).click?.()");pg.wait_for_timeout(1000)
    print('errors',errs);b.close()
