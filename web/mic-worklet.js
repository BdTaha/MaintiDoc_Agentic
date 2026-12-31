// Forward microphone samples in ~32 ms blocks. Nothing is stored or sent from here.
class MicTap extends AudioWorkletProcessor {
  constructor() { super(); this.size = Math.round(sampleRate * 0.032); this.block = new Float32Array(this.size); this.fill = 0; }
  process(inputs) {
    const channel = inputs[0][0];
    if (channel) for (const value of channel) {
      this.block[this.fill++] = value;
      if (this.fill === this.size) { this.port.postMessage(this.block.slice()); this.fill = 0; }
    }
    return true;
  }
}
registerProcessor('mic-tap', MicTap);
