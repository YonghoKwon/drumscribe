import fs from 'node:fs';
import {OnsetDetector,LiveFollower,LIVE_PARAMETERS} from '../frontend/live-engine.mjs';
const manifest=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),started=performance.now();
const raw=fs.readFileSync(manifest.pcm),samples=new Float32Array(raw.buffer,raw.byteOffset,raw.byteLength/4);
const detector=new OnsetDetector(manifest.sampleRate),onsets=[],trace=[],follower=new LiveFollower(manifest.events,manifest.bpm,{startTime:manifest.startTime??0});let lastTrace=-1;
for(const time of manifest.clicks||[])detector.excludeClick(time);
for(let offset=0;offset<samples.length;offset+=128){
  const found=detector.process(samples.subarray(offset,offset+128));onsets.push(...found);
  for(const hit of found)if(hit.time>=(manifest.startTime??0))follower.hit(hit);
  follower.advance((offset+128)/manifest.sampleRate);
  const time=(offset+128)/manifest.sampleRate;if(time-lastTrace>=.1){trace.push({time,...follower.snapshot(time)});lastTrace=time;}
}
follower.advance(samples.length/manifest.sampleRate+1);
const elapsed=(performance.now()-started)/1000;
fs.writeFileSync(manifest.output,JSON.stringify({parameters:LIVE_PARAMETERS,seconds:elapsed,duration:samples.length/manifest.sampleRate,
  onsets,notes:follower.notes,resyncs:follower.resyncs,bpm:follower.bpm,trace},null,2)+'\n');
console.log(JSON.stringify({output:manifest.output,seconds:elapsed,onsets:onsets.length,notes:follower.notes.length}));
