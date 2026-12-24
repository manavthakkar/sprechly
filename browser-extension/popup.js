const elements = {
  count: document.getElementById("count"),
  addForm: document.getElementById("addForm"),
  wordInput: document.getElementById("wordInput"),
  status: document.getElementById("status"),
  youtube: document.getElementById("youtube"),
  youtubeButton: document.getElementById("youtubeButton"),
  list: document.getElementById("list"),
  empty: document.getElementById("empty"),
  sendButton: document.getElementById("sendButton"),
  serverForm: document.getElementById("serverForm"),
  serverInput: document.getElementById("serverInput"),
  shortcutSentence: document.getElementById("shortcutSentence"),
  shortcutWord: document.getElementById("shortcutWord"),
};

function ask(message) {
  return chrome.runtime.sendMessage(message);
}

// Shows a reply from the background script: its word list when it has one, its error otherwise.
function show(result) {
  if (Array.isArray(result?.pending)) render(result.pending);
  if (result?.error) elements.status.textContent = result.error;
}

function plural(count) {
  return count === 1 ? "1 word" : `${count} words`;
}

function render(pending) {
  elements.count.textContent = pending.length ? `${pending.length} waiting` : "";
  elements.empty.hidden = pending.length > 0;
  elements.sendButton.hidden = pending.length === 0;
  elements.list.replaceChildren(
    ...pending.map((item) => {
      const row = document.createElement("li");
      const text = document.createElement("div");
      text.className = "text";
      const word = document.createElement("div");
      word.className = "word";
      word.textContent = item.word;
      text.append(word);
      if (item.sentence) {
        const sentence = document.createElement("div");
        sentence.className = "sentence";
        const drop = document.createElement("button");
        drop.type = "button";
        drop.className = "drop-sentence";
        drop.textContent = "Remove sentence";
        drop.addEventListener("click", async () => show(await ask({ type: "clear-sentence", id: item.id })));
        sentence.append(item.sentence, " ", drop);
        text.append(sentence);
      }
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "remove";
      remove.textContent = "×";
      remove.title = `Remove ${item.word}`;
      remove.setAttribute("aria-label", remove.title);
      remove.addEventListener("click", async () => show(await ask({ type: "remove", id: item.id })));
      row.append(text, remove);
      return row;
    }),
  );
}

async function send() {
  elements.sendButton.disabled = true;
  elements.status.textContent = "Looking for Sprechly…";
  const result = await ask({ type: "send" });
  if (result?.state === "sent") {
    elements.status.textContent = `Sent ${plural(result.sent)} to your Sprechly basket.`;
  } else if (result?.state === "offline") {
    elements.status.textContent = "Sprechly isn’t running. Words stay here until it is.";
  } else {
    elements.status.textContent = "";
  }
  show(result);
  elements.sendButton.disabled = false;
}

elements.addForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const word = elements.wordInput.value.trim();
  if (!word) return;
  elements.wordInput.value = "";
  elements.status.textContent = "";
  show(await ask({ type: "add", word }));
});

elements.sendButton.addEventListener("click", send);

elements.serverForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const result = await ask({ type: "set-server", server: elements.serverInput.value });
  if (result.error) {
    elements.status.textContent = result.error;
    return;
  }
  elements.serverInput.value = result.server;
  await send();
});

// Firefox does not turn on a site that an update adds, so the learner has to allow YouTube once.
const YOUTUBE_ACCESS = { origins: ["https://www.youtube.com/*"] };

async function showYoutubeAccess() {
  elements.youtube.hidden = await chrome.permissions.contains(YOUTUBE_ACCESS);
}

elements.youtubeButton.addEventListener("click", async () => {
  if (await chrome.permissions.request(YOUTUBE_ACCESS)) {
    elements.status.textContent = "Reload open YouTube pages, then click a word in the captions.";
  }
  await showYoutubeAccess();
});

// The shortcuts as currently set; they can be changed in the browser's extension settings.
async function showShortcuts() {
  const commands = await chrome.commands.getAll();
  const key = (name) => commands.find((command) => command.name === name)?.shortcut || "not set";
  elements.shortcutSentence.textContent = key("save-selection");
  elements.shortcutWord.textContent = key("save-word");
}

(async () => {
  showShortcuts();
  showYoutubeAccess();
  const state = await ask({ type: "state" });
  elements.serverInput.value = state.server;
  render(state.pending);
  if (state.pending.length) await send();
  elements.wordInput.focus();
})();
