// The interview mic's audio worklet (lib/assessment/transcribe-stream.ts).
//
// Reads the microphone at the context's own rate, averages it down to the
// target rate (16 kHz for Amazon Transcribe), and posts 100 ms chunks of
// PCM16 mono with the chunk's RMS level, which the page uses to stop after a
// long silence. The averaging is a box filter: enough for speech, which
// carries little above 8 kHz. Int16Array is little endian on every platform
// a browser runs on, which is what Transcribe expects.
//
// Nothing is kept: each chunk is handed to the page and forgotten.

class Pcm16Downsampler extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const targetRate = options.processorOptions.targetRate;
    this.ratio = sampleRate / targetRate;
    this.chunkSize = Math.round(targetRate / 10);
    this.out = new Int16Array(this.chunkSize);
    this.filled = 0;
    this.sumSquares = 0;
    this.acc = 0;
    this.accCount = 0;
    this.position = 0;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;
    for (let i = 0; i < channel.length; i += 1) {
      this.acc += channel[i];
      this.accCount += 1;
      this.position += 1;
      if (this.position < this.ratio) continue;
      this.position -= this.ratio;
      const value = Math.max(-1, Math.min(1, this.acc / this.accCount));
      this.acc = 0;
      this.accCount = 0;
      this.out[this.filled] = value < 0 ? value * 0x8000 : value * 0x7fff;
      this.sumSquares += value * value;
      this.filled += 1;
      if (this.filled === this.chunkSize) {
        const pcm = this.out.buffer;
        const rms = Math.sqrt(this.sumSquares / this.chunkSize);
        this.port.postMessage({ pcm, rms }, [pcm]);
        this.out = new Int16Array(this.chunkSize);
        this.filled = 0;
        this.sumSquares = 0;
      }
    }
    return true;
  }
}

registerProcessor("pcm16-downsampler", Pcm16Downsampler);
