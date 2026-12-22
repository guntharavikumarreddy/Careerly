// Forward mono frames to the page for pause detection. Never play the mic to the speaker.
class CareerlyMicrophone extends AudioWorkletProcessor {
  process(inputs) {
    const frame = inputs[0]?.[0];
    if (frame) this.port.postMessage(frame);
    return true;
  }
}
registerProcessor("careerly-microphone", CareerlyMicrophone);
