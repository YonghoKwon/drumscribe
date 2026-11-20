export function heldBpm(previous, estimate) {
  return Math.abs(estimate-previous) < .5 ? previous : Number(estimate.toFixed(1));
}

// A displaced attack provides little evidence for a new tempo. The cost
// saturates smoothly outside the main cluster of timing residuals.
function timingCost(residual) {
  const squared = residual * residual;
  const fourth = squared * squared;
  return .0025 * fourth / (fourth + .040 ** 4);
}

export class DisplayTempo {
  constructor(bpm, startTime=0, barBeats=4) {
    this.barBeats = barBeats;
    this.accents = new Map();
    this.value = Number(bpm.toFixed(1));
    this.pending = null;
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
        const cost = prior.cost + (delta < .01 ? 0 : .005 + .00008*delta);
        this.models.push({time:prior.time,bpm,seconds:60/bpm,cost});
      };
      add(prior.bpm);
      for (let bpm=Math.ceil(low*2)/2; bpm<=high; bpm+=.5) {
        if (Math.abs(bpm-prior.bpm) > .01) add(bpm);
      }
    }
    this.best = this.models[0];
  }

  advanceBar(now) {
    const cells = new Set(), priors = [];
    for (const m of this.models.sort((a,b)=>a.cost-b.cost)) {
      // A rest can cross several boundaries. Carry the measured period
      // through empty bars before proposing changes at the next attack.
      const duration = this.barBeats * m.seconds;
      const elapsedBars = Math.max(1, Math.floor((now + .05 - m.time) / duration));
      const time = m.time + elapsedBars * duration;
      const cell = Math.round(time/.008)+','+Math.round(m.bpm/1.5);
      if (cells.has(cell)) continue;
      cells.add(cell);
      priors.push({time,bpm:m.bpm,cost:(m.cost-this.best.cost)*.94});
      if (priors.length === 48) break;
    }
    this.beginBar(priors);
  }

  observe(time, clockBpm, family) {
    const boundary = () => this.best.time+this.barBeats*this.best.seconds;
    if (time-boundary() > 4*this.barBeats*this.best.seconds) {
      this.accents.clear();
      this.pending = null;
      this.beginBar([{time,bpm:clockBpm,cost:0}]);
    }
    while (time >= boundary()-.05) this.advanceBar(time);

    // Learn a family preference for beats or offbeats from earlier attacks.
    // Weak or mixed patterns contribute only timing evidence.
    const votes = this.accents.get(family) ?? [1,1];
    const confidence = Math.abs(votes[0]-votes[1]) / (votes[0]+votes[1]);
    const accentPenalty = family ? Math.max(0, confidence-.5)*.003 : 0;
    const phase = votes[0]>votes[1] ? 0 : .5;
    for (const m of this.models) {
      const beats = (time-m.time)/m.seconds;
      const residual = (beats-Math.round(beats*2)/2)*m.seconds;
      const familyResidual = (beats-phase-Math.round(beats-phase))*m.seconds;
      const mismatch = Math.min(accentPenalty, familyResidual**2-residual**2);
      m.cost += timingCost(residual) + mismatch + .0000005*Math.min(12,Math.abs(m.bpm-clockBpm))**2;
    }
    this.best = this.models.reduce((a,b)=>a.cost<=b.cost?a:b);
    const position = (time-this.best.time)/this.best.seconds;
    const eighth = Math.round(position*2);
    if (family && Math.abs(position-eighth/2)<.18) {
      votes[0] *= .985;
      votes[1] *= .985;
      votes[Math.abs(eighth)%2]++;
      this.accents.set(family,votes);
    }

    let total = 0, weighted = 0;
    for (const m of this.models) {
      if (m.cost-this.best.cost > .003 || Math.abs(m.bpm-this.best.bpm)>3) continue;
      const weight = Math.exp((this.best.cost-m.cost)/.00045);
      weighted += m.bpm*weight; total += weight;
    }
    const estimate = weighted/total;
    const distance = estimate-this.value;
    // Require another attack in the same direction for a large jump.
    const corroborated = this.pending!==null && (this.pending-this.value)*Math.sign(distance)>1.5;
    if (Math.abs(distance)<2 || corroborated) this.value = heldBpm(this.value,estimate);
    this.pending = estimate;
  }
}
