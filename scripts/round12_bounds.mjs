import fs from 'node:fs';
import {IdealClock} from './round12_ideal.mjs';
const jobs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
for(const m of jobs){const r=JSON.parse(fs.readFileSync(m.output,'utf8'));
 const ideal=new IdealClock({bpm:m.bpm,startTime:m.startTime,subdivision:4}),estimated=new IdealClock({bpm:m.bpm,startTime:m.startTime,subdivision:4,estimatePhase:true});
 for(const e of r.onsets){ideal.hit(e);estimated.hit(e);}r.ideal=ideal.hits;r.estimated_phase=estimated.hits;fs.writeFileSync(m.output,JSON.stringify(r));}
