export function mediaRecorderOptions({
  video = false,
  mediaRecorderClass = globalThis.MediaRecorder,
} = {}) {
  const candidates = video
    ? [
      "video/mp4",
      "video/webm;codecs=vp9,opus",
      "video/webm;codecs=vp8,opus",
      "video/webm",
    ]
    : [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/mp4",
    ];

  for (const mimeType of candidates) {
    if (mediaRecorderClass?.isTypeSupported?.(mimeType)) {
      return { mimeType };
    }
  }

  return {};
}

export function versionedMediaUrl(url, version, paramName = "v") {
  const value = String(url || "").trim();
  const versionValue = String(version || "").trim();
  const parameter = String(paramName || "v").trim() || "v";
  if (!value || !versionValue || /^(?:blob|data):/i.test(value)) {
    return value;
  }

  const hashIndex = value.indexOf("#");
  const base = hashIndex >= 0 ? value.slice(0, hashIndex) : value;
  const hash = hashIndex >= 0 ? value.slice(hashIndex) : "";
  const separator = base.includes("?") ? "&" : "?";
  return `${base}${separator}${encodeURIComponent(parameter)}=${encodeURIComponent(versionValue)}${hash}`;
}

export function trimAudioBuffer(buffer, threshold = 0.01) {
  const channels = Array.from({ length: buffer.numberOfChannels }, (_, index) =>
    buffer.getChannelData(index),
  );
  let start = 0;
  let end = buffer.length - 1;

  while (start < buffer.length) {
    if (channels.some((channel) => Math.abs(channel[start]) > threshold)) {
      break;
    }
    start += 1;
  }

  while (end > start) {
    if (channels.some((channel) => Math.abs(channel[end]) > threshold)) {
      break;
    }
    end -= 1;
  }

  const frameCount = Math.max(1, end - start + 1);
  const trimmed = new AudioBuffer({
    numberOfChannels: buffer.numberOfChannels,
    length: frameCount,
    sampleRate: buffer.sampleRate,
  });

  for (let channelIndex = 0; channelIndex < buffer.numberOfChannels; channelIndex += 1) {
    trimmed.copyToChannel(channels[channelIndex].subarray(start, end + 1), channelIndex, 0);
  }

  return trimmed;
}

export function mergeAudioBuffers(buffers) {
  const sampleRate = buffers[0].sampleRate;
  const numberOfChannels = Math.max(...buffers.map((buffer) => buffer.numberOfChannels));
  const totalLength = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
  const merged = new AudioBuffer({
    numberOfChannels,
    length: totalLength,
    sampleRate,
  });

  let offset = 0;
  for (const buffer of buffers) {
    for (let channelIndex = 0; channelIndex < numberOfChannels; channelIndex += 1) {
      const target = merged.getChannelData(channelIndex);
      const source = buffer.getChannelData(
        Math.min(channelIndex, buffer.numberOfChannels - 1),
      );
      target.set(source, offset);
    }
    offset += buffer.length;
  }

  return merged;
}

export function audioBufferToWavBlob(buffer) {
  const channelCount = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const sampleCount = buffer.length;
  const bytesPerSample = 2;
  const blockAlign = channelCount * bytesPerSample;
  const dataSize = sampleCount * blockAlign;
  const bytes = new ArrayBuffer(44 + dataSize);
  const view = new DataView(bytes);
  let offset = 0;

  const writeString = (value) => {
    for (let index = 0; index < value.length; index += 1) {
      view.setUint8(offset, value.charCodeAt(index));
      offset += 1;
    }
  };

  writeString("RIFF");
  view.setUint32(offset, 36 + dataSize, true);
  offset += 4;
  writeString("WAVE");
  writeString("fmt ");
  view.setUint32(offset, 16, true);
  offset += 4;
  view.setUint16(offset, 1, true);
  offset += 2;
  view.setUint16(offset, channelCount, true);
  offset += 2;
  view.setUint32(offset, sampleRate, true);
  offset += 4;
  view.setUint32(offset, sampleRate * blockAlign, true);
  offset += 4;
  view.setUint16(offset, blockAlign, true);
  offset += 2;
  view.setUint16(offset, 16, true);
  offset += 2;
  writeString("data");
  view.setUint32(offset, dataSize, true);
  offset += 4;

  const channels = Array.from(
    { length: channelCount },
    (_, index) => buffer.getChannelData(index),
  );

  for (let frameIndex = 0; frameIndex < sampleCount; frameIndex += 1) {
    for (let channelIndex = 0; channelIndex < channelCount; channelIndex += 1) {
      const sample = Math.max(-1, Math.min(1, channels[channelIndex][frameIndex]));
      view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
      offset += 2;
    }
  }

  return new Blob([bytes], { type: "audio/wav" });
}

export function recordedLineSegments(buffers, turnsInLineOrder) {
  const segments = [];
  let offsetSeconds = 0;

  for (let index = 0; index < buffers.length; index += 1) {
    const buffer = buffers[index];
    const turn = turnsInLineOrder[index];
    const startSeconds = offsetSeconds;
    offsetSeconds += buffer.duration;
    segments.push({
      lineIndex: turn.lineIndex,
      startSeconds,
      endSeconds: offsetSeconds,
    });
  }

  return segments;
}

// The download name of a recording, without its extension: German spelled
// without umlauts, and the learner's own clock time.
export function sessionRecordingFileName(title, date = new Date()) {
  const umlauts = { ä: "ae", ö: "oe", ü: "ue", ß: "ss" };
  const baseName = String(title || "")
    .normalize("NFC")
    .toLowerCase()
    .replace(/[äöüß]/g, (letter) => umlauts[letter])
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "sprechly";
  const localTime = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 19)
    .replace(/[:T]/g, "-");
  return `${baseName}-session-${localTime}`;
}
