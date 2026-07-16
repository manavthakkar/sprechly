export function libraryTagKey(tag) {
  return String(tag || "")
    .trim()
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "");
}

export function normalizeLibraryTags(value) {
  const rawItems = Array.isArray(value)
    ? value
    : (typeof value === "string" ? value.split(/[,\n]/u) : []);
  const tags = [];
  const seen = new Set();
  for (const item of rawItems) {
    const tag = String(item || "").trim();
    if (!tag) {
      continue;
    }
    const key = libraryTagKey(tag);
    if (!key || seen.has(key)) {
      continue;
    }
    seen.add(key);
    tags.push(tag);
  }
  return tags;
}

export function legacyLibraryTagFromItem(item) {
  const explicitLabel = String(item?.format_label || "").trim();
  const loweredExplicit = explicitLabel.toLowerCase();
  if (explicitLabel && loweredExplicit !== "other" && loweredExplicit !== "uncategorized") {
    return explicitLabel;
  }
  const legacyValue = String((item?.format_key ?? item?.type) || "").trim();
  const normalizedLegacy = legacyValue.toLowerCase();
  if (!legacyValue || normalizedLegacy === "other" || normalizedLegacy === "uncategorized") {
    return "";
  }
  if (normalizedLegacy === "conversation") return "Conversation";
  if (normalizedLegacy === "podcast") return "Podcast";
  if (normalizedLegacy === "grammar") return "Grammar";
  if (normalizedLegacy === "news") return "News";
  if (normalizedLegacy === "story") return "Story";
  if (normalizedLegacy === "interview") return "Interview";
  return legacyValue;
}

export function syncTagAddButtonState(input, button, disabled = false) {
  if (!(input instanceof HTMLInputElement) || !(button instanceof HTMLButtonElement)) {
    return;
  }
  button.disabled = disabled || !String(input.value || "").trim();
}

export function syncSelectAddButtonState(select, button, disabled = false) {
  if (!(select instanceof HTMLSelectElement) || !(button instanceof HTMLButtonElement)) {
    return;
  }
  button.disabled = disabled || !String(select.value || "").trim();
}

export function setSelectOptions(select, values, formatLabel, currentValue) {
  select.innerHTML = "";
  for (const value of values) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = formatLabel(value);
    if (value === currentValue) {
      option.selected = true;
    }
    select.append(option);
  }
}

export function renderTagChipList(list, tags, action, disabled = false, emptyText = "No tags yet.") {
  if (!(list instanceof HTMLElement)) {
    return;
  }

  list.innerHTML = "";
  if (!tags.length) {
    const empty = document.createElement("span");
    empty.className = "chip-list-empty";
    empty.textContent = emptyText;
    list.append(empty);
    return;
  }

  tags.forEach((tag, index) => {
    const chip = document.createElement("span");
    chip.className = "topic-chip";

    const label = document.createElement("span");
    label.textContent = tag;

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "topic-chip-remove";
    removeButton.dataset.action = action;
    removeButton.dataset.tagIndex = String(index);
    removeButton.setAttribute("aria-label", `Remove ${tag}`);
    removeButton.textContent = "\u00d7";
    removeButton.disabled = disabled;

    chip.append(label, removeButton);
    list.append(chip);
  });
}

