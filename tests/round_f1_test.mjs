import assert from 'node:assert/strict';
import test from 'node:test';
import {BeatPlan} from '../frontend/timing-engine.mjs';
import {scoreSchedule} from '../frontend/score-audio.mjs';
import {pedalAction,pedalSettings} from '../frontend/pedals.mjs';

test('two laps with a pickup, lead-in, half tick, chord and tempo change',()=>{
  const events=[0,8,8.5,12,12,20,28].map((tick,i)=>({
    instrument:i===4?'snare':'kick',grid_tick:Math.floor(tick),subtick:tick%1*2
  }));
  const times=[];
  for(const startTime of [1,5.5]){
    const plan=new BeatPlan({startTime,bpm:120,leadBars:1,barBeats:1,
      bars:[{length:4,bpm:120},{length:16,bpm:60}]});
    const pump=scoreSchedule(events,plan,8,28,(_,at)=>times.push(at));
    for(let now=startTime-.5;now<plan.endTime;now+=.025)pump(now);
  }
  const expected=[1,1.0625,1.5,1.5,3.5,5.5,5.5625,6,6,8];
  assert.equal(times.length,expected.length);
  const max=Math.max(...times.map((t,i)=>Math.abs(t-expected[i])*1000));
  assert.ok(max<=1);
  console.log('schedule max error (ms)',max);
});

test('pedal keys, editing, local preferences and unavailable storage',()=>{
  const store=new Map(),storage={getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)};
  const defaults={left:'previous',right:'next'};
  assert.deepEqual(pedalSettings(storage),defaults);
  const mapped=pedalSettings(storage,{left:'restart',right:'toggle'});
  assert.deepEqual(pedalSettings(storage),mapped);
  for(const key of ['ArrowLeft','ArrowUp','PageUp'])assert.equal(pedalAction({key},mapped),'restart');
  for(const key of ['ArrowRight','ArrowDown','PageDown',' ','Enter'])assert.equal(pedalAction({key},mapped),'toggle');
  for(const event of [{target:{closest:()=>true}},{target:{isContentEditable:true}},{repeat:true},{ctrlKey:true}]){
    assert.equal(pedalAction({key:'Enter',...event},mapped),undefined);
  }
  assert.deepEqual(pedalSettings({setItem(){throw Error();}},mapped),defaults);
  assert.deepEqual(pedalSettings(undefined),defaults);
});
