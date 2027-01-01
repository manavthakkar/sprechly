import { uiText } from "./i18n/text.js";
import {
  normalizePracticeLineNote,
  normalizePracticeNoteDraftValue,
} from "./practice/notes.js";

export function normalizeMarkdownHref(href) {
  const candidate = String(href || "").trim();
  if (!candidate) {
    return "";
  }

  try {
    const parsed = new URL(candidate, window.location.href);
    const protocol = parsed.protocol.toLowerCase();
    if (protocol !== "http:" && protocol !== "https:" && protocol !== "mailto:") {
      return "";
    }
    return parsed.href;
  } catch (_error) {
    return "";
  }
}

function findInlineMarkdownToken(text, startIndex = 0) {
  for (let index = startIndex; index < text.length; index += 1) {
    if (text[index] === "`") {
      const endIndex = text.indexOf("`", index + 1);
      if (endIndex > index + 1) {
        return {
          type: "code",
          index,
          end: endIndex + 1,
          raw: text.slice(index, endIndex + 1),
          content: text.slice(index + 1, endIndex),
        };
      }
    }

    if (text[index] === "[") {
      const labelEnd = text.indexOf("]", index + 1);
      if (labelEnd > index + 1 && text[labelEnd + 1] === "(") {
        const hrefEnd = text.indexOf(")", labelEnd + 2);
        if (hrefEnd > labelEnd + 2) {
          return {
            type: "link",
            index,
            end: hrefEnd + 1,
            raw: text.slice(index, hrefEnd + 1),
            label: text.slice(index + 1, labelEnd),
            href: text.slice(labelEnd + 2, hrefEnd),
          };
        }
      }
    }

    const doubleDelimiter = text.slice(index, index + 2);
    if (doubleDelimiter === "**" || doubleDelimiter === "__") {
      const endIndex = text.indexOf(doubleDelimiter, index + 2);
      if (endIndex > index + 2) {
        return {
          type: "strong",
          index,
          end: endIndex + 2,
          raw: text.slice(index, endIndex + 2),
          content: text.slice(index + 2, endIndex),
        };
      }
    }

    if ((text[index] === "*" || text[index] === "_") && text[index + 1] !== text[index]) {
      const endIndex = text.indexOf(text[index], index + 1);
      if (endIndex > index + 1) {
        return {
          type: "emphasis",
          index,
          end: endIndex + 1,
          raw: text.slice(index, endIndex + 1),
          content: text.slice(index + 1, endIndex),
        };
      }
    }
  }

  return null;
}

function appendInlineMarkdown(target, text) {
  const source = String(text || "");
  let cursor = 0;

  while (cursor < source.length) {
    const token = findInlineMarkdownToken(source, cursor);
    if (!token) {
      target.append(document.createTextNode(source.slice(cursor)));
      return;
    }

    if (token.index > cursor) {
      target.append(document.createTextNode(source.slice(cursor, token.index)));
    }

    if (token.type === "code") {
      const code = document.createElement("code");
      code.textContent = token.content;
      target.append(code);
    } else if (token.type === "link") {
      const href = normalizeMarkdownHref(token.href);
      if (!href) {
        target.append(document.createTextNode(token.raw));
      } else {
        const link = document.createElement("a");
        link.href = href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        appendInlineMarkdown(link, token.label);
        target.append(link);
      }
    } else if (token.type === "strong") {
      const strong = document.createElement("strong");
      appendInlineMarkdown(strong, token.content);
      target.append(strong);
    } else if (token.type === "emphasis") {
      const emphasis = document.createElement("em");
      appendInlineMarkdown(emphasis, token.content);
      target.append(emphasis);
    } else {
      target.append(document.createTextNode(token.raw));
    }

    cursor = token.end;
  }
}

function createMarkdownParagraph(lines) {
  const paragraph = document.createElement("p");
  lines.forEach((line, index) => {
    if (index > 0) {
      paragraph.append(document.createElement("br"));
    }
    appendInlineMarkdown(paragraph, line);
  });
  return paragraph;
}

function markdownParagraphGroupsFromLines(lines) {
  const paragraphs = [];
  let currentParagraph = [];

  for (const line of lines) {
    const trimmedLine = String(line || "").trim();
    if (!trimmedLine) {
      if (currentParagraph.length) {
        paragraphs.push(currentParagraph);
        currentParagraph = [];
      }
      continue;
    }
    currentParagraph.push(trimmedLine);
  }

  if (currentParagraph.length) {
    paragraphs.push(currentParagraph);
  }

  return paragraphs;
}

function markdownListMarkerMatch(line, ordered = false) {
  const source = String(line || "");
  return ordered
    ? source.match(/^(\s*)(\d+)\.\s+(.+)$/u)
    : source.match(/^(\s*)[-*+]\s+(.+)$/u);
}

