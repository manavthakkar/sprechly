function noop() {}

function defaultNormalizeUiText(text) {
  return String(text || "").trim();
}

export function easyGermanTitleFromHtml(html, parserFactory = null) {
  const source = String(html || "");
  const factory = parserFactory || (() => new DOMParser());
  try {
    const documentNode = factory().parseFromString(source, "text/html");
    return String(documentNode.querySelector("h1#title")?.textContent || "").trim();
  } catch (_error) {
    return "";
  }
}

const TRANSCRIPT_TIMESTAMP_RE = /^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)$/u;

// Same rule as parse_timestamp on the server: [h:]m:s, minutes and seconds
// under 60.
function isTranscriptTimestamp(value) {
  const match = TRANSCRIPT_TIMESTAMP_RE.exec(String(value || "").trim());
  return Boolean(match) && Number(match[2]) < 60 && Number(match[3]) < 60;
}

function transcriptSpeakerLabel(text) {
  return String(text || "")
    .replace(/\s+/gu, " ")
    .trim()
    .replace(/:+$/u, "")
    .trim();
}
const TRANSCRIPT_PREVIEW_MAX_LINES = 300;

// A browser-side reading of the transcript for the preview, following the
// rules of the server's parser (EasyGermanTranscriptParser in
// sprechly/easy_german_import.py): one line per paragraph with timed text,
// and each bold label in a paragraph names a speaker, the last one the
// line's. Like the server, a bold label or timed span that opens inside
// another starts afresh, dropping what the outer one had collected and
// anything after the inner one closes. Void elements such as <br> hold
// nothing here and are skipped there. Broken markup, which the browser
// repairs and the server does not, can still read differently.
export function easyGermanTranscriptPreviewFromHtml(html, parserFactory = null) {
  const factory = parserFactory || (() => new DOMParser());
  const preview = { lines: [], speakers: [] };
  try {
    const documentNode = factory().parseFromString(String(html || ""), "text/html");
    const isTimed = (element) => element.tagName === "SPAN"
      && element.hasAttribute("title")
      && isTranscriptTimestamp(element.getAttribute("title"));
    const isLabel = (element) => element.tagName === "B" || element.tagName === "STRONG";
    const paragraphs = Array.from(documentNode.querySelectorAll("p"))
      .filter((paragraph) => !paragraph.parentElement?.closest("p"));

    for (const paragraph of paragraphs) {
      const timed = { depth: 0, parts: [] };
      const label = { depth: 0, parts: [] };
      const spans = [];
      let speaker = "";

      const visit = (node) => {
        if (node.nodeType === 3) {
          if (timed.depth) timed.parts.push(node.data);
          if (label.depth) label.parts.push(node.data);
          return;
        }
        if (node.nodeType !== 1) {
          return;
        }
        // Start tag, as the server sees it.
        if (isLabel(node)) {
          label.depth = 1;
          label.parts = [];
        } else if (label.depth) {
          label.depth += 1;
        }
        if (isTimed(node)) {
          timed.depth = 1;
          timed.parts = [];
        } else if (timed.depth) {
          timed.depth += 1;
        }
        node.childNodes.forEach(visit);
        // End tag.
        if (timed.depth) {
          timed.depth -= 1;
          if (timed.depth === 0) {
            const text = timed.parts.join("");
            if (text.trim()) spans.push(text);
            timed.parts = [];
          }
        }
        if (label.depth) {
          label.depth -= 1;
          if (label.depth === 0) {
            const name = transcriptSpeakerLabel(label.parts.join(""));
            if (name) {
              if (!preview.speakers.includes(name)) preview.speakers.push(name);
              speaker = name;
            }
            label.parts = [];
          }
        }
      };
      paragraph.childNodes.forEach(visit);

      const text = spans.join("").replace(/\s+/gu, " ").trim();
      if (text) {
        preview.lines.push({ speaker, text });
      }
    }
  } catch (_error) {
    return preview;
  }
  return preview;
}

// Dropped files skip the picker's filter, so check them against accept.
function fileMatchesAccept(file, accept) {
  const tokens = String(accept || "").split(",").map((token) => token.trim().toLowerCase()).filter(Boolean);
  if (!tokens.length) {
    return true;
  }
  const name = String(file?.name || "").toLowerCase();
  const type = String(file?.type || "").toLowerCase();
  return tokens.some((token) => (token.startsWith(".") ? name.endsWith(token) : type === token));
}

function formatFileSize(bytes) {
  const size = Number(bytes) || 0;
  if (size >= 1024 * 1024) {
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  }
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}

