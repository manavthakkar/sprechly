import { enhanceSelects, learnerOption } from "../select-menu.js";

// The "My role" dropdown: the chosen speaker's turns play muted at their usual
// pace, so the learner can speak them. Off for every newly opened text.
export function createSpeechRoleController({ refs, callbacks }) {
  const { speechRoleCard: card, speechRoleSelect: select } = refs;
  const { currentItemKey, currentTurns, audioAvailable, onChange } = callbacks;
  const menu = enhanceSelects(document, [select]);
  let itemKey = null;
  let namesKey = "";

  function sync() {
    const names = audioAvailable()
      ? [...new Set(currentTurns().map((turn) => turn.speaker_name).filter(Boolean))]
      : [];
    card.hidden = names.length < 2;
    const nextItemKey = currentItemKey();
    const role = nextItemKey === itemKey ? select.value : "";
    itemKey = nextItemKey;
    // Repeat mode has no turns: keep the list, and the role, for the way back.
    const nextNamesKey = card.hidden ? namesKey : names.join("\n");
    // The text is drawn again on every edit; only a real change redraws the list.
    if (role === select.value && nextNamesKey === namesKey) {
      return;
    }
    if (nextNamesKey !== namesKey) {
      namesKey = nextNamesKey;
      select.replaceChildren(new Option("Off", ""), ...names.map((name) => learnerOption(name)));
    }
    select.value = names.includes(role) ? role : "";
    menu.sync();
    onChange();
  }

  function isMyTurn(wordIndex) {
    return !card.hidden && Boolean(select.value) && currentTurns().some((turn) => (
      turn.speaker_name === select.value
      && wordIndex >= turn.start_word_index
      && wordIndex < turn.end_word_index
    ));
  }

  select.addEventListener("change", () => {
    onChange();
    // The menu focuses its button after a choice; let go of it so Space plays.
    queueMicrotask(() => document.activeElement?.blur());
  });
  return { sync, isMyTurn };
}