function parseMarkdownList(lines, startIndex, ordered = false) {
  const firstMatch = markdownListMarkerMatch(lines[startIndex], ordered);
  if (!firstMatch) {
    return null;
  }

  const items = [];
  let index = startIndex;
  const startNumber = ordered ? Math.max(1, Number.parseInt(firstMatch[2], 10) || 1) : 1;

  while (index < lines.length) {
    const markerMatch = markdownListMarkerMatch(lines[index], ordered);
    if (!markerMatch) {
      break;
    }

    const indent = markerMatch[1].length;
    const itemLines = [ordered ? markerMatch[3] : markerMatch[2]];
    index += 1;

    while (index < lines.length) {
      const nextLine = String(lines[index] || "");
      const nextTrimmedLine = nextLine.trim();

      if (!nextTrimmedLine) {
        let probe = index + 1;
        while (probe < lines.length && !String(lines[probe] || "").trim()) {
          probe += 1;
        }
        if (probe >= lines.length) {
          index = probe;
          break;
        }

        const nextItemMatch = markdownListMarkerMatch(lines[probe], ordered);
        if (nextItemMatch && nextItemMatch[1].length <= indent) {
          index = probe;
          break;
        }

        itemLines.push("");
        index += 1;
        continue;
      }

      const nextItemMatch = markdownListMarkerMatch(nextLine, ordered);
      if (nextItemMatch && nextItemMatch[1].length <= indent) {
        break;
      }

      if (/^\s{2,}\S/u.test(nextLine) || /^\t+\S/u.test(nextLine)) {
        itemLines.push(nextLine);
        index += 1;
        continue;
      }

      break;
    }

    items.push(itemLines);
  }

  return {
    items,
    nextIndex: index,
    startNumber,
  };
}

function createMarkdownListItemContent(lines) {
  const fragment = document.createDocumentFragment();
  let paragraphLines = [];
  let index = 0;

  function appendPendingParagraphs() {
    const paragraphs = markdownParagraphGroupsFromLines(paragraphLines);
    paragraphLines = [];
    if (paragraphs.length === 1 && paragraphs[0].length === 1) {
      appendInlineMarkdown(fragment, paragraphs[0][0]);
      return;
    }
    for (const paragraph of paragraphs) {
      fragment.append(createMarkdownParagraph(paragraph));
    }
  }

  while (index < lines.length) {
    const unorderedList = parseMarkdownList(lines, index);
    const orderedList = unorderedList ? null : parseMarkdownList(lines, index, true);
    const nestedList = unorderedList || orderedList;
    if (!nestedList) {
      paragraphLines.push(lines[index]);
      index += 1;
      continue;
    }

    appendPendingParagraphs();
    fragment.append(createMarkdownList(
      nestedList.items,
      Boolean(orderedList),
      nestedList.startNumber,
    ));
    index = nestedList.nextIndex;
  }

  appendPendingParagraphs();
  return fragment;
}

function createMarkdownList(items, ordered = false, startNumber = 1) {
  const list = document.createElement(ordered ? "ol" : "ul");
  if (ordered && startNumber > 1) {
    list.start = startNumber;
  }
  for (const lines of items) {
    const item = document.createElement("li");
    item.append(createMarkdownListItemContent(lines));
    list.append(item);
  }
  return list;
}

function parseMarkdownTableRow(line) {
  const source = String(line || "").trim();
  if (!source.includes("|")) {
    return null;
  }

  let working = source;
  if (working.startsWith("|")) {
    working = working.slice(1);
  }
  if (working.endsWith("|")) {
    working = working.slice(0, -1);
  }

  const cells = [];
  let current = "";
  let escaped = false;
  for (const char of working) {
    if (escaped) {
      current += char;
      escaped = false;
      continue;
    }
    if (char === "\\") {
      escaped = true;
      continue;
    }
    if (char === "|") {
      cells.push(current.trim());
      current = "";
      continue;
    }
    current += char;
  }
  cells.push(current.trim());

  return cells.length ? cells : null;
}

function parseMarkdownTableAlignments(line) {
  const cells = parseMarkdownTableRow(line);
  if (!cells || !cells.length) {
    return null;
  }

  const alignments = [];
  for (const cell of cells) {
    const trimmed = cell.replace(/\s+/gu, "");
    if (!/^:?-{3,}:?$/u.test(trimmed)) {
      return null;
    }

    if (trimmed.startsWith(":") && trimmed.endsWith(":")) {
      alignments.push("center");
    } else if (trimmed.endsWith(":")) {
      alignments.push("right");
    } else {
      alignments.push("left");
    }
  }

  return alignments;
}

