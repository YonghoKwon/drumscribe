"""Read-only state diagnostic for this task's own headless acceptance session."""
import json
from pathlib import Path
from urllib.request import urlopen
import websocket

profile=max(Path('var/qa/round07/acceptance').glob('chrome-*'),key=lambda p:p.stat().st_mtime)
port=(profile/'DevToolsActivePort').read_text().splitlines()[0]
tabs=json.load(urlopen(f'http://127.0.0.1:{port}/json'))
tab=next(t for t in tabs if t.get('type')=='page' and '127.0.0.1:8767' in t.get('url',''))
ws=websocket.create_connection(tab['webSocketDebuggerUrl'],suppress_origin=True)
expression="""({url:location.href,revision:typeof pdfState==='undefined'?null:pdfState?.revision,
dirty:typeof pdfDirty==='undefined'?null:pdfDirty,error:document.getElementById('pdfError')?.textContent||document.getElementById('liveError')?.textContent,
undoDisabled:document.getElementById('pdfUndo')?.disabled,live:window.liveTelemetry&&{marks:liveTelemetry.paintEvents.length,finished:liveTelemetry.finished,precise:liveTelemetry.precise}})"""
ws.send(json.dumps(dict(id=1,method='Runtime.evaluate',params=dict(expression=expression,returnByValue=True))))
while True:
    data=json.loads(ws.recv())
    if data.get('id')==1:print(json.dumps(data,ensure_ascii=False));break
ws.close()
