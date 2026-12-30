// Vertical tabs in the Settings dialog. Each [role="tab"][data-settings-tab]
// shows the panel named by its aria-controls; [data-settings-open] elements
// switch to the tab they name. Another `name` runs a second set inside a panel:
// "ai" uses data-ai-tab and data-ai-open for the three AI options.
export function createSettingsTabs({ root, name: set = "settings", onSelect = () => {} } = {}) {
  const tabs = root ? Array.from(root.querySelectorAll(`[role="tab"][data-${set}-tab]`)) : [];

  function panelFor(tab) {
    const id = tab.getAttribute("aria-controls");
    return id ? root.ownerDocument.getElementById(id) : null;
  }

  function select(name, { focus = false, focusVisible } = {}) {
    const target = tabs.find(tab => tab.dataset[`${set}Tab`] === name);
    if (!target) return;
    for (const tab of tabs) {
      const selected = tab === target;
      tab.setAttribute("aria-selected", selected ? "true" : "false");
      tab.tabIndex = selected ? 0 : -1;
      const panel = panelFor(tab);
      if (panel) panel.hidden = !selected;
    }
    if (focus) target.focus({ focusVisible });
    onSelect(name);
  }

  function onKeydown(event) {
    const index = tabs.indexOf(event.currentTarget);
    let next = -1;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowUp" || event.key === "ArrowLeft") next = (index - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    if (next < 0) return;
    event.preventDefault();
    select(tabs[next].dataset[`${set}Tab`], { focus: true });
  }

  function bindEvents() {
    for (const tab of tabs) {
      tab.addEventListener("click", () => select(tab.dataset[`${set}Tab`]));
      tab.addEventListener("keydown", onKeydown);
    }
    for (const opener of root?.querySelectorAll(`[data-${set}-open]`) || []) {
      opener.addEventListener("click", () => select(opener.dataset[`${set}Open`], { focus: true }));
    }
  }

  return { bindEvents, select };
}
