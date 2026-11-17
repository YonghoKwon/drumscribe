import {OnsetDetector} from './live-engine.mjs';
class DrumOnsets extends AudioWorkletProcessor {
  constructor(){super();this.detector=new OnsetDetector(sampleRate);this.epoch=currentTime;this.active=true;
    this.port.onmessage=event=>{if(event.data.type==='click')this.detector.excludeClick(event.data.time-this.epoch);if(event.data.type==='stop')this.active=false;};
    this.port.postMessage({type:'epoch',time:this.epoch});
  }
  process(inputs){if(!this.active)return false;const channels=inputs[0];{
    // The processor clock must advance during file decoding and before the
    // source connects. Otherwise every reported attack is shifted backwards
    // by the decode/setup delay relative to AudioContext.currentTime.
    const mono=new Float32Array(channels?.[0]?.length||128);for(const c of channels||[])for(let i=0;i<mono.length;i++)mono[i]+=c[i]/channels.length;
    const events=this.detector.process(mono);if(events.length)this.port.postMessage({type:'onsets',events:events.map(e=>({...e,time:e.time+this.epoch,detectedAt:e.detectedAt+this.epoch}))});}
    return true;
  }
}
registerProcessor('drum-onsets',DrumOnsets);
