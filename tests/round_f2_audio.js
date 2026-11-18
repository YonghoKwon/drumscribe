// Invoked by the CDP acceptance runner in a browser with real Web Audio.
(async () => {
  const {prepareKit}=await import('/acoustic-kit.mjs');
  const {scoreSchedule}=await import('/score-audio.mjs');
  const {BeatPlan}=await import('/timing-engine.mjs');
  const instruments=['kick','snare','side_stick','high_tom','mid_tom','floor_tom',
    'closed_hat','pedal_hat','open_hat','ride','ride_bell','crash','china','splash'];
  const rate=44100, audio=new OfflineAudioContext(1,rate*(instruments.length*2+6),rate);
  const play=await prepareKit(audio,audio.destination,'acoustic',instruments);
  const starts=[], create=audio.createBufferSource.bind(audio);
  audio.createBufferSource=()=>{
    const source=create(),start=source.start.bind(source);
    source.start=t=>{starts.push(t);start(t);};return source;
  };
  const bars=instruments.map((_,i)=>({length:4,bpm:i%2?40:30}));
  const plan=new BeatPlan({bpm:30,startTime:.25,bars});
  const events=instruments.map((instrument,i)=>({instrument,grid_tick:4*i,subtick:i%2}));
  const pump=scoreSchedule(events,plan,0,4*instruments.length,play);
  for(let now=0;now<plan.endTime;now+=.025)pump(now);
  const expected=events.map((e,i)=>plan.segments[i].time+e.subtick*.5*15/bars[i].bpm);
  const error=Math.max(...expected.map((t,i)=>Math.abs(starts[i]-t)*1000));
  const extra=plan.endTime+.3;
  play({instrument:'snare',ghost:true},extra);
  play({instrument:'snare',accent:true},extra+1);
  play({instrument:'open_hat'},extra+2);
  play({instrument:'closed_hat'},extra+2.04);
  const samples=(await audio.startRendering()).getChannelData(0);
  function stats(t,duration){
    const offset=Math.round(t*rate), end=offset+Math.round(duration*rate);
    let energy=0,diff=0,peak=0,last=0,late=0,early=0,tail=0;
    for(let i=offset;i<end;i++){
      const x=samples[i],at=(i-offset)/rate;
      energy+=x*x;diff+=(x-last)**2;last=x;
      peak=Math.max(peak,Math.abs(x));if(Math.abs(x)>.002)tail=at;
      if(at<.08)early+=x*x;
      if(at>=.3)late+=x*x;
    }
    return {peak,rms:Math.sqrt(energy/(end-offset)),brightness:diff/energy,tail,early,late};
  }
  const kit=Object.fromEntries(instruments.map((name,i)=>[name,stats(expected[i],1.3)]));
  const check=(c,m)=>{if(!c)throw Error(m);};
  check(starts.length===expected.length+4 && error<=1,'schedule');
  for(const [name,v] of Object.entries(kit)){
    check(v.peak>.015 && v.peak<1 && v.tail>.015 && v.early>v.late,name+' render');
  }
  check(kit.open_hat.tail>kit.closed_hat.tail && kit.ride.tail>kit.side_stick.tail,'decay');
  check(kit.snare.brightness>kit.kick.brightness && kit.closed_hat.brightness>kit.snare.brightness,'spectrum');
  check(kit.high_tom.brightness>kit.mid_tom.brightness && kit.mid_tom.brightness>kit.floor_tom.brightness,'tom spectrum');
  const ghost=stats(extra,.5),accent=stats(extra+1,.5);
  check(ghost.rms<accent.rms && ghost.brightness<accent.brightness,'dynamics');
  check(stats(extra+2.16,.14).rms<stats(expected[8]+.16,.14).rms,'hi-hat choke');
  return {scheduleErrorMs:error, kit, ghost, accent};
})()
