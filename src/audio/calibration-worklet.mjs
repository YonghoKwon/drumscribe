const { AudioWorkletProcessor, registerProcessor } = globalThis

/** Collect raw microphone PCM separately from drum and click detection. */
class CalibrationCapture extends AudioWorkletProcessor {
  buffer = new Float32Array(4096)
  used = 0
  start = 0

  process(inputs) {
    const channels = inputs[0] ?? []
    const length = channels[0]?.length || 128
    for (let i = 0; i < length; i++) {
      if (!this.used) this.start = (globalThis.currentFrame + i) / globalThis.sampleRate
      let value = 0
      for (const channel of channels) value += channel[i] / channels.length
      this.buffer[this.used++] = value
      if (this.used === this.buffer.length) {
        this.port.postMessage({ time: this.start, samples: this.buffer })
        this.used = 0
      }
    }
    return true
  }
}

registerProcessor('calibration-capture', CalibrationCapture)
