import { api } from "./shared";

// Capture at the device sample rate, then convert the utterance to mono 16 kHz PCM.
function pcm(frames, size, rate) {
  const samples = new Float32Array(size);
  let at = 0;
  for (const frame of frames) {
    samples.set(frame, at);
    at += frame.length;
  }
  const step = rate / 16000;
  const output = new Int16Array(Math.min(Math.floor(size / step), 480000));
  for (let i = 0; i < output.length; i++) {
    const a = Math.floor(i * step),
      b = Math.max(a + 1, Math.floor((i + 1) * step));
    let value = 0;
    for (let j = a; j < b; j++) value += samples[j];
    output[i] = Math.max(-1, Math.min(1, value / (b - a))) * 32767;
  }
  return new Blob([output], { type: "application/octet-stream" });
}

export async function captureQuestion(signal, cloud, progress, ready) {
  const audio = new AudioContext();
  let stream, source, node, timeout;
  function release() {
    clearTimeout(timeout);
    stream?.getTracks().forEach((track) => track.stop());
    source?.disconnect();
    if (node) {
      node.port.onmessage = null;
      node.disconnect();
    }
    if (audio.state !== "closed") audio.close().catch(() => {});
  }
  signal.addEventListener("abort", release, { once: true });
  let clip;
  try {
    await audio.resume();
    await audio.audioWorklet.addModule("/careerly-microphone.js");
    signal.throwIfAborted();
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    signal.throwIfAborted();
    source = audio.createMediaStreamSource(stream);
    node = new AudioWorkletNode(audio, "careerly-microphone");
    const rate = audio.sampleRate;
    clip = await new Promise((resolve, reject) => {
      const frames = [];
      let size = 0,
        spoken = 0,
        last = 0,
        energy = 0,
        n = 0,
        noise = 0.002,
        finished = false;
      const done = () => {
        if (finished) return;
        finished = true;
        if (spoken < rate * 0.1)
          reject(Error("I didn’t hear a question. Move closer to the microphone and try again."));
        else resolve(pcm(frames, size, rate));
      };
      ready(done);
      progress("Listening…");
      signal.addEventListener("abort", () => reject(signal.reason), { once: true });
      timeout = setTimeout(done, 30000);
      node.port.onmessage = ({ data: frame }) => {
        if (finished || signal.aborted) return;
        frames.push(frame);
        size += frame.length;
        for (let i = 0; i < frame.length; i++) energy += frame[i] * frame[i];
        n += frame.length;
        if (n < rate * 0.03) return;
        const rms = Math.sqrt(energy / n);
        if (rms > Math.max(0.005, noise * 2.6)) {
          spoken += n;
          last = size;
        } else noise = noise * 0.95 + rms * 0.05;
        n = 0;
        energy = 0;
        if (
          (spoken > rate * 0.1 && size - last > rate * 1.65) ||
          (!last && size > rate * 8) ||
          size >= rate * 29.8
        )
          done();
      };
      source.connect(node);
      node.connect(audio.destination);
    });
  } finally {
    signal.removeEventListener("abort", release);
    release();
  }
  signal.throwIfAborted();
  progress("Transcribing…");
  const form = new FormData();
  form.append("audio", clip, "voice.pcm");
  const result = await api("/assistant/transcribe?cloud=" + Boolean(cloud), "POST", form, signal);
  return result.text;
}
