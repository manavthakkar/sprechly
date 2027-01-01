import { audioBufferToWavBlob } from "./media.js";

const RECOGNITION_SAMPLE_RATE = 16000;

// The WAV the speech recognition on this computer expects: 16 kHz and one channel.
export async function recordingToWav(blob) {
  // Decoding inside a 16 kHz context also converts the sample rate.
  const context = new OfflineAudioContext(1, 1, RECOGNITION_SAMPLE_RATE);
  const buffer = await context.decodeAudioData(await blob.arrayBuffer());
  if (buffer.numberOfChannels === 1) return audioBufferToWavBlob(buffer);
  const mono = new AudioBuffer({ length: buffer.length, numberOfChannels: 1, sampleRate: buffer.sampleRate });
  const target = mono.getChannelData(0);
  for (let channel = 0; channel < buffer.numberOfChannels; channel += 1) {
    const source = buffer.getChannelData(channel);
    for (let index = 0; index < source.length; index += 1) target[index] += source[index] / buffer.numberOfChannels;
  }
  return audioBufferToWavBlob(mono);
}