function parseMarkdownTable(lines, startIndex) {
  if (startIndex < 0 || startIndex + 1 >= lines.length) {
    return null;
  }

  const headerCells = parseMarkdownTableRow(lines[startIndex]);
  const alignments = parseMarkdownTableAlignments(lines[startIndex + 1]);
  if (!headerCells || !alignments || !headerCells.length || headerCells.length !== alignments.length) {
    return null;
  }

  const bodyRows = [];
  let nextIndex = startIndex + 2;
  while (nextIndex < lines.length) {
    const rowLine = lines[nextIndex];
    if (!String(rowLine || "").trim()) {
      break;
    }
    const cells = parseMarkdownTableRow(rowLine);
    if (!cells || cells.length !== headerCells.length) {
      break;
    }
    bodyRows.push(cells);
    nextIndex += 1;
  }

  return {
    headerCells,
    alignments,
    bodyRows,
    nextIndex,
  };
}

function createMarkdownTable(headerCells, alignments, bodyRows) {
  const table = document.createElement("table");
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");

  headerCells.forEach((cell, index) => {
    const heading = document.createElement("th");
    heading.scope = "col";
    heading.style.textAlign = alignments[index] || "left";
    appendInlineMarkdown(heading, cell);
    headRow.append(heading);
  });

  thead.append(headRow);
  table.append(thead);

  if (bodyRows.length) {
    const tbody = document.createElement("tbody");
    for (const row of bodyRows) {
      const tableRow = document.createElement("tr");
      row.forEach((cell, index) => {
        const data = document.createElement("td");
        data.style.textAlign = alignments[index] || "left";
        appendInlineMarkdown(data, cell);
        tableRow.append(data);
      });
      tbody.append(tableRow);
    }
    table.append(tbody);
  }

  return table;
}

function markdownLineIsHorizontalRule(line) {
  return /^\s*((-\s*){3,}|(\*\s*){3,}|(_\s*){3,})\s*$/u.test(line);
}

export function renderMarkdownPreview(
  container,
  markdown,
  { emptyMessage = "No note saved for this line yet." } = {},
) {
  if (!(container instanceof HTMLElement)) {
    return;
  }

  const source = normalizePracticeNoteDraftValue(markdown);
  const trimmed = normalizePracticeLineNote(source);
  container.replaceChildren();

  if (!trimmed) {
    const empty = document.createElement("p");
    empty.className = "notes-empty";
    empty.textContent = uiText(emptyMessage);
    container.append(empty);
    return;
  }

  const lines = source.split("\n");
  const nodes = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    const trimmedLine = line.trim();

    if (!trimmedLine) {
      index += 1;
      continue;
    }

    if (/^\s*```/u.test(trimmedLine)) {
      const codeLines = [];
      index += 1;
      while (index < lines.length && !/^\s*```/u.test(lines[index].trim())) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) {
        index += 1;
      }
      const pre = document.createElement("pre");
      const code = document.createElement("code");
      code.textContent = codeLines.join("\n");
      pre.append(code);
      nodes.push(pre);
      continue;
    }

    const headingMatch = trimmedLine.match(/^(#{1,4})\s+(.*)$/u);
    if (headingMatch) {
      const heading = document.createElement(`h${headingMatch[1].length}`);
      appendInlineMarkdown(heading, headingMatch[2]);
      nodes.push(heading);
      index += 1;
      continue;
    }

    const table = parseMarkdownTable(lines, index);
    if (table) {
      nodes.push(createMarkdownTable(table.headerCells, table.alignments, table.bodyRows));
      index = table.nextIndex;
      continue;
    }

    if (markdownLineIsHorizontalRule(line)) {
      nodes.push(document.createElement("hr"));
      index += 1;
      continue;
    }

    const unorderedList = parseMarkdownList(lines, index);
    if (unorderedList) {
      nodes.push(createMarkdownList(unorderedList.items));
      index = unorderedList.nextIndex;
      continue;
    }

    const orderedList = parseMarkdownList(lines, index, true);
    if (orderedList) {
      nodes.push(createMarkdownList(orderedList.items, true, orderedList.startNumber));
      index = orderedList.nextIndex;
      continue;
    }

    const paragraphLines = [line];
    index += 1;
    while (index < lines.length) {
      const nextLine = lines[index];
      const nextTrimmedLine = nextLine.trim();
      if (
        !nextTrimmedLine
        || /^\s*```/u.test(nextTrimmedLine)
        || /^(#{1,4})\s+(.*)$/u.test(nextTrimmedLine)
        || parseMarkdownTable(lines, index)
        || markdownLineIsHorizontalRule(nextLine)
        || /^\s*[-*+]\s+.+$/u.test(nextLine)
        || /^\s*\d+\.\s+.+$/u.test(nextLine)
      ) {
        break;
      }
      paragraphLines.push(nextLine);
      index += 1;
    }
    nodes.push(createMarkdownParagraph(paragraphLines));
  }

  container.append(...nodes);
}
