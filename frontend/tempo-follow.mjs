// Realtime tempo for the "watch while playing" view. Causal and DOM-free: feed
// detected onsets in time order, ask for a snapshot at any later time.
const GRID=[0,.25,1/3,.5,2/3,.75,1];
const WINDOW_BEATS=8,REST_BEATS=2,MERGE_SECONDS=.03,FADE_BEATS=3;
export const STATE_LABELS=Object.freeze({waiting:'치기 시작하면 바로 잡아요',counting:'세는 중',measuring:'빠르기를 재는 중',good:'딱 좋아요',
  bit_fast:'조금 빨라요',much_fast:'많이 빨라요',bit_slow:'조금 느려요',much_slow:'많이 느려요'});
export const STEADY_LABELS=Object.freeze({even:'고르게',uneven:'조금 들쭉날쭉',rough:'들쭉날쭉'});

const median=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2;};
const snap=beats=>{const whole=Math.floor(beats),part=beats-whole;return whole+GRID.reduce((a,b)=>Math.abs(b-part)<Math.abs(a-part)?b:a);};
export const paceState=(bpm,reference)=>{const change=bpm/reference-1,size=Math.abs(change);
  return size<=.02?'good':(size<=.05?'bit_':'much_')+(change>0?'fast':'slow');};
export const steadyState=ms=>ms<=12?'even':ms<=20?'uneven':'rough';

// A word on screen changes only after the new one has lasted one beat.
class Held {
  constructor(value){this.value=value;this.next=value;this.since=0;}
  update(next,time,hold){
    if(next!==this.next){this.next=next;this.since=time;}
    if(this.value===null||time-this.since>=hold)this.value=this.next;
    return this.value;
  }
}

// Weighted repetition at a lag: how often two recent hits are this far apart.
function repetition(hits,weight){
  const step=.004,size=Math.ceil(5/step),table=new Float64Array(size);let norm=0;
  for(let i=0;i<hits.length;i++){
    const own=weight(hits[i]);norm+=own**2;
    for(let j=i-1;j>=0;j--){
      const lag=(hits[i].time-hits[j].time)/step;if(lag>=size-8)break;
      const at=Math.round(lag),product=own*weight(hits[j]);
      for(let k=Math.max(0,at-7);k<Math.min(size,at+8);k++)table[k]+=product*Math.exp(-.5*((k-lag)*step/.012)**2);
    }
  }
  return seconds=>{const x=seconds/step,i=Math.floor(x);return i<0||i+1>=size?0:(table[i]+(table[i+1]-table[i])*(x-i))/(norm||1);};
}

// Follow grid positions hit by hit, then fit time = origin + position*period.
function fit(hits,period){
  let origin=hits[0].time,previous=0;
  const points=[{x:0,time:hits[0].time,weight:hits[0].weight}],end=hits.at(-1).time;
  for(const hit of hits.slice(1)){
    const x=Math.max(previous,snap((hit.time-origin)/period));
    origin+=.35*(hit.time-origin-x*period);previous=x;points.push({x,time:hit.time,weight:hit.weight});
  }
  for(const p of points)p.weight*=2**(-(end-p.time)/(FADE_BEATS*period));
  let weights=points.map(p=>p.weight),line=null;
  for(let pass=0;pass<4;pass++){
    let total=0,mx=0,mt=0,spread=0,cross=0;
    points.forEach((p,i)=>{total+=weights[i];mx+=weights[i]*p.x;mt+=weights[i]*p.time;});mx/=total;mt/=total;
    points.forEach((p,i)=>{spread+=weights[i]*(p.x-mx)**2;cross+=weights[i]*(p.x-mx)*(p.time-mt);});
    if(spread<=1e-9)return null;
    line={period:cross/spread,origin:mt-mx*cross/spread};
    const residual=points.map(p=>p.time-line.origin-p.x*line.period);
    const limit=Math.max(.008,2*median(residual.map(Math.abs)));
    weights=points.map((p,i)=>p.weight*Math.min(1,limit/Math.max(1e-9,Math.abs(residual[i]))));
  }
  // A repeated position such as a swung eighth is feel, not unevenness.
  const groups=new Map();
  for(const p of points){const key=Math.round((p.x%1)*12);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(p.time-line.origin-p.x*line.period);}
  const distances=[];
  for(const [key,values] of groups){const offset=key&&values.length>=4?median(values):0;for(const v of values)distances.push(Math.abs(v-offset));}
  return {...line,spreadMs:1000*median(distances),span:points.at(-1).x};
}

