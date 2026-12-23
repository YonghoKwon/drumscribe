// The additions for the screens leave the frozen realtime engine's results as they were.
// The hash is what tag round-b1-engine-freeze-2 gives for tempo_golden_cases.mjs.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {TempoFollower} from '../frontend/tempo-follow.mjs';
import {trace} from './tempo_golden_cases.mjs';

assert.equal(createHash('sha256').update(JSON.stringify(trace(TempoFollower))).digest('hex'),
  'bebe3dfba0cbcd4951937691dec7c7d6035a392e1aa2bb2203e7210b959e8983');

// Half and double: the same playing read at the other beat.
const follower=new TempoFollower({target:60});
let last;
for(let i=0;i<64;i++){follower.hit({time:1+i*.25,strength:1,family:i%4===2?'snare':i%2?'cymbal':'kick'});last=follower.snapshot(1+i*.25);}
follower.setFactor(.5);
const half=follower.snapshot(1+63*.25+.1);
assert.ok(Math.abs(half.bpm-last.bpm/2)<=.1);
follower.setFactor(2);
assert.ok(Math.abs(follower.snapshot(1+63*.25+.1).bpm-last.bpm*2)<=.1);
const own=new TempoFollower();
for(let i=0;i<64;i++){own.hit({time:1+i*.25,strength:1,family:i%4===2?'snare':i%2?'cymbal':'kick'});own.snapshot(1+i*.25);}
const before=own.snapshot(17);own.setFactor(.5);const after=own.snapshot(17);
assert.ok(Math.abs(after.reference-before.reference/2)<=.1&&after.state===before.state);
console.log('realtime engine unchanged, half/double: PASS');
