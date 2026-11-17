import fs from 'node:fs';
import {OnsetDetector} from '../frontend/live-engine.mjs';
const m=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),bytes=fs.readFileSync(m.pcm),pcm=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4);
const d=new OnsetDetector(m.sampleRate,m.parameters||{}),onsets=[];
for(let i=0;i<pcm.length;i+=128)onsets.push(...d.process(pcm.subarray(i,i+128)));
fs.writeFileSync(m.output,JSON.stringify({onsets}));
