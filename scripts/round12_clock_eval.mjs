import fs from 'node:fs';
import {BeatClock} from '../frontend/timing-engine.mjs';
import {IdealClock} from './round12_ideal.mjs';
const input=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),rows=[];
for(const item of input){
 const result=JSON.parse(fs.readFileSync(item.source,'utf8'));
 const clock=new BeatClock({bpm:130,startTime:2,subdivision:4,mode:'local'}),ideal=new IdealClock({bpm:130,startTime:2,subdivision:4});
 const estimated=new IdealClock({bpm:130,startTime:2,subdivision:4,estimatePhase:true});
 const target=[],trace=[];let cursor=0;
 for(const sample of result.trace){
  while(cursor<result.onsets.length&&result.onsets[cursor].time<=sample.time){const e=result.onsets[cursor++];const h=clock.hit(e);ideal.hit(e);estimated.hit(e);if(h)target.push({...h,offset_ms:h.target_ms,status:Math.abs(h.target_ms)<=Math.min(40,.18*15/130*1000)?'ok':h.target_ms<0?'early':'late'});}
  trace.push({...sample,...clock.snapshot(sample.time)});
 }
 result.local=clock.hits;result.target=target;result.trace=trace;result.ideal=ideal.hits;result.estimated_phase=estimated.hits;
 fs.writeFileSync(item.output,JSON.stringify(result));rows.push(item.output);
}
console.log(JSON.stringify(rows));
