from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    pg=b.new_context(viewport={'width':820,'height':1100}).new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if '시작' in o[1]][0];pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    tap=lambda n:pg.evaluate(f"document.querySelector('.bar-targets button[data-bar=\"{n}\"]').click()")
    print('speed default',pg.evaluate("document.getElementById('rangeSpeed').value"), pg.evaluate("document.querySelector('.range-speed span')?.textContent"))
    tap(2);pg.wait_for_timeout(200);tap(3);pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('rangeListen').click()");pg.wait_for_timeout(5000)
    tick=lambda:pg.evaluate("window.liveTelemetry.cursorSamples.at(-1)?.tick")
    print('before change tick',tick())
    tap(6);pg.wait_for_timeout(200);tap(7);pg.wait_for_timeout(900)
    print('after change tick (bar6 starts at 80)',tick(), 'loop fields',pg.evaluate("[liveMeasure.value,liveEndMeasure.value,liveLoop.checked]"))
    pg.select_option('#rangeSpeed','80');pg.wait_for_timeout(1200)
    print('bpm at 80%',pg.evaluate("document.getElementById('liveBpm').textContent"),'tick',tick(),'errors',errs)
    b.close()
