// ROUND-K1 browser acceptance (K1-K4, S3 old value, S6, round_f2 audio, transcription overlay). Run from the repo root
// after round_k1_fixture.py filled var/qa/round-k1/server and var/qa/round-k1/main-tree/var/server.
import {readFileSync,writeFileSync} from 'node:fs';
import {OUT,server,chrome,stopAll} from './round_k1_cdp.mjs';
import {JOB,SIZES,MEASURE,open,playTo} from './round_k1_shots.mjs';
import {analyze} from '../tests/round_k1_analyze.mjs';

const events=JSON.parse(readFileSync(`${OUT}/server/jobs/${JOB}/events.json`,'utf8')).events
  .map(e=>({at:e.grid_tick+(e.subtick??0)/2,name:e.instrument}));
const names=[...new Set(events.map(e=>e.name))];
const report={},failures=[];
const gate=(ok,text)=>{if(!ok)failures.push(text);return ok;};

// One record per animation frame, read after the app has drawn it.
const RECORD=`window.frames_=[];(function f(){
  const s=liveTelemetry.cursorSamples?.at(-1),lamps={};
  for(const g of document.querySelectorAll('[data-lamp]')){const o=Number(g.querySelector('.kit-glow').style.opacity);if(o>0)lamps[g.dataset.lamp]=o;}
  frames_.push({at:performance.now(),running:liveTest.running,paused:liveTest.context?.state==='suspended',
    shown:s?.shown,tick:s?.tick,lamps,now:drumKit.querySelector('.kit-now strong').textContent});
  if(!window.stopRecording)requestAnimationFrame(f);})()`;

// Lit instruments must have a written hit inside [start,end) no older than the fade, and every fresh hit must be lit.
function consistent(frames,start,end,bpmAt,label){
  let checked=0,wrong=0,missing=0;
  for(const fr of frames){
    if(!fr.running){if(Object.keys(fr.lamps).length)wrong++;continue;}
    if(fr.tick==null)continue;
    const spt=15/bpmAt(fr.tick);checked++;
    const age=e=>(fr.tick-e.at)*spt,inRange=e=>e.at>=start&&e.at<end&&e.at<=fr.tick+1e-6;
    for(const name of Object.keys(fr.lamps))if(!events.some(e=>e.name===name&&inRange(e)&&age(e)<.19))wrong++;
    for(const e of events)if(inRange(e)&&age(e)<.15&&!fr.lamps[e.name])missing++;
  }
  gate(checked>50&&!wrong&&!missing,`${label}: frames ${checked} wrong ${wrong} missing ${missing}`);
  return {frames:checked,wrong,missing,lit:frames.filter(f=>Object.keys(f.lamps).length).length};
}
const bpmAt=tick=>tick<64?100:132;

async function listenSync(b,url){
  await open(b,url,[393,852]);
  await b.js("liveLead.value=0;liveListen.click()");await b.wait('liveTest.running');
  await b.js(RECORD);
  await b.wait('!liveTest.running',40);await b.sleep(300);
  const {frames,notes}=await b.js("(window.stopRecording=true,{frames:frames_,notes:liveTelemetry.scoreNotes})");
  const gaps=frames.slice(1).map((f,i)=>f.at-frames[i].at).sort((a,b)=>a-b),frameMs=gaps[gaps.length>>1];
  // The gate is "within one frame", counted in recorded frames. Milliseconds cannot express it: the
  // shown clock itself sometimes steps further than the median frame between two frames.
  const delays=[],seen=new Set();let unlit=0,lateFrames=0,maxLate=0;
  for(const note of notes){
    const eligible=frames.findIndex(f=>f.running&&f.shown>=note.time-1e-9);
    for(const e of events.filter(e=>Math.abs(e.at-note.tick)<1e-6)){
      const lit=eligible<0?-1:frames.findIndex((f,i)=>i>=eligible&&f.lamps[e.name]>0);
      if(lit<0){unlit++;continue;}
      const late=lit-eligible;
      if(late){lateFrames++;maxLate=Math.max(maxLate,late);}
      delays.push((frames[lit].shown-note.time)*1000);seen.add(e.name);
    }
  }
  delays.sort((a,b)=>a-b);
  const places=await b.js("Object.fromEntries([...document.querySelectorAll('[data-lamp]')].map(g=>[g.dataset.lamp,g.closest('[data-part]').dataset.part]))");
  const expected={kick:'kick',snare:'snare',side_stick:'snare',high_tom:'high_tom',mid_tom:'mid_tom',floor_tom:'floor_tom',closed_hat:'hat',
    open_hat:'hat',pedal_hat:'hat',ride:'ride',ride_bell:'ride',crash:'crash',china:'china',splash:'splash'};
  gate(Object.entries(expected).every(([k,v])=>places[k]===v),'K1 places '+JSON.stringify(places));
  const max=delays.at(-1),lit=seen.size;
  gate(!unlit&&lit===14&&!lateFrames,`K1 unlit ${unlit} instruments ${lit} late ${lateFrames} (max ${maxLate} frames)`);
  report.K1={hits:delays.length,unlit,instruments:lit,lateFrames,maxLateFrames:maxLate,maxFrameGapMs:+gaps.at(-1).toFixed(1),maxPictureStepMs:+(Math.max(...frames.slice(1).map((f,i)=>f.running&&frames[i].running?f.shown-frames[i].shown:0))*1000).toFixed(1),delayMs:{median:+delays[delays.length>>1].toFixed(1),p99:+delays[Math.floor(delays.length*.99)].toFixed(1),max:+max.toFixed(1)},
    frameMs:+frameMs.toFixed(1),consistency:consistent(frames,0,128,bpmAt,'K1 listen')};
}

