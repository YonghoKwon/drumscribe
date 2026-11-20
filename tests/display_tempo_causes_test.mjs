import assert from 'node:assert/strict';
import test from 'node:test';
import {DisplayTempo} from '../frontend/display-tempo.mjs';

function timingJitter(seed) {
  function random() {
    seed = (Math.imul(seed,1664525)+1013904223) >>> 0;
    return seed/2**32;
  }
  return () => (random()-.5)*(random()<.8 ? .060 : .160);
}

// The clock stays at the starting tempo during transitions. Deliver the
// pattern in time order, including any inserted or displaced attacks.
function phrase(display, start, bpm, beats, {clock=bpm, jitter=()=>0, omit=[], extras=[], displace={}}={}) {
  const attacks = [];
  for (let beat=0; beat<beats; beat+=.5) {
    if (omit.includes(beat)) continue;
    const time = start+beat*60/bpm+jitter()+(displace[beat] ?? 0);
    attacks.push({beat,time,family:beat%1 ? 'cymbal' : 'kick'});
  }
  for (const beat of extras) attacks.push({beat,time:start+beat*60/bpm,family:'snare'});
  return attacks.sort((a,b)=>a.time-b.time).map(attack=>{
    display.observe(attack.time,clock,attack.family);
    return {beat:attack.beat,bpm:display.value};
  });
}

function steady(observations, target, from=0) {
  const tail = observations.filter(o=>o.beat>=from);
  assert.ok(tail.length>0);
  for (const row of tail) {
    assert.ok(Math.abs(row.bpm-target)<=1+1e-9, `beat ${row.beat}, expected ${target}, got ${row.bpm}`);
  }
}

function steadyRiff(changes) {
  const display = new DisplayTempo(126);
  const jitter = timingJitter(37);
  phrase(display,0,126,16,{jitter});
  return phrase(display,960/126,126,16,{jitter,...changes});
}

test('a displaced eighth next to a sixteenth fill preserves the following pulse',()=>{
  steady(steadyRiff({displace:{3.5:.055},extras:[3.25,8.25,10.25]}),126);
});

test('resume after two empty bars and follow a slower pulse',()=>{
  const display = new DisplayTempo(126);
  const jitter = timingJitter(4);
  phrase(display,0,126,8,{jitter});
  steady(phrase(display,960/126,115,16,{clock:126,jitter}),115,8);
});

test('extra attacks between consecutive eighths cannot set a new tempo',()=>{
  steady(steadyRiff({extras:[3.25,8.25,10.25]}),126);
});

test('omitted downbeats and consecutive missing eighths preserve the pulse',()=>{
  steady(steadyRiff({omit:[2,2.5,5,8,8.5,11.5]}),126);
});

test('catch a step within eight beats while the supplied clock still lags',()=>{
  const display = new DisplayTempo(126);
  const jitter = timingJitter(4);
  phrase(display,0,126,16,{jitter});
  steady(phrase(display,960/126,115,16,{clock:126,jitter}),115,8);
});

test('hold a subthreshold change and release the display as evidence accumulates',()=>{
  const display = new DisplayTempo(120);
  const small = phrase(display,0,120.3,16);
  assert.ok(small.slice(-8).every(o=>o.bpm===120));
  const larger = phrase(display,960/120.3,123,16);
  steady(larger,123,8);
  assert.ok(larger.at(-1).bpm>120.5);
});
