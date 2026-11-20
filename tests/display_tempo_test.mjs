import assert from 'node:assert/strict';
import {DisplayTempo,heldBpm} from '../frontend/display-tempo.mjs';

assert.equal(heldBpm(120,120.499),120);
assert.equal(heldBpm(120,119.501),120);
assert.equal(heldBpm(120,120.5),120.5);
assert.equal(heldBpm(120,119.5),119.5);
const display = new DisplayTempo(120,2);
let start = 2;
for (const bpm of [120,128,119]) {
  for (let step=0;step<40;step++) {
    const jitter = .010*Math.sin(step*1.31);
    display.observe(start+step*.5*60/bpm+jitter,120);
    if (step>=16) assert.ok(Math.abs(display.value-bpm)<=1,`step ${step}: ${display.value} vs ${bpm}`);
  }
  start += 20*60/bpm;
}
