import { translator } from "./text.js";

// AI answers keep these headings in English, because the app finds the parts of a card by them.
const HEADINGS = new Map([
  "Dictionary form", "Corrected sentence", "Example sentence", "German sentence", "Meaning in this sentence", "Meaning",
  "Other common meanings", "Word details", "Synonyms", "Useful notes", "Examples",
].map((heading) => [heading.toLowerCase(), heading]));
const CARD_HEADING = /^Vocabulary card:/iu;
const HEADING_LINE = /^(\s{0,3}#{1,6}\s+)(.*?[^\s#:：])([\s#:：]*)$/u;
const LABEL_LINE = /^(\s*(?:[-*]\s*)?\*\*\s*)([^*\n]+?)(\s*(?:\*\*\s*[:：]|[:：]\s*\*\*).*)$/u;

export function localMeaningHeadings(markdown) {
  if (!translator) return markdown;
  return String(markdown || "").split("\n").map((line) => {
    const found = HEADING_LINE.exec(line) || LABEL_LINE.exec(line);
    const german = found && translator.translate(CARD_HEADING.test(found[2]) ? found[2] : HEADINGS.get(found[2].toLowerCase()));
    return german ? `${found[1]}${german}${found[3]}` : line;
  }).join("\n");
}
