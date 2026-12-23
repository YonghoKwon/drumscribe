// Realtime tempo for the "watch while playing" view. Causal and DOM-free: feed
// detected onsets in time order, ask for a snapshot at any later time.
const GRID=[0,.25,1/3,.5,2/3,.75,1];
const WINDOW_BEATS=8,REST_BEATS=2,MERGE_SECONDS=.03,FADE_BEATS=4;
// Beat choice: history kept for the pattern test, and the same limits as tempo.py.
const READ_SECONDS=.5,HISTORY_SECONDS=60,LONGEST_LAG=10,NEAR=1.08,EXPLAINED=.8;
// The work of one hit grows with the hits kept: this caps it, whatever the input.
const MAX_HITS=720;
// Readings vote on leaving the target's beat: none counts for more than
// VOTE_CAP, the target starts HEAD_START full votes ahead, and nothing moves
// before SETTLE_READINGS of them, unless the gap is DECISIVE (nothing to wait for).
const VOTE_CAP=.05,HEAD_START=2,SETTLE_READINGS=6,DECISIVE=.5;
const BIT={kick:1,snare:2,cymbal:4};
const bitCount=n=>(n&1)+(n>>1&1)+(n>>2&1);
const pick=(low,high,value)=>{
  let best=null;
  for(let bpm=low;bpm<=high;bpm*=1.006){const score=value(bpm);if(!best||score>best.score)best={bpm,score};}
  return best;
};
const peaks=(low,high,value)=>{
  const all=[];
  for(let bpm=low;bpm<=high;bpm*=1.006)all.push({bpm,score:value(bpm)});
  return all.filter((p,i)=>(i===0||p.score>=all[i-1].score)&&(i===all.length-1||p.score>all[i+1].score)).sort((a,b)=>b.score-a.score);
};
export const STATE_LABELS=Object.freeze({waiting:'치기 시작하면 바로 잡아요',counting:'세는 중',measuring:'빠르기를 재는 중',good:'딱 좋아요',
  bit_fast:'조금 빨라요',much_fast:'많이 빨라요',bit_slow:'조금 느려요',much_slow:'많이 느려요'});
export const STEADY_LABELS=Object.freeze({even:'고르게',uneven:'조금 들쭉날쭉',rough:'들쭉날쭉'});

const median=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2;};
const snap=beats=>{const whole=Math.floor(beats),part=beats-whole;return whole+GRID.reduce((a,b)=>Math.abs(b-part)<Math.abs(a-part)?b:a);};
export const paceState=(bpm,reference)=>{const change=bpm/reference-1,size=Math.abs(change);
  return size<=.02?'good':(size<=.05?'bit_':'much_')+(change>0?'fast':'slow');};
export const steadyState=ms=>ms<=12?'even':ms<=20?'uneven':'rough';

// A word on screen changes only after the new one has lasted one beat. To say
// for the first time which way the pace is off, the direction lasting that long
// is enough: flicker between "a bit" and "much" must not delay it.
const direction=word=>/_(fast|slow)$/.exec(word)?.[1]??word;
class Held {
  constructor(value){this.value=value;this.next=value;this.since=0;this.sinceDirection=0;}
  update(next,time,hold){
    if(next!==this.next){
      if(direction(next)!==direction(this.next))this.sinceDirection=time;
      this.next=next;this.since=time;
    }
    const since=direction(next)===direction(this.value??'')?this.since:this.sinceDirection;
    if(this.value===null||time-since>=hold)this.value=this.next;
    return this.value;
  }
}

