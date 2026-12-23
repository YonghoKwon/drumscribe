// Score-independent causal beat clock. Shared by both practice screens and
// headless evaluation. Nothing here has access to score notes or ground truth.
import {toleranceMs} from './live-engine.mjs?v=round-b1';
export const median=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2;};
// Theil-Sen initialization followed by Huber IRLS. Grid numbers are fixed
// before fitting; intervals, missing notes and isolated extras are not beats.
export function fitGrid(points,nominal){
  const slopes=[];
  for(let i=0;i<points.length;i++)for(let j=i+1;j<points.length;j++){
    const dx=points[j].beat-points[i].beat;
    if(dx>=2)slopes.push((points[j].time-points[i].time)/dx);
  }
  if(!slopes.length)return null;
  let seconds=median(slopes),origin=median(points.map(a=>a.time-a.beat*seconds));
  if(seconds<nominal/1.5||seconds>nominal/.6)return null;
  for(let k=0;k<4;k++){
    const residuals=points.map(a=>a.time-origin-a.beat*seconds);
    const scale=Math.max(.004,1.4826*median(residuals.map(Math.abs))),limit=1.345*scale;
    const weights=residuals.map(r=>Math.min(1,limit/Math.max(1e-9,Math.abs(r))));
    const total=weights.reduce((a,b)=>a+b,0);
    const x=points.reduce((s,p,i)=>s+weights[i]*p.beat,0)/total,y=points.reduce((s,p,i)=>s+weights[i]*p.time,0)/total;
    const den=points.reduce((s,p,i)=>s+weights[i]*(p.beat-x)**2,0);
    seconds=points.reduce((s,p,i)=>s+weights[i]*(p.beat-x)*(p.time-y),0)/den;origin=y-seconds*x;
  }
  return {seconds,origin};
}
export function countLabel(index,subdivision=1){
  const beat=Math.floor(index/subdivision)+1,part=((index%subdivision)+subdivision)%subdivision;
  return subdivision===1||part===0?String(beat):subdivision===2?'&':['','e','&','a'][part];
}
export class BeatPlan {
  constructor({bpm=120,startTime=0,leadBars=1,barBeats=4,startBar=1,subdivision=1,audible=true,soundBars=0,silentBars=0,bars=[]}={}){
    Object.assign(this,{bpm,startTime,leadBars,barBeats,startBar,subdivision,audible,soundBars,silentBars});
    this.step=60/bpm/subdivision;this.first=-Math.round(leadBars*barBeats*subdivision);
    let time=startTime,index=0,beat=0;
    this.segments=bars.map(({length,bpm},bar)=>{
      const step=60/bpm/subdivision;
      const segment={time,index,beat,bar,step,bpm};
      time+=length/4*60/bpm;
      beat+=length/4;
      index+=Math.ceil(length/4*subdivision);
      return segment;
    });
    this.endTime=time;
  }
  silent(bar){const cycle=this.soundBars+this.silentBars;return bar>=0&&cycle>0&&this.silentBars>0&&bar%cycle>=this.soundBars;}
  at(index){
    const segment=this.segments.findLast(s=>s.index<=index);
    if(segment){
      const local=index-segment.index,bar=segment.bar;
      return {time:segment.time+local*segment.step,index,bar,measure:this.startBar+bar,
        lead:false,strong:local===0,label:countLabel(local,this.subdivision),silent:this.silent(bar),audible:this.audible&&!this.silent(bar)};
    }
    const time=this.startTime+index*this.step,beat=index/this.subdivision,bar=Math.floor(beat/this.barBeats);
    const size=Math.round(this.barBeats*this.subdivision),inBar=((index%size)+size)%size;
    return {time,index,bar,measure:bar<0?bar:this.startBar+bar,lead:bar<0,strong:inBar===0,label:countLabel(inBar,this.subdivision),silent:this.silent(bar),audible:bar<0||this.audible&&!this.silent(bar)};
  }
  now(time){
    const s=this.segments.findLast(s=>s.time<=time);
    return this.at(s?s.index+Math.floor((time-s.time)/s.step+1e-7):Math.floor((time-this.startTime)/this.step+1e-7));
  }
}
export function scheduleClick(ctx,event,output=ctx.destination){
  const oscillator=ctx.createOscillator(),gain=ctx.createGain();oscillator.frequency.value=event.strong?2520:2400;
  gain.gain.setValueAtTime(event.strong?.06:.035,event.time);gain.gain.exponentialRampToValueAtTime(.0001,event.time+.012);
  oscillator.connect(gain).connect(output);oscillator.start(event.time);oscillator.stop(event.time+.015);return oscillator;
}
export class ClickScheduler {
  constructor(ctx,plan,exclude=()=>{},output=ctx.destination){this.output=output;this.ctx=ctx;this.plan=plan;this.exclude=exclude;this.index=plan.first;this.events=[];this.nodes=[];}
  pump(){while(this.plan.at(this.index).time<Math.min(this.ctx.currentTime+.15,this.plan.segments.length?this.plan.endTime:Infinity)){
    const event=this.plan.at(this.index++);if(event.time<this.ctx.currentTime)continue;this.events.push(event);
    if(event.audible){this.exclude(event.time);this.nodes.push(scheduleClick(this.ctx,event,this.output));}
  }}
  stop(){for(const node of this.nodes)try{node.stop();}catch{}this.nodes=[];}
}
export class BeatClock {
  constructor({bpm=120,startTime=0,subdivision=2,barBeats=4,mode='target'}={}){
    this.targetBpm=bpm;this.seconds=60/bpm;this.origin=startTime;this.startTime=startTime;
    this.subdivision=subdivision;this.barBeats=barBeats;this.mode=mode;
    this.anchors=[];this.hits=[];this.trace=[];this.last=-Infinity;this.lastBeat=-Infinity;this.recoveries=[];
  }
  followPlan(plan,time){
    const s=plan.segments.findLast(s=>s.time<=time);
    if(!s || this.planSegment===s)return;
    const beat=this.beatAt(s.time),ratio=this.targetBpm/s.bpm;
    this.seconds*=ratio;this.origin=s.time-beat*this.seconds;
    this.targetBpm=s.bpm;this.targetOrigin=s.time-s.beat*60/s.bpm;
    this.anchors=[];this.planSegment=s;
  }
  beatAt(time){return (time-this.origin)/this.seconds;}
  hit(onset){
    const time=onset.time;
    if(time<this.startTime||time-this.last<=.030)return null;
    this.last=time;
    const predicted=this.beatAt(time),beat=Math.round(predicted*this.subdivision)/this.subdivision;
    const targetBeat=Math.round((time-(this.targetOrigin??this.startTime))/(60/this.targetBpm)*this.subdivision)/this.subdivision;
    const localMs=(time-(this.origin+beat*this.seconds))*1000;
    const targetMs=(time-((this.targetOrigin??this.startTime)+targetBeat*60/this.targetBpm))*1000;
    const error=this.mode==='local'?localMs:targetMs;
    const tolerance=toleranceMs((this.mode==='local'?this.seconds:60/this.targetBpm)/4);
    const hit={time,beat:this.mode==='local'?beat:targetBeat,local_ms:localMs,target_ms:targetMs,offset_ms:error,
      status:Math.abs(error)<=tolerance?'ok':error<0?'early':'late',bpm:60/this.seconds,
      detectedAt:onset.detectedAt??time};
    this.hits.push(hit);
    const nominal=60/this.targetBpm;
    // Judge first with past observations only, then update the next prediction.
    // Reject an ambiguous nearest-grid assignment beyond 35% of one cell.
    this.anchors.push({time,assignedBeat:beat});
    this.anchors=this.anchors.filter(a=>time-a.time<=nominal*8);
    if(this.anchors.length>=6&&time-this.anchors[0].time>=nominal*2){
      // Search the recent half-beat backbone before the fine-grid regression.
      // A rare sixteenth or a missed eighth must not select a tempo alias.
      const division=Math.min(2,this.subdivision),at=this.beatAt(time);let best=null;
      for(let k=850;k<=1150;k+=2){
        const seconds=nominal*k/1000,period=seconds/division;
        const reference=time-at*seconds;
        let re=0,im=0;
        for(const a of this.anchors){const angle=2*Math.PI*(a.time-reference)/period;re+=Math.cos(angle);im+=Math.sin(angle);}
        let phase=Math.atan2(im,re)/(2*Math.PI)*period;
        phase+=median(this.anchors.map(a=>{const x=a.time-reference-phase;return x-Math.round(x/period)*period;}));
        const origin=reference+phase;
        const residuals=this.anchors.map(a=>Math.abs(a.time-origin-Math.round((a.time-origin)/period)*period));
        const cost=residuals.reduce((s,r)=>s+Math.min(r,.035)**2,0)/residuals.length+.01*Math.log(seconds/this.seconds)**2;
        if(!best||cost<best.cost)best={seconds,origin,cost};
      }
      const points=this.anchors.map(a=>({...a,beat:Math.round((a.time-best.origin)/best.seconds*this.subdivision)/this.subdivision}))
        .filter(a=>Math.abs(a.time-best.origin-a.beat*best.seconds)<best.seconds/this.subdivision*.35);
      // Retain the beat numbers agreed by existing observations. Periodic
      // phase estimates alone can silently jump by an eighth at a wrap.
      const shift=Math.round(median(points.map(a=>a.assignedBeat-a.beat))*division)/division;
      for(const point of points)point.beat+=shift;
      const fit=points.length>=6?fitGrid(points,nominal):null;
      if(fit&&Math.abs(Math.log(fit.seconds/best.seconds))<.02){this.seconds=fit.seconds;this.origin=fit.origin;}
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
    const beat=this.beatAt(time),targetBeat=(time-(this.targetOrigin??this.startTime))*this.targetBpm/60;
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
