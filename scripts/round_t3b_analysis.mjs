// Offline ROUND-T3B analysis. Only the scorer and counterfactual replays see labels.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const [tune, out, baseline] = process.argv.slice(2);
const {DisplayTempo} = await import(pathToFileURL(path.resolve(baseline, 'frontend/display-tempo.mjs')));
const read = file => JSON.parse(fs.readFileSync(file));
const median = xs => xs.sort((a,b)=>a-b)[Math.floor(xs.length/2)];
const fitCost = residual => Math.min(residual**2, .045**2);

// The oracle receives a boundary notification when it occurs. The blind
// reference uses a rolling eight-beat window and estimates its own phase.
class Reference {
  constructor(bpm, start, oracle) {
    this.value = this.initial = bpm;
    this.oracle = oracle;
    this.reset(start);
  }
  reset(time) {
    this.origin = time;
    this.times = [];
  }
  observe(time) {
    if (time < this.origin) return;
    this.times.push(time);
    if (!this.oracle) this.times = this.times.filter(t=>time-t<=8*60/this.value);
    if (this.times.length < 4) return;
    const origin = this.oracle ? this.origin : this.times[0];
    let best = Infinity, estimate = this.value;
    for (let k=Math.ceil(this.initial*.75*5);k<=this.initial*1.25*5;k++) {
      const bpm = k/5, step = 30/bpm;
      const residuals = this.times.map(t=>t-origin-Math.round((t-origin)/step)*step);
      const phase = this.oracle ? 0 : median([...residuals]);
      const cost = residuals.reduce((s,r)=>{
        const d = r-phase;
        return s+fitCost(d-Math.round(d/step)*step);
      }, this.oracle ? 0 : .000006*(bpm-this.value)**2);
      if (cost < best) { best = cost; estimate = bpm; }
    }
    this.value = estimate;
  }
}

const refs=[], episodes=[], windows=[];
for (const file of fs.readdirSync(tune).filter(n=>/^\d+-\d+\.json$/.test(n))) {
  const [seed,rate] = file.slice(0,-5).split('-').map(Number);
  const {clocks,gold,sounds,bpm} = read(path.join(out,`gold-${seed}.json`));
  const {observations,trace:mainTrace} = read(path.join(tune,file));
  const bars = clocks.filter((c,i)=>!i || c.bpm!==clocks[i-1].bpm);
  const oracle = new Reference(bpm,bars[0].start,true);
  const blind = new Reference(bpm,bars[0].start,false);
  const active = new DisplayTempo(bpm,bars[0].start);
  const extraFree = new DisplayTempo(bpm,bars[0].start);
  const filled = new DisplayTempo(bpm,bars[0].start);
  const noRest = new DisplayTempo(bpm,bars[0].start);
  const restHits = clocks.filter(c=>!gold.some(n=>Math.floor(n.tick/16)+1===c.bar))
    .flatMap(c=>Array.from({length:8},(_,i)=>c.start+i*30/c.bpm));
  const extras = sounds.filter(([t])=>!gold.some(n=>n.time===t)).map(([t])=>t);
  const misses = gold.filter(n=>!observations.some(o=>n.time!=null && Math.abs(o.time-n.time)<.03))
    .map(n=>n.time??n.expected+n.error_ms/1000).sort((a,b)=>a-b);
  let restIndex=0, lastClock=bpm, matchedTime=null;
  let next=0, boundary=0, missing=0, raw=bpm, tickError=null, boundaryError=null, assignedBpm=bpm;
  const trace=[];
  for (const {time,bpm:displayed} of mainTrace) {
    // A block that became available before a boundary is processed before reset.
    function resetUntil(t) {
      while (boundary<bars.length && bars[boundary].start<=t) oracle.reset(bars[boundary++].start);
    }
    while (next<observations.length && observations[next].available<=time) {
      const o=observations[next++];
      resetUntil(o.available);
      oracle.observe(o.time); blind.observe(o.time);
      active.observe(o.time,o.bpm);
      if (!extras.some(t=>Math.abs(o.time-t)<.03)) extraFree.observe(o.time,o.bpm);
      while (missing<misses.length && misses[missing]<o.time) filled.observe(misses[missing++],o.bpm);
      filled.observe(o.time,o.bpm);
      while (restIndex<restHits.length && restHits[restIndex]<o.time) noRest.observe(restHits[restIndex++],lastClock);
      noRest.observe(o.time,o.bpm);
      lastClock=o.bpm;
      let sum=0, weight=0;
      for (const m of active.models) {
        if (m.cost-active.best.cost>.003 || Math.abs(m.bpm-active.best.bpm)>3) continue;
        const w=Math.exp((active.best.cost-m.cost)/.00045);
        sum+=w*m.bpm;weight+=w;
      }
      raw=sum/weight;
      const n=gold.find(n=>n.time!=null && Math.abs(o.time-n.time)<.03);
      if (n) {
        matchedTime=o.time;
        const predictedTick=Math.round((o.time-active.best.time)/active.best.seconds*2)*2;
        const delta=(predictedTick-n.tick)%16;
        tickError=delta>8?delta-16:delta< -8?delta+16:delta;
        const trueBar=clocks[Math.floor(n.tick/16)];
        boundaryError=(active.best.time-trueBar.start)*1000;
        assignedBpm=active.best.bpm;
      }
    }
    resetUntil(time);
    if (Math.abs(active.value-displayed)>1e-8) throw Error('main replay mismatch');
    trace.push({time,displayed,raw,tickError,matchedTime,boundaryError,assignedBpm,noRest:noRest.value,extraFree:extraFree.value,filled:filled.value,oracle:oracle.value,blind:blind.value});
  }
  for (const [i,b] of bars.entries()) {
    const end=bars[i+1]?.start??clocks.at(-1).start+240/clocks.at(-1).bpm;
    const samples=trace.filter(s=>s.time>=b.start && s.time<end);
    const steady=samples.filter(s=>s.time>=b.start+480/b.bpm);
    const beats=t=>(t-b.start)*b.bpm/60;
    const hits=observations.filter(o=>o.available>=b.start && beats(o.available)<=8);
    const errors=gold.filter(n=>n.time!==null && n.expected>=b.start && beats(n.expected)<8).map(n=>Math.abs(n.error_ms));
    windows.push({seed,rate,bar:b.bar,count:hits.length,errors});
    for (const name of ['oracle','blind']) {
      const last=samples.findLastIndex(s=>Math.abs(s[name]-b.bpm)>1+1e-9);
      refs.push({seed,rate,bar:b.bar,name,max:Math.max(...steady.map(s=>Math.abs(s[name]-b.bpm))),
        beats:i && samples[last+1]?beats(samples[last+1].time):null});
    }
    let group=[];
    function finish() {
      if (!group.length) return;
      const peak=group.reduce((a,s)=>Math.abs(s.displayed-b.bpm)>Math.abs(a.displayed-b.bpm)?s:a);
      const near=samples.find(s=>s.time<=peak.time && Math.abs(s.displayed-b.bpm)<=1+1e-9);
      episodes.push({seed,rate,bar:b.bar,truth:b.bpm,start:beats(group[0].time),end:beats(group.at(-1).time),
        peak:beats(peak.time),firstNear:near ? beats(near.time) : null,...peak,previous:bars[i-1]?.bpm});
      group=[];
    }
    for (const s of steady) {
      if (Math.abs(s.displayed-b.bpm)>2+1e-9) group.push(s); else finish();
    }
    finish();
  }
}
fs.writeFileSync(path.join(out,'analysis.json'),JSON.stringify({refs,episodes,windows}));
