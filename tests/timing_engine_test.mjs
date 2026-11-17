import assert from 'node:assert/strict';
import {BeatClock,BeatPlan,countLabel} from '../frontend/timing-engine.mjs';
const clock=new BeatClock({bpm:120,startTime:1,subdivision:2});
assert.equal(clock.hit({time:.9}),null);
for(let i=0;i<32;i++)clock.hit({time:1+i*.25});
assert.ok(Math.abs(clock.snapshot(9).bpm-120)<.001);
assert.equal(clock.summary().ok_ratio,1);
assert.equal(clock.snapshot(10).lost,false);
assert.equal(clock.snapshot(14).lost,true);
const faster=new BeatClock({bpm:120,startTime:1,subdivision:2,mode:'local'});
for(let i=0;i<48;i++)faster.hit({time:1+i*.25/1.08});
assert.ok(Math.abs(faster.snapshot(12).bpm-129.6)<1);
assert.ok(faster.snapshot(12).gapBeats>0);
assert.ok(faster.snapshot(12).gapMs<0);
const correction=new BeatClock({bpm:120,startTime:0});
correction.correct(1.1,.5);assert.ok(correction.snapshot(.5).beat>1&&correction.snapshot(.5).beat<1.1);
const phase=correction.origin;correction.correct(8,.5);assert.equal(correction.origin,phase);
for(const leadBars of [0,1,2,3,4])for(const subdivision of [1,2,4]){
  const p=new BeatPlan({bpm:120,startTime:10,leadBars,startBar:33,subdivision,soundBars:1,silentBars:3});
  assert.equal(p.at(p.first).time,10-leadBars*2);
  assert.equal(p.at(0).measure,33);
  assert.equal(p.at(0).strong,true);
  assert.deepEqual([0,1,2,3,4].map(b=>p.at(b*4*subdivision).audible),[true,false,false,false,true]);
  for(let i=p.first;i<0;i++)assert.equal(p.at(i).audible,true);
}
assert.deepEqual(Array.from({length:8},(_,i)=>countLabel(i,2)),['1','&','2','&','3','&','4','&']);
assert.deepEqual(Array.from({length:4},(_,i)=>countLabel(i,4)),['1','e','&','a']);
console.log('independent beat clock, silence and signed bars: PASS');
