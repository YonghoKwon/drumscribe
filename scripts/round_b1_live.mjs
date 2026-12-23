// Replay PCM through the real live onset detector and TempoFollower.
// Usage: node round_b1_live.mjs <manifest.json> <output.json>
import fs from 'node:fs';
import {OnsetDetector} from '../frontend/live-engine.mjs';
import {TempoFollower} from '../frontend/tempo-follow.mjs';

const {pcm,rate,runs}=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const bytes=fs.readFileSync(pcm);
const audio=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4);
const detector=new OnsetDetector(rate),onsets=[];
for(let at=0;at<audio.length;at+=128){
  for(const hit of detector.process(audio.subarray(at,at+128)))onsets.push({...hit,available:Math.min(audio.length,at+128)/rate});
}
const output=runs.map(target=>{
  const follower=new TempoFollower({target}),trace=[];let next=0;
  for(let frame=0;frame*.05<audio.length/rate;frame++){
    const now=frame*.05;
    while(next<onsets.length&&onsets[next].available<=now)follower.hit(onsets[next++]);
    const s=follower.snapshot(now);
    trace.push([Number(now.toFixed(2)),s.bpm,s.state,s.resting?1:0]);
  }
  return trace;
});
fs.writeFileSync(process.argv[3],JSON.stringify(output));
