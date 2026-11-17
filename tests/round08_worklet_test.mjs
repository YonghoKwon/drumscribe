import assert from 'node:assert/strict';
for(const sr of [44100,48000]){
  const messages=[];let Processor;
  globalThis.sampleRate=sr;globalThis.currentTime=1;
  globalThis.AudioWorkletProcessor=class {constructor(){this.port={postMessage:x=>messages.push(x)};}};
  globalThis.registerProcessor=(name,ctor)=>{Processor=ctor;};
  await import(`../frontend/live-worklet.mjs?sampleRate=${sr}`);
  const worklet=new Processor();const setupBlocks=100;
  for(let i=0;i<setupBlocks;i++){globalThis.currentTime=1+i*128/sr;worklet.process([[]]);}
  const pcm=new Float32Array(sr);
  for(let j=0;j<sr*.1;j++)pcm[Math.round(.4*sr)+j]=.8*Math.sin(2*Math.PI*70*j/sr)*Math.exp(-j/sr*60);
  for(let i=0;i<pcm.length;i+=128){globalThis.currentTime=1+(setupBlocks*128+i)/sr;worklet.process([[pcm.subarray(i,i+128)]]);}
  const events=messages.flatMap(m=>m.events||[]),expected=1+setupBlocks*128/sr+.4;
  assert(events.some(e=>Math.abs(e.time-expected)<.025),`clock includes disconnected setup ${sr}`);
}
console.log('Worklet clock before source connection 44.1/48kHz: PASS');
