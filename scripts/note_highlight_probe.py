from playwright.sync_api import sync_playwright
out='C:/Users/ho270/AppData/Local/Temp/claude/2ab6ac2b95ae5407/11d3e833-8bec-41de-97ca-f86e357607c0/scratchpad/cmp/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    pg=b.new_context(viewport={'width':820,'height':1100}).new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if '시작' in o[1]][0];pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    pg.evaluate("document.getElementById('liveListen').click()")
    counts=[]
    for i in range(30):
        pg.wait_for_timeout(150);counts.append(pg.evaluate("document.querySelectorAll('#liveScore .note-now').length"))
        if i==20: pg.screenshot(path=out+'hl.png',clip={'x':0,'y':40,'width':820,'height':420})
    print('lit counts',counts,'errors',errs)
    b.close()
