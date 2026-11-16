// Browser/AudioWorklet/Node share this exact module. No DOM, network or model.
export const LIVE_PARAMETERS = Object.freeze({version:1,fftSize:1024,hop:256,refractorySeconds:.045,historyFrames:96,thresholdRatio:2.8,peakDecay:.992,peakFraction:.15,minimumFlux:.012,clickExclusionSeconds:.035,clickFrequency:2400,localWindowTicks:32});
export const toleranceMs = sixteenthSeconds => Math.min(40, .18*sixteenthSeconds*1000);
export const family = name => name==='kick'||name==='pedal_hat'?'kick':(/hat|crash|ride|china|splash/.test(name)?'cymbal':'snare');
const median = values => { if(!values.length)return 0; const a=[...values].sort((x,y)=>x-y),m=a.length>>1;return a.length%2?a[m]:(a[m-1]+a[m])/2; };

class Spectrum {
  constructor(size) {
    this.n=size;this.real=new Float64Array(size);this.imag=new Float64Array(size);this.reverse=new Uint16Array(size);
    this.cos=new Float64Array(size/2);this.sin=new Float64Array(size/2);this.window=new Float64Array(size);
    const bits=Math.log2(size);for(let i=0;i<size;i++){let x=i,r=0;for(let j=0;j<bits;j++){r=(r<<1)|(x&1);x>>=1;}this.reverse[i]=r;this.window[i]=.5-.5*Math.cos(2*Math.PI*i/(size-1));}
    for(let i=0;i<size/2;i++){this.cos[i]=Math.cos(2*Math.PI*i/size);this.sin[i]=-Math.sin(2*Math.PI*i/size);}
  }
  transform(ring,offset) {
    const n=this.n,r=this.real,im=this.imag;
    for(let i=0;i<n;i++){const j=this.reverse[i];r[j]=ring[(offset+i)%n]*this.window[i];im[j]=0;}
    for(let length=2;length<=n;length*=2){const half=length/2,step=n/length;
      for(let start=0;start<n;start+=length)for(let j=0;j<half;j++){
        const a=start+j,b=a+half,c=this.cos[j*step],s=this.sin[j*step],tr=r[b]*c-im[b]*s,ti=r[b]*s+im[b]*c;
        r[b]=r[a]-tr;im[b]=im[a]-ti;r[a]+=tr;im[a]+=ti;
      }
    }
    return r;
  }
}

