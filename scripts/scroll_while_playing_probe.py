from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    ctx=b.new_context(viewport={'width':393,'height':660},has_touch=True,is_mobile=True);pg=ctx.new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if '시작' in o[1]][0];pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    pg.evaluate("document.getElementById('liveListen').click()");pg.wait_for_timeout(2500)
    r=pg.evaluate("""async()=>{const pane=document.querySelector('.score-scroll');pane.dispatchEvent(new TouchEvent('touchstart',{bubbles:true}));
      pane.scrollTop=pane.scrollHeight;const want=pane.scrollTop;await new Promise(r=>setTimeout(r,1500));const kept=pane.scrollTop;
      await new Promise(r=>setTimeout(r,4000));return {want,kept,after:pane.scrollTop}}""")
    print('errors',errs,r);b.close()
