import {
  itemIsEasyGermanImport,
  itemIsTimedTranscriptImport,
  itemIsYouTubeImport,
} from "./source-kind.js";

const SAVED_CONVERSATION_SPEAKER_COLOR_COUNT = 8;

function savedConversationSpeakerSlot(value) {
  if (value === null || value === undefined || value === "") {
    return null;
  }
  const slot = Number(value);
  return Number.isInteger(slot) && slot >= 0 ? slot : null;
}

export function savedConversationPreviewTurns(item) {
  const lines = Array.isArray(item?.lines) ? item.lines : [];
  const speakerSlots = new Set();
  for (const line of lines) {
    const lineSlot = savedConversationSpeakerSlot(line?.speaker_slot);
    if (lineSlot !== null) {
      speakerSlots.add(lineSlot);
    }
    for (const turn of Array.isArray(line?.speech_conversation_turns)
      ? line.speech_conversation_turns
      : []) {
      const turnSlot = savedConversationSpeakerSlot(turn?.speaker_slot);
      if (turnSlot !== null) {
        speakerSlots.add(turnSlot);
      }
    }
  }

  if (!item?.conversation_enabled && speakerSlots.size < 2) {
    return [];
  }

  const previewTurns = [];
  for (const line of lines) {
    const german = String(line?.german || "");
    if (!german.trim()) {
      continue;
    }
    const germanCodePoints = Array.from(german);

    const rangedTurns = (Array.isArray(line?.speech_conversation_turns)
      ? line.speech_conversation_turns
      : [])
      .map((turn) => ({
        turn,
        start: Math.max(0, Number(turn?.start_char_index) || 0),
        end: Math.max(0, Number(turn?.end_char_index) || 0),
      }))
      .filter(({ start, end }) => start < end && end <= germanCodePoints.length)
      .sort((left, right) => left.start - right.start);

    const rangedTurnsCoverLine = rangedTurns.length > 0 && rangedTurns.every((range, index) => {
      const previousEnd = index > 0 ? rangedTurns[index - 1].end : 0;
      return range.start >= previousEnd
        && !germanCodePoints.slice(previousEnd, range.start).join("").trim();
    }) && !germanCodePoints.slice(rangedTurns[rangedTurns.length - 1].end).join("").trim();
    if (rangedTurnsCoverLine) {
      for (const { turn, start, end } of rangedTurns) {
        const text = germanCodePoints.slice(start, end).join("").trim();
        if (!text) {
          continue;
        }
        const speakerSlot = savedConversationSpeakerSlot(turn?.speaker_slot);
        previewTurns.push({
          text,
          speakerSlot,
        });
      }
      continue;
    }

    const speakerSlot = savedConversationSpeakerSlot(line?.speaker_slot);
    previewTurns.push({
      text: german.trim(),
      speakerSlot,
    });
  }
  return previewTurns;
}