export class OnsetDetector {
  constructor(sampleRate, parameters={}) {
    this.sampleRate=sampleRate;this.p={...LIVE_PARAMETERS,...parameters};this.fft=new Spectrum(this.p.fftSize);
    this.ring=new Float32Array(this.p.fftSize);this.previous=new Float64Array(this.p.fftSize/2);
    this.samples=0;this.offset=0;this.history=[];this.previousFlux=0;this.pending=null;this.lastTime=-Infinity;this.peak=0;this.clicks=[];
  }
  excludeClick(time) { this.clicks.push(time); }
  process(samples) {
    const events=[];
    for(const value of samples){this.ring[this.offset]=Number.isFinite(value)?value:0;this.offset=(this.offset+1)%this.ring.length;this.samples++;
      if(this.samples<this.ring.length||this.samples%this.p.hop)continue;
      this.fft.transform(this.ring,this.offset);const energies=[0,0,0];let flux=0,clickFlux=0,totalFlux=0,clickPower=0,totalPower=0;
      const time=(this.samples-this.ring.length/2)/this.sampleRate;
      const clicking=this.clicks.some(t=>Math.abs(t-time)<=this.p.clickExclusionSeconds);
      for(let k=1;k<this.previous.length;k++){
        const frequency=k*this.sampleRate/this.ring.length;
        if(frequency<30||frequency>Math.min(14000,this.sampleRate*.48))continue;
        const magnitude=Math.sqrt(Math.hypot(this.fft.real[k],this.fft.imag[k])/this.ring.length);
        const power=magnitude**4;totalPower+=power;
        if(Math.abs(frequency-this.p.clickFrequency)<300)clickPower+=power;
        const change=Math.max(0,magnitude-this.previous[k]);this.previous[k]=magnitude;
        totalFlux+=change;
        // Remove only the known app click's narrow spectral band. Never mute
        // the whole time window: a real drum can coincide with a click.
        if(clicking&&Math.abs(frequency-this.p.clickFrequency)<300){clickFlux+=change;continue;}
        const band=frequency<180?0:frequency<2500?1:2;energies[band]+=change;flux+=change;
      }
      if(clicking&&(clickFlux>totalFlux*.6||clickPower>totalPower*.60)){flux=0;this.pending=null;}
      const threshold=Math.max(this.p.minimumFlux,median(this.history)*this.p.thresholdRatio,this.peak*this.p.peakFraction);
      this.peak=Math.max(flux,this.peak*this.p.peakDecay);
      if(this.pending && this.pending.flux>=flux && this.pending.flux>=this.previousFlux){
        const event=this.pending;
        if(event.time-this.lastTime>=this.p.refractorySeconds){
          this.lastTime=event.time;events.push({time:event.time,family:event.family,bands:event.bands,strength:event.flux,detectedAt:this.samples/this.sampleRate});
        }
        this.pending=null;
      }
      if(flux>threshold&&flux>this.previousFlux){
        // Band mass is normalized for bandwidth before coarse classification.
        const normalized=[energies[0]*12,energies[1]*2,energies[2]],maximum=Math.max(...normalized);
        const bands=normalized.map((v,i)=>v>=maximum*.30?['kick','snare','cymbal'][i]:null).filter(Boolean);
        this.pending={time,flux,bands,family:['kick','snare','cymbal'][normalized.indexOf(maximum)]};
      }
      this.previousFlux=flux;this.history.push(flux);if(this.history.length>this.p.historyFrames)this.history.shift();
      this.clicks=this.clicks.filter(t=>t>time-1);
    }
    return events;
  }
}