export function createLibraryTagsController({
  state,
  refs = {},
  callbacks = {},
} = {}) {
  const {
    tagsList,
    tagSuggestionSelect,
    addSuggestedTagButton,
    tagsInput,
    addTagButton,
    speechTagsList,
    speechTagSuggestionSelect,
    speechAddSuggestedTagButton,
    speechTagsInput,
    speechAddTagButton,
    youtubeTagsList,
    youtubeTagSuggestionSelect,
    youtubeAddSuggestedTagButton,
    youtubeTagsInput,
    youtubeAddTagButton,
    easyGermanTagsList,
    easyGermanTagSuggestionSelect,
    easyGermanAddSuggestedTagButton,
    easyGermanTagsInput,
    easyGermanAddTagButton,
    savedPreviewTagsList,
    savedPreviewTagSuggestionSelect,
    savedPreviewAddSuggestedTagButton,
    savedPreviewTagsInput,
    savedPreviewAddTagButton,
  } = refs;

  const {
    syncSpeechComposer,
    syncYouTubeComposer,
  } = callbacks;

  function buildLibraryTagCatalog(items = state.savedLibrary.items) {
    const catalog = [];
    const seen = new Set();

    for (const item of items) {
      for (const tag of normalizeLibraryTags(item?.tags)) {
        const key = libraryTagKey(tag);
        if (!key || seen.has(key)) {
          continue;
        }
        seen.add(key);
        catalog.push({ key, label: tag });
      }
    }

    return catalog.sort((left, right) => left.label.localeCompare(right.label, undefined, { sensitivity: "base" }));
  }

  function canonicalizeLibraryTags(value, { catalog = buildLibraryTagCatalog() } = {}) {
    const rawItems = Array.isArray(value)
      ? value
      : (typeof value === "string" ? value.split(/[,\n]/u) : []);
    const catalogLabels = new Map(catalog.map((entry) => [entry.key, entry.label]));
    const tags = [];
    const seen = new Set();

    for (const item of rawItems) {
      const tag = String(item || "").trim();
      const key = libraryTagKey(tag);
      if (!key || seen.has(key)) {
        continue;
      }
      seen.add(key);
      tags.push(catalogLabels.get(key) || tag);
    }

    return tags;
  }

  function renderSuggestedTagPicker(select, button, selectedTags, disabled = false) {
    if (!(select instanceof HTMLSelectElement)) {
      return;
    }

    const selectedKeys = new Set(normalizeLibraryTags(selectedTags).map(libraryTagKey));
    const availableTags = buildLibraryTagCatalog()
      .filter((entry) => !selectedKeys.has(entry.key))
      .map((entry) => entry.label);

    setSelectOptions(
      select,
      ["", ...availableTags],
      (value) => (value ? value : "Add existing tag"),
      "",
    );
    select.disabled = disabled || !availableTags.length;
    syncSelectAddButtonState(select, button, disabled || !availableTags.length);
  }

  function tagEditorConfig(kind) {
    if (kind === "create") {
      return {
        tags: state.createTags,
        setTags: setCreateTags,
        list: tagsList,
        select: tagSuggestionSelect,
        addSuggestedButton: addSuggestedTagButton,
        input: tagsInput,
        addButton: addTagButton,
        removeAction: "remove-create-tag",
        disabled: state.creatingText,
      };
    }

    if (kind === "speech") {
      return {
        tags: state.speechTags,
        setTags: setSpeechTags,
        list: speechTagsList,
        select: speechTagSuggestionSelect,
        addSuggestedButton: speechAddSuggestedTagButton,
        input: speechTagsInput,
        addButton: speechAddTagButton,
        removeAction: "remove-speech-tag",
        disabled: state.speech.loading,
      };
    }

    if (kind === "youtube") {
      return {
        tags: state.youtubeTags,
        setTags: setYouTubeTags,
        list: youtubeTagsList,
        select: youtubeTagSuggestionSelect,
        addSuggestedButton: youtubeAddSuggestedTagButton,
        input: youtubeTagsInput,
        addButton: youtubeAddTagButton,
        removeAction: "remove-youtube-tag",
        disabled: state.youtubeImport.loading,
      };
    }

    if (kind === "easy-german") {
      return {
        tags: state.easyGermanTags,
        setTags: setEasyGermanTags,
        list: easyGermanTagsList,
        select: easyGermanTagSuggestionSelect,
        addSuggestedButton: easyGermanAddSuggestedTagButton,
        input: easyGermanTagsInput,
        addButton: easyGermanAddTagButton,
        removeAction: "remove-easy-german-tag",
        disabled: state.easyGermanImport.loading,
      };
    }

    if (kind === "saved-preview") {
      return {
        tags: state.savedPreviewEdit.tags,
        setTags: applySavedPreviewEditTags,
        list: savedPreviewTagsList,
        select: savedPreviewTagSuggestionSelect,
        addSuggestedButton: savedPreviewAddSuggestedTagButton,
        input: savedPreviewTagsInput,
        addButton: savedPreviewAddTagButton,
        removeAction: "remove-saved-preview-tag",
        disabled: state.savedPreviewEdit.saving || state.savedLibrary.disabled,
      };
    }

    return null;
  }

  function renderTagEditor(kind) {
    const config = tagEditorConfig(kind);
    if (!config) {
      return;
    }

    renderTagChipList(config.list, config.tags, config.removeAction, config.disabled);
    renderSuggestedTagPicker(
      config.select,
      config.addSuggestedButton,
      config.tags,
      config.disabled,
    );
    syncTagAddButtonState(config.input, config.addButton, config.disabled);
  }

  function renderCreateTagsEditor() {
    renderTagEditor("create");
  }

  function setCreateTags(tags) {
    state.createTags = canonicalizeLibraryTags(tags);
    renderCreateTagsEditor();
  }

  function setSpeechTags(tags) {
    state.speechTags = canonicalizeLibraryTags(tags);
    renderTagEditor("speech");
    if (typeof syncSpeechComposer === "function") {
      syncSpeechComposer();
    }
  }

  function setYouTubeTags(tags) {
    state.youtubeTags = canonicalizeLibraryTags(tags);
    renderTagEditor("youtube");
    if (typeof syncYouTubeComposer === "function") {
      syncYouTubeComposer();
    }
  }

  function setEasyGermanTags(tags) {
    state.easyGermanTags = canonicalizeLibraryTags(tags);
    renderTagEditor("easy-german");
    if (typeof callbacks.syncEasyGermanComposer === "function") {
      callbacks.syncEasyGermanComposer();
    }
  }

  function setSavedPreviewEditTags(tags) {
    state.savedPreviewEdit.tags = canonicalizeLibraryTags(tags);
    renderTagEditor("saved-preview");
  }

  function applySavedPreviewEditTags(tags) {
    if (typeof callbacks.setSavedPreviewEditTags === "function") {
      callbacks.setSavedPreviewEditTags(tags);
      return;
    }
    setSavedPreviewEditTags(tags);
  }

  function tagEditorValues(tags, input) {
    const pending = String(input?.value || "").trim();
    if (!pending) {
      return canonicalizeLibraryTags(tags);
    }
    return canonicalizeLibraryTags([...canonicalizeLibraryTags(tags), pending]);
  }

  function addTagToEditor(kind) {
    const config = tagEditorConfig(kind);
    if (!config) {
      return;
    }

    const nextTags = tagEditorValues(config.tags, config.input);
    if (config.input instanceof HTMLInputElement) {
      config.input.value = "";
    }
    config.setTags(nextTags);
  }

  function addSuggestedTagToEditor(kind) {
    const config = tagEditorConfig(kind);
    if (!config || !(config.select instanceof HTMLSelectElement)) {
      return;
    }
    const pending = String(config.select.value || "").trim();
    if (!pending) {
      return;
    }
    config.setTags([...config.tags, pending]);
  }

  function removeTagFromEditor(kind, index) {
    const config = tagEditorConfig(kind);
    if (!config) {
      return;
    }

    const numericIndex = Number(index);
    if (!Number.isInteger(numericIndex) || numericIndex < 0) {
      return;
    }

    const nextTags = config.tags.filter((_tag, tagIndex) => tagIndex !== numericIndex);
    config.setTags(nextTags);
  }

  return {
    addSuggestedTagToEditor,
    addTagToEditor,
    buildLibraryTagCatalog,
    canonicalizeLibraryTags,
    legacyLibraryTagFromItem,
    libraryTagKey,
    normalizeLibraryTags,
    removeTagFromEditor,
    renderSuggestedTagPicker,
    renderTagChipList,
    renderTagEditor,
    setCreateTags,
    setSavedPreviewEditTags,
    setSelectOptions,
    setSpeechTags,
    setYouTubeTags,
    setEasyGermanTags,
    syncSelectAddButtonState,
    syncTagAddButtonState,
    tagEditorValues,
  };
}
