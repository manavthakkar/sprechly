// The app's themed dropdown: a button and an option list drawn over a hidden
// native <select>, which stays the source of truth (its value and "change").
// Used by every dropdown in the app.
//
// Each config is { key, select, button, menu } plus optional
// label(text) -> aria-label for the button, and reselectChanges: picking the
// chosen option again still fires "change" (the Library tag filter).

import { uiText } from "./i18n/text.js";

// Tags, names and other words of the learner are never translated.
export function learnerOption(text, value = text, selected = false) {
  const option = new Option(text, value, false, selected);
  option.dataset.learnerText = "";
  return option;
}

const isLearnerText = (option) => option.dataset?.learnerText !== undefined;
const optionText = (option) => (isLearnerText(option) ? option.textContent.trim() : uiText(option.textContent.trim()));

export function createSelectMenus({ root, viewport, configs }) {
  function activeRootElement() {
    return root?.activeElement || root?.ownerDocument?.activeElement || document.activeElement;
  }

  function menuOptions(menu) {
    return Array.from(menu.querySelectorAll(".saved-library-menu-option"))
      .filter((option) => option instanceof HTMLButtonElement && !option.disabled);
  }

  function focusOption(menu, index) {
    const options = menuOptions(menu);
    if (!options.length) {
      return;
    }

    const normalizedIndex = ((index % options.length) + options.length) % options.length;
    options.forEach((option, optionIndex) => {
      option.tabIndex = optionIndex === normalizedIndex ? 0 : -1;
    });
    options[normalizedIndex].focus();
  }

  function focusSelection(menu, { fallback = "first" } = {}) {
    const options = menuOptions(menu);
    if (!options.length) {
      return;
    }

    const selectedIndex = options.findIndex((option) => option.classList.contains("is-selected"));
    if (selectedIndex >= 0) {
      focusOption(menu, selectedIndex);
      return;
    }

    focusOption(menu, fallback === "last" ? options.length - 1 : 0);
  }

  function sync(config) {
    const { select, button, menu } = config;
    const selected = Array.from(select.selectedOptions);
    button.textContent = selected.map(optionText).join(" · ") || select.options[0]?.textContent.trim() || "";
    if (selected.some(isLearnerText)) button.dataset.learnerText = "";
    else delete button.dataset.learnerText;
    if (config.label) {
      button.setAttribute("aria-label", config.label(button.textContent));
    }
    if (selected[0]?.lang) button.lang = selected[0].lang;
    button.disabled = select.disabled;
    button.setAttribute("aria-disabled", select.disabled ? "true" : "false");
    if (select.disabled || !select.options.length) {
      menu.hidden = true;
    }

    const open = !menu.hidden;
    // A redraw while the list is open must not drop the keyboard focus.
    const focusedIndex = open ? menuOptions(menu).indexOf(activeRootElement()) : -1;
    button.classList.toggle("is-open", open);
    button.setAttribute("aria-expanded", open ? "true" : "false");

    menu.innerHTML = "";
    Array.from(select.options).forEach((option, index) => {
      if (option.hidden) {
        return;
      }
      if (option.dataset.group) {
        const heading = root.createElement("p");
        heading.className = "saved-library-menu-group";
        heading.setAttribute("role", "presentation");
        heading.textContent = option.dataset.group;
        menu.append(heading);
      }
      const menuOption = root.createElement("button");
      menuOption.type = "button";
      menuOption.className = "saved-library-menu-option";
      menuOption.id = `${menu.id || select.id}-option-${index}`;
      menuOption.dataset.selectValue = option.value;
      menuOption.dataset.optionIndex = String(index);
      menuOption.setAttribute("role", "option");
      menuOption.setAttribute("aria-selected", option.selected ? "true" : "false");
      menuOption.tabIndex = option === selected[0] ? 0 : -1;
      menuOption.textContent = option.textContent;
      if (option.lang) menuOption.lang = option.lang;
      if (isLearnerText(option)) menuOption.dataset.learnerText = "";
      menuOption.classList.toggle("is-selected", option.selected);
      menu.append(menuOption);
    });
    if (focusedIndex >= 0) {
      focusOption(menu, focusedIndex);
    }
  }

  function syncAll() {
    for (const config of configs()) {
      sync(config);
    }
  }

  function close(config, { restoreFocus = false } = {}) {
    config.menu.hidden = true;
    sync(config);
    if (restoreFocus && !config.button.disabled) {
      config.button.focus();
    }
  }

  function closeAll({ exceptKey = "", restoreFocus = false } = {}) {
    for (const config of configs()) {
      if (exceptKey && config.key === exceptKey) {
        continue;
      }
      if (!config.menu.hidden) {
        close(config, { restoreFocus: restoreFocus && !exceptKey });
      }
    }
  }

  function open(config, { focus = "selected" } = {}) {
    if (config.select.disabled || config.button.disabled || !config.select.options.length) {
      return;
    }

    closeAll({ exceptKey: config.key });
    config.menu.hidden = false;
    sync(config);
    viewport.requestAnimationFrame(() => {
      config.menu.scrollIntoView?.({ block: "nearest" });
      if (focus === "last") {
        focusSelection(config.menu, { fallback: "last" });
        return;
      }
      focusSelection(config.menu);
    });
  }

  function toggle(config) {
    if (config.menu.hidden) {
      open(config);
      return;
    }
    close(config, { restoreFocus: true });
  }

  function select(config, value) {
    const previousValue = config.select.value;
    config.select.value = value;
    if (config.select.value !== previousValue || config.reselectChanges) {
      config.select.dispatchEvent(new Event("change", { bubbles: true }));
    }
    close(config, { restoreFocus: true });
  }

  function handleButtonKeydown(config, event) {
    if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      open(config);
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      open(config, { focus: "last" });
      return;
    }

    if (event.key === "Escape" && !config.menu.hidden) {
      event.preventDefault();
      close(config, { restoreFocus: true });
    }
  }

  function handleMenuKeydown(config, event) {
    const options = menuOptions(config.menu);
    const currentIndex = Math.max(0, options.indexOf(activeRootElement()));

    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusOption(config.menu, currentIndex + 1);
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      focusOption(config.menu, currentIndex - 1);
      return;
    }

    if (event.key === "Home") {
      event.preventDefault();
      focusOption(config.menu, 0);
      return;
    }

    if (event.key === "End") {
      event.preventDefault();
      focusOption(config.menu, options.length - 1);
      return;
    }

    if (event.key === "Enter" || event.key === " ") {
      const option = activeRootElement();
      if (option instanceof HTMLButtonElement && option.classList.contains("saved-library-menu-option")) {
        event.preventDefault();
        select(config, option.dataset.selectValue || "");
      }
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      close(config, { restoreFocus: true });
      return;
    }

    if (event.key === "Tab") {
      close(config);
    }
  }

  function contains(target) {
    if (!(target instanceof Element)) {
      return false;
    }
    return configs().some((config) => (
      config.button.contains(target) || config.menu.contains(target)
    ));
  }

  function bind() {
    for (const config of configs()) {
      config.button.addEventListener("click", () => {
        toggle(config);
      });
      config.button.addEventListener("keydown", (event) => {
        handleButtonKeydown(config, event);
      });
      config.menu.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const option = target.closest(".saved-library-menu-option");
        if (!(option instanceof HTMLButtonElement) || !config.menu.contains(option)) {
          return;
        }
        select(config, option.dataset.selectValue || "");
      });
      config.menu.addEventListener("keydown", (event) => {
        handleMenuKeydown(config, event);
      });
    }

    root.addEventListener("click", (event) => {
      if (!contains(event.target)) {
        closeAll();
      }
    });
    root.addEventListener("focusin", (event) => {
      if (!contains(event.target)) {
        closeAll();
      }
    });
    syncAll();
  }

  return { bind, sync: syncAll, closeAll };
}

