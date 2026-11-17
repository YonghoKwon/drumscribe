import assert from 'node:assert/strict';
import {BeatClock} from '../frontend/timing-engine.mjs';
const c=new BeatClock({bpm:120,startTime:1,subdivision:4,mode:'local'});
for(let i=0;i<96;i++)c.hit({time:1+i*.25});
assert.equal(c.snapshot(24).displayBpm,120);assert.ok(c.windowBeats>=16);
const prefix=JSON.stringify(c.hits);c.hit({time:25.04});assert.equal(JSON.stringify(c.hits.slice(0,-1)),prefix,'later observations cannot revise earlier judgements');
const raw=c.seconds;c.displayBpm=120.1;c.hit({time:25.25});assert.equal(c.displayBpm,120.1,'sub-0.5 BPM change keeps display');
assert.ok(Number.isFinite(raw));assert.ok(c.hits.at(-1).bpm!==undefined);
console.log('stable window, display hysteresis, causal prefix: PASS');
