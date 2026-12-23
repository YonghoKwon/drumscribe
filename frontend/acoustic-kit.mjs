import {drumSynth} from './score-audio.mjs?v=20261120focus';
import {INSTRUMENTS,hitLayer,random,renderBank} from './drum-voices.mjs?v=round-k1';

// How loud each piece sits in the kit; the buffers themselves are peak-levelled.
const balance={kick:1,snare:1,side_stick:1.05,high_tom:.78,mid_tom:.76,floor_tom:.74,
  closed_hat:.44,pedal_hat:.38,open_hat:.40,ride:.62,ride_bell:.56,crash:.86,china:.76,splash:.74};
const banks=new Map();
const pause=()=>new Promise(resolve=>setTimeout(resolve,0));

async function load(ctx,names){
  const rate=ctx.sampleRate,bank=new Map();
  for(const name of names){
    const key=rate+'/'+name;
    if(!banks.has(key)){
      await pause(); // one instrument at a time, so the page stays responsive
      if(!banks.has(key))banks.set(key,renderBank(name,rate).map(takes=>takes.map(samples=>{
        const buffer=ctx.createBuffer(1,samples.length,rate);buffer.getChannelData(0).set(samples);return buffer;
      })));
    }
    bank.set(name,banks.get(key));
  }
  return bank;
}

export async function prepareKit(ctx, output, kind, instruments) {
  if(kind==='simple') return drumSynth(ctx,output);
  const rate=ctx.sampleRate;
  const bank=await load(ctx,[...new Set(instruments)].filter(name=>INSTRUMENTS.includes(name)));
  const master=ctx.createDynamicsCompressor();
  // Phone speakers need loudness: compress more, add make-up gain (set so a groove is as loud as before), then soft-limit peaks.
  master.threshold.value=-26; master.knee.value=6; master.ratio.value=6; master.attack.value=.003; master.release.value=.12;
  const makeup=ctx.createGain(); makeup.gain.value=2.55;
  const limiter=ctx.createWaveShaper();
  limiter.curve=Float32Array.from({length:2049},(_,i)=>.97*Math.tanh((i/1024-1)*1.25));
  master.connect(makeup).connect(limiter).connect(output);
  const room=ctx.createConvolver(), wet=ctx.createGain();
  const impulse=ctx.createBuffer(2,Math.ceil(rate*.12),rate);
  for(let channel=0;channel<2;channel++){
    const data=impulse.getChannelData(channel),rng=random(101+channel);
    for(let i=Math.ceil(rate*.009);i<data.length;i++) data[i]=(rng()*2-1)*Math.exp(-8*i/data.length);
  }
  room.buffer=impulse; wet.gain.value=.13; room.connect(wet).connect(master);
  const turn=new Map(), jitter=random(7);
  let openHat;
  const play=(hit,time,bus)=>{
    const velocity=hit.velocity??80;
    const layer=hitLayer(hit), takes=bank.get(hit.instrument)[layer];
    const slot=hit.instrument+layer, count=turn.get(slot)??0;
    turn.set(slot,count+1);
    const source=ctx.createBufferSource(), gain=ctx.createGain();
    source.buffer=takes[count%takes.length];
    source.playbackRate.value=.994+jitter()*.012;
    gain.gain.value=[.42,.66,.86][layer]*balance[hit.instrument]*Math.max(.45,Math.min(1.05,velocity/88));
    source.connect(gain);
    if(bus)gain.connect(bus);else{gain.connect(master);gain.connect(room);}
    if(openHat && ['closed_hat','pedal_hat','open_hat'].includes(hit.instrument)){
      openHat.gain.setTargetAtTime(0,time,.006); openHat=null;
    }
    if(hit.instrument==='open_hat') openHat=gain;
    source.onended=()=>{source.disconnect();gain.disconnect();};
    source.start(time);
  };
  play.connectBus=bus=>{bus.connect(master);bus.connect(room);};
  return play;
}
