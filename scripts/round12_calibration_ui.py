"""Headless, virtual speaker→microphone loopback through the actual worklets."""
from scripts.round12_common import *
from scripts.round12_browser import Session,BASE

VIRTUAL = r"""(()=>{
  const Native=window.AudioContext;let current;window.calFakeMode='auto';
  window.AudioContext=class extends Native{constructor(options){super(options);current=this;this.capture=this.createMediaStreamDestination();this.delay=this.createDelay();this.delay.delayTime.value=.025;this.delay.connect(this.capture);this.calClicks=0;}
    createMediaStreamSource(){return this.delay;}
    createOscillator(){const oscillator=super.createOscillator(),start=oscillator.start.bind(oscillator),context=this;
      oscillator.start=function(time){start(time);if(window.calFakeMode==='manual'&&context.calClicks++>=2){
        const buffer=context.createBuffer(1,Math.round(context.sampleRate*.12),context.sampleRate),a=buffer.getChannelData(0);let state=719;
        for(let i=0;i<a.length;i++){state=(1664525*state+1013904223)>>>0;a[i]=(state/4294967296-.5)*.5*Math.exp(-i/context.sampleRate*60);}
        const source=context.createBufferSource();source.buffer=buffer;source.connect(context.delay);source.start(time);
      }};return oscillator;
    }};
  const connect=AudioNode.prototype.connect;
  AudioNode.prototype.connect=function(destination,...rest){if(destination===current?.destination&&window.calFakeMode==='auto')connect.call(this,current.delay);return connect.call(this,destination,...rest);};
  navigator.mediaDevices.getUserMedia=async()=>current.capture.stream;
  return true;
})()"""

def main():
    checks={};rows=[]
    with Session(8813) as s:
        b=s.browser
        for width in (1280,390):
            b.command('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=width==390))
            b.command('Page.navigate',dict(url='http://127.0.0.1:8813/beat.html'));b.wait('!!window.beatTest')
            b.js("document.querySelector('[data-sheet=beatSheet]').click();true")
            checks[f'sheet_{width}']=b.js("document.getElementById('beatSheet').open&&document.querySelectorAll('#beatSheet [data-cal=auto]').length===1")
            b.js(VIRTUAL)
            auto=b.js("window.beatTest.calibration.capture('auto')");rows.append(dict(width=width,kind='auto',result=auto))
            checks[f'auto_{width}']=abs(auto['latencyMs']-25)<=3
            b.js("window.calFakeMode='manual';true")
            manual=b.js("window.beatTest.calibration.capture('manual')");rows.append(dict(width=width,kind='manual',result=manual))
            checks[f'manual_{width}']=abs(manual['latencyMs']-25)<=3
            checks[f'saved_{width}']=b.js("document.querySelector('[data-cal=saved]').textContent.includes('25.')&&!!localStorage.getItem('drumscribe.microphone-calibration.v1')")
            b.screen(f'calibration-{width}.png')
            b.js("window.pendingCalibration=window.beatTest.calibration.capture('auto').catch(e=>e.message);true")
            b.wait('window.beatTest.calibration.busy')
            b.js("document.querySelector('[data-cal=cancel]').click();true");b.wait('!window.beatTest.calibration.busy',20)
            checks[f'cancel_{width}']=b.js("document.querySelector('[data-cal=auto]').disabled===false")
        checks['exceptions']=not b.exceptions
        report=dict(checks=checks,rows=rows,exceptions=b.exceptions,pass_=all(checks.values()))
        write(OUT/'calibration-ui.json',report);print(report,flush=True)

if __name__=='__main__':main()
