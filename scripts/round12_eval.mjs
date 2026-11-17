import fs from 'node:fs';
import {OnsetDetector,LiveFollower} from '../frontend/live-engine.mjs';
import {BeatClock} from '../frontend/timing-engine.mjs';
import {IdealClock} from './round12_ideal.mjs';
import {FlowFollower} from '../frontend/performance-engine.mjs';
const m=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),bytes=fs.readFileSync(m.pcm),pcm=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4);
const latency=m.latencySeconds||0;
const detector=new OnsetDetector(m.sampleRate,m.detectorParameters||{});for(const t of m.clicks||[])detector.excludeClick(t+latency);
const target=new BeatClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,mode:'target'});
const local=new BeatClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,mode:'local'});
const performanceClock=new BeatClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,mode:'local'});
const follower=new FlowFollower(m.events||[],m.bpm,{startTime:m.startTime,clock:performanceClock});
const ideal=new IdealClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4});
const estimated=new IdealClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,estimatePhase:true});
const onsets=[],trace=[];let nextTrace=0;const started=performance.now();
for(let i=0;i<pcm.length;i+=128){const now=(i+128)/m.sampleRate;
  for(const raw of detector.process(pcm.subarray(i,i+128))){
    const e={...raw,rawTime:raw.time,time:raw.time-latency};
    onsets.push(e);target.hit(e);local.hit(e);ideal.hit(e);estimated.hit(e);follower.hit(e,now);
  }
  follower.advance(now);
  if(now>=nextTrace){trace.push({time:now,...performanceClock.snapshot(now),displayBpm:target.snapshot(now).displayBpm,follower:follower.snapshot(now)});nextTrace+=.02;}
}
follower.advance(pcm.length/m.sampleRate+.3);
fs.writeFileSync(m.output,JSON.stringify({onsets,ideal:ideal.hits,estimated_phase:estimated.hits,target:target.hits,local:local.hits,trace,notes:follower.notes,resyncs:follower.resyncs,seconds:(performance.now()-started)/1000}));
