// Fixed inputs for the frozen realtime engine: every snapshot, every 100 ms.
function groove(beats,bpm,start=1,fractions=[0,.5]){
  return Array.from({length:beats},(_,beat)=>fractions.map((part,i)=>({
    time:start+(beat+part)*60/bpm+.006*Math.sin((beat*fractions.length+i)*7.3),strength:1+.2*Math.sin(i+beat),
    family:i?'cymbal':beat%2?'snare':'kick'}))).flat();
}
const hats=Array.from({length:4},(_,i)=>({time:1+i*.6,strength:.5,family:'cymbal'}));
const CASES=[
  [{target:120},groove(40,120)],[{target:100},groove(40,120,2.317)],[{},groove(40,97)],
  [{target:120},[...groove(32,120),...groove(32,126,17)]],[{target:96},groove(48,72)],
  [{target:130},groove(48,130,1,[0,2/3])],[{target:120},[...hats,...groove(32,120,3.4)]],
  [{target:120,clickStart:1},groove(32,121)],
];
export function trace(Follower){
  return CASES.map(([options,onsets])=>{
    const follower=new Follower(options),rows=[];let next=0;
    for(let step=0;step*.1<=onsets.at(-1).time+2;step++){
      const now=step*.1;
      while(next<onsets.length&&onsets[next].time<=now)follower.hit(onsets[next++]);
      rows.push(follower.snapshot(now));
    }
    return rows;
  });
}
