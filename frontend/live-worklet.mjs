import {OnsetDetector} from './live-engine.mjs?v=round-b1';
class DrumOnsets extends AudioWorkletProcessor {
  constructor(){super();this.detector=new OnsetDetector(sampleRate);this.epoch=currentTime;this.active=true;this.latencySeconds=0;
    this.port.onmessage=event=>{
      if(event.data.type==='configure'){
        this.latencySeconds=Number.isFinite(event.data.latencySeconds)?Math.max(0,Math.min(.5,event.data.latencySeconds)):0;
        const levels=event.data.parameters?.minimumFluxByBand;
        if(Array.isArray(levels)&&levels.length===3&&levels.every(v=>Number.isFinite(v)&&v>0))this.detector.p.minimumFluxByBand=levels;
      }
      if(event.data.type==='click')this.detector.excludeClick(event.data.time-this.epoch+this.latencySeconds);
      if(event.data.type==='stop')this.active=false;
    };
    this.port.postMessage({type:'epoch',time:this.epoch});
  }
  process(inputs){if(!this.active)return false;const channels=inputs[0];{
    // Construction and the first rendered quantum need not share a frame.
    // Anchor samples to the actual render clock, including any graph gaps.
    const epoch=currentTime-this.detector.samples/sampleRate,shift=epoch-this.epoch;
    if(Math.abs(shift)>1e-9){this.detector.clicks=this.detector.clicks.map(t=>t-shift);this.epoch=epoch;}
    // The processor clock must advance during file decoding and before the
    // source connects. Otherwise every reported attack is shifted backwards
    // by the decode/setup delay relative to AudioContext.currentTime.
    const mono=new Float32Array(channels?.[0]?.length||128);for(const c of channels||[])for(let i=0;i<mono.length;i++)mono[i]+=c[i]/channels.length;
    const events=this.detector.process(mono);if(events.length)this.port.postMessage({type:'onsets',events:events.map(e=>({...e,rawTime:e.time+this.epoch,time:e.time+this.epoch-this.latencySeconds,detectedAt:e.detectedAt+this.epoch}))});}
    return true;
  }
}
registerProcessor('drum-onsets',DrumOnsets);
