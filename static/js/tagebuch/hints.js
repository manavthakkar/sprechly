// The server's group names and the headings shown for them.
const GROUPS = [
  ["words", "Wortschatz"],
  ["connectors", "Konnektoren"],
  ["phrases", "Redewendungen"],
  ["grammar", "Grammatik"],
];

// Attempts at the same task share their hints, whatever the order of its tags.
export function hintsKey(topic) {
  return JSON.stringify([topic?.title || "", topic?.task || "", topic?.level || "", [...(topic?.tags || [])].sort()]);
}

// One row per group: the German, then its short meaning or example.
export function renderHints(root, pane, { hints, error, retry }) {
  if (!hints) {
    const message = root.createElement("p");
    message.setAttribute("role", error ? "alert" : "status");
    message.textContent = error || "Finding words and phrases for this task…";
    pane.replaceChildren(message);
    if (error) {
      const button = root.createElement("button");
      button.type = "button";
      button.textContent = "Try again";
      button.addEventListener("click", retry);
      pane.append(button);
    }
    return;
  }
  pane.replaceChildren(...GROUPS.filter(([key]) => hints[key]?.length).map(([key, label]) => {
    const row = root.createElement("section");
    const heading = root.createElement("h3");
    heading.className = "field-label";
    heading.lang = "de";
    heading.textContent = label;
    const list = root.createElement("ul");
    for (const hint of hints[key]) {
      const item = root.createElement("li");
      const german = root.createElement("span");
      german.lang = "de";
      german.textContent = hint.german;
      const note = root.createElement("small");
      note.textContent = hint.note;
      // The space keeps the two apart for screen readers and copying.
      item.append(german, " ", note);
      list.append(item);
    }
    row.append(heading, list);
    return row;
  }));
}
