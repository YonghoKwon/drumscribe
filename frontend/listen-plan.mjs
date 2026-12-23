import {BeatPlan} from './timing-engine.mjs?v=round-b1';

// The boundary includes the optional count-in. Score events start at plan.startTime.
export function listeningPlan(bars, start, end, bpm, boundary, lead, repeatLead, lap, options){
  const first=bars[start-1];
  const leadBars=lap===1||repeatLead?lead:0;
  return new BeatPlan({...options,bpm,startBar:start,leadBars,barBeats:first.length/4,
    startTime:boundary+leadBars*first.length*15/bpm,
    bars:bars.slice(start-1,end).map(bar=>({length:bar.length,bpm:bar.bpm*bpm/first.bpm}))});
}
