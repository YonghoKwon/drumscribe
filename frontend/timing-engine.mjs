// Score-independent causal beat clock. Shared by both practice screens and
// headless evaluation. Nothing here has access to score notes or ground truth.
import {toleranceMs} from './live-engine.mjs';
export const median=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2;};
export function countLabel(index,subdivision=1){
  const beat=Math.floor(index/subdivision)+1,part=((index%subdivision)+subdivision)%subdivision;
  return subdivision===1||part===0?String(beat):subdivision===2?'&':['','e','&','a'][part];
}
export class BeatPlan {
  constructor({bpm=120,startTime=0,leadBars=1,barBeats=4,startBar=1,subdivision=1,audible=true,soundBars=0,silentBars=0}={}){
    Object.assign(this,{bpm,startTime,leadBars,barBeats,startBar,subdivision,audible,soundBars,silentBars});
    this.step=60/bpm/subdivision;this.first=-Math.round(leadBars*barBeats*subdivision);
  }
  silent(bar){const cycle=this.soundBars+this.silentBars;return bar>=0&&cycle>0&&this.silentBars>0&&bar%cycle>=this.soundBars;}
  at(index){
    const time=this.startTime+index*this.step,beat=index/this.subdivision,bar=Math.floor(beat/this.barBeats);
    const size=Math.round(this.barBeats*this.subdivision),inBar=((index%size)+size)%size;
    return {time,index,bar,measure:bar<0?bar:this.startBar+bar,lead:bar<0,strong:inBar===0,label:countLabel(inBar,this.subdivision),silent:this.silent(bar),audible:bar<0||this.audible&&!this.silent(bar)};
  }
  now(time){return this.at(Math.floor((time-this.startTime)/this.step+1e-7));}
}
export function scheduleClick(ctx,event){
  const oscillator=ctx.createOscillator(),gain=ctx.createGain();oscillator.frequency.value=event.strong?2520:2400;
  gain.gain.setValueAtTime(event.strong?.06:.035,event.time);gain.gain.exponentialRampToValueAtTime(.0001,event.time+.012);
  oscillator.connect(gain).connect(ctx.destination);oscillator.start(event.time);oscillator.stop(event.time+.015);return oscillator;
}
export class ClickScheduler {
  constructor(ctx,plan,exclude=()=>{}){this.ctx=ctx;this.plan=plan;this.exclude=exclude;this.index=plan.first;this.events=[];this.nodes=[];}
  pump(){while(this.plan.at(this.index).time<this.ctx.currentTime+.15){
    const event=this.plan.at(this.index++);if(event.time<this.ctx.currentTime)continue;this.events.push(event);
    if(event.audible){this.exclude(event.time);this.nodes.push(scheduleClick(this.ctx,event));}
  }}
  stop(){for(const node of this.nodes)try{node.stop();}catch{}this.nodes=[];}
}
export class BeatClock {
  constructor({bpm=120,startTime=0,subdivision=2,barBeats=4,mode='target'}={}){
    this.targetBpm=bpm;this.seconds=60/bpm;this.origin=startTime;this.startTime=startTime;
    this.subdivision=subdivision;this.barBeats=barBeats;this.mode=mode;
    this.anchors=[];this.hits=[];this.trace=[];this.last=-Infinity;this.lastBeat=-Infinity;this.recoveries=[];
  }
  beatAt(time){return (time-this.origin)/this.seconds;}
  hit(onset){
    const time=onset.time;
    if(time<this.startTime||time-this.last<=.030)return null;
    this.last=time;
    const predicted=this.beatAt(time),beat=Math.round(predicted*this.subdivision)/this.subdivision;
    const targetBeat=Math.round((time-this.startTime)/(60/this.targetBpm)*this.subdivision)/this.subdivision;
    const localMs=(time-(this.origin+beat*this.seconds))*1000;
    const targetMs=(time-(this.startTime+targetBeat*60/this.targetBpm))*1000;
    const error=this.mode==='local'?localMs:targetMs;
    const tolerance=toleranceMs((this.mode==='local'?this.seconds:60/this.targetBpm)/4);
    const hit={time,beat:this.mode==='local'?beat:targetBeat,local_ms:localMs,target_ms:targetMs,offset_ms:error,
      status:Math.abs(error)<=tolerance?'ok':error<0?'early':'late',bpm:60/this.seconds,
      detectedAt:onset.detectedAt??time};
    this.hits.push(hit);
    // Estimate tempo from interval consensus, not from the latest hit's
    // quantized phase (which can walk by a subdivision after a tempo change).
    // Half-beat backbone consensus tolerates sparse 16ths, misses and extras;
    // the chosen grid is still used, unchanged, for every timing judgment.
    this.anchors.push({time});this.anchors=this.anchors.filter(a=>time-a.time<=this.seconds*8);
    const slopes=[];
    for(let i=0;i<this.anchors.length;i++)for(let j=i+1;j<this.anchors.length;j++){
      const dt=this.anchors[j].time-this.anchors[i].time,span=Math.round(dt/this.seconds*2)/2;
      if(span>=1.5&&span<=6)slopes.push(dt/span);
    }
    if(slopes.length>=4){
      const at=this.beatAt(time),nominal=60/this.targetBpm;
      const intervals=[];
      for(let i=0;i<this.anchors.length;i++)for(let j=i+1;j<this.anchors.length;j++){
        const dt=this.anchors[j].time-this.anchors[i].time;
        if(dt>=this.seconds*1.5&&dt<=this.seconds*6)intervals.push(dt);
      }
      let best={cost:Infinity,seconds:this.seconds};
      for(let k=-120;k<=120;k++){
        const candidate=this.seconds*(1+k/1000);
        if(candidate<nominal/1.5||candidate>nominal/.6)continue;
        const residual=intervals.map(dt=>Math.abs(dt/candidate-Math.round(dt/candidate*2)/2));
        const cost=median(residual)+.12*Math.abs(candidate/this.seconds-1);
        if(cost<best.cost)best={cost,seconds:candidate};
      }
      this.seconds=best.seconds;
      this.origin=time-at*this.seconds;
      const residuals=this.anchors.map(a=>a.time-(this.origin+Math.round(this.beatAt(a.time)*2)/2*this.seconds));
      this.origin+=median(residuals);
    }
    this.lastBeat=beat;
    this.trace.push({time,bpm:60/this.seconds,beat:this.beatAt(time)});return hit;
  }
  correct(beat,time){
    // Score alignment is optional bounded phase evidence, never the clock.
    const error=beat-this.beatAt(time);
    if(Math.abs(error)<.25)this.origin-=Math.max(-.02,Math.min(.02,error*this.seconds*.1));
  }
  snapshot(time){
    const beat=this.beatAt(time),targetBeat=(time-this.startTime)*this.targetBpm/60;
    return {beat,targetBeat,bpm:60/this.seconds,lost:time>=this.startTime&&time-this.last>this.seconds*this.barBeats*2,
      gapBeats:beat-targetBeat,gapMs:-(beat-targetBeat)*60000/this.targetBpm};
  }
  summary(){
    const values=this.hits.map(h=>h.offset_ms),ok=this.hits.filter(h=>h.status==='ok').length;
    const positions=Array.from({length:Math.round(this.barBeats*this.subdivision)},(_,i)=>{
      const a=this.hits.filter(h=>((Math.round(h.beat*this.subdivision)%Math.round(this.barBeats*this.subdivision))+Math.round(this.barBeats*this.subdivision))%Math.round(this.barBeats*this.subdivision)===i);
      return {position:i,mean_ms:a.length?a.reduce((s,h)=>s+h.offset_ms,0)/a.length:null,count:a.length};
    });
    return {hits:values.length,ok_ratio:values.length?ok/values.length:0,mean_ms:values.length?values.reduce((a,b)=>a+b,0)/values.length:0,
      positions,tempo_start:this.trace[0]?.bpm??this.targetBpm,tempo_end:this.trace.at(-1)?.bpm??this.targetBpm};
  }
}
