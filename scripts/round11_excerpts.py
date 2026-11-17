"""Private headless four-measure comparisons, fixed seed, no cherry-picking."""
import base64
import random
from scripts.round11_probe import OUT,write

def comparisons(browser,score,index):
    unique={b['source_measure']:i for i,b in reversed(list(enumerate(score['bars']))) if b.get('source_measure')}
    selected=sorted(random.Random(11).sample(sorted(unique),min(4,len(unique))))
    rows=[]
    browser.command('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
    for number in selected:
        i=unique[number]
        browser.js(f"(async()=>{{await selectBar({i});return true}})()")
        browser.wait(f'pdfBar==={i}&&!actionPending&&!!document.querySelector("#pdfNotation svg")')
        box=browser.js("(()=>{let r=document.querySelector('.pdf-comparison').getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height,scale:1}})()")
        result=browser.command('Page.captureScreenshot',dict(format='png',captureBeyondViewport=True,clip=box))
        path=OUT/'real'/f'file-{index}-written-{number}-comparison.png';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(result['data']))
        rows.append(dict(source_measure=number,expanded_measure=i+1,page=score['bars'][i]['page'],image=str(path),seed=11))
    write(OUT/'real'/f'file-{index}-samples.json',rows)
    return rows

def headers():
    import json
    from PIL import Image
    report=json.loads((OUT/'browser/results.json').read_text(encoding='utf-8'))
    for i,r in enumerate(report['rows'][1:],1):
        if 'score_id' not in r:continue
        image=Image.open(OUT/'browser/api/scores'/r['score_id']/'page-1.png')
        # Header only, above the first staff; it contains no extra score bars.
        image.crop((0,0,image.width,285)).save(OUT/'real'/f'file-{i}-header.png')

if __name__=='__main__':headers()
