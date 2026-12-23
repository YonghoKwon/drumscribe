// What the tempo check screens work out without the DOM.
import assert from 'node:assert/strict';
import {chart,clockText,compactReport,encodeWav,farFromTarget,joinBlocks,level,logEntry,startText} from '../frontend/beat-report.mjs';

assert.equal(clockText(72.9),'1:12');
const joined=joinBlocks([{time:1,samples:new Float32Array([.1,.2])},{time:1.4,samples:new Float32Array([.3])}],10);
assert.deepEqual([...joined].map(v=>Math.round(v*10)),[1,2,0,0,3]);
assert.equal(joinBlocks([],10).length,0);
const wav=new DataView(encodeWav(new Float32Array([0,1,-1,2]),44100));
assert.equal(wav.byteLength,52);assert.equal(wav.getUint32(24,true),44100);
assert.deepEqual([44,46,48,50].map(at=>wav.getInt16(at,true)),[0,32767,-32768,32767]);
assert.equal(level(new Float32Array(100)),0);assert.equal(level(new Float32Array(100).fill(1)),1);

assert.equal(farFromTarget({target:100,bpm_average:116}),true);
assert.equal(farFromTarget({target:100,bpm_average:86}),false);
assert.equal(farFromTarget({target:null,bpm_average:86}),false);
assert.equal(startText({start_time:2.7,count_in:{count:2}}),'시작 0:02 · 하이햇 2번 세고 시작했어요');
assert.equal(startText({start_time:0,count_in:{count:0}}),'시작 0:00 · 처음부터 연주예요');

const curve=Array.from({length:1500},(_,i)=>({time:i*.5,bpm:100+(i>700?6:0),segment:i<900?0:1,beat:i}));
const result={state:'ok',message:'m',target:100,reference:100,bpm_average:102,curve,count_in:{count:0},
  keep:{ratio:.5,label:'조금 흔들렸어요'},even:{ms:9,label:'고르게'},trend:{label:'6% 빨라짐'},
  spots:[{start:360,end:380,direction:'fast',label:'6:00~6:20 6% 빨라짐'}],habits:{},onsets:[1]};
const small=compactReport(result);
assert.ok(small.curve.length<=603&&small.curve.at(-1).time===curve.at(-1).time&&small.curve.some(r=>r.time===450));
assert.equal(small.onsets,undefined);assert.ok(JSON.stringify(small).length<200000);
const entry=logEntry(result,'');
assert.deepEqual([entry.screen,entry.kind,entry.title,entry.keep_ratio,entry.spots.length],['beat','analysis','악보 없이',.5,1]);

const drawn=chart(result,360,220);
assert.equal(drawn.lines.length,2);assert.equal(drawn.bands.length,2);assert.equal(drawn.spots.length,1);
assert.ok(Math.abs(drawn.time(drawn.x(360))-360)<1e-6);
assert.ok(drawn.y(106)<drawn.y(100)&&drawn.spots[0].x+drawn.spots[0].width<=360);
// A written tempo change moves the band with it.
const changed=chart({...result,curve:[{time:0,bpm:100,segment:0,ref:100},{time:10,bpm:120,segment:0,ref:120}],spots:[]},360,220);
assert.ok(changed.y(120*1.02)>=changed.top);
console.log('tempo check screens: PASS');