export function createSavedLibraryController({
  state,
  refs = {},
  api,
  callbacks = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    savedSearchInput,
    savedSearchClearButton,
    savedTagPicker,
    savedTagPickerButton,
    savedTagPickerMenu,
    savedSortSelect,
    savedSortSelectButton,
    savedSortSelectMenu,
    savedLibraryList,
    savedPreviewStatus,
    savedPreviewEmpty,
    savedPreviewEmptyHeading,
    savedPreviewEmptyText,
    savedPreviewSection,
    savedPreviewEditSection,
    savedPreviewSourceButtonWrap,
    savedPreviewSourceButton,
    savedPreviewSourceBubble,
    savedPreviewTitle,
    savedPreviewText,
    savedPreviewActions,
    editSavedButton,
    savedPreviewTitleInput,
    savedPreviewSourceInput,
    savedPreviewTagsList,
    savedPreviewTagsInput,
    savedPreviewAddTagButton,
    backSavedPreviewButton,
    saveSavedPreviewButton,
    loadSavedButton,
    openSavedSpeechButton,
    deleteSavedButton,
    deleteSavedDialog,
    deleteSavedDialogTitle,
    deleteSavedDialogText,
    deleteSavedDialogStatus,
    cancelDeleteSavedButton,
    confirmDeleteSavedButton,
    discardSavedPreviewDialog,
    cancelDiscardSavedPreviewButton,
    confirmDiscardSavedPreviewButton,
  } = refs;

  const {
    addTagToEditor,
    buildLibraryTagCatalog,
    canonicalizeLibraryTags,
    legacyLibraryTagFromItem,
    libraryTagKey,
    loadItemIntoPractice,
    normalizeLibraryTags,
    normalizePracticeLines,
    normalizeSourceText,
    normalizeUiText,
    removeTagFromEditor,
    renderTagEditor,
    resetLoadedPracticeItem,
    scheduleSavedLibraryLayoutUpdate,
    setActiveTab,
    setCreateTags,
    sourceLinkHref,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  let savedPreviewMessageTimer = null;
  let savedPreviewSourceBubbleText = "";
  let savedPreviewSourceBubbleKey = "";
  let savedPreviewSourceBubbleOpen = false;
  let savedPreviewSourceBubbleHover = false;
  let savedPreviewSourceBubbleHoverSuppressed = false;

  function savedLibraryMenuConfigs() {
    return [
      {
        key: "tag",
        select: savedTagPicker,
        button: savedTagPickerButton,
        menu: savedTagPickerMenu,
      },
      {
        key: "sort",
        select: savedSortSelect,
        button: savedSortSelectButton,
        menu: savedSortSelectMenu,
      },
    ].filter((config) => (
      config.select instanceof HTMLSelectElement
      && config.button instanceof HTMLButtonElement
      && config.menu instanceof HTMLElement
    ));
  }

  function activeRootElement() {
    return root?.activeElement || root?.ownerDocument?.activeElement || document.activeElement;
  }

  function savedLibraryMenuOptions(menu) {
    return Array.from(menu.querySelectorAll(".saved-library-menu-option"))
      .filter((option) => option instanceof HTMLButtonElement && !option.disabled);
  }

  function focusSavedLibraryMenuOption(menu, index) {
    const options = savedLibraryMenuOptions(menu);
    if (!options.length) {
      return;
    }

    const normalizedIndex = ((index % options.length) + options.length) % options.length;
    options.forEach((option, optionIndex) => {
      option.tabIndex = optionIndex === normalizedIndex ? 0 : -1;
    });
    options[normalizedIndex].focus();
  }

  function focusSavedLibraryMenuSelection(menu, { fallback = "first" } = {}) {
    const options = savedLibraryMenuOptions(menu);
    if (!options.length) {
      return;
    }

    const selectedIndex = options.findIndex((option) => option.classList.contains("is-selected"));
    if (selectedIndex >= 0) {
      focusSavedLibraryMenuOption(menu, selectedIndex);
      return;
    }

    focusSavedLibraryMenuOption(menu, fallback === "last" ? options.length - 1 : 0);
  }

  function syncSavedLibraryMenuControl(config) {
    const { select, button, menu } = config;
    const selected = Array.from(select.selectedOptions);
    button.textContent = selected.map((option) => option.textContent.trim()).join(" · ")
      || select.options[0]?.textContent.trim() || "";
    if (config.key === "tag") {
      button.setAttribute("aria-label", `Filter library, ${button.textContent}`);
    }
    button.disabled = select.disabled;
    button.setAttribute("aria-disabled", select.disabled ? "true" : "false");
    if (select.disabled || !select.options.length) {
      menu.hidden = true;
    }

    const open = !menu.hidden;
    button.classList.toggle("is-open", open);
    button.setAttribute("aria-expanded", open ? "true" : "false");

    menu.innerHTML = "";
    Array.from(select.options).forEach((option, index) => {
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
      menuOption.classList.toggle("is-selected", option.selected);
      menu.append(menuOption);
    });
  }

  function syncSavedLibraryMenuControls() {
    for (const config of savedLibraryMenuConfigs()) {
      syncSavedLibraryMenuControl(config);
    }
  }

  function closeSavedLibraryMenu(config, { restoreFocus = false } = {}) {
    config.menu.hidden = true;
    syncSavedLibraryMenuControl(config);
    if (restoreFocus && !config.button.disabled) {
      config.button.focus();
    }
  }

  function closeSavedLibraryMenus({ exceptKey = "", restoreFocus = false } = {}) {
    for (const config of savedLibraryMenuConfigs()) {
      if (exceptKey && config.key === exceptKey) {
        continue;
      }
      if (!config.menu.hidden) {
        closeSavedLibraryMenu(config, { restoreFocus: restoreFocus && !exceptKey });
      }
    }
  }

  function openSavedLibraryMenu(config, { focus = "selected" } = {}) {
    if (config.select.disabled || config.button.disabled || !config.select.options.length) {
      return;
    }

    closeSavedLibraryMenus({ exceptKey: config.key });
    config.menu.hidden = false;
    syncSavedLibraryMenuControl(config);
    viewport.requestAnimationFrame(() => {
      if (focus === "last") {
        focusSavedLibraryMenuSelection(config.menu, { fallback: "last" });
        return;
      }
      focusSavedLibraryMenuSelection(config.menu);
    });
  }

  function toggleSavedLibraryMenu(config) {
    if (config.menu.hidden) {
      openSavedLibraryMenu(config);
      return;
    }
    closeSavedLibraryMenu(config, { restoreFocus: true });
  }

  function selectSavedLibraryMenuOption(config, value) {
    const previousValue = config.select.value;
    config.select.value = value;
    // In the filter menu, picking a chosen type or tag again turns it off.
    if (config.select.value !== previousValue || config.key === "tag") {
      config.select.dispatchEvent(new Event("change", { bubbles: true }));
    }
    closeSavedLibraryMenu(config, { restoreFocus: true });
  }

  function handleSavedLibraryMenuButtonKeydown(config, event) {
    if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openSavedLibraryMenu(config);
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      openSavedLibraryMenu(config, { focus: "last" });
      return;
    }

    if (event.key === "Escape" && !config.menu.hidden) {
      event.preventDefault();
      closeSavedLibraryMenu(config, { restoreFocus: true });
    }
  }

  function handleSavedLibraryMenuKeydown(config, event) {
    const options = savedLibraryMenuOptions(config.menu);
    const currentIndex = Math.max(0, options.indexOf(activeRootElement()));

    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusSavedLibraryMenuOption(config.menu, currentIndex + 1);
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      focusSavedLibraryMenuOption(config.menu, currentIndex - 1);
      return;
    }

    if (event.key === "Home") {
      event.preventDefault();
      focusSavedLibraryMenuOption(config.menu, 0);
      return;
    }

    if (event.key === "End") {
      event.preventDefault();
      focusSavedLibraryMenuOption(config.menu, options.length - 1);
      return;
    }

    if (event.key === "Enter" || event.key === " ") {
      const option = activeRootElement();
      if (option instanceof HTMLButtonElement && option.classList.contains("saved-library-menu-option")) {
        event.preventDefault();
        selectSavedLibraryMenuOption(config, option.dataset.selectValue || "");
      }
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      closeSavedLibraryMenu(config, { restoreFocus: true });
      return;
    }

    if (event.key === "Tab") {
      closeSavedLibraryMenu(config);
    }
  }

  function targetInsideSavedLibraryMenu(target) {
    if (!(target instanceof Element)) {
      return false;
    }
    return savedLibraryMenuConfigs().some((config) => (
      config.button.contains(target) || config.menu.contains(target)
    ));
  }

  function supportsDialogElement(dialog) {
    return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
  }

  function supportsDeleteDialogElement() {
    return supportsDialogElement(deleteSavedDialog);
  }

  function supportsSavedPreviewDiscardDialogElement() {
    return supportsDialogElement(discardSavedPreviewDialog);
  }

  function countLibraryWords(text) {
    const matches = String(text || "").match(/[\p{L}\p{N}]+(?:[’'][\p{L}\p{N}]+)?/gu);
    return matches ? matches.length : 0;
  }

  function wordCountForLines(lines) {
    if (!Array.isArray(lines)) {
      return 0;
    }
    return lines.reduce((total, line) => total + countLibraryWords(line?.german), 0);
  }

  // The server's per-file audio version wins; the item timestamp is only a
  // fallback, since it changes on every edit even when the audio does not.
  function applySavedAudioCacheKey(lines, fallbackKey) {
    const fallback = String(fallbackKey || "").trim();
    return lines.map((line) => {
      if (!String(line?.audio_url || "").trim()) {
        return line;
      }
      const value = String(line?.audio_version || "").trim() || fallback;
      return value ? { ...line, audio_cache_key: value } : line;
    });
  }

  function normalizeSpeakerVoices(items) {
    if (!Array.isArray(items)) {
      return [];
    }
    return items
      .map((item) => {
        if (!item || typeof item !== "object" || Array.isArray(item)) {
          return null;
        }
        const name = String(item.name || item.speaker_name || "").trim();
        const voice = String(item.voice || "").trim();
        if (!name && !voice) {
          return null;
        }
        return { ...(name ? { name } : {}), ...(voice ? { voice } : {}) };
      })
      .filter(Boolean);
  }

  function normalizeSavedLibraryItem(item, { catalog = null } = {}) {
    const legacyFormatTag = legacyLibraryTagFromItem(item);
    const rawTags = normalizeLibraryTags([
      ...(Array.isArray(item?.tags) ? item.tags : []),
      ...(Array.isArray(item?.topics) ? item.topics : []),
      ...(legacyFormatTag ? [legacyFormatTag] : []),
    ]);
    const defaultVoice = String(item?.voice || "").trim();
    const updatedAt = String(item?.updated_at || "").trim();
    const createdAt = String(item?.created_at || "").trim();
    const lines = applySavedAudioCacheKey(
      normalizePracticeLines(item?.lines, defaultVoice),
      updatedAt || createdAt,
    );
    const wordState = item?.speech_word_state || null;
    if (wordState) {
      const byLine = new Map((wordState.lines || []).map((line) => [Number(line.line_id), line]));
      for (const line of lines) {
        line.speech_word_state = byLine.get(Number(line.id)) || { marked_token_indices: [], meaning_token_indices: [] };
      }
    }
    const hasAudio = Object.prototype.hasOwnProperty.call(item || {}, "has_audio")
      ? Boolean(item?.has_audio)
      : lines.some((line) => Boolean(String(line.audio_url || "").trim()));
    const rawWordCount = Number(item?.word_count);
    const computedWordCount = wordCountForLines(lines);
    return {
      slug: String(item?.slug || "").trim(),
      tagebuch_date: String(item?.tagebuch_date || "").trim(),
      title: String(item?.title || "").trim() || "Untitled text",
      line_count: Math.max(0, Number(item?.line_count) || lines.length),
      word_count: Number.isFinite(rawWordCount) && rawWordCount > 0
        ? Math.round(rawWordCount)
        : computedWordCount,
      pending_meaning_count: wordState ? wordState.pending.length : Math.max(0, Math.trunc(Number(item?.pending_meaning_count) || 0)),
      speech_word_state: wordState,
      updated_at: updatedAt,
      source_type: String(item?.source_type || "").trim() || "manual",
      source: normalizeSourceText(item?.source),
      source_kind: String(item?.source_kind || "").trim(),
      youtube_video_id: String(item?.youtube_video_id || "").trim(),
      youtube_url: normalizeSourceText(item?.youtube_url),
      video_url: String(item?.video_url || "").trim(),
      video_download_error: String(item?.video_download_error || "").trim(),
      transcript_language_code: String(item?.transcript_language_code || "").trim(),
      transcript_kind: String(item?.transcript_kind || "").trim(),
      english_transcript_kind: String(item?.english_transcript_kind || "").trim(),
      tags: catalog ? canonicalizeLibraryTags(rawTags, { catalog }) : rawTags,
      has_audio: hasAudio,
      favorite: Boolean(item?.favorite),
      created_at: createdAt,
      last_practiced_at: String(item?.last_practiced_at || "").trim(),
      practice_count: Math.max(0, Number(item?.practice_count) || 0),
      practice_seconds: Math.max(0, Math.round(Number(item?.practice_seconds) || 0)),
      playback_progress: item?.playback_progress && typeof item.playback_progress === "object"
        ? {
          word_index: Math.max(0, Math.trunc(Number(item.playback_progress.word_index) || 0)),
          total_words: Math.max(0, Math.trunc(Number(item.playback_progress.total_words) || 0)),
          updated_at: String(item.playback_progress.updated_at || "").trim(),
        }
        : null,
      voice: String(item?.voice || "").trim(),
      secondary_voice: String(item?.secondary_voice || "").trim(),
      audio_provider: String(item?.audio_provider || "").trim(),
      audio_voices: Array.isArray(item?.audio_voices)
        ? item.audio_voices.map((voice) => String(voice || "").trim()).filter(Boolean)
        : [],
      conversation_enabled: Boolean(item?.conversation_enabled),
      speaker_voices: normalizeSpeakerVoices(item?.speaker_voices),
      prompt: String(item?.prompt || "").trim(),
      content: String(item?.content || ""),
      lines,
    };
  }

  function normalizeSavedLibraryItems(items) {
    const normalizedItems = items.map((item) => normalizeSavedLibraryItem(item));
    const catalog = buildLibraryTagCatalog(normalizedItems);
    return normalizedItems.map((item) => ({
      ...item,
      tags: canonicalizeLibraryTags(item.tags, { catalog }),
    }));
  }

  function normalizeSavedPreviewItem(item) {
    const draftItem = normalizeSavedLibraryItem(item);
    const catalog = buildLibraryTagCatalog([...state.savedLibrary.items, draftItem]);
    return normalizeSavedLibraryItem(item, { catalog });
  }

  function savedItemAudioUrls(item) {
    if (!Array.isArray(item?.lines)) {
      return [];
    }

    const audioUrls = [];
    const seen = new Set();
    for (const line of item.lines) {
      const audioUrl = String(line?.audio_url || "").trim();
      if (!audioUrl || seen.has(audioUrl)) {
        continue;
      }
      seen.add(audioUrl);
      audioUrls.push(audioUrl);
    }
    return audioUrls;
  }

  const LIBRARY_TYPE_FILTER_PREFIX = "type:";
  const LIBRARY_TAG_FILTER_PREFIX = "tag:";
  const LIBRARY_TYPE_FILTERS = {
    conversation: { label: "Conversations", plural: "conversations", matches: (item) => savedItemUsesConversationAudio(item) },
    "with-audio": { label: "With audio", plural: "texts with audio", matches: (item) => savedItemHasAudio(item) },
    "without-audio": { label: "Without audio", plural: "texts without audio", matches: (item) => !savedItemHasAudio(item) },
  };

  function savedItemHasAudio(item) {
    if (Object.prototype.hasOwnProperty.call(item || {}, "has_audio")) {
      return Boolean(item?.has_audio);
    }
    return savedItemAudioUrls(item).length > 0;
  }

  const savedItemIsYouTubeSource = itemIsYouTubeImport;
  const savedItemIsEasyGermanSource = itemIsEasyGermanImport;
  const savedItemIsTimedTranscriptSource = itemIsTimedTranscriptImport;

  function sourceLooksLikeYouTubeUrl(source) {
    const value = normalizeSourceText(source).replace(/^\/\//u, "").toLowerCase();
    return /^(?:(?:www|m|music)\.)?youtube\.com(?:[/?#:]|$)/u.test(value)
      || /^youtu\.be(?:[/?#:]|$)/u.test(value)
      || /^(?:www\.)?youtube-nocookie\.com(?:[/?#:]|$)/u.test(value);
  }

  function displayVoiceName(voice) {
    const value = String(voice || "").trim();
    return value ? value.charAt(0).toUpperCase() + value.slice(1) : "";
  }

  function savedItemVoiceSummary(item) {
    const voices = [];
    const seen = new Set();
    const pushVoice = (voice) => {
      const label = displayVoiceName(voice);
      const key = label.toLowerCase();
      if (!label || seen.has(key)) {
        return;
      }
      seen.add(key);
      voices.push(label);
    };

    pushVoice(item?.voice);
    pushVoice(item?.secondary_voice);
    if (Array.isArray(item?.audio_voices)) {
      for (const voice of item.audio_voices) {
        pushVoice(voice);
      }
    }
    if (Array.isArray(item?.speaker_voices)) {
      for (const speaker of item.speaker_voices) {
        pushVoice(speaker?.voice);
      }
    }
    if (Array.isArray(item?.lines)) {
      for (const line of item.lines) {
        pushVoice(line?.voice);
      }
    }
    return voices.join(" / ");
  }

  function savedItemUsesConversationAudio(item) {
    if (item?.conversation_enabled) {
      return true;
    }
    if (!Array.isArray(item?.lines)) {
      return false;
    }

    const audioVoices = new Set();
    const speakerSlots = new Set();
    for (const line of item.lines) {
      if (!String(line?.audio_url || "").trim()) {
        continue;
      }

      const voice = String(line?.voice || "").trim().toLowerCase();
      if (voice) {
        audioVoices.add(voice);
      }

      const speakerSlot = Number(line?.speaker_slot);
      if (Number.isInteger(speakerSlot) && speakerSlot >= 0) {
        speakerSlots.add(speakerSlot);
      }
    }

    return speakerSlots.size > 1 || audioVoices.size > 1;
  }

  function savedItemAudioMode(item) {
    if (savedItemIsEasyGermanSource(item)) {
      return {
        className: "easy-german-audio",
        label: "Easy German Podcast audio",
        title: "Easy German Podcast audio",
      };
    }
    if (savedItemIsYouTubeSource(item)) {
      return {
        className: "youtube-audio",
        label: "YouTube source audio",
        title: "YouTube source audio",
      };
    }

    if (!savedItemHasAudio(item)) {
      return {
        className: "no-audio",
        label: "No audio",
        title: "Speech text without audio",
      };
    }

    const voiceSummary = savedItemVoiceSummary(item);
    const voiceSuffix = voiceSummary ? ` (${voiceSummary})` : "";
    if (savedItemUsesConversationAudio(item)) {
      return {
        className: "conversation-audio",
        label: "Conversation audio",
        title: `Conversation audio${voiceSuffix}`,
      };
    }

    return {
      className: "single-audio",
      label: "Single voice audio",
      title: `Single voice audio${voiceSuffix}`,
    };
  }

  // Outline star; CSS fills it when the text is a favorite.
  const savedFavoriteIcon = `
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"></path>
    </svg>
  `;

  const savedAudioModeIcons = {
    "single-audio": `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 9.5v5h3.3l4.2 3.3c.55.43 1.35.04 1.35-.67V6.87c0-.71-.8-1.1-1.35-.67L8.3 9.5H5z" fill="currentColor"></path>
        <path d="M16.2 8.3a5 5 0 0 1 0 7.4" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      </svg>
    `,
    "conversation-audio": `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path fill="currentColor" fill-rule="evenodd" d="M1.75 1A1.75 1.75 0 000 2.75v9.5C0 13.216.784 14 1.75 14H3v1.543a1.457 1.457 0 002.487 1.03L8.061 14h6.189A1.75 1.75 0 0016 12.25v-9.5A1.75 1.75 0 0014.25 1H1.75zM1.5 2.75a.25.25 0 01.25-.25h12.5a.25.25 0 01.25.25v9.5a.25.25 0 01-.25.25h-6.5a.75.75 0 00-.53.22L4.5 15.44v-2.19a.75.75 0 00-.75-.75h-2a.25.25 0 01-.25-.25v-9.5z"></path>
        <path fill="currentColor" d="M22.5 8.75a.25.25 0 00-.25-.25h-3.5a.75.75 0 010-1.5h3.5c.966 0 1.75.784 1.75 1.75v9.5A1.75 1.75 0 0122.25 20H21v1.543a1.457 1.457 0 01-2.487 1.03L15.939 20H10.75A1.75 1.75 0 019 18.25v-1.465a.75.75 0 011.5 0v1.465c0 .138.112.25.25.25h5.5a.75.75 0 01.53.22l2.72 2.72v-2.19a.75.75 0 01.75-.75h2a.25.25 0 00.25-.25v-9.5z"></path>
      </svg>
    `,
    "no-audio": `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 5.5h12M6 9.5h12M6 13.5h9M6 17.5h7" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      </svg>
    `,
    "youtube-audio": `
      <svg viewBox="0 -3 20 20" aria-hidden="true">
        <path fill="currentColor" fill-rule="evenodd" d="M7.988432 9.58588V3.97425c1.992206.93743 3.53517 1.84295 5.360031 2.81928-1.505112.83471-3.367825 1.77115-5.360031 2.79235M19.090998 1.18289C18.747343.73013 18.161634.37809 17.538073.26141 15.705243-.08664 4.270974-.08763 2.439141.26141c-.500044.09374-.945302.32012-1.327806.67216C-.50036 2.42947.004664 10.45151.393145 11.75096c.16336.56246.374534.96835.640494 1.23462.342659.35203.811824.59437 1.350716.70307 1.509096.31215 9.283682.48667 15.121843.04687.537896-.09374 1.014033-.34405 1.389597-.71105 1.490137-1.48992 1.388535-9.96273.195203-11.84158"></path>
      </svg>
    `,
    "easy-german-audio": `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 12a7 7 0 0 1 14 0v5a2 2 0 0 1-2 2h-2v-7h4M5 12h4v7H7a2 2 0 0 1-2-2v-5Z" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
      </svg>
    `,
  };

  function createSavedAudioModeBadge(item) {
    const mode = savedItemAudioMode(item);
    const badge = root.createElement("span");
    badge.className = `saved-library-media-badge ${mode.className}`;
    badge.title = mode.title;
    badge.setAttribute("aria-label", mode.title);
    badge.innerHTML = savedAudioModeIcons[mode.className] || "";
    return badge;
  }

  function currentSavedLibrarySelection() {
    return String(state.savedLibrary.selectedSlug || "").trim();
  }

  function savedPreviewMatchesSelection() {
    const item = state.savedPreview.item;
    return Boolean(item && item.slug && item.slug === currentSavedLibrarySelection());
  }

  function activeSavedPreviewItem() {
    return savedPreviewMatchesSelection() ? state.savedPreview.item : null;
  }

  function tagListSignature(tags) {
    return canonicalizeLibraryTags(tags).map(libraryTagKey).join("\n");
  }

  function normalizeEditableTitle(title) {
    return String(title || "").trim();
  }

  // The chosen tags plus text still in the tag field, so a tag typed but not
  // added counts as a change and is saved, as in the create forms.
  function savedPreviewEditTags() {
    return tagEditorValues(state.savedPreviewEdit.tags, savedPreviewTagsInput);
  }

  function clearSavedPreviewTagInput() {
    if (savedPreviewTagsInput instanceof HTMLInputElement) {
      savedPreviewTagsInput.value = "";
    }
  }

  function savedPreviewEditHasChanges() {
    const titleChanged = normalizeEditableTitle(state.savedPreviewEdit.title)
      !== normalizeEditableTitle(state.savedPreviewEdit.initialTitle);
    const sourceChanged = normalizeSourceText(state.savedPreviewEdit.source)
      !== normalizeSourceText(state.savedPreviewEdit.initialSource);
    const tagsChanged = tagListSignature(savedPreviewEditTags())
      !== tagListSignature(state.savedPreviewEdit.initialTags);
    return state.savedPreviewEdit.editing
      && (titleChanged || sourceChanged || tagsChanged);
  }

  function resetSavedPreviewEditState({ closeDiscardDialog = true } = {}) {
    state.savedPreviewEdit.editing = false;
    state.savedPreviewEdit.saving = false;
    state.savedPreviewEdit.title = "";
    state.savedPreviewEdit.initialTitle = "";
    state.savedPreviewEdit.source = "";
    state.savedPreviewEdit.initialSource = "";
    state.savedPreviewEdit.tags = [];
    state.savedPreviewEdit.initialTags = [];
    clearSavedPreviewTagInput();

    if (!closeDiscardDialog) {
      return;
    }

    state.savedPreviewDiscardDialog.open = false;
    state.savedPreviewDiscardDialog.requestedSlug = "";
    state.savedPreviewDiscardDialog.returnFocus = null;
    if (supportsSavedPreviewDiscardDialogElement() && discardSavedPreviewDialog.open) {
      discardSavedPreviewDialog.close();
    }
  }

  function focusSavedPreviewDiscardDialogPrimaryAction() {
    viewport.requestAnimationFrame(() => {
      if (
        cancelDiscardSavedPreviewButton instanceof HTMLButtonElement
        && !cancelDiscardSavedPreviewButton.disabled
      ) {
        cancelDiscardSavedPreviewButton.focus();
      }
    });
  }

  function closeSavedPreviewDiscardDialog({ restoreFocus = true } = {}) {
    const returnFocusTarget = restoreFocus ? state.savedPreviewDiscardDialog.returnFocus : null;
    state.savedPreviewDiscardDialog.open = false;
    state.savedPreviewDiscardDialog.requestedSlug = "";
    state.savedPreviewDiscardDialog.returnFocus = null;

    if (supportsSavedPreviewDiscardDialogElement() && discardSavedPreviewDialog.open) {
      discardSavedPreviewDialog.close();
    }

    if (!(returnFocusTarget instanceof HTMLElement)) {
      return;
    }

    viewport.requestAnimationFrame(() => {
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden) {
        return;
      }
      if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function openSavedPreviewDiscardDialog({ requestedSlug = "", returnFocus = null } = {}) {
    state.savedPreviewDiscardDialog.open = true;
    state.savedPreviewDiscardDialog.requestedSlug = String(requestedSlug || "").trim();
    state.savedPreviewDiscardDialog.returnFocus = returnFocus instanceof HTMLElement
      ? returnFocus
      : backSavedPreviewButton;

    if (!supportsSavedPreviewDiscardDialogElement()) {
      const confirmed = viewport.confirm("Discard your unsaved detail changes?");
      if (!confirmed) {
        closeSavedPreviewDiscardDialog();
        return;
      }
      void confirmDiscardSavedPreviewChanges();
      return;
    }

    if (!discardSavedPreviewDialog.open) {
      discardSavedPreviewDialog.showModal();
      focusSavedPreviewDiscardDialogPrimaryAction();
      return;
    }

    focusSavedPreviewDiscardDialogPrimaryAction();
  }

  function openSavedPreviewEditMode() {
    const activeItem = activeSavedPreviewItem();
    if (!activeItem || state.savedPreview.loading || state.savedLibrary.disabled) {
      return;
    }

    state.savedPreviewEdit.editing = true;
    state.savedPreviewEdit.saving = false;
    state.savedPreviewEdit.initialTitle = normalizeEditableTitle(activeItem.title);
    state.savedPreviewEdit.title = normalizeEditableTitle(activeItem.title);
    state.savedPreviewEdit.initialSource = normalizeSourceText(activeItem.source);
    state.savedPreviewEdit.source = normalizeSourceText(activeItem.source);
    state.savedPreviewEdit.initialTags = canonicalizeLibraryTags(activeItem.tags);
    state.savedPreviewEdit.tags = canonicalizeLibraryTags(activeItem.tags);
    clearSavedPreviewTagInput();
    state.savedPreview.message = "";
    renderSavedLibraryList();
    renderSavedPreview();

    viewport.requestAnimationFrame(() => {
      if (savedPreviewTitleInput instanceof HTMLInputElement && !savedPreviewTitleInput.disabled) {
        savedPreviewTitleInput.focus();
      }
    });
  }

  async function requestExitSavedPreviewEdit({ requestedSlug = "", returnFocus = null } = {}) {
    if (!state.savedPreviewEdit.editing || state.savedPreviewEdit.saving) {
      return;
    }

    const nextSlug = String(requestedSlug || "").trim();
    if (!savedPreviewEditHasChanges()) {
      resetSavedPreviewEditState();
      renderSavedLibraryList();
      renderSavedPreview();

      if (nextSlug) {
        await previewSavedItem(nextSlug);
        return;
      }

      const focusTarget = returnFocus instanceof HTMLElement ? returnFocus : editSavedButton;
      if (focusTarget instanceof HTMLElement) {
        viewport.requestAnimationFrame(() => {
          if (root.contains(focusTarget) && !focusTarget.hidden && !focusTarget.disabled) {
            focusTarget.focus();
          }
        });
      }
      return;
    }

    openSavedPreviewDiscardDialog({ requestedSlug: nextSlug, returnFocus });
  }

  async function confirmDiscardSavedPreviewChanges() {
    const nextSlug = state.savedPreviewDiscardDialog.requestedSlug;
    closeSavedPreviewDiscardDialog({ restoreFocus: false });
    resetSavedPreviewEditState({ closeDiscardDialog: false });
    renderSavedLibraryList();
    renderSavedPreview();

    if (nextSlug) {
      await previewSavedItem(nextSlug);
    }
  }

  function previewContentForItem(item) {
    const directContent = String(item?.content || "").trim();
    if (directContent) {
      return directContent;
    }

    if (Array.isArray(item?.lines) && item.lines.length) {
      return item.lines
        .map((line) => String(line?.german || "").trim())
        .filter(Boolean)
        .join("\n");
    }

    return "No text available.";
  }

  function renderSavedPreviewContent(item) {
    const conversationTurns = savedConversationPreviewTurns(item);
    savedPreviewText.classList.toggle("is-conversation", Boolean(conversationTurns.length));
    if (!conversationTurns.length) {
      savedPreviewText.textContent = previewContentForItem(item);
      return;
    }

    const conversation = root.createElement("div");
    conversation.className = "saved-preview-conversation";
    conversation.setAttribute("role", "list");
    conversation.setAttribute("aria-label", "Conversation transcript");
    for (const turn of conversationTurns) {
      const turnElement = root.createElement("div");
      turnElement.className = "saved-preview-conversation-turn";
      turnElement.setAttribute("role", "listitem");
      if (turn.speakerSlot === null) {
        turnElement.classList.add("saved-preview-conversation-narration");
      } else {
        turnElement.classList.add(
          `saved-preview-conversation-speaker-${
            turn.speakerSlot % SAVED_CONVERSATION_SPEAKER_COLOR_COUNT
          }`,
        );
      }

      const text = root.createElement("span");
      text.className = "saved-preview-conversation-copy";
      text.textContent = turn.text;
      turnElement.append(text);
      conversation.append(turnElement);
    }
    savedPreviewText.replaceChildren(conversation);
  }

  function deleteDialogTextForItem(title, audioCount) {
    const safeTitle = String(title || "").trim();
    const what = safeTitle ? `“${safeTitle}”` : "This text";
    const audio = audioCount > 0 ? " and its audio" : "";
    return `${what}${audio} will be deleted permanently. This can’t be undone.`;
  }

  function deleteSuccessMessage(title, relatedAudioCount, deletedAudioCount) {
    const safeTitle = String(title || "").trim() || "Untitled text";
    if (relatedAudioCount <= 0) {
      return `Deleted “${safeTitle}”.`;
    }

    if (deletedAudioCount >= relatedAudioCount) {
      return `Deleted “${safeTitle}” and ${deletedAudioCount} audio file${deletedAudioCount === 1 ? "" : "s"}.`;
    }

    if (deletedAudioCount > 0) {
      const keptAudioCount = Math.max(0, relatedAudioCount - deletedAudioCount);
      return `Deleted “${safeTitle}”. Removed ${deletedAudioCount} audio file${deletedAudioCount === 1 ? "" : "s"} and kept ${keptAudioCount} shared audio file${keptAudioCount === 1 ? "" : "s"}.`;
    }

    return `Deleted “${safeTitle}”. Kept ${relatedAudioCount} shared audio file${relatedAudioCount === 1 ? "" : "s"}.`;
  }

  function savedPreviewMetadataSuccessMessage() {
    return "Updated details.";
  }

  function syncSavedPreviewSaveButtonState() {
    if (!(saveSavedPreviewButton instanceof HTMLButtonElement)) {
      return;
    }

    const activeItem = activeSavedPreviewItem();
    const editing = Boolean(activeItem && state.savedPreviewEdit.editing);
    const hasTitle = normalizeEditableTitle(state.savedPreviewEdit.title).length > 0;
    saveSavedPreviewButton.disabled = !editing
      || state.savedPreviewEdit.saving
      || state.savedLibrary.disabled
      || !hasTitle
      || !savedPreviewEditHasChanges();
    saveSavedPreviewButton.classList.toggle("button-loading", state.savedPreviewEdit.saving);
    saveSavedPreviewButton.textContent = state.savedPreviewEdit.saving ? "Saving" : "Save";
  }

  function libraryTagOptions() {
    return buildLibraryTagCatalog().map((entry) => entry.label);
  }

  // Prefix both kinds of option because a saved tag can itself be "type:conversation".
  function renderSavedTagFilter(editorDisabled = false) {
    if (!(savedTagPicker instanceof HTMLSelectElement)) {
      return;
    }

    const { type, tag } = state.savedLibrary;
    const selectedTag = libraryTagKey(tag);
    const options = [
      { value: "", label: "All texts", selected: !type && !tag },
      ...Object.entries(LIBRARY_TYPE_FILTERS).map(([key, { label }], index) => ({
        value: `${LIBRARY_TYPE_FILTER_PREFIX}${key}`, label, selected: key === type, group: index === 0 ? "Type" : "",
      })),
      ...libraryTagOptions().map((label, index) => ({
        value: `${LIBRARY_TAG_FILTER_PREFIX}${label}`, label, selected: libraryTagKey(label) === selectedTag,
        group: index === 0 ? "Tags" : "",
      })),
    ];
    savedTagPicker.replaceChildren(...options.map(({ value, label, selected, group }) => {
      const option = new Option(label, value, false, selected);
      if (group) {
        option.dataset.group = group;
      }
      return option;
    }));
    savedTagPicker.disabled = editorDisabled;
  }

  function syncSavedLibraryControls() {
    const disabled = state.savedLibrary.disabled || state.savedPreviewEdit.editing || state.savedPreviewEdit.saving;
    const hasItems = Boolean(state.savedLibrary.items.length);
    if (savedSearchInput instanceof HTMLInputElement) {
      savedSearchInput.disabled = disabled || !hasItems;
    }
    if (savedSortSelect instanceof HTMLSelectElement) {
      savedSortSelect.disabled = disabled || !hasItems;
    }
    renderSavedTagFilter(disabled || !hasItems);
    syncSavedLibraryMenuControls();
  }

  function syncSavedLibraryFilterOptions() {
    const availableTags = libraryTagOptions();
    const availableTagKeys = new Set(availableTags.map(libraryTagKey));
    if (!availableTagKeys.has(libraryTagKey(state.savedLibrary.tag))) {
      state.savedLibrary.tag = "";
    }
    if (savedSearchInput instanceof HTMLInputElement) {
      savedSearchInput.value = state.savedLibrary.query;
    }
    if (savedSortSelect instanceof HTMLSelectElement) {
      savedSortSelect.value = state.savedLibrary.sort;
    }
    syncSavedLibraryControls();
  }

  function libraryQueryMatches(item, query) {
    if (!query) {
      return true;
    }

    const haystack = [
      item.title,
      item.content,
      item.tags.join(" "),
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(query);
  }

  function filteredSavedLibraryItems() {
    const query = state.savedLibrary.query.trim().toLowerCase();
    const typeFilter = LIBRARY_TYPE_FILTERS[state.savedLibrary.type];
    const items = state.savedLibrary.items.filter((item) => {
      if (typeFilter && !typeFilter.matches(item)) {
        return false;
      }
      if (state.savedLibrary.tag) {
        const itemTagKeys = new Set(item.tags.map(libraryTagKey));
        if (!itemTagKeys.has(libraryTagKey(state.savedLibrary.tag))) {
          return false;
        }
      }
      return libraryQueryMatches(item, query);
    });

    const sorted = [...items];
    const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
    const sortMode = state.savedLibrary.sort;

    sorted.sort((left, right) => {
      if (sortMode === "favorites") {
        const favoriteDelta = Number(Boolean(right.favorite)) - Number(Boolean(left.favorite));
        if (favoriteDelta !== 0) {
          return favoriteDelta;
        }
        const updatedDelta = Date.parse(right.updated_at || "") - Date.parse(left.updated_at || "");
        if (Number.isFinite(updatedDelta) && updatedDelta !== 0) {
          return updatedDelta;
        }
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "title") {
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "practiced") {
        const practiceDelta = (right.practice_seconds || 0) - (left.practice_seconds || 0);
        if (practiceDelta !== 0) {
          return practiceDelta;
        }
        const practicedAtDelta = Date.parse(right.last_practiced_at || "") - Date.parse(left.last_practiced_at || "");
        if (Number.isFinite(practicedAtDelta) && practicedAtDelta !== 0) {
          return practicedAtDelta;
        }
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "recent") {
        const leftPracticedAt = Date.parse(left.last_practiced_at || "");
        const rightPracticedAt = Date.parse(right.last_practiced_at || "");
        const leftHasPracticeTimestamp = Number.isFinite(leftPracticedAt);
        const rightHasPracticeTimestamp = Number.isFinite(rightPracticedAt);

        if (leftHasPracticeTimestamp !== rightHasPracticeTimestamp) {
          return Number(rightHasPracticeTimestamp) - Number(leftHasPracticeTimestamp);
        }
        if (leftHasPracticeTimestamp && rightHasPracticeTimestamp && rightPracticedAt !== leftPracticedAt) {
          return rightPracticedAt - leftPracticedAt;
        }
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "newest") {
        const createdDelta = Date.parse(right.created_at || "") - Date.parse(left.created_at || "");
        if (Number.isFinite(createdDelta) && createdDelta !== 0) {
          return createdDelta;
        }
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "shortest") {
        const wordDelta = (left.word_count || 0) - (right.word_count || 0);
        if (wordDelta !== 0) {
          return wordDelta;
        }
        return collator.compare(left.title, right.title);
      }
      if (sortMode === "longest") {
        const wordDelta = (right.word_count || 0) - (left.word_count || 0);
        if (wordDelta !== 0) {
          return wordDelta;
        }
        return collator.compare(left.title, right.title);
      }

      return collator.compare(left.title, right.title);
    });

    return sorted;
  }

  function formatSavedLibraryTimestamp(value) {
    if (!value) {
      return "";
    }

    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return "";
    }

    return new Intl.DateTimeFormat(undefined, {
      month: "short",
      day: "numeric",
    }).format(parsed);
  }

  function formatSavedLibraryPracticeDuration(seconds) {
    const totalSeconds = Math.max(0, Math.round(Number(seconds) || 0));
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const remainder = totalSeconds % 60;

    if (hours > 0) {
      return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
    }

    if (minutes > 0) {
      return `${minutes}m`;
    }

    return totalSeconds > 0 ? `${remainder}s` : "";
  }

  function renderSavedLibraryList() {
    try {
      renderSavedLibraryListItems();
    } finally {
      syncSavedPreviewEmptyState();
    }
  }

  function renderSavedLibraryListItems() {
    syncSavedLibraryFilterOptions();
    if (!(savedLibraryList instanceof HTMLElement)) {
      return;
    }
    savedLibraryList.innerHTML = "";

    if (state.savedLibrary.disabled) {
      const copy = root.createElement("p");
      copy.className = "saved-library-empty";
      copy.textContent = "Library unavailable.";
      savedLibraryList.append(copy);
      scheduleSavedLibraryLayoutUpdate();
      return;
    }

    if (!state.savedLibrary.items.length) {
      const copy = root.createElement("p");
      copy.className = "saved-library-empty";
      copy.textContent = "No texts in your library yet.";
      savedLibraryList.append(copy);
      scheduleSavedLibraryLayoutUpdate();
      return;
    }

    const visibleItems = filteredSavedLibraryItems();
    const selectedSlug = currentSavedLibrarySelection();
    const selectedVisible = visibleItems.some((item) => item.slug === selectedSlug);
    if (selectedSlug && !selectedVisible) {
      state.savedLibrary.selectedSlug = "";
      clearSavedPreview();
    }

    if (!visibleItems.length) {
      const copy = root.createElement("p");
      copy.className = "saved-library-empty";
      copy.textContent = "No library texts match the current filters.";
      savedLibraryList.append(copy);
      scheduleSavedLibraryLayoutUpdate();
      return;
    }

    for (const item of visibleItems) {
      const card = root.createElement("article");
      card.className = "saved-library-item";
      card.dataset.savedSlug = item.slug;
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-label", `Open ${item.title}`);
      if (item.slug === currentSavedLibrarySelection()) {
        card.classList.add("active");
      }

      const head = root.createElement("div");
      head.className = "saved-library-head";

      const titleGroup = root.createElement("div");
      titleGroup.className = "saved-library-title-group";

      const title = root.createElement("strong");
      title.className = "saved-library-title";
      title.textContent = item.title;

      const wordCount = Math.max(0, Number(item.word_count) || 0);
      const wordCountBadge = root.createElement("span");
      wordCountBadge.className = "saved-library-count";
      const wordCountText = root.createElement("span");
      wordCountText.className = "saved-library-word-count";
      wordCountText.textContent = `${wordCount} word${wordCount === 1 ? "" : "s"}`;
      wordCountBadge.append(wordCountText);
      const pendingCount = Math.max(0, Number(item.pending_meaning_count) || 0);
      if (pendingCount > 0) {
        const pendingBadge = root.createElement("span");
        pendingBadge.className = "saved-library-pending-meanings";
        pendingBadge.textContent = `⚑ ${pendingCount} meaning${pendingCount === 1 ? "" : "s"} pending`;
        wordCountBadge.append(pendingBadge);
      }

      const mediaBadge = createSavedAudioModeBadge(item);

      titleGroup.append(title);
      if (wordCount > 0 || pendingCount > 0) {
        titleGroup.append(wordCountBadge);
      }

      const favoriteButton = root.createElement("button");
      favoriteButton.type = "button";
      favoriteButton.className = `saved-library-favorite${item.favorite ? " active" : ""}`;
      favoriteButton.dataset.action = "toggle-saved-favorite";
      favoriteButton.dataset.savedSlug = item.slug;
      favoriteButton.setAttribute("aria-pressed", item.favorite ? "true" : "false");
      favoriteButton.setAttribute("aria-label", item.favorite ? "Remove favorite" : "Add favorite");
      favoriteButton.title = item.favorite ? "Remove favorite" : "Add favorite";
      favoriteButton.innerHTML = savedFavoriteIcon;
      favoriteButton.disabled = state.savedPreviewEdit.editing || state.savedPreviewEdit.saving;

      const headSide = root.createElement("div");
      headSide.className = "saved-library-head-side";
      headSide.append(favoriteButton);

      head.append(titleGroup, headSide);
      card.append(head);

      const chips = root.createElement("div");
      chips.className = "saved-library-chips";

      for (const tag of item.tags.slice(0, 4)) {
        const tagChip = root.createElement("span");
        tagChip.className = "saved-library-chip";
        tagChip.textContent = tag;
        chips.append(tagChip);
      }

      if (chips.childElementCount) {
        card.append(chips);
      }

      const meta = root.createElement("p");
      meta.className = "saved-library-meta";
      const metaParts = [];
      const practiceDuration = formatSavedLibraryPracticeDuration(item.practice_seconds);
      if (practiceDuration) {
        metaParts.push(`Practiced ${practiceDuration}`);
        const practicedAt = formatSavedLibraryTimestamp(item.last_practiced_at);
        if (practicedAt) {
          metaParts.push(`Last practiced ${practicedAt}`);
        }
      }
      if (!metaParts.length) {
        metaParts.push("Not practiced yet");
      }
      meta.textContent = metaParts.join(" • ");

      const footer = root.createElement("div");
      footer.className = "saved-library-footer";
      footer.append(meta, mediaBadge);
      card.append(footer);

      savedLibraryList.append(card);
    }

    scheduleSavedLibraryLayoutUpdate();
  }

  // What the preview frame says when it has no text to show. It says nothing
  // before the list has loaded, for an unavailable library, or when the
  // selected text failed to load: the status line explains those.
  function savedPreviewEmptyContent() {
    if (!state.savedLibrary.loaded || state.savedLibrary.disabled || currentSavedLibrarySelection()) {
      return null;
    }
    if (!state.savedLibrary.items.length) {
      return {
        heading: "Your library is empty",
        text: "Create your first text to start practicing.",
        create: true,
        fullWidth: true,
      };
    }
    if (!filteredSavedLibraryItems().length) {
      return { heading: "No matching texts", text: activeFilterSummary(), clearFilters: true, fullWidth: true };
    }
    return { heading: "Choose a text", text: "Select a text from your library to preview it here." };
  }

  // With no text to show, the empty state takes the frame's place, as in
  // Practice. While a text loads, the frame stays so the column does not
  // jump. The list calls this too, since a search or filter change can leave
  // nothing selected.
  function syncSavedPreviewEmptyState() {
    if (!(savedPreviewSection instanceof HTMLElement)) {
      return;
    }
    const activeItem = activeSavedPreviewItem();
    const editing = Boolean(activeItem && state.savedPreviewEdit.editing);
    const showFrame = Boolean(activeItem) || state.savedPreview.loading;
    savedPreviewSection.hidden = editing || !showFrame;
    if (!(savedPreviewEmpty instanceof HTMLElement)) {
      return;
    }
    const content = showFrame ? null : savedPreviewEmptyContent();
    savedPreviewEmpty.hidden = !content;
    // With no texts to list, the empty state takes the whole width instead
    // of sitting beside a list column that only says the same thing.
    savedPreviewEmpty.closest(".saved-browser-layout")?.classList.toggle("is-list-empty", Boolean(content?.fullWidth));
    if (!content) {
      return;
    }
    if (savedPreviewEmptyHeading instanceof HTMLElement) {
      savedPreviewEmptyHeading.textContent = content.heading;
    }
    if (savedPreviewEmptyText instanceof HTMLElement) {
      savedPreviewEmptyText.textContent = content.text;
    }
    const createButton = savedPreviewEmpty.querySelector("#savedPreviewCreateButton");
    if (createButton instanceof HTMLElement) {
      createButton.hidden = !content.create;
    }
    const clearButton = savedPreviewEmpty.querySelector("#savedPreviewClearFiltersButton");
    if (clearButton instanceof HTMLElement) {
      clearButton.hidden = !content.clearFilters;
    }
  }

  // Names what is hiding every text: "No conversations tagged “A1” match “Zug”."
  function activeFilterSummary() {
    const { query, tag, type } = state.savedLibrary;
    const what = LIBRARY_TYPE_FILTERS[type]?.plural || "texts";
    const tagged = tag ? ` tagged “${tag}”` : "";
    const search = query.trim();
    return search ? `No ${what}${tagged} match “${search}”.` : `No ${what}${tagged}.`;
  }

  function clearSavedLibraryFilters() {
    state.savedLibrary.query = "";
    state.savedLibrary.tag = "";
    state.savedLibrary.type = "";
    renderSavedLibraryList();
  }

  function renderSavedPreview() {
    const activeItem = activeSavedPreviewItem();
    const message = normalizeUiText(state.savedPreview.message);
    const editing = Boolean(activeItem && state.savedPreviewEdit.editing);
    const previewDisabled = !activeItem || state.savedPreview.loading || state.savedLibrary.disabled;

    syncSavedLibraryControls();
    syncSetupViewButtons();
    savedPreviewStatus.textContent = message;
    savedPreviewStatus.hidden = !message;
    savedPreviewStatus.classList.toggle(
      "is-error",
      Boolean(message) && state.savedPreview.message === state.savedPreview.errorMessage,
    );
    syncSavedPreviewEmptyState();
    if (savedPreviewEditSection instanceof HTMLElement) {
      savedPreviewEditSection.hidden = !activeItem || !editing;
    }
    if (savedPreviewActions instanceof HTMLElement) {
      savedPreviewActions.hidden = editing;
    }
    const activeItemHasAudio = activeItem ? savedItemHasAudio(activeItem) : false;
    const activeItemIsTimedImport = activeItem ? savedItemIsTimedTranscriptSource(activeItem) : false;
    loadSavedButton.disabled = previewDisabled || !activeItemHasAudio;
    if (activeItemIsTimedImport) {
      loadSavedButton.disabled = true;
    }
    loadSavedButton.title = activeItemIsTimedImport
      ? "Timed transcript imports are available in Speech mode only"
      : (activeItem && !activeItemHasAudio
      ? "No audio available for this text"
      : "Open in Repeat mode");
    loadSavedButton.setAttribute("aria-label", loadSavedButton.title);
    // Texts that cannot open in Repeat mode offer only the Speech button.
    loadSavedButton.hidden = Boolean(activeItem) && (activeItemIsTimedImport || !activeItemHasAudio);
    if (openSavedSpeechButton instanceof HTMLButtonElement) {
      openSavedSpeechButton.disabled = previewDisabled;
      openSavedSpeechButton.hidden = !activeItem;
      openSavedSpeechButton.title = "Open in Speech mode";
      openSavedSpeechButton.setAttribute("aria-label", "Open in Speech mode");
    }
    if (deleteSavedButton instanceof HTMLButtonElement) {
      deleteSavedButton.hidden = !activeItem;
      deleteSavedButton.disabled = previewDisabled
        || state.deleteDialog.pending;
    }
    if (editSavedButton instanceof HTMLButtonElement) {
      editSavedButton.disabled = previewDisabled || state.savedPreviewEdit.saving;
      editSavedButton.hidden = !activeItem;
    }
    if (backSavedPreviewButton instanceof HTMLButtonElement) {
      backSavedPreviewButton.disabled = !editing || state.savedPreviewEdit.saving;
    }
    if (savedPreviewTitleInput instanceof HTMLInputElement) {
      savedPreviewTitleInput.disabled = !editing || state.savedPreviewEdit.saving || state.savedLibrary.disabled;
      savedPreviewTitleInput.value = editing ? state.savedPreviewEdit.title : "";
    }
    if (savedPreviewSourceInput instanceof HTMLInputElement) {
      savedPreviewSourceInput.disabled = !editing || state.savedPreviewEdit.saving || state.savedLibrary.disabled;
      savedPreviewSourceInput.value = editing ? state.savedPreviewEdit.source : "";
    }
    syncSavedPreviewSaveButtonState();

    if (!activeItem) {
      if (savedPreviewSourceButtonWrap instanceof HTMLElement) {
        savedPreviewSourceButtonWrap.hidden = true;
        savedPreviewSourceButtonWrap.title = "";
      }
      if (savedPreviewSourceButton instanceof HTMLButtonElement) {
        savedPreviewSourceButton.disabled = true;
        savedPreviewSourceButton.dataset.href = "";
        savedPreviewSourceButton.title = "";
        savedPreviewSourceButton.setAttribute("aria-label", "Open source");
      }
      syncSavedPreviewSourceBubble("", "");
      savedPreviewTitle.textContent = "";
      savedPreviewText.classList.remove("is-conversation");
      savedPreviewText.textContent = "";
      renderTagEditor("saved-preview");
      scheduleSavedLibraryLayoutUpdate();
      return;
    }

    const source = normalizeSourceText(activeItem.source);
    const youtubeUrl = normalizeSourceText(activeItem.youtube_url);
    const sourceLabel = source || youtubeUrl;
    const sourceUrlHref = sourceLinkHref(source);
    const youtubeUrlHref = sourceLinkHref(youtubeUrl);
    const useYouTubeFallback = !source
      || (savedItemIsYouTubeSource(activeItem) && !sourceUrlHref && sourceLooksLikeYouTubeUrl(source));
    const sourceHref = sourceUrlHref || (useYouTubeFallback ? youtubeUrlHref : "");
    savedPreviewTitle.textContent = activeItem.title || "Untitled text";
    renderSavedPreviewContent(activeItem);
    if (savedPreviewSourceButtonWrap instanceof HTMLElement) {
      savedPreviewSourceButtonWrap.hidden = !sourceLabel;
      savedPreviewSourceButtonWrap.title = sourceLabel;
    }
    if (savedPreviewSourceButton instanceof HTMLButtonElement) {
      // A plain-text source stays enabled so it reads as a button; hovering shows the text.
      savedPreviewSourceButton.disabled = previewDisabled || !sourceLabel;
      savedPreviewSourceButton.dataset.href = sourceHref;
      savedPreviewSourceButton.title = sourceLabel;
      savedPreviewSourceButton.setAttribute("aria-label", sourceHref ? "Open source link" : `Source: ${sourceLabel}`);
    }
    syncSavedPreviewSourceBubble(!previewDisabled && !sourceHref ? sourceLabel : "", activeItem.slug);
    if (editing) {
      renderTagEditor("saved-preview");
    }
    scheduleSavedLibraryLayoutUpdate();
  }

  // Plain-text sources have no URL to open. Their text shows in a bubble that works as the
  // hover tooltip and stays open after a click; no native title, so it never shows twice.
  function syncSavedPreviewSourceBubble(text, itemKey) {
    const bubbleText = normalizeSourceText(text);
    const bubbleKey = String(itemKey || "");
    if (bubbleText !== savedPreviewSourceBubbleText || bubbleKey !== savedPreviewSourceBubbleKey) {
      savedPreviewSourceBubbleOpen = false;
      savedPreviewSourceBubbleHoverSuppressed = false;
    }
    savedPreviewSourceBubbleText = bubbleText;
    savedPreviewSourceBubbleKey = bubbleKey;
    renderSavedPreviewSourceBubble();
  }

  function savedPreviewSourceBubbleVisible() {
    return Boolean(savedPreviewSourceBubbleText) && (
      savedPreviewSourceBubbleOpen
      || (savedPreviewSourceBubbleHover && !savedPreviewSourceBubbleHoverSuppressed)
    );
  }

  function renderSavedPreviewSourceBubble() {
    const open = savedPreviewSourceBubbleOpen && Boolean(savedPreviewSourceBubbleText);
    const visible = savedPreviewSourceBubbleVisible();
    if (savedPreviewSourceBubble instanceof HTMLElement) {
      savedPreviewSourceBubble.textContent = visible ? savedPreviewSourceBubbleText : "";
      savedPreviewSourceBubble.hidden = !visible;
    }
    if (savedPreviewSourceButton instanceof HTMLButtonElement) {
      if (savedPreviewSourceBubbleText) {
        savedPreviewSourceButton.setAttribute("aria-expanded", open ? "true" : "false");
        savedPreviewSourceButton.title = "";
        if (savedPreviewSourceButtonWrap instanceof HTMLElement) {
          savedPreviewSourceButtonWrap.title = "";
        }
      } else if (typeof savedPreviewSourceButton.removeAttribute === "function") {
        savedPreviewSourceButton.removeAttribute("aria-expanded");
      }
    }
  }

  function setSavedPreviewSourceBubbleOpen(open) {
    const nextOpen = Boolean(open) && Boolean(savedPreviewSourceBubbleText);
    savedPreviewSourceBubbleOpen = nextOpen;
    // Closing hides the bubble even under the pointer, until the pointer leaves.
    savedPreviewSourceBubbleHoverSuppressed = !nextOpen && savedPreviewSourceBubbleHover;
    renderSavedPreviewSourceBubble();
  }

  function setSavedPreviewSourceBubbleHover(hover) {
    savedPreviewSourceBubbleHover = Boolean(hover);
    savedPreviewSourceBubbleHoverSuppressed = false;
    renderSavedPreviewSourceBubble();
  }

  function savedPreviewSourceIsVisible() {
    if (!(savedPreviewSourceButtonWrap instanceof HTMLElement) || savedPreviewSourceButtonWrap.hidden) {
      return false;
    }
    // A hidden Library view or preview leaves the wrap without layout boxes.
    return typeof savedPreviewSourceButtonWrap.getClientRects !== "function"
      || savedPreviewSourceButtonWrap.getClientRects().length > 0;
  }

  function targetInsideSavedPreviewSource(target) {
    return savedPreviewSourceButtonWrap instanceof HTMLElement
      && target instanceof Node
      && savedPreviewSourceButtonWrap.contains(target);
  }

  function renderDeleteSavedDialog() {
    if (!(deleteSavedDialogTitle instanceof HTMLElement) || !(deleteSavedDialogText instanceof HTMLElement)) {
      return;
    }

    deleteSavedDialogTitle.textContent = "Delete this text?";
    deleteSavedDialogText.textContent = deleteDialogTextForItem(
      state.deleteDialog.title,
      state.deleteDialog.audioCount,
    );

    if (deleteSavedDialogStatus instanceof HTMLElement) {
      const status = normalizeUiText(state.deleteDialog.status);
      deleteSavedDialogStatus.textContent = status;
      deleteSavedDialogStatus.hidden = !status;
    }

    if (cancelDeleteSavedButton instanceof HTMLButtonElement) {
      cancelDeleteSavedButton.disabled = state.deleteDialog.pending;
    }

    if (confirmDeleteSavedButton instanceof HTMLButtonElement) {
      confirmDeleteSavedButton.disabled = state.deleteDialog.pending || !state.deleteDialog.slug;
      confirmDeleteSavedButton.classList.toggle("button-loading", state.deleteDialog.pending);
      confirmDeleteSavedButton.textContent = state.deleteDialog.pending
        ? "Deleting"
        : "Delete";
    }
  }

  function clearSavedPreviewMessageTimer() {
    if (!savedPreviewMessageTimer) {
      return;
    }

    (viewport.clearTimeout || globalThis.clearTimeout)(savedPreviewMessageTimer);
    savedPreviewMessageTimer = null;
  }

  function scheduleSavedPreviewMessageClear(message) {
    clearSavedPreviewMessageTimer();
    savedPreviewMessageTimer = (viewport.setTimeout || globalThis.setTimeout)(() => {
      savedPreviewMessageTimer = null;
      if (state.savedPreview.message !== message) {
        return;
      }
      state.savedPreview.message = "";
      renderSavedPreview();
    }, 3000);
  }

  function clearSavedPreview({ preserveMessage = false } = {}) {
    if (!preserveMessage) {
      clearSavedPreviewMessageTimer();
    }
    resetSavedPreviewEditState();
    state.savedPreview.item = null;
    state.savedPreview.loading = false;
    state.savedPreview.requestId += 1;
    if (!preserveMessage) {
      state.savedPreview.message = "";
    }
    renderSavedPreview();
  }

  function setSavedPreviewItem(item, { message = "" } = {}) {
    clearSavedPreviewMessageTimer();
    resetSavedPreviewEditState();
    state.savedPreview.item = normalizeSavedPreviewItem(item);
    state.savedPreview.loading = false;
    state.savedPreview.message = message;
    renderSavedPreview();
  }

  function focusDeleteDialogPrimaryAction() {
    viewport.requestAnimationFrame(() => {
      if (cancelDeleteSavedButton instanceof HTMLButtonElement && !cancelDeleteSavedButton.disabled) {
        cancelDeleteSavedButton.focus();
      }
    });
  }

  function closeDeleteSavedDialog({ restoreFocus = true } = {}) {
    const returnFocusTarget = restoreFocus ? state.deleteDialog.returnFocus : null;
    state.deleteDialog.open = false;
    state.deleteDialog.pending = false;
    state.deleteDialog.slug = "";
    state.deleteDialog.title = "";
    state.deleteDialog.audioCount = 0;
    state.deleteDialog.status = "";
    state.deleteDialog.returnFocus = null;
    renderDeleteSavedDialog();

    if (supportsDeleteDialogElement() && deleteSavedDialog.open) {
      deleteSavedDialog.close();
    }

    if (!(returnFocusTarget instanceof HTMLElement)) {
      return;
    }

    viewport.requestAnimationFrame(() => {
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden) {
        return;
      }
      if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function openDeleteSavedDialog() {
    const activeItem = savedPreviewMatchesSelection() ? state.savedPreview.item : null;
    if (!activeItem || state.savedPreview.loading || state.savedLibrary.disabled) {
      return;
    }

    state.deleteDialog.open = true;
    state.deleteDialog.pending = false;
    state.deleteDialog.slug = activeItem.slug;
    state.deleteDialog.title = activeItem.title || "Untitled text";
    state.deleteDialog.audioCount = savedItemAudioUrls(activeItem).length;
    state.deleteDialog.status = "";
    state.deleteDialog.returnFocus = deleteSavedButton instanceof HTMLButtonElement
      ? deleteSavedButton
      : savedSearchInput;

    if (!supportsDeleteDialogElement()) {
      const confirmed = viewport.confirm(
        deleteDialogTextForItem(state.deleteDialog.title, state.deleteDialog.audioCount),
      );
      if (!confirmed) {
        closeDeleteSavedDialog();
        return;
      }
      void confirmDeleteSavedItem();
      return;
    }

    renderDeleteSavedDialog();

    if (!deleteSavedDialog.open) {
      deleteSavedDialog.showModal();
      focusDeleteDialogPrimaryAction();
      return;
    }

    focusDeleteDialogPrimaryAction();
  }

  async function confirmDeleteSavedItem() {
    const slug = String(state.deleteDialog.slug || "").trim();
    if (!slug || state.deleteDialog.pending) {
      return;
    }

    const deletedTitle = state.deleteDialog.title;
    const relatedAudioCount = state.deleteDialog.audioCount;
    state.deleteDialog.pending = true;
    state.deleteDialog.status = "";
    renderDeleteSavedDialog();

    let payload;
    try {
      payload = await api.deleteLibraryItem(slug);
    } catch (error) {
      state.deleteDialog.pending = false;
      state.deleteDialog.status = error?.message || String(error);
      renderDeleteSavedDialog();
      return;
    }

    const successMessage = deleteSuccessMessage(
      deletedTitle,
      relatedAudioCount,
      Math.max(0, Number(payload?.deleted_audio_count) || 0),
    );
    const deletedCurrentPractice = state.currentItem?.slug === slug;

    closeDeleteSavedDialog({ restoreFocus: false });
    state.savedLibrary.selectedSlug = "";
    clearSavedPreview({ preserveMessage: true });
    state.savedLibrary.items = state.savedLibrary.items.filter((item) => item.slug !== slug);
    renderSavedLibraryList();

    if (deletedCurrentPractice) {
      resetLoadedPracticeItem("This text was deleted from the library.");
    }

    try {
      await refreshLibrary();
    } catch (error) {
      state.savedPreview.message = `${successMessage} ${normalizeUiText(error?.message || "Could not refresh the library.")}`.trim();
      state.savedPreview.errorMessage = state.savedPreview.message;
      renderSavedPreview();
      return;
    }

    state.savedPreview.message = successMessage;
    renderSavedPreview();
    scheduleSavedPreviewMessageClear(successMessage);

    viewport.requestAnimationFrame(() => {
      if (savedSearchInput instanceof HTMLInputElement) {
        savedSearchInput.focus();
      }
    });
  }

  async function saveSavedPreviewMetadata() {
    const activeItem = activeSavedPreviewItem();
    if (
      !activeItem
      || !state.savedPreviewEdit.editing
      || state.savedPreviewEdit.saving
      || state.savedLibrary.disabled
    ) {
      return;
    }

    const requestedTitle = normalizeEditableTitle(state.savedPreviewEdit.title);
    if (!requestedTitle) {
      state.savedPreview.message = "Add a title first.";
      state.savedPreview.errorMessage = state.savedPreview.message;
      renderSavedPreview();
      return;
    }

    if (!savedPreviewEditHasChanges()) {
      resetSavedPreviewEditState();
      renderSavedLibraryList();
      renderSavedPreview();
      return;
    }

    state.savedPreviewEdit.tags = savedPreviewEditTags();
    clearSavedPreviewTagInput();
    state.savedPreviewEdit.saving = true;
    state.savedPreview.message = "";
    renderSavedLibraryList();
    renderSavedPreview();

    let updatedItem;
    try {
      updatedItem = normalizeSavedPreviewItem(
        await api.updateLibraryItem({
          slug: activeItem.slug,
          title: requestedTitle,
          source: normalizeSourceText(state.savedPreviewEdit.source),
          tags: state.savedPreviewEdit.tags,
        }),
      );
    } catch (error) {
      state.savedPreviewEdit.saving = false;
      state.savedPreview.message = error?.message || "Could not update details.";
      state.savedPreview.errorMessage = state.savedPreview.message;
      renderSavedLibraryList();
      renderSavedPreview();
      return;
    }

    resetSavedPreviewEditState();
    state.savedPreview.item = updatedItem;
    state.savedPreview.message = savedPreviewMetadataSuccessMessage();
    updateSavedLibraryItemMeta(activeItem.slug, updatedItem);

    if (state.currentItem?.slug === activeItem.slug) {
      state.currentItem = {
        ...state.currentItem,
        title: updatedItem.title,
        source: updatedItem.source,
        tags: updatedItem.tags,
        updated_at: updatedItem.updated_at,
      };
    }

    if (currentSavedLibrarySelection() !== activeItem.slug) {
      state.savedPreview.item = null;
    }

    renderSavedPreview();
  }

  function updateSavedLibraryItemMeta(slug, updates) {
    if (!slug) {
      return;
    }

    if (state.practiceSourceItem?.slug === slug) {
      state.practiceSourceItem = {
        ...state.practiceSourceItem,
        ...updates,
      };
    }

    const index = state.savedLibrary.items.findIndex((item) => item.slug === slug);
    if (index === -1) {
      return;
    }

    state.savedLibrary.items.splice(index, 1, {
      ...state.savedLibrary.items[index],
      ...updates,
    });
    renderSavedLibraryList();
  }

  async function refreshLibrary({ selectFirst = false } = {}) {
    const payload = await api.listLibraryItems();
    state.savedLibrary.items = Array.isArray(payload.items)
      ? normalizeSavedLibraryItems(payload.items)
      : [];
    state.savedLibrary.disabled = false;
    state.savedLibrary.loaded = true;
    setCreateTags(state.createTags);

    const selectedSlug = currentSavedLibrarySelection();
    if (selectedSlug && !state.savedLibrary.items.some((item) => item.slug === selectedSlug)) {
      state.savedLibrary.selectedSlug = "";
      clearSavedPreview();
    }

    if (selectFirst && !currentSavedLibrarySelection()) {
      const [firstVisibleItem] = filteredSavedLibraryItems();
      if (firstVisibleItem?.slug) {
        await previewSavedItem(firstVisibleItem.slug);
        return;
      }
    }

    renderSavedLibraryList();
    renderSavedPreview();
  }

  async function requestSavedPreviewSelection(slug, returnFocus = null) {
    const nextSlug = String(slug || "").trim();
    if (!nextSlug) {
      return;
    }

    if (state.savedPreviewEdit.editing && nextSlug !== currentSavedLibrarySelection()) {
      openSavedPreviewDiscardDialog({ requestedSlug: nextSlug, returnFocus });
      return;
    }

    await previewSavedItem(nextSlug);
  }

  async function previewSavedItem(slug) {
    if (!slug) {
      state.savedLibrary.selectedSlug = "";
      renderSavedLibraryList();
      clearSavedPreview();
      return;
    }

    if (slug === currentSavedLibrarySelection() && savedPreviewMatchesSelection()) {
      renderSavedLibraryList();
      renderSavedPreview();
      return;
    }

    state.savedLibrary.selectedSlug = slug;
    renderSavedLibraryList();

    const requestId = state.savedPreview.requestId + 1;
    state.savedPreview.requestId = requestId;
    state.savedPreview.loading = true;
    state.savedPreview.message = "Loading library text…";
    state.savedPreview.item = null;
    renderSavedPreview();

    try {
      const item = await api.loadLibraryItem(slug);
      if (requestId !== state.savedPreview.requestId || currentSavedLibrarySelection() !== slug) {
        return;
      }
      setSavedPreviewItem(item);
    } catch (error) {
      if (requestId !== state.savedPreview.requestId || currentSavedLibrarySelection() !== slug) {
        return;
      }
      state.savedPreview.loading = false;
      state.savedPreview.item = null;
      state.savedPreview.message = error?.message || String(error);
      state.savedPreview.errorMessage = state.savedPreview.message;
      renderSavedPreview();
    }
  }

  function loadPreviewedItemIntoPractice() {
    if (!savedPreviewMatchesSelection() || !state.savedPreview.item || state.savedPreview.loading) {
      return;
    }

    if (!savedItemHasAudio(state.savedPreview.item)) {
      state.savedPreview.message = "No audio available for this text.";
      renderSavedPreview();
      return;
    }

    loadItemIntoPractice(state.savedPreview.item);
    setActiveTab("practice");
  }

  function loadPreviewedItemIntoSpeechPractice() {
    if (!savedPreviewMatchesSelection() || !state.savedPreview.item || state.savedPreview.loading) {
      return;
    }

    loadItemIntoPractice(state.savedPreview.item, { sessionType: "speech" });
    setActiveTab("practice");
  }

  function setSavedPreviewEditTags(tags) {
    state.savedPreviewEdit.tags = canonicalizeLibraryTags(tags);
    renderSavedPreview();
  }

  // Takes a pick from the filter menu: "All texts" clears both filters, a
  // type or a tag replaces its own kind and keeps the other, and the one
  // already chosen turns off.
  function setSavedLibraryFilterTag(value) {
    const text = String(value || "");
    if (!text) {
      state.savedLibrary.type = "";
      state.savedLibrary.tag = "";
    } else if (text.startsWith(LIBRARY_TYPE_FILTER_PREFIX)) {
      const type = text.slice(LIBRARY_TYPE_FILTER_PREFIX.length);
      state.savedLibrary.type = Object.hasOwn(LIBRARY_TYPE_FILTERS, type) && type !== state.savedLibrary.type ? type : "";
    } else {
      const label = text.startsWith(LIBRARY_TAG_FILTER_PREFIX) ? text.slice(LIBRARY_TAG_FILTER_PREFIX.length) : text;
      const tag = canonicalizeLibraryTags([label])[0] || "";
      state.savedLibrary.tag = libraryTagKey(tag) === libraryTagKey(state.savedLibrary.tag) ? "" : tag;
    }
    renderSavedLibraryList();
  }

  async function toggleSavedFavorite(slug) {
    const item = state.savedLibrary.items.find((entry) => entry.slug === slug);
    if (!item) {
      return;
    }

    try {
      const updatedItem = normalizeSavedPreviewItem(
        await api.updateLibraryItem({
          slug,
          favorite: !item.favorite,
        }),
      );
      updateSavedLibraryItemMeta(slug, updatedItem);
      if (state.savedPreview.item?.slug === slug) {
        state.savedPreview.item = updatedItem;
        renderSavedPreview();
      }
      if (state.currentItem?.slug === slug) {
        state.currentItem = {
          ...state.currentItem,
          favorite: updatedItem.favorite,
          updated_at: updatedItem.updated_at,
        };
      }
    } catch (error) {
      state.savedPreview.message = error?.message || "Could not update favorite.";
      state.savedPreview.errorMessage = state.savedPreview.message;
      renderSavedPreview();
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (savedPreviewTagsInput instanceof HTMLInputElement) {
      savedPreviewTagsInput.addEventListener("input", () => {
        syncTagAddButtonState(
          savedPreviewTagsInput,
          savedPreviewAddTagButton,
          state.savedPreviewEdit.saving || state.savedLibrary.disabled,
        );
        syncSavedPreviewSaveButtonState();
      });
      savedPreviewTagsInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== ",") {
          return;
        }
        event.preventDefault();
        addTagToEditor("saved-preview", { preferSuggestion: event.key === "Enter" });
      });
    }

    if (savedPreviewAddTagButton instanceof HTMLButtonElement) {
      savedPreviewAddTagButton.addEventListener("click", () => {
        addTagToEditor("saved-preview");
      });
    }

    if (savedSearchInput instanceof HTMLInputElement) {
      savedSearchInput.addEventListener("input", () => {
        state.savedLibrary.query = savedSearchInput.value;
        renderSavedLibraryList();
      });
    }

    if (savedSearchInput instanceof HTMLInputElement && savedSearchClearButton instanceof HTMLButtonElement) {
      savedSearchClearButton.addEventListener("click", () => {
        savedSearchInput.value = "";
        savedSearchInput.dispatchEvent(new Event("input", { bubbles: true }));
        savedSearchInput.focus();
      });
    }

    for (const config of savedLibraryMenuConfigs()) {
      config.button.addEventListener("click", () => {
        toggleSavedLibraryMenu(config);
      });
      config.button.addEventListener("keydown", (event) => {
        handleSavedLibraryMenuButtonKeydown(config, event);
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
        selectSavedLibraryMenuOption(config, option.dataset.selectValue || "");
      });
      config.menu.addEventListener("keydown", (event) => {
        handleSavedLibraryMenuKeydown(config, event);
      });
    }

    root.addEventListener("click", (event) => {
      if (!targetInsideSavedLibraryMenu(event.target)) {
        closeSavedLibraryMenus();
      }
    });
    root.addEventListener("focusin", (event) => {
      if (!targetInsideSavedLibraryMenu(event.target)) {
        closeSavedLibraryMenus();
      }
    });
    syncSavedLibraryMenuControls();

    root.querySelector?.("#savedPreviewClearFiltersButton")?.addEventListener("click", clearSavedLibraryFilters);

    if (savedTagPicker instanceof HTMLSelectElement) {
      savedTagPicker.addEventListener("change", () => {
        setSavedLibraryFilterTag(savedTagPicker.value);
      });
    }

    if (savedSortSelect instanceof HTMLSelectElement) {
      savedSortSelect.addEventListener("change", () => {
        state.savedLibrary.sort = savedSortSelect.value;
        renderSavedLibraryList();
      });
    }

    if (savedPreviewTagsList instanceof HTMLElement) {
      savedPreviewTagsList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        const button = target.closest("[data-action='remove-saved-preview-tag']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        removeTagFromEditor("saved-preview", button.dataset.tagIndex);
      });
    }

    if (savedLibraryList instanceof HTMLElement) {
      savedLibraryList.addEventListener("click", async (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }

        const favoriteButton = target.closest("[data-action='toggle-saved-favorite']");
        if (favoriteButton instanceof HTMLButtonElement) {
          if (state.savedPreviewEdit.editing || state.savedPreviewEdit.saving) {
            return;
          }

          const slug = String(favoriteButton.dataset.savedSlug || "").trim();
          if (!slug) {
            return;
          }

          await toggleSavedFavorite(slug);
          return;
        }

        const button = target.closest("[data-saved-slug]");
        if (!(button instanceof HTMLElement)) {
          return;
        }

        const slug = String(button.dataset.savedSlug || "").trim();
        if (!slug) {
          return;
        }

        await requestSavedPreviewSelection(slug, button);
      });

      savedLibraryList.addEventListener("keydown", async (event) => {
        const target = event.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        if (event.key !== "Enter" && event.key !== " ") {
          return;
        }
        if (target.closest("[data-action='toggle-saved-favorite']")) {
          return;
        }
        const item = target.closest("[data-saved-slug]");
        if (!(item instanceof HTMLElement)) {
          return;
        }
        event.preventDefault();
        const slug = String(item.dataset.savedSlug || "").trim();
        if (!slug) {
          return;
        }
        await requestSavedPreviewSelection(slug, item);
      });
    }

    if (editSavedButton instanceof HTMLButtonElement) {
      editSavedButton.addEventListener("click", openSavedPreviewEditMode);
    }

    if (savedPreviewSourceButton instanceof HTMLButtonElement) {
      savedPreviewSourceButton.addEventListener("click", () => {
        if (savedPreviewSourceButton.disabled) {
          return;
        }

        const sourceHref = String(savedPreviewSourceButton.dataset.href || "").trim();
        if (!sourceHref) {
          setSavedPreviewSourceBubbleOpen(!savedPreviewSourceBubbleOpen);
          return;
        }

        viewport.open(sourceHref, "_blank", "noopener,noreferrer");
      });
    }

    if (savedPreviewSourceButtonWrap instanceof HTMLElement) {
      savedPreviewSourceButtonWrap.addEventListener("pointerenter", (event) => {
        if (event.pointerType === "mouse") {
          setSavedPreviewSourceBubbleHover(true);
        }
      });
      savedPreviewSourceButtonWrap.addEventListener("pointerleave", () => {
        setSavedPreviewSourceBubbleHover(false);
      });
    }

    root.addEventListener("click", (event) => {
      if (savedPreviewSourceBubbleOpen && !targetInsideSavedPreviewSource(event.target)) {
        setSavedPreviewSourceBubbleOpen(false);
      }
    });
    root.addEventListener("focusin", (event) => {
      if (savedPreviewSourceBubbleOpen && !targetInsideSavedPreviewSource(event.target)) {
        setSavedPreviewSourceBubbleOpen(false);
      }
    });
    root.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !savedPreviewSourceBubbleVisible()) {
        return;
      }
      if (!savedPreviewSourceBubbleOpen || !savedPreviewSourceIsVisible()) {
        // A hover tooltip, or a bubble left open when the Library was left: hide it and
        // let Escape reach other handlers.
        setSavedPreviewSourceBubbleOpen(false);
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      setSavedPreviewSourceBubbleOpen(false);
      if (savedPreviewSourceButton instanceof HTMLButtonElement) {
        savedPreviewSourceButton.focus();
      }
    });

    if (backSavedPreviewButton instanceof HTMLButtonElement) {
      backSavedPreviewButton.addEventListener("click", async () => {
        await requestExitSavedPreviewEdit({ returnFocus: editSavedButton });
      });
    }

    if (saveSavedPreviewButton instanceof HTMLButtonElement) {
      saveSavedPreviewButton.addEventListener("click", async () => {
        await saveSavedPreviewMetadata();
      });
    }

    if (savedPreviewTitleInput instanceof HTMLInputElement) {
      savedPreviewTitleInput.addEventListener("input", () => {
        state.savedPreviewEdit.title = savedPreviewTitleInput.value;
        syncSavedPreviewSaveButtonState();
      });
    }

    if (savedPreviewSourceInput instanceof HTMLInputElement) {
      savedPreviewSourceInput.addEventListener("input", () => {
        state.savedPreviewEdit.source = savedPreviewSourceInput.value;
        syncSavedPreviewSaveButtonState();
      });
    }

    if (loadSavedButton instanceof HTMLButtonElement) {
      loadSavedButton.addEventListener("click", loadPreviewedItemIntoPractice);
    }

    if (openSavedSpeechButton instanceof HTMLButtonElement) {
      openSavedSpeechButton.addEventListener("click", loadPreviewedItemIntoSpeechPractice);
    }

    if (deleteSavedButton instanceof HTMLButtonElement) {
      deleteSavedButton.addEventListener("click", openDeleteSavedDialog);
    }

    if (cancelDeleteSavedButton instanceof HTMLButtonElement) {
      cancelDeleteSavedButton.addEventListener("click", () => {
        closeDeleteSavedDialog();
      });
    }

    if (confirmDeleteSavedButton instanceof HTMLButtonElement) {
      confirmDeleteSavedButton.addEventListener("click", async () => {
        await confirmDeleteSavedItem();
      });
    }

    if (cancelDiscardSavedPreviewButton instanceof HTMLButtonElement) {
      cancelDiscardSavedPreviewButton.addEventListener("click", () => {
        closeSavedPreviewDiscardDialog();
      });
    }

    if (confirmDiscardSavedPreviewButton instanceof HTMLButtonElement) {
      confirmDiscardSavedPreviewButton.addEventListener("click", async () => {
        await confirmDiscardSavedPreviewChanges();
      });
    }

    if (supportsDeleteDialogElement()) {
      deleteSavedDialog.addEventListener("cancel", (event) => {
        if (state.deleteDialog.pending) {
          event.preventDefault();
          return;
        }
        event.preventDefault();
        closeDeleteSavedDialog();
      });
      deleteSavedDialog.addEventListener("click", (event) => {
        if (state.deleteDialog.pending || event.target !== deleteSavedDialog) {
          return;
        }
        closeDeleteSavedDialog();
      });
    }

    if (supportsSavedPreviewDiscardDialogElement()) {
      discardSavedPreviewDialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        closeSavedPreviewDiscardDialog();
      });

      discardSavedPreviewDialog.addEventListener("click", (event) => {
        if (event.target !== discardSavedPreviewDialog) {
          return;
        }
        closeSavedPreviewDiscardDialog();
      });
    }
  }

  return {
    activeSavedPreviewItem,
    bindEvents,
    clearSavedPreview,
    closeDeleteSavedDialog,
    closeSavedPreviewDiscardDialog,
    confirmDeleteSavedItem,
    confirmDiscardSavedPreviewChanges,
    currentSavedLibrarySelection,
    filteredSavedLibraryItems,
    loadPreviewedItemIntoPractice,
    loadPreviewedItemIntoSpeechPractice,
    normalizeSavedLibraryItem,
    normalizeSavedLibraryItems,
    normalizeSavedPreviewItem,
    openDeleteSavedDialog,
    openSavedPreviewDiscardDialog,
    openSavedPreviewEditMode,
    previewSavedItem,
    renderDeleteSavedDialog,
    renderSavedLibraryList,
    renderSavedPreview,
    requestExitSavedPreviewEdit,
    requestSavedPreviewSelection,
    resetSavedPreviewEditState,
    refreshLibrary,
    savedItemAudioUrls,
    savedItemHasAudio,
    savedPreviewEditHasChanges,
    savedPreviewMatchesSelection,
    saveSavedPreviewMetadata,
    setSavedLibraryFilterTag,
    setSavedPreviewEditTags,
    setSavedPreviewItem,
    syncSavedLibraryControls,
    syncSavedPreviewSaveButtonState,
    updateSavedLibraryItemMeta,
  };
}
