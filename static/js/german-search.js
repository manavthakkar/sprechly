// What each letter of a search may stand for in a text, so "fruhstuck" and
// "fruehstueck" both find "Frühstück". A typed umlaut stays strict: "schön"
// does not find "schon". Keep in step with german_search_pattern in
// sprechly/text_processing.py.
const SEARCH_LETTERS = {
  ae: "(?:ae|ä|aë)", oe: "(?:oe|ö|oë)", ue: "(?:ue|ü)", ss: "(?:ss|ß)",
  ä: "(?:ä|ae)", ö: "(?:ö|oe)", ü: "(?:ü|ue)", ß: "(?:ß|ss)",
  a: "[aäàáâ]", c: "[cç]", e: "[eéèêë]", o: "[oöóô]", s: "[sß]", u: "[uüùúû]",
};

// A test for whether a text contains the query; an empty query matches all.
export function germanTextMatcher(query) {
  const pattern = new RegExp(
    String(query || "").normalize("NFC").trim().toLowerCase()
      .replace(/[\\^$.*+?()[\]{}|/]/g, "\\$&")
      .replace(/ae|oe|ue|ss|[äöüßaceosu]/g, (letters) => SEARCH_LETTERS[letters]),
    "iu",
  );
  return (text) => pattern.test(text);
}

// "No cards match “haus” with these filters."
export function noMatchesText(what, query, filtered) {
  const search = query.trim();
  return `No ${what} ${search ? `“${search}”${filtered ? " with these filters" : ""}` : "these filters"}.`;
}
