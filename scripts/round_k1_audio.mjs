// Before (origin/main export) and after WAVs through the real playback chain. Run from the repo root.
import {mkdirSync,writeFileSync} from 'node:fs';
import {OUT,server,chrome,stopAll} from './round_k1_cdp.mjs';
import {analyze,spectrum} from '../tests/round_k1_analyze.mjs';

const ORDER=['kick','snare','side_stick','high_tom','mid_tom','floor_tom','closed_hat','pedal_hat','open_hat',
  'ride','ride_bell','crash','china','splash'];
const LONG={crash:5,ride:4.5,china:4,ride_bell:4};
const events=[],sections=[];
let at=.5;
for(const instrument of ORDER){
  sections.push([instrument,at]);
  // ghost, normal, normal (alternate take), accent
  [{velocity:36,ghost:instrument==='snare'},{velocity:88},{velocity:88},{velocity:118,accent:true}]
    .forEach((hit,i)=>events.push({instrument,...hit,time:at+i*.55}));
  at+=LONG[instrument]??3.2;
}
sections.push(['groove',at]);
const sixteenth=15/96;
for(let bar=0;bar<4;bar++){
  const add=(step,instrument,velocity,extra={})=>events.push({instrument,velocity,...extra,time:at+(bar*16+step)*sixteenth});
  for(let step=0;step<16;step+=2)add(step,bar===2?'ride':bar===3&&step===14?'open_hat':'closed_hat',step%4?62:88);
  if(bar===0)add(0,'crash',112,{accent:true});
  for(const step of [0,7,8,10])add(step,'kick',step===7?70:100);
  for(const step of [4,12])add(step,'snare',118,{accent:true});
  for(const step of [2,7,9,15])add(step,'snare',32,{ghost:true});
  if(bar===3)[[12,'high_tom'],[13,'mid_tom'],[14,'floor_tom'],[15,'floor_tom']].forEach(([s,n])=>add(s,n,104));
}
events.push({instrument:'crash',velocity:118,accent:true,time:at+64*sixteenth},{instrument:'kick',velocity:110,time:at+64*sixteenth});
events.sort((a,b)=>a.time-b.time);
const total=at+64*sixteenth+3.5,rate=44100;

// A few hits of every voice tuned against the reference recordings.
function compare(){
  const events=[],sections=[];let at=.5;
  for(const [label,instrument,velocities] of [['snare ghost, normal, accent','snare',[30,90,120]],['closed hat','closed_hat',[90,90,110]],
    ['open hat','open_hat',[90,90,110]],['kick','kick',[90,90,110]]]){
    sections.push([label,at]);
    velocities.forEach((velocity,i)=>events.push({instrument,velocity,ghost:velocity<48,time:at+i*.9}));
    at+=velocities.length*.9+.8;
  }
  return {events,sections,total:at};
}

// The hi-hat and snare comparison: the priority voices on their own and in a beat.
function hatSnare(){
  const events=[],sections=[];let at=.5;
  const add=(offset,instrument,velocity,extra={})=>events.push({instrument,velocity,...extra,time:at+offset});
  const part=(name,length)=>{sections.push([name,at]);at+=length;};
  const eighth=60/96/2;
  for(let i=0;i<16;i++)add(i*eighth,'closed_hat',i%4?66:112,i%4?{}:{accent:true});
  part('closed hat eighths',16*eighth+.8);
  for(let i=0;i<4;i++){
    [0,1,2].forEach(k=>add(i*8*eighth+k*eighth,'closed_hat',88));
    add(i*8*eighth+3*eighth,'open_hat',96);add(i*8*eighth+6*eighth,'closed_hat',96);
  }
  part('closed-open-closed choke',32*eighth+.8);
  for(let i=0;i<8;i++)add(i*2*eighth,'pedal_hat',i%2?70:92);
  part('pedal hat',16*eighth+.8);
  [['ghost',36,{ghost:true}],['normal',88,{}],['accent',118,{accent:true}]].forEach(([,velocity,extra],k)=>{
    for(let i=0;i<4;i++)add(k*2.6+i*.55,'snare',velocity,extra);
  });
  part('snare ghost, normal, accent',7.8+.6);
  const step=60/96/4;
  for(let bar=0;bar<4;bar++){
    const hit=(s,instrument,velocity,extra={})=>add((bar*16+s)*step,instrument,velocity,extra);
    for(let s=0;s<16;s+=2)hit(s,bar===1&&s===14||bar===3&&s===14?'open_hat':'closed_hat',s%4?64:94);
    for(const s of [0,8,10])hit(s,'kick',100);
    for(const s of [4,12])hit(s,'snare',116,{accent:true});
    for(const s of [2,7,9,15])hit(s,'snare',32,{ghost:true});
    if(bar===3)for(const s of [13,14,15])hit(s,'snare',60+(s-13)*24);
  }
  part('4-bar beat with ghosts',64*step+2);
  events.sort((a,b)=>a.time-b.time);
  return {events,sections,total:at};
}

