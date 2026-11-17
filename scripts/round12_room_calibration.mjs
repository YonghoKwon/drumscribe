import fs from 'node:fs';
import {loopbackLatency} from '../frontend/calibration.mjs';
const m=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),bytes=fs.readFileSync(m.pcm),pcm=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4);
fs.writeFileSync(m.output,JSON.stringify(loopbackLatency(pcm,m.sr,m.times)));
