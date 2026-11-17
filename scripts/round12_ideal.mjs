// Privileged known-shape causal benchmark only; never imported by the app.
// No generator clock, seed, authored note, current or future residual as input.
import {toleranceMs} from '../frontend/live-engine.mjs';
export class IdealClock {
  constructor({bpm,startTime,subdivision=4,estimatePhase=false}) {
    this.estimatePhase=estimatePhase;this.bpm=bpm;this.start=startTime;this.division=subdivision;this.sum=0;this.n=0;this.last=-Infinity;this.hits=[];
    this.segments=[];let time=startTime;
    for(const rate of [1,1.03,1.08,.97,.92,1,1.08,1]){this.segments.push({time,seconds:60/bpm/rate});time+=16*60/bpm/rate;}
  }
  hit(e){
    if(e.time<this.start||e.time-this.last<=.030)return;this.last=e.time;
    const phase=this.estimatePhase&&this.n?this.sum/this.n:0;
    let k=this.segments.findLastIndex(s=>s.time<=e.time-phase);k=Math.max(0,k);
    const s=this.segments[k],beat=k*16+Math.round((e.time-phase-s.time)/s.seconds*this.division)/this.division;
    const expected=s.time+(beat-k*16)*s.seconds,offset=(e.time-expected-phase)*1000;
    this.hits.push({time:e.time,offset_ms:offset,status:Math.abs(offset)<=toleranceMs(s.seconds/4)?'ok':offset<0?'early':'late'});
    // Optional mean-phase benchmark is a diagnostic, not an optimal bound;
    // it is not an oracle and can still move at classification boundaries.
    if(Math.abs(e.time-expected)<s.seconds/this.division*.35){this.sum+=e.time-expected;this.n++;}
  }
}