async function loopPauseSeekStop(b,url){
  await open(b,url,[393,852]);
  await b.js("liveLead.value=1;liveMeasure.value=2;liveEndMeasure.value=3;liveLoop.checked=true;liveLoop.onchange();liveListen.click()");
  await b.wait('liveTest.running');
  await b.js(RECORD);
  const laps=await (async()=>{await b.wait("/^2/.test(lapNumber.textContent)",30);await b.sleep(1500);return b.js('lapNumber.textContent');})();
  await b.js('livePause.click()');await b.sleep(300);
  const from=await b.js('frames_.length');await b.sleep(700);
  const held=await b.js(`frames_.slice(${from}).map(f=>JSON.stringify([f.lamps,f.now]))`);
  gate(new Set(held).size===1,'K2 pause picture changes');
  await b.js('livePause.click()');await b.sleep(500);
  // Seek to the middle of the loop while playing.
  await b.js("liveSeek.value=(Number(liveSeek.value)>6?4:6.5);liveSeek.onchange()");await b.sleep(2500);
  await b.js('liveStop.click()');await b.sleep(700);
  const frames=await b.js('(window.stopRecording=true,frames_)');
  const after=frames.slice(-20);
  gate(after.every(f=>!f.running&&!Object.keys(f.lamps).length&&f.now==='—'),'K2 lit after stop');
  report.K2={laps,pausedFrames:held.length,loop:consistent(frames,16,48,bpmAt,'K2 loop/pause/seek/stop')};
}

async function filePractice(b,url){
  await open(b,url,[393,852]);
  const {root}=await b.send('DOM.getDocument');
  const {nodeId}=await b.send('DOM.querySelector',{nodeId:root.nodeId,selector:'#liveFile'});
  await b.send('DOM.setFileInputFiles',{nodeId,files:[`${OUT}/server/silence.wav`]});
  await b.wait("/불확실|실패|완료/.test(alignStatus.textContent)",120);
  await b.js("liveDetailed.checked=false;liveLead.value=0;livePlay.click()");await b.wait('liveTest.running');
  await b.js(`window.rises=[];(function f(was){
    const on=new Set();for(const g of document.querySelectorAll('[data-lamp]'))if(Number(g.querySelector('.kit-glow').style.opacity)>0)on.add(g.dataset.lamp);
    if(liveTest.running){const p=liveTest.plan,t=liveTest.context.currentTime;
      for(const name of on)if(!was.has(name)){const seg=p.segments.findLast(s=>s.time<=t)??p.segments[0];rises.push({name,tick:(seg.beat+(t-seg.time)*seg.bpm/60)*4,bpm:seg.bpm});}}
    if(!window.stopRecording)requestAnimationFrame(()=>f(on));})(new Set())`);
  await b.sleep(6000);
  await b.js('liveStop.click()');await b.sleep(700);
  const r=await b.js("(window.stopRecording=true,{rises,lit:[...document.querySelectorAll('.kit-glow')].filter(e=>Number(e.style.opacity)>0).length})");
  const delays=r.rises.map(x=>Math.min(...events.filter(e=>e.name===x.name&&e.at<=x.tick+.01).map(e=>(x.tick-e.at)*15/x.bpm*1000)));
  gate(r.rises.length>15&&Math.max(...delays)<40&&!r.lit,`K1 practice rises ${r.rises.length} max ${Math.max(...delays)} lit after stop ${r.lit}`);
  report.practice={rises:r.rises.length,maxDelayMs:+Math.max(...delays).toFixed(1),litAfterStop:r.lit};
}

