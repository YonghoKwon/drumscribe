// Realtime tempo follower on synthetic onsets.
import assert from 'node:assert/strict';
import {TempoFollower} from '../frontend/tempo-follow.mjs';

// Eighth-note groove: kick/snare on beats, hat on every half.
function groove(beats,bpm,start=1,offset=0){
  const out=[];
  for(let i=0;i<beats*2;i++){
    const time=start+i*30/bpm,jitter=.006*Math.sin(i*7.3);
    out.push({time:time+offset+jitter,strength:1,family:i%2?'cymbal':i%4?'snare':'kick'});
  }
  return out;
}
function play(follower,onsets){
  const trace=[];let next=0;const end=onsets.at(-1).time;
  for(let now=0;now<=end;now+=.05){
    while(next<onsets.length&&onsets[next].time<=now)follower.hit(onsets[next++]);
    trace.push({now,...follower.snapshot(now)});
  }
  return trace;
}

assert.equal(new TempoFollower({target:120}).snapshot(0).label,'치기 시작하면 바로 잡아요');

// Whenever it starts and whatever the target, the pace itself is read.
for(const target of [100,120,160,null]){
  const trace=play(new TempoFollower({target}),groove(40,120,2.317));
  for(const s of trace.filter(s=>s.now>6.4))assert.ok(Math.abs(s.bpm-120)<=1,`target ${target}: ${s.bpm} at ${s.now}`);
}
const onTarget=play(new TempoFollower({target:120}),groove(40,120));
assert.ok(onTarget.filter(s=>s.now>5).every(s=>s.state==='good'&&s.steady==='even'));
assert.equal(onTarget.at(-1).label,'딱 좋아요');
const own=play(new TempoFollower(),groove(40,97));
assert.equal(own.at(-1).referenceKind,'own');
assert.ok(Math.abs(own.at(-1).reference-97)<1);

// A speed-up of just over 4% is told within eight beats; a long silence reads as resting.
const step=1+32*.5,faster=new TempoFollower({target:120});
const trace=play(faster,[...groove(32,120),...groove(32,125,step)]);
const told=trace.find(s=>s.state.endsWith('fast'));
assert.ok(told&&told.now-step<=8*60/125,'told at '+(told&&told.now-step));
assert.match(trace.at(-1).label,/조금 빨라요 \+\d/);
assert.equal(faster.snapshot(trace.at(-1).now+3).resting,true);

// Four hat hits count the player in: nothing is judged until the drums enter.
const hats=Array.from({length:4},(_,i)=>({time:1+i*.6,strength:.5,family:'cymbal'}));
const counted=play(new TempoFollower({target:120}),[...hats,...groove(32,120,3.4)]);
assert.ok(counted.filter(s=>s.now>1.1&&s.now<3.35).every(s=>s.state==='counting'&&s.label==='세는 중'));
assert.ok(counted.every(s=>!/fast|slow/.test(s.state)));
assert.ok(Math.abs(counted.at(-1).bpm-120)<=1);
// A ninth hat in a row means the hats are the playing.
const only=play(new TempoFollower({target:120}),groove(24,120).map(o=>({...o,family:'cymbal'})));
assert.equal(only.at(-1).state,'good');
assert.ok(only.filter(s=>s.now>4).every(s=>!s.counting));

// Taps followed by a long pause are not the start.
const tapped=play(new TempoFollower({target:120}),[{time:.5,strength:1,family:'snare'},...groove(24,120,5)]);
assert.ok(Math.abs(tapped.at(-1).bpm-120)<=1);
console.log('tempo follow tests passed');

// Shuffle, triplets and a fast groove stay on the target beat; playing that
// really is at .75 or 1.3 times the target is still followed.
function feel(bpm,fractions,beats=48){
  return Array.from({length:beats},(_,beat)=>fractions.map((part,i)=>({
    time:1+(beat+part)*60/bpm+.006*Math.sin((beat*fractions.length+i)*7.3),strength:1,
    family:i?'cymbal':beat%2?'snare':'kick'}))).flat();
}
for(const [bpm,fractions,target] of [[130,[0,2/3],130],[96,[0,1/3,2/3],96],[190,[0,.5],190],
  [72,[0,.5],96],[125,[0,.5],96]]){
  const trace=play(new TempoFollower({target}),feel(bpm,fractions));
  const late=trace.filter(s=>s.now>1+8*60/bpm);
  const wrong=late.filter(s=>Math.abs(s.bpm-bpm)>2);
  assert.ok(!wrong.length,`${bpm} with target ${target}: ${wrong[0]?.bpm} at ${wrong[0]?.now.toFixed(2)}`);
}
console.log('metre tests passed');
