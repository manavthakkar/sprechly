import { LEARNER_TEXT } from "./learner-text.js";
import { createPageTranslator } from "./page.js";
import { translator } from "./text.js";

if (translator) {
  createPageTranslator({ translator, skip: LEARNER_TEXT }).start();
  document.documentElement.setAttribute("data-translated", "");
  for (const name of ["alert", "confirm"]) {
    const show = window[name].bind(window);
    window[name] = (message) => show(translator.translateLines(message));
  }
}