const RECTS=`(()=>{
  const out={};
  const add=(k,e)=>{const r=e?.getBoundingClientRect();out[k]=r&&r.width?[r.left,r.top,r.width,r.height].map(Math.round).join(' '):'-';};
  for(const s of ['.appbar','.page-intro','.practice-head','#liveReference','#liveDelete','.stage','.score-frame','.score-scroll','#liveScore svg','#scoreFocus','#liveControls'])add(s,document.querySelector(s));
  for(const e of document.querySelectorAll('#liveControls .btn'))add(e.id||e.htmlFor||e.textContent.trim(),e);
  out.spill=[...document.querySelectorAll('#liveControls .btn')].filter(e=>e.scrollWidth>e.clientWidth+.5).map(e=>e.id).join()||'-';
  return out;
})()`;
async function layout(b,url,main){
  report.K3={};report.K4={};
  for(const size of SIZES){
    const key=size.join('x');
    await open(b,url,size,1);await b.sleep(500);
    await b.js("localStorage.removeItem('drumscribe.kit')");await open(b,url,size,1);await b.sleep(500);
    const idle=await b.js(MEASURE);
    await playTo(b,48.15);
    const playing=await b.js(MEASURE);
    await b.js('liveStop.click()');
    for(const [state,v] of [['idle',idle],['playing',playing]]){
      report.K3[`${key} ${state}`]={overflow:v.overflow,covered:v.covered,scorePercent:v.scorePercent,labelPx:v.labelPx,spill:v.spill};
      gate(!v.overflow&&!v.covered.length&&(size[0]>size[1]||v.scorePercent>=30),`K3 ${key} ${state} ${JSON.stringify(v)}`);
    }
    // Off must match main, apart from where the new switch sits.
    for(const state of ['idle','playing']){
      const got={};
      for(const [which,base] of [['main',main],['branch',url]]){
        await open(b,base,size,1);
        await b.js("localStorage.setItem('drumscribe.kit','0')");await open(b,base,size,1);await b.sleep(600);
        if(state==='playing')await playTo(b,48.15);
        got[which]=await b.js(RECTS);
        if(state==='playing')await b.js('liveStop.click()');
      }
      const diff=Object.fromEntries(Object.keys(got.main).filter(k=>got.main[k]!==got.branch[k]).map(k=>[k,got.main[k]+' -> '+got.branch[k]]));
      report.K4[`${key} ${state}`]={diff,mainSpill:got.main.spill};
      gate(Object.keys(diff).every(k=>k==='#liveReference'||k==='#liveDelete'),`K4 ${key} ${state} ${JSON.stringify(diff)}`);
    }
  }
  // The switch: on -> off -> remembered -> on, never on the score.
  await open(b,url,[852,393],1);
  await b.js("localStorage.removeItem('drumscribe.kit')");await open(b,url,[852,393],1);
  const sw=`(()=>{const t=kitToggle.getBoundingClientRect(),s=document.querySelector('.score-scroll').getBoundingClientRect();
    return {shown:!drumKit.hidden,pressed:kitToggle.getAttribute('aria-pressed'),size:[Math.round(t.width),Math.round(t.height)],
      onScore:t.left<s.right&&t.right>s.left&&t.top<s.bottom&&t.bottom>s.top,scoreWidth:Math.round(s.width),engraved:Math.round(document.querySelector('#liveScore svg').getBoundingClientRect().width)};})()`;
  const steps=[await b.js(sw)];
  await b.js('kitToggle.click()');await b.sleep(800);steps.push(await b.js(sw));
  await open(b,url,[852,393],1);steps.push(await b.js(sw));
  await b.js('kitToggle.click()');await b.sleep(800);steps.push(await b.js(sw));
  report.toggle=steps;
  gate(steps.map(s=>s.shown).join()==='true,false,false,true'&&steps.every(s=>!s.onScore&&s.size[0]>=44&&s.size[1]>=44&&s.engraved<=s.scoreWidth),'toggle '+JSON.stringify(steps));
}

