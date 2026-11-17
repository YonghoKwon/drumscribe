import fs from 'node:fs';
import {OnsetDetector,LiveFollower} from '../frontend/live-engine.mjs';
import {BeatClock} from '../frontend/timing-engine.mjs';
const m=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),bytes=fs.readFileSync(m.pcm),pcm=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4);
const detector=new OnsetDetector(m.sampleRate);for(const t of m.clicks||[])detector.excludeClick(t);
const target=new BeatClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,mode:'target'});
const local=new BeatClock({bpm:m.bpm,startTime:m.startTime,subdivision:m.subdivision||4,mode:'local'});
const follower=new LiveFollower(m.events||[],m.bpm,{startTime:m.startTime});
const onsets=[],trace=[];let nextTrace=0;const started=performance.now();
for(let i=0;i<pcm.length;i+=128){const now=(i+128)/m.sampleRate;
  for(const e of detector.process(pcm.subarray(i,i+128))){onsets.push(e);target.hit(e);local.hit(e);follower.hit(e,now);}
  follower.advance(now);
  if(now>=nextTrace){trace.push({time:now,...local.snapshot(now),follower:follower.snapshot(now)});nextTrace+=.02;}
}
follower.advance(pcm.length/m.sampleRate+.3);
fs.writeFileSync(m.output,JSON.stringify({onsets,target:target.hits,local:local.hits,trace,notes:follower.notes,resyncs:follower.resyncs,seconds:(performance.now()-started)/1000}));
