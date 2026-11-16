"""Two frozen local excerpts per level: ordinary pattern and fill, <=4 bars/song.

No copyrighted image, note grid, MusicXML, or audio is written outside var/real.
"""
import copy,functools,json,shutil,subprocess,sys,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,BASE,SOURCES,read,write
import fitz

# Coordinates refer only to authorized 2x PDF page renders made in A.
EXCERPTS={
    'cheongrok': [('ordinary',3,(60,245,351,362)),('fill',10,(905,400,1135,491))],
    'shutdown': [('ordinary',2,(303,177,515,254)),('fill',37,(872,1420,1135,1515))],
}

def run(song):
    base=ROOT/'var/real'/song;dest=base/'compare';dest.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'frontend/vendor/opensheetmusicdisplay.min.js',dest/'osmd.js')
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(dest)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    rows=[]
    try:
        for level in (1,2):
            for kind,bar,box in EXCERPTS[song]:
                if song=='shutdown' and level==1 and kind=='fill':box=(860,1420,1135,1515)
                name=f'round03-lv{level}-{kind}-bar{bar}'
                pdf_path=BASE/'드럼 악보/악보_열드럼'/SOURCES[song][0].format(level=level)
                with fitz.open(pdf_path) as pdf:
                    pdf[0].get_pixmap(matrix=fitz.Matrix(6,6),clip=fitz.Rect(*(value/2 for value in box))).save(dest/(name+'-reference.png'))
                score=ET.parse(base/f'lv{level}/round03-final/score.musicxml').getroot()
                part=score.find('part');attrs=copy.deepcopy(part.find('measure/attributes'))
                excerpt=copy.deepcopy(next(m for m in part.findall('measure') if int(m.get('number'))==bar))
                for child in list(part):part.remove(child)
                for child in list(excerpt):
                    if child.tag in ('print','direction'):excerpt.remove(child)
                if excerpt.find('attributes') is None:excerpt.insert(0,attrs)
                part.append(excerpt)
                xml=ET.tostring(score,encoding='unicode')
                (dest/(name+'.musicxml')).write_text(xml,encoding='utf-8')
                html='<!doctype html><meta charset="utf-8"><style>body{font:20px Arial;background:white;margin:24px}h1{font-size:24px}main{display:grid;grid-template-columns:1fr 1fr;gap:30px}.panel{padding:20px;border:1px solid #bbb;min-width:0}img{width:95%;max-height:190px;object-fit:contain;margin-top:20px}#score{width:760px}h2{font-size:20px}</style>'
                html+=f'<h1>{song} Lv{level} / {kind} / corresponding printed bar {bar} / local only</h1><main><section class="panel"><h2>Reference</h2><img src="{name}-reference.png"></section><section class="panel"><h2>Generated: frozen ROUND-03 policy</h2><div id="score"></div></section></main><script src="osmd.js"></script><script>'
                html+='const r=new opensheetmusicdisplay.OpenSheetMusicDisplay(document.getElementById("score"),{backend:"svg",drawTitle:false,drawComposer:false,drawPartNames:false,drawMeasureNumbers:true});(async()=>{await r.load('+json.dumps(xml)+');r.Zoom=1.6;r.render();document.title="render-complete"})()</script>'
                (dest/(name+'.html')).write_text(html,encoding='utf-8')
                with (dest/(name+'.log')).open('wb') as log:
                    result=subprocess.run(['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking',f'--user-data-dir={dest/"round03-profile"}','--window-size=1800,700','--virtual-time-budget=4000',f'--screenshot={dest/(name+".png")}',f'http://127.0.0.1:{server.server_port}/{name}.html'],stdout=log,stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
                assert result.returncode==0
                rows.append(dict(song=song,level=level,kind=kind,bar=bar,path=(dest/(name+'.png')).relative_to(ROOT).as_posix()))
    finally:server.shutdown();server.server_close()
    return rows

if __name__=='__main__':
    rows=[]
    for song in EXCERPTS:rows.extend(run(song))
    write(ROOT/'docs/verification/round-03-comparisons.json',dict(excerpts_per_song_per_level=2,rows=rows))
    print(rows)
