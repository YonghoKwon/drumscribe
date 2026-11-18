import test from 'node:test';
import assert from 'node:assert/strict';
import {listeningPlan} from '../frontend/listen-plan.mjs';
import {scoreSchedule} from '../frontend/score-audio.mjs';
import {ClickScheduler} from '../frontend/timing-engine.mjs';

test('three adjacent listening laps keep count, attacks and clicks on one clock',()=>{
  const bars=[{length:16,bpm:100},{length:12,bpm:105},{length:16,bpm:120}];
  const events=[15,16,16,24,27.5,28].map(tick=>({instrument:'kick',grid_tick:tick}));
  const attacks=[], clicks=[], plans=[];
  let boundary=2;
  for(let lap=1;lap<=3;lap++){
    const plan=listeningPlan(bars,2,2,105,boundary,1,false,lap,{audible:true});
    plans.push(plan);
    const pump=scoreSchedule(events,plan,16,28,(hit,time)=>attacks.push({lap,tick:hit.grid_tick,time}));
    // Capture the scheduler events without an audio device.
    const ctx={currentTime:boundary-.1,destination:{},createOscillator:()=>({
      frequency:{},connect(dest){return dest;},start(){},stop(){}}),createGain:()=>({
      gain:{setValueAtTime(){},exponentialRampToValueAtTime(){}},connect(){}})};
    const scheduler=new ClickScheduler(ctx,plan);
    while(ctx.currentTime<plan.endTime){
      scheduler.pump();pump(ctx.currentTime);ctx.currentTime+=.025;
    }
    clicks.push(...scheduler.events);
    boundary=plan.endTime;
  }
  assert.deepEqual(plans.map(p=>p.leadBars),[1,0,0]);
  assert.deepEqual(plans.slice(1).map((p,i)=>p.startTime-plans[i].endTime),[0,0]);
  assert.deepEqual(attacks.map(a=>a.tick),[16,24,27.5,16,24,27.5,16,24,27.5]);
  assert.equal(new Set(attacks.map(a=>a.time)).size,9);
  assert.equal(clicks.length,12);
  assert.equal(new Set(clicks.map(c=>c.time)).size,12);
  for(const plan of plans){
    assert.ok(attacks.some(a=>a.time===plan.startTime));
    assert.ok(clicks.some(c=>c.time===plan.startTime));
  }
  assert.equal(listeningPlan(bars,2,2,105,boundary,1,true,2,{}).leadBars,1);
});
