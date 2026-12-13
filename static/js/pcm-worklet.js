// AudioWorklet: mic -> 16 kHz mono PCM16 frames of 512 samples (1024 bytes = Prisma's frame size).
// Decimation by box-averaging: each output sample is the mean of the input samples it covers,
// which doubles as a simple low-pass filter. Works for any input rate (44.1k, 48k, ...).
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.acc = 0;
    this.n = 0;
    this.pos = 0;
    this.frame = new Int16Array(512);
    this.fi = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;
    const ch = input[0];
    for (let i = 0; i < ch.length; i++) {
      this.acc += ch[i];
      this.n++;
      this.pos += 1;
      if (this.pos >= this.ratio) {
        let v = this.acc / this.n;
        v = Math.max(-1, Math.min(1, v));
        this.frame[this.fi++] = v < 0 ? v * 0x8000 : v * 0x7fff;
        if (this.fi === 512) {
          const out = this.frame.buffer.slice(0);
          this.port.postMessage(out, [out]);
          this.fi = 0;
        }
        this.pos -= this.ratio;
        this.acc = 0;
        this.n = 0;
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
