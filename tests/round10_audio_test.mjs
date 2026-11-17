import assert from 'node:assert/strict';
import {BeatClock,fitGrid} from '../frontend/timing-engine.mjs';
import {levelProfile} from '../frontend/calibration.mjs';
const points=Array.from({length:30},(_,i)=>({beat:i*.5,time:2+i*.25+(i===12?.15:Math.sin(i)*.002)}));
const fit=fitGrid(points,.5);assert.ok(Math.abs(60/fit.seconds-120)<.1);
const clock=new BeatClock({bpm:120,startTime:2,subdivision:4,mode:'local'});
for(let i=0;i<24;i++)clock.hit({time:2+i*.25});
const before=clock.origin,seconds=clock.seconds,time=8.012,predicted=(time-before)/seconds,beat=Math.round(predicted*4)/4;
const hit=clock.hit({time});assert.ok(Math.abs(hit.offset_ms-(time-before-beat*seconds)*1000)<1e-8,'current hit must not fit its own prediction');
for(const sr of [44100,48000])for(const delay of [.025,.060]){
  let Processor;const messages=[];globalThis.sampleRate=sr;globalThis.currentTime=1;
  globalThis.AudioWorkletProcessor=class{constructor(){this.port={postMessage:x=>messages.push(x)};}};
  globalThis.registerProcessor=(_,ctor)=>Processor=ctor;
  await import(`../frontend/live-worklet.mjs?calibration=${sr}:${delay}`);
  const worklet=new Processor();worklet.port.onmessage({data:{type:'configure',latencySeconds:delay}});
  worklet.port.onmessage({data:{type:'click',time:1.4}});
  const pcm=new Float32Array(sr*2);
  for(let i=0;i<sr*.012;i++)pcm[Math.round((.4+delay)*sr)+i]=.035*Math.sin(2*Math.PI*2400*i/sr)*Math.exp(-600*i/sr);
  for(let i=0;i<sr*.12;i++)pcm[Math.round((1+delay)*sr)+i]=.8*Math.sin(2*Math.PI*70*i/sr)*Math.exp(-50*i/sr);
  for(let i=0;i<pcm.length;i+=128){globalThis.currentTime=1+i/sr;worklet.process([[pcm.subarray(i,i+128)]]);}
  const events=messages.flatMap(m=>m.events||[]);
  assert.ok(events.length>0&&events.every(e=>Math.abs(e.time-2)<=.003),JSON.stringify({sr,delay,events}));
  assert.ok(events.every(e=>Math.abs(e.rawTime-e.time-delay)<1e-9));
}
{
  const sr=44100,pcm=new Float32Array(sr*12);let state=901;
  const noise=()=>{state=(1664525*state+1013904223)>>>0;return state/4294967296-.5;};
  for(let i=0;i<pcm.length;i++)pcm[i]=noise()*.0001;
  const sections=[{start:2,end:5},{start:5,end:8},{start:8,end:11}];
  for(const [b,s] of sections.entries())for(let j=0;j<5;j++){
    const at=Math.round((s.start+.2+j*.5)*sr);let previous=0;
    for(let i=0;i<sr*.12;i++){const t=i/sr,n=noise(),x=b===0?.8*Math.sin(2*Math.PI*70*t):b===1?n*.5+.4*Math.sin(2*Math.PI*190*t):(n-previous)*.5;previous=n;pcm[at+i]+=x*Math.exp(-t*(b===2?95:60));}
  }
  const profile=levelProfile(pcm,sr,sections);assert.ok(profile.noiseRms>0&&profile.counts.every(n=>n>=2));
  assert.ok(profile.minimumFluxByBand.every(x=>Number.isFinite(x)&&x>=.012));
}
console.log('causal timing, delayed worklet clicks/drums and room levels: PASS');
// The first render quantum may follow construction by several audio blocks.
// This used to shift every real-file hit early by the graph connection gap.
{
  const sr=44100,gap=.032;let Processor;const messages=[];
  globalThis.sampleRate=sr;globalThis.currentTime=1;
  globalThis.AudioWorkletProcessor=class{constructor(){this.port={postMessage:x=>messages.push(x)};}};
  globalThis.registerProcessor=(_,ctor)=>Processor=ctor;
  await import('../frontend/live-worklet.mjs?first-quantum-gap');const worklet=new Processor();
  const pcm=new Float32Array(sr*2);
  for(let i=0;i<sr*.12;i++)pcm[Math.round(.5*sr)+i]=.8*Math.sin(2*Math.PI*70*i/sr)*Math.exp(-50*i/sr);
  for(let i=0;i<pcm.length;i+=128){globalThis.currentTime=1+gap+i/sr;worklet.process([[pcm.subarray(i,i+128)]]);}
  assert.ok(messages.flatMap(m=>m.events||[]).some(e=>Math.abs(e.time-(1+gap+.5))<=.003),'render frame must anchor physical attack time');
}