// Weighted repetition at a lag: how often two recent hits are this far apart.
// Each `shared(a,b)` weighs a pair of hits (a hit with itself gives the zero
// lag); all of them are gathered in one pass over the pairs.
function repetition(hits,...shared){
  const step=.004,size=Math.ceil(LONGEST_LAG/step),tables=shared.map(()=>new Float64Array(size)),norms=shared.map(()=>0);
  for(let i=0;i<hits.length;i++){
    shared.forEach((f,n)=>{norms[n]+=f(hits[i],hits[i]);});
    for(let j=i-1;j>=0;j--){
      const lag=(hits[i].time-hits[j].time)/step;if(lag>=size-8)break;
      const at=Math.round(lag),from=Math.max(0,at-7),to=Math.min(size,at+8),products=shared.map(f=>f(hits[i],hits[j]));
      for(let k=from;k<to;k++){
        const near=Math.exp(-.5*((k-lag)*step/.012)**2);
        for(let n=0;n<tables.length;n++)tables[n][k]+=products[n]*near;
      }
    }
  }
  return tables.map((table,n)=>seconds=>{const x=seconds/step,i=Math.floor(x);return i<0||i+1>=size?0:(table[i]+(table[i+1]-table[i])*(x-i))/(norms[n]||1);});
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
    this.reference=this.target;this.hits=[];this.period=null;this.unit=null;this.decided=0;this.unsure=false;this.first=null;this.spreadMs=null;this.stable=[];
    this.state=new Held(null);this.steady=new Held(null);this.clickOffsetMs=null;
    this.counting=true;this.count=[];this.total=0;this.lastTime=-Infinity;
    this.factor=1;
  }
  // The player says the beat was taken at half or double: 2 or .5 from then on.
  // Only what is shown and graded changes, not how hits are followed.
  setFactor(factor){this.factor=factor;this.state=new Held(null);}
  restart(){
    this.hits=[];this.period=null;this.unit=null;this.decided=0;this.first=null;this.spreadMs=null;this.stable=[];this.reference=this.target;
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
      this.counting=false;this.hits=this.count.slice(0,-1).map(h=>({...h,bits:BIT.cymbal}));this.total=this.hits.length;this.first=this.hits[0].time;this.count=[];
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
    const bit=BIT[onset.family]??BIT.snare;
    if(last&&time-last.time<MERGE_SECONDS){last.strength=Math.max(last.strength,onset.strength??1);last.drum||=drum;last.bits|=bit;return;}
    this.total++;
    // After a long rest the old hits say nothing about the current pace.
    if(last&&this.period&&time-last.time>4*this.period){this.hits=[];this.stable=[];this.unit=null;}
    this.first??=time;
    this.hits.push({time,strength:onset.strength??1,drum,bits:bit});
    while(this.hits.length>MAX_HITS||this.hits.length>6&&time-this.hits[0].time>HISTORY_SECONDS)this.hits.shift();
    if(this.clickStart!==null){const half=30/this.target,d=time-this.clickStart;this.clickOffsetMs=1000*(d-Math.round(d/half)*half);}
    this.estimate(time);
  }
  // What the history says about the beat unit right now; pure, no memory.
  // With a target: the best beat near it and the best one elsewhere, each with
  // how well every instrument's pattern repeats on it (two, four, eight beats).
  // Without a target: the strongest few beats.
  reading(now){
    const hits=this.hits,length=now-hits[0].time;
    // Kick and snare mark the beat; anything may carry the half beat.
    const beat=h=>h.weight*(h.drum?1:.1);
    const [every,skeleton,each]=repetition(hits,(a,b)=>a.weight*b.weight,(a,b)=>beat(a)*beat(b),
      (a,b)=>a.weight*b.weight*bitCount(a.bits&b.bits));
    const lags=longest=>{const fit=[2,4,8].filter(k=>k*longest<=.75*length);return fit.length?fit:[2];};
    const evidence=(p,set)=>set.reduce((sum,k)=>sum+Math.min(1,each(k*p)/Math.max(.25,1-k*p/length)),0)/set.length;
    const structure=p=>skeleton(p)+.5*skeleton(2*p)+.5*skeleton(4*p)+every(p/2);
    const natural=(bpm,spread)=>Math.exp(-.5*(Math.log2(bpm/108)/spread)**2);
    if(!this.target){
      const set=lags(.75),value=bpm=>structure(60/bpm)*natural(bpm,.45)*(.3+evidence(60/bpm,set));
      return {peaks:peaks(55,200,value).slice(0,6)};
    }
    const near=pick(this.target/NEAR,this.target*NEAR,bpm=>structure(60/bpm));
    const low=this.target/1.42,all=lags(60/low);
    const far=pick(low,this.target*1.42,bpm=>Math.abs(Math.log(bpm/this.target))<=Math.log(NEAR)?-1:
      structure(60/bpm)*natural(bpm,.7)*Math.exp(-.5*(Math.max(0,Math.abs(Math.log2(bpm/this.target))-.42)/.15)**2)*evidence(60/bpm,all)**2);
    const set=lags(60/Math.min(far.bpm,near.bpm));
    const nearest=pick(this.target/NEAR,this.target*NEAR,bpm=>evidence(60/bpm,set)).score;
    return {near:{bpm:near.bpm,e:nearest},far:far.score>0?{bpm:far.bpm,e:evidence(60/far.bpm,set)}:null};
  }
  // Which beat unit is being played. One reading is too weak to call it, so with
  // a target they add up: the beat near the target stands until a distant one
  // has repeated better for long enough, by however little, and the other way
  // round. While the latest reading disagrees with that, no fast/slow word.
  decide(reading){
    if(!this.unit){this.lead=-HEAD_START*VOTE_CAP;this.readings=0;this.distant=false;this.unsure=false;}
    if(!this.target){
      const best=reading.peaks[0];
      return best&&best.score>0?60/best.bpm:null;
    }
    const {near,far}=reading;
    const margin=far&&near.e<EXPLAINED?far.e-near.e:-VOTE_CAP;
    this.lead+=Math.max(-VOTE_CAP,Math.min(VOTE_CAP,margin));this.readings++;
    if(margin>=DECISIVE)this.lead=Math.max(this.lead,VOTE_CAP);
    this.distant=this.lead>0&&(this.readings>=SETTLE_READINGS||margin>=DECISIVE);
    this.unsure=Boolean(far)&&(margin>0)!==this.distant;
    return 60/(this.distant&&far?far.bpm:near.bpm);
  }
  // The pace now: the peak of recent repetition close to the chosen beat.
  beatPeriod(now){
    // The unit is looked at on a fixed clock; that is enough and keeps phones cool.
    if(!this.unit||now-this.decided>=READ_SECONDS){this.decided=now;this.unit=this.decide(this.reading(now));}
    if(!this.unit)return null;
    const span=Math.max(6,WINDOW_BEATS*this.unit);
    const recent=this.hits.filter(h=>now-h.time<=span);
    const beat=h=>h.weight*(h.drum?1:.1);
    const [every,skeleton]=repetition(recent,(a,b)=>a.weight*b.weight,(a,b)=>beat(a)*beat(b));
    const best=pick(60/this.unit/NEAR,60/this.unit*NEAR,bpm=>{
      const p=60/bpm,score=skeleton(p)+.5*skeleton(2*p)+.5*skeleton(4*p)+every(p/2);
      return this.period&&Math.abs(Math.log(p/this.period))<.06?1.3*score:score;
    });
    return best.score>0?60/best.bpm:this.unit;
  }
  estimate(now){
    if(this.hits.length<5||now-this.hits[0].time<1.2)return;
    const typical=median(this.hits.map(h=>h.strength))||1;
    for(const h of this.hits)h.weight=Math.max(.25,Math.min(1.5,h.strength/typical));
    const best={p:this.beatPeriod(now)};
    if(!(best.p>0))return;
    const recent=this.hits.filter(h=>now-h.time<=WINDOW_BEATS*best.p+.05);
    const hits=recent.length>=6?recent:this.hits.slice(-6);
    let result=fit(hits,best.p);
    if(result&&Math.abs(Math.log(result.period/best.p))>.04)result=null;
    this.period=result?Math.sqrt(result.period*best.p):best.p;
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
    // Even playing gives a firm estimate, so a change in it is believed sooner.
    const hold=this.spreadMs!==null&&this.spreadMs<=12?.75*this.period:this.period;
    this.state.update(ready&&!this.unsure?paceState(60/this.period*(this.target?this.factor:1),this.reference):'measuring',now,hold);
    if(this.spreadMs!==null)this.steady.update(steadyState(this.spreadMs),now,this.period);
  }
  snapshot(now){
    const last=this.hits.at(-1),period=this.period;
    const resting=Boolean(last&&period&&now-last.time>REST_BEATS*period);
    if(!resting)this.words(now);
    const bpm=period===null?null:Number((60/period*this.factor).toFixed(1));
    const reference=this.target||this.reference===null?this.reference:Number((this.reference*this.factor).toFixed(1));
    const counting=this.counting&&this.count.length>0;
    const state=counting?'counting':period===null?(this.first===null?'waiting':'measuring'):this.state.value;
    const difference=bpm===null||reference===null?null:Number((bpm-reference).toFixed(1));
    const whole=difference===null?0:Math.round(Math.abs(difference));
    const suffix=/fast|slow/.test(state)&&whole?` ${difference>0?'+':'−'}${whole}`:'';
    const gaps=this.count.slice(1).map((h,i)=>h.time-this.count[i].time);
    return {counting,countHits:this.count.length,countBpm:counting&&gaps.length?Number((60/median(gaps)).toFixed(1)):null,
      started:this.first!==null,resting,bpm,reference,
      referenceKind:this.target?'target':this.reference===null?'pending':'own',difference,
      state,label:STATE_LABELS[state]+suffix,steady:this.steady.value,
      steadyLabel:this.steady.value?STEADY_LABELS[this.steady.value]:'',clickOffsetMs:this.clickOffsetMs===null?null:Math.round(this.clickOffsetMs)};
  }
}
