import {drumSynth} from './score-audio.mjs?v=20261120focus';

const voices = {
  kick: [48,.38], snare: [188,.26], side_stick: [815,.09],
  high_tom: [166,.32], mid_tom: [124,.4], floor_tom: [83,.52],
  closed_hat: [7200,.085], pedal_hat: [5800,.13], open_hat: [6400,.57],
  ride: [3300,.89], ride_bell: [970,.56], crash: [2380,1.22],
  china: [1560,.75], splash: [4020,.46]
};
const buffers = new Map();

async function render(name, layer, rate) {
  const [pitch, duration] = voices[name];
  const audio = new OfflineAudioContext(1, Math.ceil(rate*duration), rate);
  const bright = [.68, 1, 1.28][layer];
  const mix = audio.createGain();
  mix.connect(audio.destination);
  function strike(source, output, amplitude, decay) {
    const env = audio.createGain();
    env.gain.setValueAtTime(0,0);
    env.gain.linearRampToValueAtTime(amplitude,.0012);
    env.gain.exponentialRampToValueAtTime(.00002,decay);
    output.connect(env).connect(mix);
    source.start(); source.stop(decay);
  }
  function mode(freq, bend, amp, decay, type='sine') {
    const osc = audio.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(freq*bend,0);
    osc.frequency.exponentialRampToValueAtTime(freq, Math.min(decay*.4,.075));
    strike(osc,osc,amp,decay);
  }
  function noise(type, cutoff, amp, decay) {
    const src = audio.createBufferSource();
    src.buffer = audio.createBuffer(1,Math.ceil(rate*decay),rate);
    const data = src.buffer.getChannelData(0);
    for(let i=0;i<data.length;i++) data[i]=Math.random()*2-1;
    const filter=audio.createBiquadFilter();
    filter.type=type; filter.frequency.value=Math.min(rate*.44,cutoff*bright);
    src.connect(filter); strike(src,filter,amp,decay);
  }
  if(name==='kick') {
    mode(pitch,3.4,.78,duration);
    mode(118,1.8,.13*bright,.075);
    noise('bandpass',2400,.3*bright,.021);
  } else if(name==='snare') {
    mode(pitch,1.34,.46,.18); mode(pitch*1.62,1.12,.19,.115);
    noise('bandpass',2550,.86,duration); noise('highpass',5100,.33*bright,.14);
  } else if(name.endsWith('_tom')) {
    mode(pitch,1.46,.64,duration);
    mode(pitch*1.58,1.24,.28,duration*.76);
    mode(pitch*2.4,1.17,.12*bright,duration*.48);
    noise('bandpass',1800,.21,.035);
  } else if(name==='side_stick'||name==='ride_bell') {
    mode(pitch,1.06,.43,duration);
    mode(pitch*2.71,1.02,.22*bright,duration*.72);
    mode(pitch*4.12,1,.14,.055); noise('bandpass',3200,.23,.019);
  } else {
    const hat=name.endsWith('_hat');
    const filter=audio.createBiquadFilter();
    filter.type='highpass'; filter.frequency.value=pitch*.76*bright;
    const env=audio.createGain();
    env.gain.setValueAtTime(.072,0);
    env.gain.exponentialRampToValueAtTime(.00001,duration);
    filter.connect(env).connect(mix);
    for(const ratio of [1,1.342,1.523,1.897,2.136,2.627]) {
      const carrier=audio.createOscillator(), mod=audio.createOscillator(), depth=audio.createGain();
      carrier.type='square'; carrier.frequency.value=(hat?415:310)*ratio;
      mod.frequency.value=carrier.frequency.value*1.41; depth.gain.value=140*bright;
      mod.connect(depth).connect(carrier.frequency); carrier.connect(filter);
      mod.start(); carrier.start();
    }
    noise('highpass',pitch,.55,duration);
    if(!hat) mode(name==='ride'?870:pitch*.37,1.01,.22,duration*.86);
  }
  return audio.startRendering();
}

export async function prepareKit(ctx, output, kind, instruments) {
  if(kind==='simple') return drumSynth(ctx,output);
  const rate=ctx.sampleRate, bank=new Map();
  for(const name of new Set(instruments)) {
    if(!Object.hasOwn(voices,name)) continue;
    const key=rate+'/'+name;
    if(!buffers.has(key)) buffers.set(key,Promise.all([0,1,2].map(i=>render(name,i,rate))).catch(error=>{
      buffers.delete(key); throw error;
    }));
    bank.set(name,await buffers.get(key));
  }
  const master=ctx.createDynamicsCompressor();
  // Phone speakers need loudness: compress more, add make-up gain, then soft-limit peaks.
  master.threshold.value=-26; master.knee.value=6; master.ratio.value=6; master.attack.value=.003; master.release.value=.12;
  const makeup=ctx.createGain(); makeup.gain.value=2.6;
  const limiter=ctx.createWaveShaper();
  limiter.curve=Float32Array.from({length:2049},(_,i)=>.97*Math.tanh((i/1024-1)*1.25));
  master.connect(makeup).connect(limiter).connect(output);
  const room=ctx.createConvolver(), wet=ctx.createGain();
  const impulse=ctx.createBuffer(2,Math.ceil(rate*.12),rate);
  for(let channel=0;channel<2;channel++){
    const data=impulse.getChannelData(channel);
    for(let i=Math.ceil(rate*.009);i<data.length;i++) data[i]=(Math.random()*2-1)*Math.exp(-8*i/data.length);
  }
  room.buffer=impulse; wet.gain.value=.13; room.connect(wet).connect(master);
  let openHat;
  const play=(hit,time,bus)=>{
    const velocity=hit.velocity??80;
    const layer=hit.ghost||velocity<48?0:hit.accent||velocity>=106||hit.articulations?.some(a=>['accent','strong-accent','^'].includes(a))?2:1;
    const source=ctx.createBufferSource(), gain=ctx.createGain();
    source.buffer=bank.get(hit.instrument)[layer];
    source.playbackRate.value=.986+Math.random()*.028;
    gain.gain.value=[.27,.67,.94][layer]*Math.max(.45,Math.min(1.05,velocity/88));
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
