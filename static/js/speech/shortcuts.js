// Single-letter speech practice shortcuts: M marks the current word, C sets or
// removes the checkpoint on its line, E shows or hides the English script, and
// Q expands or collapses the speech text or, in Repeat mode, the practice cards. The caller has already ruled out text
// fields and open dialogs.
export function createSpeechShortcutHandler({ callbacks = {} } = {}) {
  const {
    speechSessionActive = () => false,
    speechTextLoaded = () => false,
    currentWordIndex = () => -1,
    speechWordCount = () => 0,
    toggleSpeechMark = async () => {},
    toggleCheckpointAtWord = () => false,
    toggleEnglish = () => false,
    expansionAvailable = () => false,
    toggleExpansion = () => {},
  } = callbacks;

  // Before playback the cursor is -1 and after the last word it is the word
  // count, so C uses the nearest real word.
  function checkpointWord() {
    const count = speechWordCount();
    return Math.min(count - 1, Math.max(0, Number(currentWordIndex()) || 0));
  }

  // Returns true when the key was handled. preventDefault happens before any
  // await, while the event is still being dispatched.
  async function handleKey(event) {
    const key = String(event?.key || "").toLowerCase();
    if (key === "q") {
      if (!expansionAvailable()) {
        return false;
      }
      event.preventDefault();
      toggleExpansion();
      return true;
    }
    if (!["m", "c", "e"].includes(key) || !speechSessionActive() || !speechTextLoaded()) {
      return false;
    }
    if (key === "m") {
      event.preventDefault();
      await toggleSpeechMark();
      return true;
    }
    const handled = key === "c" ? toggleCheckpointAtWord(checkpointWord()) : toggleEnglish();
    if (handled) {
      event.preventDefault();
    }
    return Boolean(handled);
  }

  return { handleKey };
}
