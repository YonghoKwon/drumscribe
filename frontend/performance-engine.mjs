// Score identity/recovery uses the same causal flow as score-free practice.
import {LocalFollower,LiveFollower,toleranceMs,family} from './live-engine.mjs?v=round-b1';
import {BeatClock} from './timing-engine.mjs?v=round-b1';

export class FlowFollower extends LocalFollower {
  constructor(events,bpm,options={}){
    super(events,bpm,options);
    this.clock=options.clock||new BeatClock({bpm,startTime:options.startTime??0,subdivision:4,mode:'local',barBeats:this.barTicks/4});
    this.locator=new LiveFollower(events,bpm,options);
    this.locator.tickSeconds=this.clock.seconds/4;
    this.locator.offset=this.clock.origin-this.baseTick*this.locator.tickSeconds;
    this.lastObservation=-Infinity;this.cluster=null;this.lastTimingHit=null;this.confidence=1;this.sync();
  }
  sync(){this.tickSeconds=this.clock.seconds/4;this.offset=this.clock.origin-this.baseTick*this.tickSeconds;}
  advance(now){this.sync();return super.advance(now);}
  hit(onset,decisionTime=onset.detectedAt??onset.time){
    this.lastTimingHit=null;const bands=new Set([onset.family,...onset.bands||[]]);
    if(onset.time-this.lastObservation<=.030&&this.cluster){
      for(const b of bands)this.cluster.bands.add(b);const updates=[];
      for(const n of this.cluster.notes)if(n.status==='missed'&&this.cluster.bands.has(n.family)){
        Object.assign(n,{status:this.cluster.status,played_time:this.cluster.time,offset_ms:this.cluster.ms,decision_time:decisionTime});updates.push(n);
      }
      if(updates.length)this.revision++;return updates;
    }
    this.lastObservation=onset.time;
    // Freeze this hit's model before learning from its timestamp.
    this.sync();const seconds=this.tickSeconds,origin=this.offset;
    const emitted=super.advance(onset.time),identity=this.locator.hit(onset,decisionTime);
    this.lastTimingHit=this.clock.hit(onset);
    if(!this.lastTimingHit){this.sync();return emitted;}
    let best=null;
    for(let j=Math.max(0,this.cursor);j<Math.min(this.targets.length,this.cursor+8);j++){
      const target=this.targets[j],error=onset.time-(origin+target.tick*seconds);
      if(Math.abs(error)>Math.max(.090,seconds*.75))continue;
      const compatible=[...bands].some(b=>target.families.has(b));
      const cost=Math.abs(error)/seconds+(compatible?0:.35)+(j-this.cursor)*.08;
      if(!best||cost<best.cost)best={j,error,cost};
    }
    if(!best){
      if(++this.unmatched>=4)this.lost=true;
      // Normal score matches never pull the tempo or phase. Only confident
      // score evidence may restore the position after the flow loses it.
      const reliable=identity.find(n=>n.played_time===onset.time&&n.status==='ok');
      if(this.lost&&reliable&&!this.locator.lost&&this.locator.confidence>=.8){
        const beat=(reliable.grid_tick-this.baseTick)/4;
        this.clock.origin=onset.time-beat*this.clock.seconds;this.clock.anchors=[];
        this.cursor=Math.max(0,this.targets.findIndex(t=>t.tick>=reliable.grid_tick));
        this.resyncs.push({time:onset.time,tick:reliable.grid_tick,method:'score-recovery-only'});
        this.lost=false;this.unmatched=0;
      }
      this.cluster=null;this.sync();return emitted;
    }
    while(this.cursor<best.j)emitted.push(...this.emit(this.targets[this.cursor++],'missed',null,null,decisionTime));
    const target=this.targets[this.cursor++],ms=best.error*1000;
    const status=Math.abs(ms)<=toleranceMs(seconds)?'ok':ms<0?'early':'late';
    const notes=this.emit(target,status,onset.time,ms,decisionTime);
    for(const n of notes)if(!bands.has(family(n.instrument)))Object.assign(n,{status:'missed',played_time:null,offset_ms:null});
    this.cluster={notes,bands,status,time:onset.time,ms};emitted.push(...notes);
    this.lastMatchedTime=onset.time;this.unmatched=0;this.lost=false;this.sync();return emitted;
  }
  snapshot(now){
    const flow=this.clock.snapshot(now);
    return {...super.snapshot(now),tick:this.baseTick+flow.beat*4,bpm:flow.bpm,lost:this.lost||flow.lost,confidence:this.confidence,
      method:'causal-beat-flow',resyncCount:this.resyncs.length,lastResync:this.resyncs.at(-1)||null};
  }
}
