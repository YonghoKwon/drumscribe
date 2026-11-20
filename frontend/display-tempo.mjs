export function heldBpm(previous, estimate) {
  return Math.abs(estimate-previous) < .5 ? previous : Number(estimate.toFixed(1));
}

// A hypothesis carries the time of the downbeat and the duration of its pulse.
// Keep competing boundary times across bars so one displaced attack cannot set
// the phase of every subsequent observation.
export class DisplayTempo {
  constructor(bpm, startTime=0, barBeats=4) {
    this.barBeats = barBeats;
    this.value = Number(bpm.toFixed(1));
    this.beginBar([{time:startTime,bpm,cost:0}]);
  }

  beginBar(priors) {
    this.models = [];
    for (const prior of priors) {
      const range = Math.ceil(prior.bpm*.16);
      const low = Math.max(20, prior.bpm-range);
      const high = Math.min(400,prior.bpm+range);
      const add = bpm => {
        const delta = Math.abs(bpm-prior.bpm);
        const cost = prior.cost + (delta < .01 ? 0 : .004 + .00008*delta);
        this.models.push({time:prior.time,bpm,seconds:60/bpm,cost});
      };
      add(prior.bpm);
      for (let bpm=Math.ceil(low*2)/2; bpm<=high; bpm+=.5) {
        if (Math.abs(bpm-prior.bpm) > .01) add(bpm);
      }
    }
    this.best = this.models[0];
  }

  advanceBar() {
    // Quantize only for pruning. Retained hypotheses keep their exact phase.
    const cells = new Set(), priors = [];
    for (const m of this.models.sort((a,b)=>a.cost-b.cost)) {
      const time = m.time+this.barBeats*m.seconds;
      const cell = Math.round(time/.008)+','+Math.round(m.bpm/1.5);
      if (cells.has(cell)) continue;
      cells.add(cell);
      priors.push({time,bpm:m.bpm,cost:(m.cost-this.best.cost)*.94});
      if (priors.length === 48) break;
    }
    this.beginBar(priors);
  }

  observe(time, clockBpm) {
    const boundary = () => this.best.time+this.barBeats*this.best.seconds;
    if (time-boundary() > 4*this.barBeats*this.best.seconds) {
      this.beginBar([{time,bpm:clockBpm,cost:0}]);
    }
    while (time >= boundary()-.05) this.advanceBar();
    for (const m of this.models) {
      const beats = (time-m.time)/m.seconds;
      const residual = (beats-Math.round(beats*2)/2)*m.seconds;
      m.cost += Math.min(.045,Math.abs(residual))**2 + .0000015*Math.min(12,Math.abs(m.bpm-clockBpm))**2;
    }
    this.best = this.models.reduce((a,b)=>a.cost<=b.cost?a:b);
    // Average nearby plausible pulses, allowing the previous bars to contribute
    // phase evidence while uncertainty is still high after a change.
    let total = 0, weighted = 0;
    for (const m of this.models) {
      if (m.cost-this.best.cost > .003 || Math.abs(m.bpm-this.best.bpm)>3) continue;
      const weight = Math.exp((this.best.cost-m.cost)/.00045);
      weighted += m.bpm*weight; total += weight;
    }
    this.value = heldBpm(this.value,weighted/total);
  }
}
