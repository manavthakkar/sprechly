import { normalize, splitMarkup } from "./translator.js";

const ATTRIBUTES = ["aria-label", "title", "placeholder", "alt", "aria-valuetext", "aria-description"];
const INLINE_TAGS = new Set(["A", "B", "BR", "BUTTON", "CODE", "EM", "I", "KBD", "MARK", "SMALL", "SPAN", "STRONG", "SVG", "svg"]);
// Hidden in the German interface, so it needs no German text.
const ENGLISH_ONLY = "[data-english-only]";
const ELEMENT = 1;
const TEXT = 3;

const ownTexts = (element) => [...element.childNodes].filter((node) => node.nodeType === TEXT && node.data.trim());

function markup(element) {
  let index = 0;
  return normalize([...element.childNodes].map((node) => {
    if (node.nodeType === TEXT) return node.data;
    if (node.nodeType !== ELEMENT) return "";
    const number = index++;
    return node.childElementCount || !node.textContent.trim() ? `<${number}/>` : `<${number}>${normalize(node.textContent)}</${number}>`;
  }).join(""));
}

// Translates a page and everything the app adds to it later. `skip` selects what belongs to the learner.
export function createPageTranslator({ translator, skip, root = document, Observer = MutationObserver }) {
  let done = new WeakSet();

  function translateAttribute(element, name) {
    const value = element.getAttribute(name);
    // A tooltip may repeat a word of the learner, such as "Start".
    if (!value || (element.matches(skip) && element.textContent.trim() === value.trim())) return;
    const german = translator.translate(value);
    if (german === null) translator.report(value, `${element.id || element.className || element.tagName}[${name}]`);
    else if (german !== value) element.setAttribute(name, german);
  }

  function translateText(node) {
    const german = translator.translate(node.data);
    if (german === null) {
      const parent = node.parentElement;
      translator.report(node.data, parent?.id || parent?.className || parent?.tagName);
      return;
    }
    // Spaces at the ends separate the text from its neighbours.
    const [, before, after] = /^(\s*).*?(\s*)$/s.exec(node.data);
    const text = `${before}${german}${after}`;
    if (text !== node.data) node.data = text;
  }

  // A sentence with links, keys or emphasis is one text, because German orders the words differently.
  function translateMarkup(element) {
    const children = [...element.children];
    if (!children.length || !children.every((child) => INLINE_TAGS.has(child.tagName))) return false;
    const german = translator.translate(markup(element));
    if (german === null) return false;
    element.replaceChildren(...splitMarkup(german).map(([first, inner]) => {
      if (typeof first === "string") return first;
      const child = children[first];
      if (inner !== null && child.textContent !== inner) child.textContent = inner;
      done.add(child);
      return child;
    }));
    return true;
  }

  function translateTexts(element) {
    const texts = ownTexts(element);
    if (texts.length && !translateMarkup(element)) texts.forEach(translateText);
  }

  // The label of a field or card is the app's, also when its content is the learner's.
  function translateTree(element) {
    if (element.matches(ENGLISH_ONLY)) return;
    for (const name of ATTRIBUTES) translateAttribute(element, name);
    if (element.matches(skip)) return;
    if (!done.has(element)) translateTexts(element);
    for (const child of element.children) translateTree(child);
  }

  const belongsToLearner = (element) => Boolean(element?.closest(skip) || element?.closest(ENGLISH_ONLY));

  function onChange(records) {
    done = new WeakSet();
    const changed = new Set();
    for (const { type, target, attributeName, addedNodes } of records) {
      if (type === "attributes") {
        if (!belongsToLearner(target.parentElement) && !target.matches(ENGLISH_ONLY)) translateAttribute(target, attributeName);
        continue;
      }
      const parent = type === "characterData" ? target.parentElement : target;
      if (!parent?.isConnected || changed.has(parent) || belongsToLearner(parent)) continue;
      if (type === "characterData") {
        translateText(target);
        continue;
      }
      if ([...addedNodes].some((node) => node.nodeType === TEXT)) {
        changed.add(parent);
        translateTexts(parent);
      }
      for (const node of addedNodes) if (node.nodeType === ELEMENT && node.isConnected) translateTree(node);
    }
    observer.takeRecords();
  }

  const observer = new Observer(onChange);

  return {
    start() {
      translateTree(root.documentElement);
      observer.observe(root.documentElement, {
        attributeFilter: ATTRIBUTES, characterData: true, childList: true, subtree: true,
      });
    },
  };
}
