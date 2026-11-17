import assert from 'node:assert/strict';
import {BeatPlan,BeatClock} from '../frontend/timing-engine.mjs';

const bars=[{length:4,bpm:120},{length:12,bpm:60},{length:16,bpm:120}];
const plan=new BeatPlan({startTime:1,bpm:120,barBeats:1,subdivision:2,bars});
assert.equal(plan.at(-2).time,.5);
assert.equal(plan.at(2).time,1.5);
assert.equal(plan.now(4.5).measure,3);
assert.equal(plan.endTime,6.5);
const clock=new BeatClock({startTime:1,bpm:120});
clock.followPlan(plan,1.5);
assert.equal(clock.snapshot(2.5).targetBeat,2);
assert.equal(clock.snapshot(2.5).beat,2);
clock.followPlan(plan,4.5);
assert.equal(clock.snapshot(5).targetBeat,5);
