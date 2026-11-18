"""CPU file alignment evaluation. Freeze this script and implementation before --holdout."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import soundfile as sf

from backend.app.practice.file_alignment import align

OUT = Path('var/qa/round-f5')
MAIN = Path('C:/Project/drumscribe/var')
RATE = 22050
CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'


def jobs():
    return sorted((MAIN/'jobs').glob('*/events.json'))


def prepare():
    from playwright.sync_api import sync_playwright
    from scripts import round_f3_browser as browser
    names = set()
    hashes = {}
    for item in jobs():
        score = json.loads(item.read_bytes())
        names.update(n['instrument'] for n in score['events'])
        dest = OUT/'api/jobs'/item.parent.name
        dest.mkdir(exist_ok=True, parents=True)
        for name in ['events.json','score.musicxml','state.json']:
            shutil.copyfile(item.with_name(name),dest/name)
            if name!='state.json':
                hashes[str(item.with_name(name))]=hashlib.sha256((dest/name).read_bytes()).hexdigest()
    (OUT/'before.json').write_text(json.dumps(hashes))
    browser.OUT=OUT
    with browser.server(sys.executable), sync_playwright() as pw:
        chrome=pw.chromium.launch(executable_path=CHROME,args=['--disable-gpu'])
        page=chrome.new_page()
        page.goto(browser.URL+'/health')
        for name in sorted(names):
            data=page.evaluate("""async name=>{
                let seed=7; Math.random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
                const rate=22050,ctx=new OfflineAudioContext(1,rate*1.5,rate);
                const mod=await import('/acoustic-kit.mjs');
                const play=await mod.prepareKit(ctx,ctx.destination,'acoustic',[name]);
                play({instrument:name,velocity:80},0);
                const a=(await ctx.startRendering()).getChannelData(0);
                return btoa(Array.from(new Uint8Array(a.buffer),v=>String.fromCharCode(v)).join(''));
            }""",name)
            np.save(OUT/(name+'.npy'),np.frombuffer(base64.b64decode(data),dtype='<f4'))
        chrome.close()


def excerpt(index, start, count):
    score=json.loads(jobs()[index].read_bytes())
    score['events']=[dict(e,grid_tick=e['grid_tick']-16*start) for e in score['events']
                     if 16*start<=e['grid_tick']<16*(start+count)]
    score['notation']['measure_count']=count
    return score


def render(score,seed,clean=False,duration=None):
    rng=np.random.default_rng(seed)
    n=score['notation']['measure_count']
    offset=rng.uniform(0,20)
    scale=rng.uniform(.85,1.15)
    slope=rng.uniform(-.04,.04)
    lengths=240/score['notation']['bpm']/scale/(1+np.linspace(-slope,slope,n))
    times=offset+np.r_[0,lengths.cumsum()]
    if duration:
        times=offset+(times-offset)*(duration-1.5-offset)/(times[-1]-offset)
    ticks=np.arange(n+1)*16
    size=round((duration or times[-1]+1.5)*RATE)
    drum=np.zeros(size,dtype='f4')
    truth=[]
    bank={}
    def strike(name,time,gain):
        if name not in bank:
            bank[name]=np.load(OUT/(name+'.npy'))
        start=max(0,round(time*RATE))
        clip=bank[name][:max(0,min(size-start,len(bank[name])))]
        drum[start:start+len(clip)]+=gain*clip
    for note in score['events']:
        tick=note['grid_tick']+(note.get('subtick') or 0)/2
        time=np.interp(tick,ticks,times)+(0 if clean else rng.uniform(-.015,.015))
        if not clean and rng.random()<.05:
            continue
        strike(note['instrument'],time,rng.uniform(.65,1.15))
        truth.append((tick,time))
    if not clean:
        for _ in range(round(len(score['events'])*.03)):
            strike(rng.choice(list(bank)),rng.uniform(times[0],times[-1]),rng.uniform(.5,1))
    t=np.arange(size)/RATE
    root=rng.uniform(65,98)
    pulse=rng.uniform(1.4,2.2)
    progression=np.array([1,4/3,1.5,2**(-3/12)])
    pitch=root*progression[(t*pulse/8).astype(int)%4]
    phase=np.cumsum(pitch)*(2*np.pi/RATE)
    bass=np.sin(phase+.6*np.sin(2*np.pi*.7*t))
    chord=sum(np.sin(phase*f) for f in (2,2.52,3))
    backing=(bass+.4*chord)*(.25+.75*np.sin(np.pi*t*pulse)**2)+rng.normal(0,.13,size)
    backing*=np.sqrt(np.mean(drum**2)/np.mean(backing**2))*10**(rng.uniform(-6,0)/20)
    prefix=round(offset*RATE)
    drum[:prefix]+=rng.normal(0,rng.uniform(0,.012),prefix)
    gain=rng.uniform(.18,.85)*(.8+.2*np.cos(2*np.pi*t/23))/max(.01,np.max(abs(drum+backing)))
    return drum*gain,backing.astype('f4')*gain,np.array(truth),times


def evaluate(seed):
    idx=seed%2
    # Choose contiguous passages of both confirmed scores, including rests.
    start=int(np.random.default_rng(seed).integers(0,60))
    score=excerpt(idx,start,12)
    drum,back,truth,times=render(score,seed)
    rows=[]
    for mixed,audio in [(False,drum),(True,drum+back)]:
        result=align(score,audio,RATE)
        errors=np.abs(np.interp(truth[:,0],result['ticks'],result['times'])-truth[:,1])*1000 if 'times' in result else []
        rows.append(dict(seed=seed,mixed=mixed,confident=result['confident'],errors=list(errors),
                         notes=len(truth),start_error=abs(result['times'][0]-times[0]) if 'times' in result else None,
                         bar=times[1]-times[0]))
    return rows


def negative(seed):
    start=seed%10
    source=excerpt(seed%2,8+start,12)
    target=excerpt(1-seed%2,12+start,12)
    drum,back,_,_=render(source,seed)
    return [dict(seed=seed,kind=label,result=align(score,audio,RATE))
            for label,score,audio in [('다른 곡',target,drum+back),('드럼 없음',source,back)]]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['prepare','dev','holdout','negative','browser-files'])
    phase=p.parse_args().phase
    if phase=='prepare':
        prepare()
    elif phase=='browser-files':
        score=json.loads(jobs()[1].read_bytes())
        for name,seconds in [('probe',None),('four-minutes',240)]:
            drum,back,truth,times=render(score,31,clean=name=='probe',duration=seconds)
            sf.write(OUT/(name+'.wav'),drum+back,RATE)
            (OUT/(name+'.json')).write_text(json.dumps(dict(truth=truth.tolist(),times=times.tolist())))
    elif phase=='negative':
        rows=[row for seed in range(10) for row in negative(seed)]
        (OUT/'negative.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    else:
        seeds=range(60) if phase=='dev' else range(1000,1020)
        with (OUT/(phase+'.jsonl')).open('x' if phase=='holdout' else 'w') as stream:
            for seed in seeds:
                for row in evaluate(seed):
                    stream.write(json.dumps(row)+'\n')
                if phase=='holdout' and seed<1010:
                    for row in negative(seed):
                        stream.write(json.dumps(row)+'\n')
                stream.flush()


if __name__=='__main__':
    main()