export class LiveFollower {
  constructor(events,bpm,{startMeasure=1,startTick=null,startTime=null,barTicks=16}={}) {
    this.scoreBpm=bpm;this.tickSeconds=15/bpm;this.baseTick=startTick??(startMeasure-1)*barTicks;this.barTicks=barTicks;
    const grouped=new Map();events.forEach((event,index)=>{
      const tick=event.grid_tick+(event.subtick||0)/2;if(tick<this.baseTick)return;
      if(!grouped.has(tick))grouped.set(tick,{tick,notes:[],families:new Set()});
      const target=grouped.get(tick);target.notes.push({...event,index});target.families.add(family(event.instrument));
    });
    this.targets=[...grouped.values()].sort((a,b)=>a.tick-b.tick);this.cursor=0;this.offset=startTime===null?null:startTime-this.baseTick*this.tickSeconds;
    this.anchors=[];this.notes=[];this.observations=[];this.lost=false;this.lastMatchedTime=null;this.unmatched=0;this.resyncs=[];this.revision=0;
  }
  expected(tick){return this.offset+tick*this.tickSeconds;}
  get bpm(){return 15/this.tickSeconds;}
  emit(target,status,time,offsetMs,decisionTime) {
    const emitted=target.notes.map(n=>({index:n.index,grid_tick:target.tick,instrument:n.instrument,family:family(n.instrument),status,
      offset_ms:offsetMs,played_time:time,expected_time:this.expected(target.tick),decision_time:decisionTime}));
    this.notes.push(...emitted);this.revision++;return emitted;
  }
  fit(tick,time,error) {
    if(Math.abs(error)>Math.max(.055,this.tickSeconds*.45))return;
    this.anchors.push({tick,time});this.anchors=this.anchors.filter(a=>a.tick>=tick-LIVE_PARAMETERS.localWindowTicks);
    if(this.anchors.length<4)return;
    const slopes=[];for(let i=0;i<this.anchors.length;i++)for(let j=i+1;j<this.anchors.length;j++){
      const dt=this.anchors[j].tick-this.anchors[i].tick;if(dt>=8)slopes.push((this.anchors[j].time-this.anchors[i].time)/dt);
    }
    if(slopes.length){const measured=median(slopes),nominal=15/this.scoreBpm;
      this.tickSeconds=Math.max(nominal/1.5,Math.min(nominal/.6,measured));
      this.offset=median(this.anchors.map(a=>a.time-a.tick*this.tickSeconds));
    }
  }
  advance(now) {
    const emitted=[];if(this.offset===null)return emitted;
    const deadline=Math.max(.18,this.tickSeconds*1.1);
    while(this.cursor<this.targets.length&&this.expected(this.targets[this.cursor].tick)+deadline<now){
      emitted.push(...this.emit(this.targets[this.cursor++],'missed',null,null,now));
    }
    if(this.lastMatchedTime!==null&&now-this.lastMatchedTime>this.tickSeconds*32&&this.cursor<this.targets.length)this.lost=true;
    return emitted;
  }
  resynchronize(onset) {
    if(this.observations.length<4)return false;
    const observations=this.observations.slice(-4),last=observations.at(-1);let best=null;
    const lower=Math.max(0,this.cursor-16),upper=Math.min(this.targets.length,this.cursor+64);
    for(let end=lower+3;end<upper;end++){
      const start=end-3;let error=0,compatible=0;
      for(let j=0;j<4;j++){
        const target=this.targets[start+j],want=(target.tick-this.targets[end].tick)*this.tickSeconds;
        error+=Math.abs((observations[j].time-last.time)-want);
        if(target.families.has(observations[j].family))compatible++;
      }
      const cost=error+Math.abs(end-this.cursor)*.0005;
      if(compatible>=3&&error<.10&&(!best||cost<best.cost))best={end,cost};
    }
    if(!best)return false;
    this.offset=onset.time-this.targets[best.end].tick*this.tickSeconds;this.cursor=best.end;
    this.anchors=[];this.lost=false;this.unmatched=0;this.resyncs.push({time:onset.time,tick:this.targets[best.end].tick});return true;
  }
  hit(onset,decisionTime=onset.detectedAt??onset.time) {
    if(!this.targets.length)return [];
    if(this.offset===null)this.offset=onset.time-this.baseTick*this.tickSeconds;
    this.observations.push(onset);if(this.observations.length>8)this.observations.shift();
    if(this.lost)this.resynchronize(onset);
    const emitted=this.advance(onset.time);let best=null;
    for(let j=this.cursor;j<Math.min(this.targets.length,this.cursor+8);j++){
      const target=this.targets[j],error=onset.time-this.expected(target.tick);
      if(Math.abs(error)>Math.max(.18,this.tickSeconds*1.3))continue;
      const compatible=target.families.has(onset.family)||(onset.bands||[]).some(f=>target.families.has(f));
      const cost=Math.abs(error)/this.tickSeconds+(j-this.cursor)*.12+(compatible?0:.35);
      if(!best||cost<best.cost)best={j,error,cost};
    }
    if(!best){if(++this.unmatched>=4)this.lost=true;return emitted;}
    while(this.cursor<best.j)emitted.push(...this.emit(this.targets[this.cursor++],'missed',null,null,decisionTime));
    const target=this.targets[this.cursor++],ms=best.error*1000;
    const status=Math.abs(ms)<=toleranceMs(this.tickSeconds)?'ok':ms<0?'early':'late';
    emitted.push(...this.emit(target,status,onset.time,ms,decisionTime));
    this.fit(target.tick,onset.time,best.error);this.lastMatchedTime=onset.time;this.unmatched=0;this.lost=false;return emitted;
  }
  snapshot(now) {
    return {bpm:this.bpm,scoreBpm:this.scoreBpm,lost:this.lost,started:this.offset!==null,
      tick:this.offset===null?this.baseTick:Math.max(this.baseTick,(now-this.offset)/this.tickSeconds),
      matched:this.notes.filter(n=>n.status!=='missed').length,revision:this.revision};
  }
}
