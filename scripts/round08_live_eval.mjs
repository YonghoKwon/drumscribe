import fs from 'node:fs';
import {OnsetDetector,SingleFluxDetector,LiveFollower,LocalFollower,LIVE_PARAMETERS} from '../frontend/live-engine.mjs';
const manifest=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),started=performance.now();
const raw=fs.readFileSync(manifest.pcm),samples=new Float32Array(raw.buffer,raw.byteOffset,raw.byteLength/4);
const Detector=manifest.detector==='single'?SingleFluxDetector:OnsetDetector;
const legacy={fftSize:1024,hop:256,refractorySeconds:.045,historyFrames:96,thresholdRatio:2.8,peakDecay:.992,peakFraction:.15,minimumFlux:.012};
const detector=new Detector(manifest.sampleRate,manifest.parameters||(manifest.detector==='single'?legacy:{})),onsets=[],trace=[];
const Follower=manifest.method==='local'?LocalFollower:LiveFollower;
const follower=new Follower(manifest.events,manifest.bpm,{startTime:manifest.startTime??0,method:manifest.method});let lastTrace=-1;
for(const time of manifest.clicks||[])detector.excludeClick(time);
for(let offset=0;offset<samples.length;offset+=128){
  const found=detector.process(samples.subarray(offset,offset+128));onsets.push(...found);
  for(const hit of found)if(hit.time>=(manifest.startTime??0)-.050)follower.hit(hit);
  const time=(offset+128)/manifest.sampleRate;follower.advance(time);
  if(time-lastTrace>=.1){trace.push({time,...follower.snapshot(time)});lastTrace=time;}
}
follower.advance(samples.length/manifest.sampleRate+1);
fs.writeFileSync(manifest.output,JSON.stringify({parameters:LIVE_PARAMETERS,method:manifest.method||LIVE_PARAMETERS.tracker,
  seconds:(performance.now()-started)/1000,duration:samples.length/manifest.sampleRate,onsets,notes:follower.notes,
  resyncs:follower.resyncs,bpm:follower.bpm,trace,stateChanges:follower.stateChanges||[]})+'\n');
console.log(JSON.stringify({output:manifest.output,seconds:(performance.now()-started)/1000,onsets:onsets.length,notes:follower.notes.length}));
