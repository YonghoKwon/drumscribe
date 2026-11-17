// Raw microphone capture for calibration, separate from drum/click rejection.
class CalibrationCapture extends AudioWorkletProcessor {
  constructor(){super();this.buffer=new Float32Array(4096);this.used=0;this.start=0;}
  process(inputs){
    const channels=inputs[0],length=channels?.[0]?.length||128;
    for(let i=0;i<length;i++){
      if(!this.used)this.start=(currentFrame+i)/sampleRate;
      let value=0;for(const channel of channels||[])value+=channel[i]/channels.length;
      this.buffer[this.used++]=value;
      if(this.used===this.buffer.length){this.port.postMessage({time:this.start,samples:this.buffer});this.used=0;}
    }
    return true;
  }
}
registerProcessor('calibration-capture',CalibrationCapture);
