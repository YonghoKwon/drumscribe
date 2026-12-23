import assert from 'node:assert/strict';
import {kitState,NAMES} from '../frontend/drum-kit-view.mjs';
import {INSTRUMENTS} from '../frontend/drum-voices.mjs';

const spt=15/100; // 100 BPM
const lit=(events,tick,...range)=>Object.keys(kitState(events,tick,spt,...range).lit).sort();

// Every instrument lights at its own position and not a moment before.
const all=INSTRUMENTS.map((instrument,i)=>({instrument,grid_tick:4*i,subtick:i%2,velocity:90}));
for(const [i,name] of INSTRUMENTS.entries()){
  const at=4*i+(i%2)/2;
  assert.ok(!lit(all,at-.01).includes(name),name+' early');
  assert.deepEqual(lit(all,at),[name]);
  assert.deepEqual(kitState(all,at,spt).now,[name]);
  assert.deepEqual(lit(all,at+1.2),[],name+' stays on');
  assert.ok(NAMES[name]);
}

// Loop and seek: nothing from before the range or from outside it.
const bars=[{instrument:'crash',grid_tick:15},{instrument:'kick',grid_tick:16},{instrument:'snare',grid_tick:32}];
assert.deepEqual(lit(bars,16,16,32),['kick']);
assert.deepEqual(lit(bars,32,16,32),[]);
assert.deepEqual(lit(bars,15.5,16,32),[]);
assert.deepEqual(kitState(bars,10,spt,16,32).next,['kick']);
assert.deepEqual(kitState(bars,31,spt,16,32).next,[]);
assert.deepEqual(kitState(bars,null,spt),{lit:{},now:[],next:[],hat:'closed'});

// The same position gives the same picture whatever was asked before (pause, seek).
const frozen=JSON.stringify(kitState(bars,16.2,spt,0,48));
kitState(bars,32.1,spt,0,48);
assert.equal(JSON.stringify(kitState(bars,16.2,spt,0,48)),frozen);

// Accent, normal and ghost differ in brightness.
const marks=[{instrument:'snare',grid_tick:0,velocity:30,ghost:true},{instrument:'kick',grid_tick:0,velocity:90},{instrument:'crash',grid_tick:0,velocity:118,accent:true}];
const state=kitState(marks,0,spt);
assert.ok(state.lit.snare.level<state.lit.kick.level&&state.lit.kick.level<state.lit.crash.level);
assert.deepEqual([state.lit.snare.strength,state.lit.kick.strength,state.lit.crash.strength],['ghost','normal','accent']);
assert.deepEqual(state.now,['crash','snare','kick']);

// Hi-hat opening follows the last hi-hat hit; next lists simultaneous hits.
const hats=[{instrument:'open_hat',grid_tick:0},{instrument:'pedal_hat',grid_tick:4},{instrument:'closed_hat',grid_tick:8},{instrument:'kick',grid_tick:8}];
assert.equal(kitState(hats,3,spt).hat,'open');
assert.equal(kitState(hats,6,spt).hat,'pedal');
assert.equal(kitState(hats,9,spt).hat,'closed');
assert.equal(kitState(hats,6,spt,5,20).hat,'closed');
assert.deepEqual(kitState(hats,6,spt).next.sort(),['closed_hat','kick']);
console.log('PASS round_k1_kit_test');