export function createLibraryEasyGermanCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
} = {}) {
  const {
    easyGermanTitleInput,
    easyGermanAudioInput,
    easyGermanTranscriptInput,
    easyGermanTagsList,
    easyGermanTagsInput,
    easyGermanAddTagButton,
    startEasyGermanImportButton,
    easyGermanImportStatus,
    easyGermanFilesMeta,
    easyGermanTranscriptPreview,
  } = refs;
  const {
    addTagToEditor = noop,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeUiText = defaultNormalizeUiText,
    refreshLibrary = async () => {},
    removeTagFromEditor = noop,
    renderSavedLibraryList = noop,
    renderTagEditor = noop,
    resetSpeechPlaybackState = noop,
    setActiveTab = noop,
    setEasyGermanTags = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  // null until a transcript has been read; { lines, speakers } after.
  let transcriptPreview = null;
  // The preview last drawn, so typing elsewhere does not redraw (and
  // re-announce) it. undefined forces the first draw.
  let renderedTranscriptPreview;
  const startButtonLabel = startEasyGermanImportButton?.textContent.trim() || "Start import";

  // What an error is about: a file input, "title", or "import" (a failed
  // import, which any new file may fix).
  let errorSource = null;

  function setStatus(text, { error = false, source = "import" } = {}) {
    state.easyGermanImport.status = normalizeUiText(text);
    state.easyGermanImport.error = error && Boolean(state.easyGermanImport.status);
    errorSource = state.easyGermanImport.error ? source : null;
  }

  // A newly chosen file replaces an earlier error about that file, such as a
  // refused drop, or a failed import. Others, such as a missing title, stay.
  function clearErrorForNewFile(input) {
    if (
      state.easyGermanImport.error
      && selectedFile(input)
      && (errorSource === input || errorSource === "import")
    ) {
      setStatus("");
    }
  }

  function selectedFile(input) {
    return input?.files?.[0] || null;
  }

  function syncEasyGermanComposer() {
    const loading = state.easyGermanImport.loading;
    const hasTitle = Boolean(String(easyGermanTitleInput?.value || "").trim());
    const hasAudio = Boolean(selectedFile(easyGermanAudioInput));
    const hasTranscript = Boolean(selectedFile(easyGermanTranscriptInput));
    for (const input of [easyGermanTitleInput, easyGermanAudioInput, easyGermanTranscriptInput]) {
      if (input instanceof HTMLInputElement) {
        input.disabled = loading;
      }
    }
    if (easyGermanImportStatus instanceof HTMLElement) {
      easyGermanImportStatus.textContent = state.easyGermanImport.status;
      easyGermanImportStatus.classList.toggle("is-error", state.easyGermanImport.error);
    }
    if (startEasyGermanImportButton instanceof HTMLButtonElement) {
      startEasyGermanImportButton.disabled = loading || !hasTitle || !hasAudio || !hasTranscript;
      startEasyGermanImportButton.classList.toggle("button-loading", loading);
      startEasyGermanImportButton.setAttribute("aria-busy", loading ? "true" : "false");
      startEasyGermanImportButton.textContent = loading ? "Importing" : startButtonLabel;
    }
    renderFileState(hasAudio, hasTranscript);
    renderTranscriptPreview();
    renderTagEditor("easy-german");
  }

  // Drop zones show the chosen file in place of their hint, and the header
  // counts how many of the two files are in.
  function renderFileState(hasAudio, hasTranscript) {
    if (easyGermanFilesMeta instanceof HTMLElement) {
      const count = Number(hasAudio) + Number(hasTranscript);
      const text = `${count} of 2 files added`;
      if (easyGermanFilesMeta.textContent !== text) {
        easyGermanFilesMeta.textContent = text;
      }
    }
    for (const input of [easyGermanAudioInput, easyGermanTranscriptInput]) {
      const zone = typeof input?.closest === "function" ? input.closest(".saved-create-dropzone") : null;
      if (!(zone instanceof HTMLElement)) {
        continue;
      }
      const file = selectedFile(input);
      zone.classList.toggle("has-file", Boolean(file));
      const fileName = zone.querySelector("[data-file-name]");
      if (fileName instanceof HTMLElement) {
        fileName.textContent = file ? `${file.name} · ${formatFileSize(file.size)}` : "";
        fileName.hidden = !file;
      }
      const hint = zone.querySelector("[data-file-hint]");
      if (hint instanceof HTMLElement) {
        hint.hidden = Boolean(file);
      }
      const browse = zone.querySelector("[data-file-browse]");
      if (browse instanceof HTMLElement) {
        browse.textContent = file ? "Change…" : "Browse…";
      }
    }
  }

  function renderTranscriptPreview() {
    const container = easyGermanTranscriptPreview;
    if (!(container instanceof HTMLElement) || typeof document === "undefined") {
      return;
    }
    if (renderedTranscriptPreview === transcriptPreview) {
      return;
    }
    renderedTranscriptPreview = transcriptPreview;
    container.innerHTML = "";
    const lines = transcriptPreview?.lines || [];

    if (!transcriptPreview || !lines.length) {
      const empty = document.createElement("div");
      empty.className = "transcript-preview-empty";
      const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      icon.setAttribute("viewBox", "0 0 24 24");
      icon.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M5 7h14M5 12h14M5 17h9");
      icon.append(path);
      const text = document.createElement("p");
      if (transcriptPreview?.unavailable) {
        text.textContent = "This browser can't preview the transcript, but the import still works.";
      } else if (transcriptPreview) {
        text.textContent = "No timed lines found in this transcript, so it may not import.";
      } else {
        text.textContent = "Add a transcript to check speakers and lines before importing.";
      }
      empty.append(icon, text);
      container.append(empty);
      return;
    }

    const summary = document.createElement("p");
    summary.className = "create-preview-summary";
    const speakers = transcriptPreview.speakers;
    summary.textContent = `${lines.length} ${lines.length === 1 ? "line" : "lines"}`
      + (speakers.length ? ` · ${speakers.length} ${speakers.length === 1 ? "speaker" : "speakers"}: ${speakers.join(", ")}` : "");
    container.append(summary);

    const list = document.createElement("ol");
    list.className = "create-preview-list transcript-preview-list";
    lines.slice(0, TRANSCRIPT_PREVIEW_MAX_LINES).forEach((line, index) => {
      const item = document.createElement("li");
      const row = document.createElement("div");
      row.className = "create-preview-line";
      const number = document.createElement("span");
      number.className = "create-preview-line-index";
      number.textContent = `${index + 1}.`;
      row.append(number);
      if (line.speaker) {
        const badge = document.createElement("span");
        badge.className = "create-preview-line-badge create-preview-line-badge-name";
        badge.textContent = line.speaker;
        row.append(badge);
      }
      const text = document.createElement("span");
      text.className = "create-preview-line-text";
      text.textContent = line.text;
      row.append(text);
      item.append(row);
      list.append(item);
    });
    container.append(list);

    if (lines.length > TRANSCRIPT_PREVIEW_MAX_LINES) {
      const more = document.createElement("p");
      more.className = "create-preview-summary";
      more.textContent = `Showing the first ${TRANSCRIPT_PREVIEW_MAX_LINES} of ${lines.length} lines.`;
      container.append(more);
    }
  }

  function resetEasyGermanImportComposer() {
    state.easyGermanImport.requestId += 1;
    state.easyGermanImport.loading = false;
    state.easyGermanImport.titleEdited = false;
    setStatus("");
    for (const input of [easyGermanTitleInput, easyGermanAudioInput, easyGermanTranscriptInput, easyGermanTagsInput]) {
      if (input instanceof HTMLInputElement) {
        input.value = "";
      }
    }
    transcriptPreview = null;
    setEasyGermanTags([]);
    syncEasyGermanComposer();
  }

  async function populateTitleFromTranscript() {
    const transcript = selectedFile(easyGermanTranscriptInput);
    const requestId = state.easyGermanImport.requestId + 1;
    state.easyGermanImport.requestId = requestId;
    if (!transcript) {
      transcriptPreview = null;
      syncEasyGermanComposer();
      return;
    }
    // The previous file's preview goes as soon as another is picked.
    transcriptPreview = null;
    syncEasyGermanComposer();
    try {
      const html = await transcript.text();
      const title = easyGermanTitleFromHtml(html);
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      transcriptPreview = typeof DOMParser === "undefined"
        ? { unavailable: true, lines: [], speakers: [] }
        : easyGermanTranscriptPreviewFromHtml(html);
      if (title && !state.easyGermanImport.titleEdited && easyGermanTitleInput instanceof HTMLInputElement) {
        easyGermanTitleInput.value = title;
        setStatus("Episode title loaded from the transcript.");
      } else if (!title) {
        setStatus("Could not read the episode title. Enter it manually.", { error: true, source: "title" });
      }
    } catch (_error) {
      if (requestId === state.easyGermanImport.requestId) {
        transcriptPreview = null;
        setStatus("Could not read the HTML transcript.", { error: true, source: easyGermanTranscriptInput });
      }
    }
    syncEasyGermanComposer();
  }

  async function startEasyGermanImport() {
    const title = String(easyGermanTitleInput?.value || "").trim();
    const audio = selectedFile(easyGermanAudioInput);
    const transcript = selectedFile(easyGermanTranscriptInput);
    if (!audio || !transcript || !title) {
      setStatus("Choose the MP3 and HTML transcript, then add a title.", { error: true });
      syncEasyGermanComposer();
      return;
    }

    const requestId = state.easyGermanImport.requestId + 1;
    state.easyGermanImport.requestId = requestId;
    state.easyGermanImport.loading = true;
    setStatus("Uploading and processing the episode…");
    syncEasyGermanComposer();
    syncSetupViewButtons();
    try {
      const formData = new FormData();
      formData.set("title", title);
      formData.set("audio", audio, audio.name);
      formData.set("transcript", transcript, transcript.name);
      const tags = tagEditorValues(state.easyGermanTags, easyGermanTagsInput);
      if (tags.length) {
        formData.set("tags", JSON.stringify(tags));
      }
      const item = await api.createLibraryEasyGermanImport(formData);
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      state.savedLibrary.query = "";
      state.savedLibrary.tag = "";
      state.savedLibrary.type = "";
      await refreshLibrary();
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      state.savedLibrary.selectedSlug = item.slug;
      renderSavedLibraryList();
      const speechItem = normalizeSavedPreviewItem(item);
      setSavedPreviewItem(speechItem);
      resetSpeechPlaybackState();
      loadItemIntoPractice(speechItem, { sessionType: "speech" });
      resetEasyGermanImportComposer();
      setSetupView("library");
      setActiveTab("practice");
    } catch (error) {
      if (requestId === state.easyGermanImport.requestId) {
        state.easyGermanImport.loading = false;
        setStatus(error?.message || "Could not import the Easy German episode.", { error: true });
      }
    } finally {
      if (requestId === state.easyGermanImport.requestId) {
        syncEasyGermanComposer();
        syncSetupViewButtons();
      }
    }
  }

  function bindEvents() {
    if (eventsBound) return;
    eventsBound = true;
    easyGermanTitleInput?.addEventListener("input", () => {
      state.easyGermanImport.titleEdited = true;
      if (state.easyGermanImport.error) setStatus("");
      syncEasyGermanComposer();
    });
    easyGermanAudioInput?.addEventListener("change", () => {
      clearErrorForNewFile(easyGermanAudioInput);
      syncEasyGermanComposer();
    });
    easyGermanTranscriptInput?.addEventListener("change", () => {
      clearErrorForNewFile(easyGermanTranscriptInput);
      void populateTitleFromTranscript();
    });
    easyGermanTagsInput?.addEventListener("input", () => {
      syncTagAddButtonState(easyGermanTagsInput, easyGermanAddTagButton, state.easyGermanImport.loading);
    });
    easyGermanTagsInput?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addTagToEditor("easy-german", { preferSuggestion: true });
      }
    });
    easyGermanAddTagButton?.addEventListener("click", () => addTagToEditor("easy-german"));
    easyGermanTagsList?.addEventListener("click", (event) => {
      const button = event.target instanceof Element
        ? event.target.closest("[data-action='remove-easy-german-tag']")
        : null;
      if (button instanceof HTMLButtonElement) {
        removeTagFromEditor("easy-german", button.dataset.tagIndex);
      }
    });
    startEasyGermanImportButton?.addEventListener("click", () => { void startEasyGermanImport(); });
    bindDropZones();
  }

  // A file dropped on a drop zone goes into its file input, as if browsed.
  function bindDropZones() {
    for (const input of [easyGermanAudioInput, easyGermanTranscriptInput]) {
      const zone = typeof input?.closest === "function" ? input.closest(".saved-create-dropzone") : null;
      if (!(zone instanceof HTMLElement)) {
        continue;
      }
      // Always cancel the browser's own drop, which would open the file in
      // the tab; while importing, the zone just refuses it.
      zone.addEventListener("dragover", (event) => {
        event.preventDefault();
        if (input.disabled) {
          if (event.dataTransfer) event.dataTransfer.dropEffect = "none";
          return;
        }
        zone.classList.add("is-dragover");
      });
      zone.addEventListener("dragleave", (event) => {
        // Moving onto the zone's own icon or text is not leaving it.
        if (event.relatedTarget instanceof Node && zone.contains(event.relatedTarget)) {
          return;
        }
        zone.classList.remove("is-dragover");
      });
      zone.addEventListener("drop", (event) => {
        zone.classList.remove("is-dragover");
        event.preventDefault();
        const file = event.dataTransfer?.files?.[0];
        if (input.disabled || !file) return;
        if (!fileMatchesAccept(file, input.accept)) {
          setStatus(`${file.name} is not a supported file here.`, { error: true, source: input });
          syncEasyGermanComposer();
          return;
        }
        const transfer = new DataTransfer();
        transfer.items.add(file);
        input.files = transfer.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
      });
    }
  }

  return {
    bindEvents,
    populateTitleFromTranscript,
    resetEasyGermanImportComposer,
    startEasyGermanImport,
    syncEasyGermanComposer,
  };
}
