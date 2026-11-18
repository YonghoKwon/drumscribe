// Pitched drum heads and filtered noise cymbals, generated in the audio context.
const kit = {
  kick: [145, .22, 'sine', 43], snare: [1800, .14, 'bandpass', 180],
  side_stick: [850, .037, 'triangle', 520],
  high_tom: [260, .19, 'sine', 155], mid_tom: [205, .24, 'sine', 116],
  floor_tom: [155, .30, 'sine', 78], closed_hat: [8500, .055, 'highpass'],
  open_hat: [6900, .36, 'highpass'], pedal_hat: [7000, .075, 'highpass'],
  crash: [3800, .75, 'highpass'], ride: [4800, .41, 'bandpass', 830],
  ride_bell: [1250, .31, 'triangle', 940], china: [2700, .53, 'highpass'],
  splash: [5900, .25, 'highpass']
};
export function drumSynth(ctx, output) {
  const noise=ctx.createBuffer(1,ctx.sampleRate,ctx.sampleRate);
  const samples=noise.getChannelData(0);
  for(let i=0;i<samples.length;i++) samples[i]=Math.random()*2-1;
  return (hit,time,bus=output)=>{
    const [frequency,length,type,end]=kit[hit.instrument];
    const accented=hit.accent||hit.articulations?.some(mark=>['accent','strong-accent','^'].includes(mark));
    let level=Math.max(.04,Math.min(.85,(hit.velocity??80)/127));
    if(hit.ghost)level*=.35;
    else if(accented)level=1;
    function voice(source,destination,volume,duration){
      const gain=ctx.createGain();
      gain.gain.setValueAtTime(Math.max(.0002,volume*level),time);
      gain.gain.exponentialRampToValueAtTime(.0001,time+duration);
      destination.connect(gain).connect(bus);
      source.start(time);source.stop(time+duration);
    }
    if(type.endsWith('pass')){
      const source=ctx.createBufferSource(),filter=ctx.createBiquadFilter();
      source.buffer=noise;filter.type=type;filter.frequency.value=frequency;
      source.connect(filter);voice(source,filter,.5,length);
      if(!end)return;
    }
    const osc=ctx.createOscillator();osc.type=type.endsWith('pass')?'sine':type;
    osc.frequency.setValueAtTime(type.endsWith('pass')?end:frequency,time);
    osc.frequency.exponentialRampToValueAtTime(end,time+length*.7);
    voice(osc,osc,.4,length);
  };
}

export function scoreSchedule(events,plan,baseTick,endTick,play){
  const attacks=new Map();
  for(const hit of events){
    const tick=hit.grid_tick+(hit.subtick??0)/2;
    if(tick>=baseTick&&tick<endTick&&Object.hasOwn(kit,hit.instrument))
      attacks.set(tick+':'+hit.instrument,{hit,beat:(tick-baseTick)/4});
  }
  const ordered=[...attacks.values()].sort((a,b)=>a.beat-b.beat);
  let segment=0,index=0;
  const notes=ordered.map(({hit,beat})=>{
    while(plan.segments[segment+1]?.beat<=beat)segment++;
    const bar=plan.segments[segment];
    return {hit,time:bar.time+(beat-bar.beat)*60/bar.bpm};
  });
  return now=>{
    while(index<notes.length&&notes[index].time<now+.15){
      const {hit,time}=notes[index++];
      if(time>=now)play(hit,time);
    }
  };
}