async function audio(b,url,main){
  await open(b,url,[1180,820],1);
  const list=JSON.stringify(['kick','snare','side_stick','high_tom','mid_tom','floor_tom','closed_hat','pedal_hat','open_hat','ride','ride_bell','crash','china','splash']);
  report.S6=await b.js(`(async()=>{
    const {prepareKit}=await import('/acoustic-kit.mjs?v=round-k1');
    const ctx=new AudioContext({sampleRate:44100});let longest=0,last=performance.now();
    const tick=setInterval(()=>{const now=performance.now();longest=Math.max(longest,now-last);last=now;},4);
    const start=performance.now();await prepareKit(ctx,ctx.destination,'acoustic',${list});
    const ms=performance.now()-start;await new Promise(r=>setTimeout(r,20));clearInterval(tick);await ctx.close();
    return {prepareMs:Math.round(ms),longestBlockMs:Math.round(longest)};
  })()`);
  gate(report.S6.prepareMs<=2000,'S6 '+report.S6.prepareMs);
  try{
    const f2=await b.js(readFileSync('tests/round_f2_audio.js','utf8'));
    report.f2={scheduleErrorMs:f2.scheduleErrorMs,pass:true};
  }catch(e){report.f2={pass:false,error:e.message};gate(false,'round_f2_audio '+e.message);}
  // Old raw buffers from main, captured as the old kit plays them.
  await open(b,main,[1180,820],1);
  const old=await b.js(`(async()=>{
    const {prepareKit}=await import('/acoustic-kit.mjs');
    const cymbals=['closed_hat','pedal_hat','open_hat','ride','ride_bell','crash','china','splash'];
    const ctx=new OfflineAudioContext(1,44100,44100),play=await prepareKit(ctx,ctx.destination,'acoustic',cymbals);
    let buffer;const create=ctx.createBufferSource.bind(ctx);
    ctx.createBufferSource=()=>{const s=create();s.start=()=>{buffer=s.buffer;};return s;};
    const out={};
    for(const instrument of cymbals)out[instrument]=[30,90,120].map(velocity=>{play({instrument,velocity},0);return Array.from(buffer.getChannelData(0));});
    return out;
  })()`);
  report.S3old=Object.fromEntries(Object.entries(old).map(([name,layers])=>[name,+Math.max(...layers.map(x=>analyze(Float32Array.from(x),44100).top*100)).toFixed(1)]));
}

async function overlay(b,url){
  await b.send('Emulation.setDeviceMetricsOverride',{width:1180,height:820,deviceScaleFactor:1,mobile:true});
  const before=b.exceptions.length;
  await b.send('Page.navigate',{url:url+'/?job='+JOB}); // the app rewrites the address
  await b.sleep(1500);
  await b.wait("!play.disabled",60);
  // Press at once, before the voices exist.
  await b.js("window.seen=new Set();document.getElementById('play').click()");
  await b.wait('!!kitPlay',20);
  await b.js("audio.pause();const real=kitPlay;kitPlay=(hit,time)=>{seen.add(hit.instrument);real(hit,time);};seekTo(0);document.getElementById('play').click()");
  await b.wait('seen.size===14||audio.ended||audio.currentTime>19',40);
  const r=await b.js("({instruments:seen.size,at:audio.currentTime})");
  await b.js('audio.pause()');
  report.overlay={instruments:r.instruments,exceptions:b.exceptions.length-before};
  gate(r.instruments===14&&b.exceptions.length===before,'overlay '+JSON.stringify(report.overlay));
}

try{
  const main=await server(8842,OUT+'/main-tree','var/server'),url=await server(8840),b=await chrome();
  const only=process.argv[2];
  for(const [name,run] of Object.entries({listenSync,loopPauseSeekStop,filePractice,layout,audio,overlay})){
    if(only&&only!==name)continue;
    console.log('...',name);
    try{await run(b,url,main);}catch(e){failures.push(name+': '+e.message);}
  }
  report.exceptions=b.exceptions;report.failures=failures;
  gate(!b.exceptions.length,'exceptions '+b.exceptions.join('; '));
  writeFileSync(`${OUT}/browser${only?'-'+only:''}.json`,JSON.stringify(report,null,1));
  console.log(JSON.stringify(report,null,1));
  await b.close();
}finally{await stopAll();}
