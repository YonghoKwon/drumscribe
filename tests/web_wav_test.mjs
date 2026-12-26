import assert from 'node:assert/strict';
import {encodeWav} from '../frontend/beat-report.mjs';
import {readWav} from '../web/wav.mjs';

// What the page records comes back as the PC app reads it: whole 16-bit steps over 32768.
const samples=Float32Array.from({length:999},(_,i)=>Math.sin(i/7)*.9),file=encodeWav(samples,44100),back=readWav(file,44100);
assert.equal(back.length,999);
back.forEach((v,i)=>assert.equal(v,Math.trunc(samples[i]*(samples[i]<0?32768:32767))/32768));
assert.equal(readWav(file,48000),null);
assert.equal(readWav(new TextEncoder().encode('no sound here at all').buffer,44100),null);
assert.equal(readWav(new ArrayBuffer(3),44100),null);

function wav(kind,bits,channels,bytes,extra=[]){
  const view=new DataView(new ArrayBuffer(44+extra.length+bytes.length)),out=new Uint8Array(view.buffer),text=(at,w)=>out.set(new TextEncoder().encode(w),at);
  text(0,'RIFF');text(8,'WAVE');text(12,'fmt ');view.setUint32(16,16,true);view.setUint16(20,kind,true);view.setUint16(22,channels,true);
  view.setUint32(24,44100,true);view.setUint16(34,bits,true);out.set(extra,36);
  const at=36+extra.length;text(at,'data');view.setUint32(at+4,bytes.length,true);out.set(bytes,at+8);return view.buffer;
}
// 24 bits, both signs, behind a chunk of another kind with an odd length and its padding.
const odd=[...new TextEncoder().encode('LIST'),3,0,0,0,1,2,3,0];
assert.deepEqual([...readWav(wav(1,24,1,[0,0,0x40,0,0,0xC0,255,255,255],odd),44100)],[.5,-.5,-1/8388608]);
assert.deepEqual([...readWav(wav(3,32,2,new Uint8Array(Float32Array.of(.5,-.25,1,0).buffer)),44100)],[.125,.5]);
assert.equal(readWav(wav(1,8,1,[1,2,3]),44100),null);
console.log('web wav: ok');
