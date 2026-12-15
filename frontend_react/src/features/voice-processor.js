// Batch local PCM to limit main-thread messaging. No network access or audible output.
class CandidatePcm extends AudioWorkletProcessor {
  buffer = new Float32Array(2048)
  offset = 0

  process(inputs) {
    const frame = inputs[0]?.[0]
    if (!frame) return true
    for (const sample of frame) {
      this.buffer[this.offset++] = sample
      if (this.offset === this.buffer.length) {
        this.port.postMessage(this.buffer, [this.buffer.buffer])
        this.buffer = new Float32Array(2048)
        this.offset = 0
      }
    }
    return true
  }
}

registerProcessor('candidate-pcm', CandidatePcm)
