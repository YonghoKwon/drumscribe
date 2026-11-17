import assert from 'node:assert/strict';
import {loopbackLatency,manualLatency,loadProfile,saveProfile,profileKey} from '../frontend/calibration.mjs';
const rows=[];
for(const sr of [44100,48000])for(const delayMs of [25,60]){
  const times=Array.from({length:8},(_,i)=>.5+i*.75),pcm=new Float32Array(sr*7);
  let state=817;const noise=()=>{state=(1664525*state+1013904223)>>>0;return state/4294967296-.5;};
  for(let i=0;i<pcm.length;i++)pcm[i]=noise()*.006;
  for(const time of times){const at=Math.round((time+delayMs/1000)*sr);
    for(let i=0;i<.012*sr;i++)pcm[at+i]+=.035*Math.sin(2*Math.PI*2400*i/sr)*Math.exp(Math.log(.0001/.035)*i/(.012*sr));
    // A quieter late room reflection must not replace the first arrival.
    for(let i=0;i<.012*sr;i++)pcm[at+Math.round(.045*sr)+i]+=.008*Math.sin(2*Math.PI*2400*i/sr)*Math.exp(-500*i/sr);
  }
  const automatic=loopbackLatency(pcm,sr,times);
  const taps=times.map((t,i)=>t+delayMs/1000+[-.004,.002,-.001,.003,-.003,.001,.004,-.002][i]);
  const manual=manualLatency(times,taps);
  assert.ok(Math.abs(automatic.latencyMs-delayMs)<=3,JSON.stringify(automatic));
  assert.ok(Math.abs(manual.latencyMs-delayMs)<=3);
  rows.push({sr,delayMs,automatic,manual});
}
assert.throws(()=>manualLatency([1,2,3,4,5,6,7,8],[1.02,2.02]),/8번/);
assert.throws(()=>loopbackLatency(new Float32Array(48000*8),48000,[1,2,3,4,5,6,7,7.4]),/찾지 못/);
const data=new Map(),storage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};
const a=profileKey({deviceId:'mic-a',groupId:'a'},{deviceId:'default',groupId:'speaker-a'},44100);
const b=profileKey({deviceId:'mic-b',groupId:'b'},{deviceId:'default',groupId:'speaker-a'},44100);
saveProfile(storage,a,{latencyMs:25});assert.equal(loadProfile(storage,a).latencyMs,25);assert.equal(loadProfile(storage,b).latencyMs,0);
assert.notEqual(a,profileKey({deviceId:'mic-a',groupId:'a'},{deviceId:'default',groupId:'speaker-b'},44100));
console.log(JSON.stringify({pass:true,rows,device_isolation:true}));
