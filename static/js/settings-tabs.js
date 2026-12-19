// Vertical tabs in the Settings dialog. Each [role="tab"][data-settings-tab]
// shows the panel named by its aria-controls; [data-settings-open] elements
// switch to the tab they name.
export function createSettingsTabs({ root, onSelect = () => {} } = {}) {
  const tabs = root ? Array.from(root.querySelectorAll('[role="tab"][data-settings-tab]')) : [];

  function panelFor(tab) {
    const id = tab.getAttribute("aria-controls");
    return id ? root.ownerDocument.getElementById(id) : null;
  }

  function select(name, { focus = false } = {}) {
    const target = tabs.find(tab => tab.dataset.settingsTab === name);
    if (!target) return;
    for (const tab of tabs) {
      const selected = tab === target;
      tab.setAttribute("aria-selected", selected ? "true" : "false");
      tab.tabIndex = selected ? 0 : -1;
      const panel = panelFor(tab);
      if (panel) panel.hidden = !selected;
    }
    if (focus) target.focus();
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
    select(tabs[next].dataset.settingsTab, { focus: true });
  }

  function bindEvents() {
    for (const tab of tabs) {
      tab.addEventListener("click", () => select(tab.dataset.settingsTab));
      tab.addEventListener("keydown", onKeydown);
    }
    for (const opener of root?.querySelectorAll("[data-settings-open]") || []) {
      opener.addEventListener("click", () => select(opener.dataset.settingsOpen, { focus: true }));
    }
  }

  return { bindEvents, select };
}
