import {
  persistBooleanPreference, persistNumberPreference, storedBooleanPreference, storedNumberPreference,
} from "../preferences.js";

const notes = {
  save: [920, 540],
  turn: [660],
  again: [330], hard: [392], good: [494], easy: [587],
  goal: [523, 659, 784],
  complete: [392, 494, 587, 784],
};

export function createSoundEffects(getContext, recording) {
  const toggle = document.getElementById("soundEffectsToggle");
  const cue = document.getElementById("turnCueToggle");
  const volume = document.getElementById("soundEffectsVolume");
  const level = document.getElementById("soundEffectsLevel");
  let enabled = storedBooleanPreference("sprechly-sound-effects", true);
  let turn = storedBooleanPreference("sprechly-turn-cue", true);
  volume.value = storedNumberPreference("sprechly-effects-volume", 100);
  let output;

  function render() {
    for (const [button, active] of [[toggle, enabled], [cue, turn]]) {
      button.textContent = active ? "On" : "Off";
      button.setAttribute("aria-pressed", String(active));
    }
    volume.disabled = cue.disabled = !enabled;
    level.value = volume.value + "%";
    if (output) output.gain.value = enabled ? volume.value / 100 : 0;
  }

  async function play(name) {
    if (!enabled || !Number(volume.value) || (name === "turn" && !turn)) return;
    try {
      if (recording()) return;
      const context = await getContext();
      if (!enabled || recording() || document.hidden) return;
      if (!output) {
        output = context.createGain();
        output.gain.value = volume.value / 100;
        output.connect(context.destination);
      }
      const chord = name === "complete";
      const tick = name === "save";
      const length = tick ? 0.065 : chord || name === "goal" ? 0.48 : 0.14;
      const start = context.currentTime + (chord ? 0.17 : 0);
      notes[name].forEach((frequency, index) => {
        const at = start + index * (name === "goal" ? 0.12 : 0.009);
        const tone = context.createOscillator();
        const envelope = context.createGain();
        tone.frequency.value = frequency;
        if (tick) tone.frequency.exponentialRampToValueAtTime(frequency * 0.45, at + length);
        envelope.gain.setValueAtTime(0, at);
        envelope.gain.linearRampToValueAtTime(chord || name === "turn" ? 0.055 : 0.14, at + (tick ? 0.002 : 0.009));
        envelope.gain.exponentialRampToValueAtTime(0.0001, at + length);
        tone.connect(envelope).connect(output);
        tone.start(at);
        tone.stop(at + length);
      });
    } catch {
      // Unavailable Web Audio must never interrupt a save or practice.
    }
  }

  toggle.addEventListener("click", () => {
    enabled = !enabled;
    persistBooleanPreference("sprechly-sound-effects", enabled);
    render();
    if (enabled) play("good");
    else stop();
  });
  cue.addEventListener("click", () => {
    turn = !turn;
    persistBooleanPreference("sprechly-turn-cue", turn);
    render();
    play("turn");
  });
  volume.addEventListener("input", render);
  volume.addEventListener("change", () => {
    persistNumberPreference("sprechly-effects-volume", volume.value);
    play("good");
  });
  function stop() {
    output?.disconnect();
    output = null;
  }

  render();
  return { play, stop };
}