let unnamedMenus = 0;

// Puts the themed dropdown over each existing <select>: the select is hidden
// in place and a button and menu are added after it. The menu follows option
// changes and "change" events on its own (a label click can still focus the
// hidden select); call sync() after setting a select's value in code.
export function enhanceSelects(root, selects) {
  const configs = [];
  for (const select of selects) {
    if (typeof HTMLSelectElement === "undefined" || !(select instanceof HTMLSelectElement)) {
      continue;
    }
    const name = select.getAttribute("aria-label")
      || select.closest("label")?.firstChild?.textContent?.trim() || "";
    const field = root.createElement("div");
    field.className = "saved-library-menu-field";
    const button = root.createElement("button");
    button.type = "button";
    button.className = "saved-library-menu-button";
    button.setAttribute("aria-haspopup", "listbox");
    const menu = root.createElement("div");
    menu.className = "saved-library-menu";
    menu.id = `${select.id || select.name || `select${++unnamedMenus}`}Menu`;
    menu.setAttribute("role", "listbox");
    menu.setAttribute("aria-label", name);
    menu.hidden = true;
    button.setAttribute("aria-controls", menu.id);
    select.classList.add("saved-library-native-select");
    select.setAttribute("aria-hidden", "true");
    select.tabIndex = -1;
    select.replaceWith(field);
    field.append(select, button, menu);
    configs.push({
      key: menu.id,
      select,
      button,
      menu,
      label: (text) => `${uiText(select.getAttribute("aria-label") || name)}, ${text}`,
    });
  }

  const menus = createSelectMenus({ root, viewport: root.defaultView || globalThis, configs: () => configs });
  menus.bind();
  const observer = new MutationObserver(() => menus.sync());
  for (const { select } of configs) {
    observer.observe(select, { childList: true, subtree: true, attributes: true });
    select.addEventListener("change", () => menus.sync());
  }
  return menus;
}
