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
    tagsInput,
    addTagButton,
    speechTagsList,
    speechTagsInput,
    speechAddTagButton,
    youtubeTagsList,
    youtubeTagsInput,
    youtubeAddTagButton,
    easyGermanTagsList,
    easyGermanTagsInput,
    easyGermanAddTagButton,
    tagSuggestions,
    speechTagSuggestions,
    youtubeTagSuggestions,
    easyGermanTagSuggestions,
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
        input: tagsInput,
        addButton: addTagButton,
        removeAction: "remove-create-tag",
        suggestions: tagSuggestions,
        disabled: state.creatingText,
      };
    }

    if (kind === "speech") {
      return {
        tags: state.speechTags,
        setTags: setSpeechTags,
        list: speechTagsList,
        input: speechTagsInput,
        addButton: speechAddTagButton,
        removeAction: "remove-speech-tag",
        suggestions: speechTagSuggestions,
        disabled: state.speech.loading,
      };
    }

    if (kind === "youtube") {
      return {
        tags: state.youtubeTags,
        setTags: setYouTubeTags,
        list: youtubeTagsList,
        input: youtubeTagsInput,
        addButton: youtubeAddTagButton,
        removeAction: "remove-youtube-tag",
        suggestions: youtubeTagSuggestions,
        disabled: state.youtubeImport.loading,
      };
    }

    if (kind === "easy-german") {
      return {
        tags: state.easyGermanTags,
        setTags: setEasyGermanTags,
        list: easyGermanTagsList,
        input: easyGermanTagsInput,
        addButton: easyGermanAddTagButton,
        removeAction: "remove-easy-german-tag",
        suggestions: easyGermanTagSuggestions,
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
    renderTagSuggestions(kind);
  }

  // Existing library tags as "+ tag" chips under the tag field, narrowed to
  // those matching what is typed. Only editors with a suggestions container
  // (the create forms) show them.
  function renderTagSuggestions(kind) {
    const config = tagEditorConfig(kind);
    const container = config?.suggestions;
    if (!(container instanceof HTMLElement)) {
      return;
    }

    const selectedKeys = new Set(normalizeLibraryTags(config.tags).map(libraryTagKey));
    const query = libraryTagKey(config.input?.value || "");
    const available = buildLibraryTagCatalog().filter((entry) => !selectedKeys.has(entry.key));
    const matching = query ? available.filter((entry) => entry.key.includes(query)) : available;
    const enterTarget = enterSuggestionFor(config);

    let labelText = "Existing tags:";
    if (enterTarget) {
      labelText = `Enter adds ${enterTarget.label}. Add creates "${String(config.input?.value || "").trim()}".`;
    } else if (query) {
      labelText = matching.length ? "Matching tags:" : "No existing tag matches. Add creates it.";
    }
    // This runs often (status polling, other fields' edits). Rebuilding the
    // chips when nothing changed would drop a focused chip's focus, or a click
    // landing mid-rebuild, so only rebuild on a real change.
    const renderKey = JSON.stringify([
      available.length ? labelText : "",
      matching.map((entry) => entry.label),
      enterTarget?.key || "",
      Boolean(config.disabled),
    ]);
    if (container.dataset.renderKey === renderKey) {
      return;
    }
    container.dataset.renderKey = renderKey;

    container.innerHTML = "";
    container.hidden = !available.length;
    if (!available.length) {
      return;
    }

    const label = document.createElement("span");
    label.className = "tag-suggestions-label";
    label.textContent = labelText;
    container.append(label);

    matching.forEach((entry) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "tag-suggestion-chip";
      chip.classList.toggle("is-enter-target", entry.key === enterTarget?.key);
      chip.dataset.action = "add-suggested-tag";
      chip.dataset.tagKind = kind;
      chip.dataset.tag = entry.label;
      chip.setAttribute("aria-label", `Add tag ${entry.label}`);
      chip.textContent = `+ ${entry.label}`;
      chip.disabled = config.disabled;
      container.append(chip);
    });
  }

  // The existing tag Enter adds in place of the typed text: the only one that
  // starts with it, when no tag matches it exactly. Text found only inside a
  // tag, such as "b1" in "Prüfung B1", stays as typed. The suggestions name
  // the swap and that Add keeps the text, so it is never a surprise.
  function enterSuggestionFor(config) {
    const typedKey = libraryTagKey(config?.input?.value || "");
    if (!typedKey || !(config.suggestions instanceof HTMLElement)) {
      return null;
    }
    const catalog = buildLibraryTagCatalog();
    if (catalog.some((entry) => entry.key === typedKey)) {
      return null;
    }
    const selectedKeys = new Set(normalizeLibraryTags(config.tags).map(libraryTagKey));
    const matches = catalog.filter((entry) => !selectedKeys.has(entry.key) && entry.key.startsWith(typedKey));
    return matches.length === 1 ? matches[0] : null;
  }

  // Clicking a suggestion adds it; typing narrows the suggestions.
  function bindTagSuggestions() {
    for (const kind of ["create", "speech", "youtube", "easy-german"]) {
      const config = tagEditorConfig(kind);
      if (!(config?.suggestions instanceof HTMLElement)) {
        continue;
      }
      config.suggestions.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const chip = target.closest("[data-action='add-suggested-tag']");
        if (!(chip instanceof HTMLButtonElement) || chip.disabled) {
          return;
        }
        const current = tagEditorConfig(kind);
        current.setTags([...current.tags, chip.dataset.tag || ""]);
        if (current.input instanceof HTMLInputElement) {
          current.input.value = "";
          renderTagSuggestions(kind);
          syncTagAddButtonState(current.input, current.addButton, current.disabled);
          current.input.focus();
        }
      });
      if (config.input instanceof HTMLInputElement) {
        config.input.addEventListener("input", () => renderTagSuggestions(kind));
      }
    }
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

  // With preferSuggestion (Enter in a create form's search-or-create field),
  // text that matches exactly one existing tag picks that tag; otherwise the
  // text is added as typed, creating a tag if it is new.
  function addTagToEditor(kind, { preferSuggestion = false } = {}) {
    const config = tagEditorConfig(kind);
    if (!config) {
      return;
    }

    const enterTarget = preferSuggestion ? enterSuggestionFor(config) : null;
    if (enterTarget) {
      if (config.input instanceof HTMLInputElement) {
        config.input.value = "";
      }
      config.setTags([...config.tags, enterTarget.label]);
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
    bindTagSuggestions,
    buildLibraryTagCatalog,
    canonicalizeLibraryTags,
    legacyLibraryTagFromItem,
    libraryTagKey,
    normalizeLibraryTags,
    removeTagFromEditor,
    renderSuggestedTagPicker,
    renderTagChipList,
    renderTagEditor,
    renderTagSuggestions,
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