export class TempoFollower {
  constructor({target=null,clickStart=null}={}){
    this.target=target>0?target:null;this.clickStart=this.target?clickStart:null;
    this.reference=this.target;this.hits=[];this.period=null;this.first=null;this.spreadMs=null;this.stable=[];
    this.state=new Held(null);this.steady=new Held(null);this.clickOffsetMs=null;
    this.counting=true;this.count=[];this.total=0;this.lastTime=-Infinity;
  }
  restart(){
    this.hits=[];this.period=null;this.first=null;this.spreadMs=null;this.stable=[];this.reference=this.target;
    this.state=new Held(null);this.steady=new Held(null);this.counting=true;this.count=[];this.total=0;
  }
  // Hi-hat or stick hits before any other drum only count the player in: up to
  // eight of them are left out; a drum, a crash or a ninth hit starts the check.
  countIn(onset,drum){
    const strength=onset.strength??1,last=this.count.at(-1);
    const crash=this.count.length>=2&&strength>3*median(this.count.map(h=>h.strength));
    if(last&&onset.time-last.time<MERGE_SECONDS){
      if(!drum){last.strength=Math.max(last.strength,strength);return true;}
      this.count.pop();
    }else if(!drum&&!crash){
      this.count.push({time:onset.time,strength,drum:false});
      if(this.count.length<=8)return true;
      this.counting=false;this.hits=this.count.slice(0,-1);this.total=this.hits.length;this.first=this.hits[0].time;this.count=[];
      return false;
    }
    this.counting=false;this.count=[];return false;
  }
  hit(onset){
    const time=onset.time;
    const drum=onset.lowShare===undefined?onset.family!=='cymbal':onset.lowShare>=.25;
    // A few taps and then three seconds of nothing: that was not the start.
    if(time-this.lastTime>=3&&this.total+this.count.length<=8)this.restart();
    this.lastTime=time;
    if(this.counting&&this.countIn(onset,drum))return;
    const last=this.hits.at(-1);
    if(last&&time-last.time<MERGE_SECONDS){last.strength=Math.max(last.strength,onset.strength??1);last.drum||=drum;return;}
    this.total++;
    // After a long rest the old hits say nothing about the current pace.
    if(last&&this.period&&time-last.time>4*this.period){this.hits=[];this.stable=[];}
    this.first??=time;
    this.hits.push({time,strength:onset.strength??1,drum});
    const keep=this.period?Math.max(6,WINDOW_BEATS*this.period):8;
    while(this.hits.length>6&&time-this.hits[0].time>keep)this.hits.shift();
    if(this.clickStart!==null){const half=30/this.target,d=time-this.clickStart;this.clickOffsetMs=1000*(d-Math.round(d/half)*half);}
    this.estimate(time);
  }
  estimate(now){
    if(this.hits.length<5||now-this.hits[0].time<1.2)return;
    const typical=median(this.hits.map(h=>h.strength))||1;
    for(const h of this.hits)h.weight=Math.max(.25,Math.min(1.5,h.strength/typical));
    // Kick and snare mark the beat; anything may carry the half beat. A target
    // only bounds the choice (.75 to 1.33 times the target counts the same).
    const every=repetition(this.hits,h=>h.weight),skeleton=repetition(this.hits,h=>h.weight*(h.drum?1:.1));
    const low=this.target?this.target/1.42:55,high=this.target?this.target*1.42:200;
    let best=null;
    for(let bpm=low;bpm<=high;bpm*=1.006){
      const p=60/bpm;
      let score=(skeleton(p)+.5*skeleton(2*p)+.5*skeleton(4*p)+every(p/2))*Math.exp(-.5*(Math.log2(bpm/108)/(this.target?.7:.45))**2);
      if(this.target)score*=Math.exp(-.5*(Math.max(0,Math.abs(Math.log2(bpm/this.target))-.42)/.15)**2);
      // Stay on the current beat unless another is clearly better.
      if(this.period&&Math.abs(Math.log(p/this.period))<.06)score*=1.3;
      if(!best||score>best.score)best={p,score};
    }
    if(!best||!(best.score>0))return;
    const recent=this.hits.filter(h=>now-h.time<=WINDOW_BEATS*best.p+.05);
    const hits=recent.length>=6?recent:this.hits.slice(-6);
    let result=fit(hits,best.p);
    if(result&&Math.abs(Math.log(result.period/best.p))>.04)result=null;
    this.period=result?result.period:best.p;
    if(result&&result.span>=2)this.spreadMs=result.spreadMs;
    const bpm=60/this.period;
    this.stable.push({time:now,bpm});
    while(this.stable.length>1&&now-this.stable[0].time>2*this.period)this.stable.shift();
    // Without a target, take the pace once eight settled beats have passed.
    if(this.reference===null&&now-this.first>=WINDOW_BEATS*this.period&&this.stable.every(s=>Math.abs(s.bpm/bpm-1)<.02))
      this.reference=Number(median(this.stable.map(s=>s.bpm)).toFixed(1));
    this.words(now);
  }
  words(now){
    if(this.period===null)return;
    const ready=this.reference!==null&&now-this.first>=4*this.period;
    this.state.update(ready?paceState(60/this.period,this.reference):'measuring',now,this.period);
    if(this.spreadMs!==null)this.steady.update(steadyState(this.spreadMs),now,this.period);
  }
  snapshot(now){
    const last=this.hits.at(-1),period=this.period;
    const resting=Boolean(last&&period&&now-last.time>REST_BEATS*period);
    if(!resting)this.words(now);
    const bpm=period===null?null:Number((60/period).toFixed(1));
    const counting=this.counting&&this.count.length>0;
    const state=counting?'counting':period===null?(this.first===null?'waiting':'measuring'):this.state.value;
    const difference=bpm===null||this.reference===null?null:Number((bpm-this.reference).toFixed(1));
    const whole=difference===null?0:Math.round(Math.abs(difference));
    const suffix=/fast|slow/.test(state)&&whole?` ${difference>0?'+':'−'}${whole}`:'';
    const gaps=this.count.slice(1).map((h,i)=>h.time-this.count[i].time);
    return {counting,countHits:this.count.length,countBpm:counting&&gaps.length?Number((60/median(gaps)).toFixed(1)):null,
      started:this.first!==null,resting,bpm,reference:this.reference,
      referenceKind:this.target?'target':this.reference===null?'pending':'own',difference,
      state,label:STATE_LABELS[state]+suffix,steady:this.steady.value,
      steadyLabel:this.steady.value?STEADY_LABELS[this.steady.value]:'',clickOffsetMs:this.clickOffsetMs===null?null:Math.round(this.clickOffsetMs)};
  }
}
