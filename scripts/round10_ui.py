"""Full current-shell acceptance, including natural automatic score scrolling."""
import time
from pypdf import PdfReader,PdfWriter
from scripts.round10_common import *
from scripts import round10_browser as ui
from scripts.round07_fixture import vector_pdf,audio_fixture

def natural(session):
    b=session.browser;single=vector_pdf(session.dest/'natural-page.pdf');writer=PdfWriter()
    for _ in range(3):writer.add_page(PdfReader(single).pages[0])
    pdf=session.dest/'natural-12bars.pdf'
    with pdf.open('wb') as f:writer.write(f)
    jid=session.upload_pdf(pdf);audio=session.dest/'natural-12bars.wav';audio_fixture(audio,measures=12)
    rows=[]
    for width in (1280,390):
        b.command('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=width==390))
        b.command('Page.navigate',dict(url=ui.BASE+f'/live.html?job={jid}'));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden")
        b.js("document.getElementById('liveLead').value=0;document.getElementById('liveOffset').value=.5;document.getElementById('liveDetailed').checked=false;window.scrollTo(0,0);true")
        b.upload('#liveFile',audio);b.js("document.getElementById('livePlay').click();true");b.wait('window.liveTest.running')
        observations=[]
        while not b.js('window.liveTelemetry.finished'):
            observations.append(b.js("""(()=>{const count=document.getElementById('liveCount').getBoundingClientRect(),stage=document.querySelector('.stage').getBoundingClientRect(),header=document.querySelector('.appbar').getBoundingClientRect(),transport=document.querySelector('.transport').getBoundingClientRect();return {time:window.liveTest.context?.currentTime,count:{top:count.top,bottom:count.bottom},stage:{top:stage.top,bottom:stage.bottom},header:header.bottom,transport:transport.top,cursors:[...document.querySelectorAll('.live-current')].map(e=>{const r=e.getBoundingClientRect();return {top:r.top,bottom:r.bottom,left:r.left,right:r.right};}),direction:document.getElementById('liveGap').textContent,visible:count.top>=header.bottom&&count.bottom<=transport.top};})()"""))
            time.sleep(.2)
        b.screen(f'natural-count-{width}.png')
        usable=[r for r in observations if r['cursors']]
        row=dict(width=width,samples=len(observations),count_visible=all(r['visible'] for r in observations),
                 two_cursors=bool(usable) and all(len(r['cursors'])==2 for r in usable),
                 gap=all('박' in r['direction'] and 'ms' in r['direction'] for r in usable),observations=observations)
        row['pass']=row['count_visible'] and row['two_cursors'] and row['gap'];rows.append(row)
    report=dict(rows=rows,pass_=all(r['pass'] for r in rows),exceptions=b.exceptions)
    write(OUT/'natural-ui.json',report);print('natural UI',[(r['width'],r['pass']) for r in rows],flush=True)
    return report

def main():
    with ui.Session(8803) as session:
        ui.core(session);ui.extra(session);natural(session)

if __name__=='__main__':main()
