import assert from 'node:assert/strict';
import {OnsetDetector,LiveFollower,toleranceMs} from '../frontend/live-engine.mjs';
for(const sr of [44100,48000]){
  const pcm=new Float32Array(sr*3);let seed=808;
  const noise=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296*2-1;};
  const times=Array.from({length:16},(_,i)=>.4+i*60/140/4);
  for(const [i,time] of times.entries())for(let j=0;j<sr*.07;j++){
    const t=j/sr,hat=noise()*.5*Math.exp(-t*95),kick=i%4===0?.8*Math.sin(2*Math.PI*70*t)*Math.exp(-t*45):0;
    pcm[Math.round(time*sr)+j]+=(i%3===0?.5:1)*(hat+kick);
  }
  const found=new OnsetDetector(sr).process(pcm);
  assert(times.every(t=>found.some(e=>Math.abs(e.time-t)<=.05)),`fast weak hits ${sr}: ${JSON.stringify({times,found})}`);
  assert(found.some(e=>e.family==='kick')&&found.some(e=>e.family==='cymbal'));
  const events=times.map((_,i)=>({grid_tick:i,instrument:'closed_hat'}));
  const follower=new LiveFollower(events,140,{startTime:.4});
  for(const t of times)follower.hit({time:t,family:'cymbal'});
  assert.equal(follower.notes.filter(n=>n.status==='ok').length,16);
}
assert.equal(toleranceMs(.125),22.5);
console.log('ROUND-08 simultaneous bands, fast weak hits, 44.1/48kHz: PASS');