const render=(events,total)=>`(async()=>{
  const {prepareKit}=await import('/acoustic-kit.mjs');
  const events=${JSON.stringify(events)};
  const ctx=new OfflineAudioContext(2,Math.ceil(${total}*${rate}),${rate});
  const t=performance.now();
  const play=await prepareKit(ctx,ctx.destination,'acoustic',${JSON.stringify(ORDER)});
  const prepareMs=performance.now()-t;
  for(const hit of events)play(hit,hit.time);
  const out=await ctx.startRendering();
  const bytes=new Uint8Array(new Float32Array([...out.getChannelData(0),...out.getChannelData(1)]).buffer);
  let text='';for(let i=0;i<bytes.length;i+=32768)text+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return {prepareMs,data:btoa(text)};
})()`;

function wav(path,left,right,gain){
  const n=left.length,b=Buffer.alloc(44+n*4);
  b.write('RIFF',0);b.writeUInt32LE(36+n*4,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);
  b.writeUInt16LE(2,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*4,28);b.writeUInt16LE(4,32);b.writeUInt16LE(16,34);
  b.write('data',36);b.writeUInt32LE(n*4,40);
  for(let i=0;i<n;i++)[left,right].forEach((c,k)=>b.writeInt16LE(Math.round(Math.max(-1,Math.min(1,c[i]*gain))*32767),44+i*4+k*2));
  writeFileSync(path,b);
}

try{
  mkdirSync(OUT+'/audio',{recursive:true});
  const before=await server(8842,OUT+'/main-tree','var/server'),after=await server(8840);
  const b=await chrome();
  // With a suffix argument (e.g. -ref) the earlier files are kept and only new "after" files are written.
  const suffix=process.argv[2]??'';
  const sets=[
    {prefix:'',events,sections,total,match:'groove'},
    {prefix:'hat-snare-',...hatSnare(),match:'4-bar beat with ghosts'}
  ];
  if(suffix)sets.push({prefix:'ref-compare',only:'after',...compare()});
  for(const set of sets){
    const takes=[];
    for(const [name,url] of [['before',before],['after',after]].filter(([n])=>!set.only||n===set.only)){
      await b.go(url+'/live.html');
      const r=await b.js(render(set.events,set.total));
      const raw=Buffer.from(r.data,'base64');
      const samples=new Float32Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length));
      const left=samples.subarray(0,samples.length/2),right=samples.subarray(samples.length/2);
      let peak=0;for(const x of samples)peak=Math.max(peak,Math.abs(x));
      // Matched on the beat section, which is what a song sounds like.
      const from=Math.round((set.sections.find(([n])=>n===set.match)?.[1]??0)*rate);
      let beat=0;for(const c of [left,right])for(let i=from;i<c.length;i++)beat+=c[i]*c[i];
      takes.push({name,left,right,rms:Math.sqrt(beat/(2*(left.length-from))),peak});
      console.log(set.prefix+name,'prepare ms',r.prepareMs.toFixed(0),'peak',peak.toFixed(3));
    }
    // Same beat loudness: bring the louder file down to the quieter one.
    const target=Math.min(...takes.map(t=>t.rms));
    for(const t of takes){
      const file=set.only?set.prefix:set.prefix+t.name+(t.name==='after'?suffix:'');
      if(!suffix||t.name==='after')wav(`${OUT}/audio/${file}.wav`,t.left,t.right,set.only?1:target/t.rms);console.log(set.prefix+t.name,'gain dB',(20*Math.log10(target/t.rms)).toFixed(2));}
    console.log(set.sections.map(([n,s])=>`${n} ${s.toFixed(1)}s`).join(', '),'end',set.total.toFixed(1));
  }
  // Single raw voices of both kits, captured as they are played.
  for(const [name,url] of [['before',before],['after',after]]){
    await b.go(url+'/live.html');
    const voices=await b.js(`(async()=>{
      const {prepareKit}=await import('/acoustic-kit.mjs');
      const ctx=new OfflineAudioContext(1,44100,44100),play=await prepareKit(ctx,ctx.destination,'acoustic',['closed_hat','open_hat','pedal_hat','snare']);
      let buffer;const create=ctx.createBufferSource.bind(ctx);
      ctx.createBufferSource=()=>{const s=create();s.start=()=>{buffer=s.buffer;};return s;};
      return [['closed hat','closed_hat',90],['open hat','open_hat',90],['pedal hat','pedal_hat',90],['snare ghost','snare',30],['snare normal','snare',90],['snare accent','snare',120]]
        .map(([label,instrument,velocity])=>{play({instrument,velocity},0);return [label,Array.from(buffer.getChannelData(0))];});
    })()`);
    for(const [label,samples] of voices){
      const data=Float32Array.from(samples),a=analyze(data,rate),{power,n}=spectrum(data);
      let high=0,all=0;for(let i=1;i<power.length;i++){all+=power[i];if(i*rate/n>5000)high+=power[i];}
      console.log(name,label.padEnd(12),'centroid',a.centroid.toFixed(0),'Hz  above 5kHz',(100*high/all).toFixed(1),'%  -40dB',a.t40.toFixed(2),'s');
    }
  }
  console.log('exceptions',b.exceptions);
  await b.close();
}finally{await stopAll();}
