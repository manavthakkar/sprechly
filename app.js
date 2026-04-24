const titleInput = document.querySelector("#titleInput");
const appShell = document.querySelector(".app-shell");
const setupTabButton = document.querySelector("#setupTabButton");
const practiceTabButton = document.querySelector("#practiceTabButton");
const vocabTabButton = document.querySelector("#vocabTabButton");
const statsTabButton = document.querySelector("#statsTabButton");
const setupTabPanel = document.querySelector("#setupTabPanel");
const practiceTabPanel = document.querySelector("#practiceTabPanel");
const vocabTabPanel = document.querySelector("#vocabTabPanel");
const statsTabPanel = document.querySelector("#statsTabPanel");
const practicePanel = document.querySelector(".practice-panel");
const practiceLayout = document.querySelector(".practice-layout");
const practiceReadingColumn = document.querySelector(".practice-reading-column");
const voiceSelect = document.querySelector("#voiceSelect");
const conversationToggle = document.querySelector("#conversationToggle");
const conversationDetails = document.querySelector("#conversationDetails");
const secondaryVoiceField = document.querySelector("#secondaryVoiceField");
const secondaryVoiceSelect = document.querySelector("#secondaryVoiceSelect");
const conversationHelpText = document.querySelector("#conversationHelpText");
const tagsList = document.querySelector("#tagsList");
const tagSuggestionSelect = document.querySelector("#tagSuggestionSelect");
const addSuggestedTagButton = document.querySelector("#addSuggestedTagButton");
const tagsInput = document.querySelector("#tagsInput");
const addTagButton = document.querySelector("#addTagButton");
const sourceInput = document.querySelector("#sourceInput");
const promptInput = document.querySelector("#promptInput");
const textInput = document.querySelector("#textInput");
const createPreviewPanel = document.querySelector("#createPreviewPanel");
const createPreviewSummary = document.querySelector("#createPreviewSummary");
const createPreviewUndoButton = document.querySelector("#createPreviewUndoButton");
const createPreviewStatus = document.querySelector("#createPreviewStatus");
const createPreviewList = document.querySelector("#createPreviewList");
const previewLinesButton = document.querySelector("#previewLinesButton");
const saveTextButton = document.querySelector("#saveTextButton");
const showCreateTextButton = document.querySelector("#showCreateTextButton");
const showSpeechModeButton = document.querySelector("#showSpeechModeButton");
const showLibraryButton = document.querySelector("#showLibraryButton");
const showLibraryFromSpeechButton = document.querySelector("#showLibraryFromSpeechButton");
const speechTitleInput = document.querySelector("#speechTitleInput");
const speechSourceInput = document.querySelector("#speechSourceInput");
const speechTagsList = document.querySelector("#speechTagsList");
const speechTagSuggestionSelect = document.querySelector("#speechTagSuggestionSelect");
const speechAddSuggestedTagButton = document.querySelector("#speechAddSuggestedTagButton");
const speechTagsInput = document.querySelector("#speechTagsInput");
const speechAddTagButton = document.querySelector("#speechAddTagButton");
const speechTextInput = document.querySelector("#speechTextInput");
const startSpeechButton = document.querySelector("#startSpeechButton");
const speechStatus = document.querySelector("#speechStatus");
const savedSearchInput = document.querySelector("#savedSearchInput");
const savedTagPicker = document.querySelector("#savedTagPicker");
const savedSortSelect = document.querySelector("#savedSortSelect");
const savedLibraryBrowserView = document.querySelector("#savedLibraryBrowserView");
const savedLibraryCreateView = document.querySelector("#savedLibraryCreateView");
const savedLibrarySpeechView = document.querySelector("#savedLibrarySpeechView");
const savedCreateLayout = document.querySelector("#savedCreateLayout");
const savedSpeechLayout = document.querySelector("#savedSpeechLayout");
const savedBrowserLayout = document.querySelector("#savedBrowserLayout");
const savedLibraryList = document.querySelector("#savedLibraryList");
const savedPreviewStatus = document.querySelector("#savedPreviewStatus");
const savedPreviewSection = document.querySelector("#savedPreviewSection");
const savedPreviewEditSection = document.querySelector("#savedPreviewEditSection");
const savedPreviewSourceButtonWrap = document.querySelector("#savedPreviewSourceButtonWrap");
const savedPreviewSourceButton = document.querySelector("#savedPreviewSourceButton");
const savedPreviewTitle = document.querySelector("#savedPreviewTitle");
const savedPreviewText = document.querySelector("#savedPreviewText");
const savedPreviewActions = document.querySelector("#savedPreviewActions");
const editSavedButton = document.querySelector("#editSavedButton");
const savedPreviewEditTitle = document.querySelector("#savedPreviewEditTitle");
const savedPreviewSourceInput = document.querySelector("#savedPreviewSourceInput");
const savedPreviewTagsList = document.querySelector("#savedPreviewTagsList");
const savedPreviewTagSuggestionSelect = document.querySelector("#savedPreviewTagSuggestionSelect");
const savedPreviewAddSuggestedTagButton = document.querySelector("#savedPreviewAddSuggestedTagButton");
const savedPreviewTagsInput = document.querySelector("#savedPreviewTagsInput");
const savedPreviewAddTagButton = document.querySelector("#savedPreviewAddTagButton");
const backSavedPreviewButton = document.querySelector("#backSavedPreviewButton");
const saveSavedPreviewButton = document.querySelector("#saveSavedPreviewButton");
const loadSavedButton = document.querySelector("#loadSavedButton");
const openSavedSpeechButton = document.querySelector("#openSavedSpeechButton");
const deleteSavedButton = document.querySelector("#deleteSavedButton");
const createChoiceDialog = document.querySelector("#createChoiceDialog");
const chooseAudioTextButton = document.querySelector("#chooseAudioTextButton");
const chooseSpeechTextButton = document.querySelector("#chooseSpeechTextButton");
const cancelCreateChoiceButton = document.querySelector("#cancelCreateChoiceButton");
const deleteSavedDialog = document.querySelector("#deleteSavedDialog");
const deleteSavedDialogTitle = document.querySelector("#deleteSavedDialogTitle");
const deleteSavedDialogText = document.querySelector("#deleteSavedDialogText");
const deleteSavedDialogStatus = document.querySelector("#deleteSavedDialogStatus");
const cancelDeleteSavedButton = document.querySelector("#cancelDeleteSavedButton");
const confirmDeleteSavedButton = document.querySelector("#confirmDeleteSavedButton");
const discardSavedPreviewDialog = document.querySelector("#discardSavedPreviewDialog");
const cancelDiscardSavedPreviewButton = document.querySelector("#cancelDiscardSavedPreviewButton");
const confirmDiscardSavedPreviewButton = document.querySelector("#confirmDiscardSavedPreviewButton");
const clearNoteDialog = document.querySelector("#clearNoteDialog");
const clearNoteDialogStatus = document.querySelector("#clearNoteDialogStatus");
const cancelClearNoteButton = document.querySelector("#cancelClearNoteButton");
const confirmClearNoteButton = document.querySelector("#confirmClearNoteButton");
const rateInput = document.querySelector("#rateInput");
const rateValue = document.querySelector("#rateValue");
const pauseInput = document.querySelector("#pauseInput");
const pauseValue = document.querySelector("#pauseValue");
const repeatToggleButton = document.querySelector("#repeatToggleButton");
const highlightToggleButton = document.querySelector("#highlightToggleButton");
const recordingToggleButton = document.querySelector("#recordingToggleButton");
const autoplayToggleButton = document.querySelector("#autoplayToggleButton");
const previousButton = document.querySelector("#previousButton");
const restartButton = document.querySelector("#restartButton");
const playPauseButton = document.querySelector("#playPauseButton");
const nextButton = document.querySelector("#nextButton");
const endSessionButton = document.querySelector("#endSessionButton");
const copySentenceButton = document.querySelector("#copySentenceButton");
const copySentencePromptButton = document.querySelector("#copySentencePromptButton");
const sentenceCard = document.querySelector("#sentenceCard");
const grammarLegendButton = document.querySelector("#grammarLegendButton");
const grammarLegendDialog = document.querySelector("#grammarLegendDialog");
const grammarLegendDialogTitle = document.querySelector("#grammarLegendDialogTitle");
const grammarLegendDialogText = document.querySelector("#grammarLegendDialogText");
const grammarDialogStatus = document.querySelector("#grammarDialogStatus");
const grammarImportPanel = document.querySelector("#grammarImportPanel");
const grammarExistingPanel = document.querySelector("#grammarExistingPanel");
const grammarCopyPromptButton = document.querySelector("#grammarCopyPromptButton");
const grammarImportTextarea = document.querySelector("#grammarImportTextarea");
const grammarImportButton = document.querySelector("#grammarImportButton");
const grammarMainToggleButton = document.querySelector("#grammarMainToggleButton");
const grammarTranscriptToggleButton = document.querySelector("#grammarTranscriptToggleButton");
const turnProgress = document.querySelector("#turnProgress");
const turnProgressFill = document.querySelector("#turnProgressFill");
const translationCard = document.querySelector("#translationCard");
const recordingIndicator = document.querySelector("#recordingIndicator");
const progressPill = document.querySelector("#progressPill");
const sourceStatus = document.querySelector("#sourceStatus");
const practiceTitle = document.querySelector("#practiceTitle");
const transcriptList = document.querySelector("#transcriptList");
const transcriptPanel = document.querySelector(".transcript-panel");
const contextPanelLabel = document.querySelector("#contextPanelLabel");
const contextHeaderActions = document.querySelector("#contextHeaderActions");
const controlPanel = document.querySelector(".control-panel");
const practiceSidebarLabel = document.querySelector("#practiceSidebarLabel");
const openNotesButton = document.querySelector("#openNotesButton");
const notesModeToggle = document.querySelector("#notesModeToggle");
const backToControlsButton = document.querySelector("#backToControlsButton");
const transportBar = document.querySelector("#transportBar");
const controlPanelContent = document.querySelector("#controlPanelContent");
const speechControlPanel = document.querySelector("#speechControlPanel");
const speechControlActions = document.querySelector(".speech-control-actions");
const speechSpeedDecreaseButton = document.querySelector("#speechSpeedDecreaseButton");
const speechSpeedValue = document.querySelector("#speechSpeedValue");
const speechSpeedIncreaseButton = document.querySelector("#speechSpeedIncreaseButton");
const speechAutoscrollButton = document.querySelector("#speechAutoscrollButton");
const speechRecordingToggleButton = document.querySelector("#speechRecordingToggleButton");
const speechPlayPauseButton = document.querySelector("#speechPlayPauseButton");
const exitSpeechButton = document.querySelector("#exitSpeechButton");
const endSpeechButton = document.querySelector("#endSpeechButton");
const speechRecordingPreviewCard = document.querySelector("#speechRecordingPreviewCard");
const speechRecordingPreviewToggleButton = document.querySelector("#speechRecordingPreviewToggleButton");
const speechRecordingPreviewVideo = document.querySelector("#speechRecordingPreviewVideo");
const notesPanelContent = document.querySelector("#notesPanelContent");
const transportNotesDivider = document.querySelector("#transportNotesDivider");
const notesEditModeButton = document.querySelector("#notesEditModeButton");
const notesPreviewModeButton = document.querySelector("#notesPreviewModeButton");
const notesEditorField = document.querySelector("#notesEditorField");
const notesTextarea = document.querySelector("#notesTextarea");
const notesPreviewSection = document.querySelector("#notesPreviewSection");
const notesPreview = document.querySelector("#notesPreview");
const notesStatus = document.querySelector("#notesStatus");
const notesActions = document.querySelector("#notesActions");
const saveNoteButton = document.querySelector("#saveNoteButton");
const clearNoteButton = document.querySelector("#clearNoteButton");
const sessionRecordingPanel = document.querySelector("#sessionRecordingPanel");
const sessionRecordingSummary = document.querySelector("#sessionRecordingSummary");
const sessionRecordingVideo = document.querySelector("#sessionRecordingVideo");
const playSessionRecordingButton = document.querySelector("#playSessionRecordingButton");
const saveSessionRecordingButton = document.querySelector("#saveSessionRecordingButton");
const discardSessionRecordingButton = document.querySelector("#discardSessionRecordingButton");
const vocabDeckStatus = document.querySelector("#vocabDeckStatus");
const vocabStartReviewButton = document.querySelector("#vocabStartReviewButton");
const vocabExportButton = document.querySelector("#vocabExportButton");
const vocabRefreshButton = document.querySelector("#vocabRefreshButton");
const vocabTotalValue = document.querySelector("#vocabTotalValue");
const vocabDueValue = document.querySelector("#vocabDueValue");
const vocabNewValue = document.querySelector("#vocabNewValue");
const vocabLearningValue = document.querySelector("#vocabLearningValue");
const vocabReviewValue = document.querySelector("#vocabReviewValue");
const vocabReviewMeta = document.querySelector("#vocabReviewMeta");
const vocabReviewCard = document.querySelector("#vocabReviewCard");
const vocabRevealButton = document.querySelector("#vocabRevealButton");
const vocabRatingButtons = document.querySelector("#vocabRatingButtons");
const vocabEndReviewButton = document.querySelector("#vocabEndReviewButton");
const vocabBrowseMeta = document.querySelector("#vocabBrowseMeta");
const vocabBrowserControls = document.querySelector(".vocab-browser-controls");
const vocabSearchInput = document.querySelector("#vocabSearchInput");
const vocabCardList = document.querySelector("#vocabCardList");
const vocabFilterButtons = Array.from(document.querySelectorAll("[data-vocab-bucket]"));
const vocabRatingButtonList = Array.from(document.querySelectorAll("[data-vocab-rating]"));
const statsUpdatedAt = document.querySelector("#statsUpdatedAt");
const statsError = document.querySelector("#statsError");
const statsEmpty = document.querySelector("#statsEmpty");
const statsYearSelect = document.querySelector("#statsYearSelect");
const totalSpeakingValue = document.querySelector("#totalSpeakingValue");
const todaySpeakingValue = document.querySelector("#todaySpeakingValue");
const yesterdaySpeakingValue = document.querySelector("#yesterdaySpeakingValue");
const weeklySpeakingValue = document.querySelector("#weeklySpeakingValue");
const monthlySpeakingValue = document.querySelector("#monthlySpeakingValue");
const yearlySpeakingValue = document.querySelector("#yearlySpeakingValue");
const todayPeriodMeta = document.querySelector("#todayPeriodMeta");
const yesterdayPeriodMeta = document.querySelector("#yesterdayPeriodMeta");
const monthlyChartLabel = document.querySelector("#monthlyChartLabel");
const yearlyChartLabel = document.querySelector("#yearlyChartLabel");
const currentStreakValue = document.querySelector("#currentStreakValue");
const longestStreakValue = document.querySelector("#longestStreakValue");
const weeklyPeriodMeta = document.querySelector("#weeklyPeriodMeta");
const monthlyPeriodMeta = document.querySelector("#monthlyPeriodMeta");
const yearlyPeriodMeta = document.querySelector("#yearlyPeriodMeta");
const statsPreviousMonthButton = document.querySelector("#statsPreviousMonthButton");
const statsNextMonthButton = document.querySelector("#statsNextMonthButton");
const heatmapSubtitle = document.querySelector("#heatmapSubtitle");
const monthlyBarChart = document.querySelector("#monthlyBarChart");
const yearlyBarChart = document.querySelector("#yearlyBarChart");
const statsHeatmapMonthLabels = document.querySelector("#statsHeatmapMonthLabels");
const statsHeatmap = document.querySelector("#statsHeatmap");
const themeOptionButtons = Array.from(document.querySelectorAll("[data-theme-option]"));

const MIN_SENTENCE_FONT_SIZE_PX = 16;
const TEXT_FIT_TOLERANCE_PX = 1;
const SENTENCE_TEXT_VERTICAL_SAFETY_PX = 2;
const MIN_PARTIAL_REPEAT_WINDOW_SECONDS = 1;
const MIN_REPEAT_WINDOW_SECONDS = 2;
const MAX_REPEAT_WINDOW_SECONDS = 24;
const REPEAT_WINDOW_WORD_SECONDS = 0.85;
const REPEAT_WINDOW_AUDIO_BUFFER_SECONDS = 1;
const STATS_MIN_YEAR = 2025;
const PREVIEW_LINES_BUTTON_LABEL = previewLinesButton?.textContent.trim() || "Preview lines";
const PREVIEW_LINES_BUTTON_LOADING_LABEL = "Previewing";
const GENERATE_BUTTON_LABEL = saveTextButton.textContent.trim() || "Generate";
const GENERATE_BUTTON_LOADING_LABEL = "Generating";
const START_SPEECH_BUTTON_LABEL = startSpeechButton?.textContent.trim() || "Start Speech";
const START_SPEECH_BUTTON_LOADING_LABEL = "Saving";
const EMPTY_PRACTICE_SENTENCE = "Select a text from the library or create a new one";
const EMPTY_PRACTICE_TRANSLATION = "English translation will appear here";
const EMPTY_PRACTICE_TRANSCRIPT = "Text script will appear here";
const EMPTY_CREATE_PREVIEW_SUMMARY = "Paste German text to preview the line breaks before generating audio and translations.";
const EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY = "Paste dialogue with one speaker-prefixed turn per line to preview alternating voices.";
const CREATE_PREVIEW_QUEUED_MESSAGE = "Updating preview...";
const CREATE_PREVIEW_DEBOUNCE_MS = 280;
const SPEECH_SPEED_MIN = 0.6;
const SPEECH_SPEED_MAX = 2.0;
const SPEECH_SPEED_STEP = 0.1;
const SPEECH_RECORDING_LINE_INDEX = 0;
const THEME_STORAGE_KEY = "sprechly-theme";
const GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main";
const GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript";
const DEFAULT_THEME = "sky";
const AVAILABLE_THEMES = new Set(["classic", "dark", "sky"]);
const VOCAB_RETRY_REVEAL_MS = 90000;
const SAVED_LIBRARY_TWO_COLUMN_MIN_WIDTH_PX = 721;
const VOCAB_TAB_LABELS = {
  meaning: "Meaning",
  usage: "Ask AI",
};
const SPEECH_MEANING_LOADING_MESSAGE = "Asking AI...this may take some time";
const VOCAB_BUCKET_LABELS = {
  all: "All",
  due: "Due",
  new: "New",
  learning: "Learning",
  review: "Review",
};
const PRACTICE_TEXT_SEGMENT_RE = /\s+|\d+(?:[.,:/-]\d+)*|[\p{L}]+(?:[-’'][\p{L}]+)*|[^\s]/gu;
const SENTENCE_END_RE = /[.!?。！？…]/u;
const SENTENCE_CLOSER_RE = /["'”’»)\]]/u;
const GRAMMAR_HIGHLIGHT_TYPES = new Set(["noun_gender"]);
const GRAMMAR_GENDER_VALUES = new Set(["masculine", "feminine", "neuter", "plural"]);

let practiceLayoutFrame = null;
let savedLibraryLayoutFrame = null;
let createPreviewDebounceTimer = null;
let vocabSearchDebounceTimer = null;
const speechMeaningPersistTimers = new Map();

function currentCalendarYear() {
  return new Date().getFullYear();
}

function currentCalendarMonth() {
  return new Date().getMonth() + 1;
}

function emptyStatsSummary(year = currentCalendarYear()) {
  return {
    selected_year: year,
    available_years: [year],
    total_speaking_seconds: 0,
    total_sessions: 0,
    active_days: 0,
    relative_days: {
      today: {
        date: "",
        speaking_seconds: 0,
        session_count: 0,
        is_today: true,
      },
      yesterday: {
        date: "",
        speaking_seconds: 0,
        session_count: 0,
        is_today: false,
      },
    },
    streaks: {
      threshold_seconds: 600,
      current_days: 0,
      longest_days: 0,
    },
    periods: {
      week: {
        label: "",
        start_date: "",
        end_date: "",
        speaking_seconds: 0,
        active_days: 0,
        session_count: 0,
        days: [],
      },
      month: {
        label: "",
        year: year,
        month: currentCalendarMonth(),
        speaking_seconds: 0,
        active_days: 0,
        session_count: 0,
        days: [],
      },
      year: {
        year,
        label: String(year),
        speaking_seconds: 0,
        active_days: 0,
        session_count: 0,
        months: [],
      },
    },
    heatmap: {
      year,
      week_count: 53,
      month_labels: [],
      days: [],
    },
    updated_at: "",
  };
}

function emptyVocabSummary() {
  return {
    total: 0,
    due: 0,
    new: 0,
    learning: 0,
    review: 0,
  };
}

const state = {
  activeTab: "setup",
  theme: DEFAULT_THEME,
  currentItem: null,
  currentIndex: 0,
  paused: false,
  sessionStatus: "idle",
  completedSessionRevision: false,
  activeLoopId: 0,
  turnProgressFrame: null,
  speechScrollFrame: null,
  speechTickStartedAt: 0,
  speechStatsStartedAt: 0,
  speechStatsUnloggedMs: 0,
  statusPhase: "Idle",
  statusDetail: "",
  statusRecording: "",
  serverStatus: null,
  audio: new Audio(),
  previewAudio: new Audio(),
  previewAudioCleanup: null,
  previewAudioObjectUrl: "",
  previewAudioMode: "",
  previewAudioLineIndex: null,
  repeatPlayback: false,
  highlightPlayback: true,
  showGrammarHintsMain: true,
  showGrammarHintsTranscript: true,
  recordingEnabled: false,
  autoplayEnabled: false,
  highlightTimer: null,
  sessionPlaybackTimer: null,
  repeatWindowTimer: null,
  repeatWindowResolve: null,
  repeatWindowStartedAt: 0,
  repeatWindowSeconds: 0,
  micStream: null,
  captureStreamMode: "off",
  mediaRecorder: null,
  currentRecordingChunks: [],
  recordedTurns: [],
  sessionRecordingBlob: null,
  sessionRecordingKind: "audio",
  sessionRecordingUrl: "",
  sessionRecordingSegments: [],
  sessionRecordingMode: false,
  sessionRecordingPlaybackComplete: false,
  compareSourceAudioPlaying: false,
  compareSourceAudioRequestId: 0,
  recordingLineIndex: null,
  audioContext: null,
  isPlayingSessionRecording: false,
  audioCleanup: null,
  sessionRecordingVideoCleanup: null,
  voicePreviewUrls: {},
  voicePreviewPromise: null,
  voicePreviewRequestId: 0,
  creatingText: false,
  createPreview: {
    loading: false,
    lines: [],
    lineCount: 0,
    undoStack: [],
    message: "",
    stale: false,
    requestId: 0,
  },
  speech: {
    text: "",
    loading: false,
    status: "",
    error: false,
    requestId: 0,
    playing: false,
    wordIndex: -1,
    speed: 1,
    autoscrollEnabled: false,
    recordingMode: "off",
    previewMinimized: false,
    draftKind: "off",
    finalizingTake: false,
    recordingSegments: [],
  },
  setupView: "library",
  practiceSessionType: "saved",
  createTags: [],
  speechTags: [],
  defaultVoice: voiceSelect.value,
  defaultSecondaryVoice: secondaryVoiceSelect?.value || "",
  defaultVoicePrompt: promptInput.value.trim(),
  savedPreview: {
    item: null,
    loading: false,
    message: "",
    requestId: 0,
  },
  savedPreviewEdit: {
    editing: false,
    saving: false,
    source: "",
    initialSource: "",
    tags: [],
    initialTags: [],
  },
  savedLibrary: {
    items: [],
    query: "",
    tag: "",
    sort: "recent",
    selectedSlug: "",
    disabled: false,
  },
  createChoiceDialog: {
    open: false,
    returnFocus: null,
  },
  deleteDialog: {
    open: false,
    pending: false,
    slug: "",
    title: "",
    audioCount: 0,
    status: "",
    returnFocus: null,
  },
  savedPreviewDiscardDialog: {
    open: false,
    requestedSlug: "",
    returnFocus: null,
  },
  clearNoteDialog: {
    open: false,
    pending: false,
    slug: "",
    lineId: 0,
    persisted: false,
    status: "",
    returnFocus: null,
  },
  grammarImport: {
    text: "",
    importing: false,
    requestId: 0,
    status: "",
    error: false,
  },
  practiceSidebarMode: "control",
  notes: {
    draftLineId: 0,
    draftMarkdown: "",
    lineDrafts: new Map(),
    viewMode: "edit",
    saving: false,
    status: "",
    error: false,
  },
  statsSummary: emptyStatsSummary(),
  statsSelectedYear: currentCalendarYear(),
  statsSelectedMonth: currentCalendarMonth(),
  statsError: "",
  statsNeedsRefresh: true,
  statsRequestId: 0,
  statsSessionCounted: false,
  libraryPracticeTracked: false,
  libraryPracticeTracking: false,
  vocab: {
    mode: "transcript",
    word: "",
    surfaceWord: "",
    tokenIndex: "",
    context: "",
    activeDetail: "usage",
    sections: emptyVocabSections(),
    errors: {},
    loadingDetail: "",
    requestId: 0,
    cache: new Map(),
    pendingLookups: new Map(),
    meaningRequests: new Map(),
    meaningDrafts: new Map(),
    savingCard: false,
    saveState: "",
    saveMessage: "",
    ask: emptyVocabAskState(),
    meaning: emptyVocabMeaningState(),
  },
  vocabDeck: {
    summary: emptyVocabSummary(),
    cards: [],
    loading: false,
    error: "",
    needsRefresh: true,
    requestId: 0,
    query: "",
    bucket: "all",
    review: {
      cards: [],
      loading: false,
      error: "",
      requestId: 0,
      active: false,
      revealed: false,
      currentIndex: 0,
    },
  },
};

function currentLines() {
  return state.currentItem?.lines || [];
}

function currentSessionIsSpeech() {
  return state.practiceSessionType === "speech";
}

function vocabMeaningActive() {
  return state.vocab.mode === "vocab"
    && Boolean(state.vocab.word)
    && Boolean(state.vocab.context);
}

function speechMeaningActive() {
  return currentSessionIsSpeech() && vocabMeaningActive();
}

function currentLine() {
  return currentLines()[state.currentIndex] || null;
}

function currentLineNoteMarkdown() {
  return normalizePracticeLineNote(currentLine()?.note_markdown);
}

function currentLineDisplayNoteMarkdown() {
  const line = currentLine();
  if (!line) {
    return "";
  }
  if (state.notes.draftLineId === line.id) {
    return normalizePracticeLineNote(state.notes.draftMarkdown);
  }
  if (state.notes.lineDrafts.has(line.id)) {
    return normalizePracticeLineNote(state.notes.lineDrafts.get(line.id) || "");
  }
  return normalizePracticeLineNote(line.note_markdown);
}

async function writeClipboardText(text) {
  const value = String(text || "");
  if (!value) {
    throw new Error("Nothing to copy");
  }

  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return;
    } catch {
      // Fall back to the legacy copy path in restricted browsers/webviews.
    }
  }

  const input = document.createElement("textarea");
  input.value = value;
  input.setAttribute("readonly", "readonly");
  input.style.position = "fixed";
  input.style.top = "-9999px";
  input.style.left = "-9999px";
  document.body.append(input);
  input.focus();
  input.select();

  try {
    if (!document.execCommand("copy")) {
      throw new Error("Could not copy sentence");
    }
  } finally {
    input.remove();
  }
}

function buildSentenceNotesPrompt(sentence) {
  const promptSentence = String(sentence || "").trim();
  return [
    "You are a German language tutor helping a learner understand sentences clearly and simply.",
    "",
    "I will give you a German sentence. You have to provide explanation in a beginner friendly way.",
    "",
    "Respond with only the requested analysis.",
    "Do not add praise, greetings, conversational filler, or closing remarks.",
    "Do not say things like \"Great sentence\", \"Let's break it down\", or \"If you want, I can...\".",
    "Start directly with section 1.",
    "",
    "For the given sentence, provide:",
    "",
    "1. **Verb explanation**",
    "   - Identify the verb or verbs in the sentence",
    "   - Give the infinitive form for each verb (not for common verbs such as sein and haben)",
    "   - Explain the tense and form briefly if useful",
    "   - Say whether the verb is separable (trennbar) or reflexive, if applicable",
    "   - Explain how the verb can be used in everyday German by giving 2 example sentences (if applicable)",
    "",
    "2. **Nouns in the sentence**",
    "   - List the nouns used in the sentence",
    "   - Give the article and gender where relevant",
    "   - State the case each noun is in, if applicable",
    "",
    "3. **Grammar of the sentence**",
    "   - Explain the basic sentence structure and case",
    "   - Mention important grammar points such as prepositions, separable verbs, reflexive usage, or clause structure only if they are actually present (mention case of verb and preposition if applicable)",
    "",
    "4. **Similar examples**",
    "   - Give 2-3 similar sentences with slight variations",
    "",
    "5. **Verb conjugation tables**",
    "   - If applicable, add conjugation tables for the main verb or verbs",
    "   - Include useful tenses one after another",
    "   - Format them as actual Markdown tables, not bullet points",
    "   - Do not make any table wider than 3 columns total",
    "   - If more tenses are needed, create another table instead of adding more columns",
    "   - Keep the tables practical and easy to read",
    "",
    "Keep the explanation clear, simple, and practical.",
    "",
    `Sentence: "${promptSentence}"`,
  ].join("\n");
}

function buildSpeechMeaningPrompt({ word = "", surfaceWord = "", context = "" } = {}) {
  const displayWord = String(surfaceWord || word || "").trim();
  const normalizedWord = String(word || displayWord).trim();
  const sentence = String(context || "").trim();
  return [
    "You are a German tutor helping an English-speaking learner create a useful vocabulary flash card.",
    "",
    "Respond with Markdown only.",
    "Do not add greetings, praise, conversational filler, or closing remarks.",
    "Do not wrap the response in markdown code fences.",
    "Focus on the target German word as it is used in the sentence.",
    "Keep the explanation clear, simple, practical, and suitable for later flash-card review.",
    "The flash card will be saved under the dictionary form, not necessarily the shown form.",
    "",
    "Use this exact structure:",
    "",
    "**Dictionary form:** <the dictionary form of the target German word>",
    "",
    "## Meaning in this sentence",
    "Give a concise English meaning of the target word as used in this exact sentence.",
    "",
    "## Word details",
    "State the part of speech. If the target word is a noun as used here, include lemma, article, gender, and plural. If it is a verb, include the infinitive and a brief note on tense/form, separable/reflexive behavior, and useful auxiliary if applicable. For adjectives, include the positive base form. For other word types, include only practical details that matter in this sentence.",
    "",
    "## Useful notes",
    "Explain grammar or usage that matters here, including case, prepositions, word order, separable verbs, reflexive usage, or common learner traps only when relevant.",
    "",
    "## Other common meanings",
    "List other common English meanings of the target word if they exist. If none are important, write \"None important here.\"",
    "",
    "## Examples",
    "Give up to 5 distinct German example sentences using the target word, each with an English translation and a short tense or usage label.",
    "Use different tenses where natural. Each example must describe a clearly different real-world situation.",
    "Do not merely rewrite the same sentence idea in different tenses. Vary the subject, setting, nouns, verbs, and sentence structure.",
    "Avoid reusing the same non-target noun or scenario across most examples.",
    "Use exactly this format for every example item:",
    "1. **<German example sentence>**",
    "   <English translation>. *(<tense or usage label>*)",
    "Keep the numbering consecutive.",
    "",
    "Dictionary form rules:",
    "- For a verb form such as \"gesagt\", write \"sagen\".",
    "- For a verb form such as \"läuft\", write \"laufen\".",
    "- For an adjective form such as \"kleinen\", write \"klein\".",
    "- For a noun form such as \"Häusern\", write \"Haus\" and put the article/gender under Word details.",
    "- For reflexive verbs, include \"sich\" when it belongs to the dictionary form, for example \"sich erinnern\".",
    "- Do not include the article in the Dictionary form line.",
    "",
    `Target word as shown: "${displayWord}"`,
    `Normalized word: "${normalizedWord}"`,
    `Sentence: "${sentence}"`,
  ].join("\n");
}

function practiceLineById(lineId) {
  const normalizedLineId = Number(lineId) || 0;
  if (!normalizedLineId) {
    return null;
  }
  return currentLines().find((line) => line.id === normalizedLineId) || null;
}

function clearAllNotesDrafts() {
  state.notes.draftLineId = 0;
  state.notes.draftMarkdown = "";
  state.notes.lineDrafts.clear();
}

function syncNotesDraftCache(lineId, draftMarkdown) {
  const normalizedLineId = Number(lineId) || 0;
  if (!normalizedLineId) {
    return;
  }

  const line = practiceLineById(normalizedLineId);
  if (!line) {
    state.notes.lineDrafts.delete(normalizedLineId);
    return;
  }

  const normalizedDraftMarkdown = normalizePracticeNoteDraftValue(draftMarkdown);
  const savedNote = normalizePracticeLineNote(line.note_markdown);
  if (normalizePracticeLineNote(normalizedDraftMarkdown) === savedNote) {
    state.notes.lineDrafts.delete(normalizedLineId);
    return;
  }

  state.notes.lineDrafts.set(normalizedLineId, normalizedDraftMarkdown);
}

function lineHasGrammarAnnotations(line) {
  return Boolean(line?.annotations?.highlights?.length);
}

function lineHasStoredGrammarAnnotations(line) {
  return Boolean(line?.annotations && Array.isArray(line.annotations.highlights));
}

function currentItemHasGrammarAnnotations() {
  return currentLines().some((line) => lineHasGrammarAnnotations(line));
}

function currentItemHasStoredGrammarAnnotations() {
  return currentLines().some((line) => lineHasStoredGrammarAnnotations(line));
}

function currentItemSupportsGrammarHints() {
  return Boolean(String(state.currentItem?.slug || "").trim() && currentLines().length);
}

function currentItemCanImportGrammarAnnotations() {
  return currentItemSupportsGrammarHints();
}

function currentItemNeedsGrammarImport() {
  return currentItemCanImportGrammarAnnotations()
    && !currentItemHasStoredGrammarAnnotations();
}

function resetGrammarImportState({ clearText = true, invalidatePending = false } = {}) {
  if (clearText) {
    state.grammarImport.text = "";
  }
  if (invalidatePending) {
    state.grammarImport.requestId += 1;
  }
  state.grammarImport.importing = false;
  state.grammarImport.status = "";
  state.grammarImport.error = false;
}

function setGrammarImportStatus(text, { error = false } = {}) {
  state.grammarImport.status = String(text || "").trim();
  state.grammarImport.error = error && Boolean(state.grammarImport.status);
}

function grammarAnnotationPromptItems(item) {
  if (!Array.isArray(item?.lines)) {
    return [];
  }
  return item.lines.map((line) => ({
    id: Number(line?.id) || 0,
    german: String(line?.german || "").trim(),
    tokens: tokenizePracticeGerman(line?.german || "").tokens,
  })).filter((line) => line.id > 0 && line.german && line.tokens.length);
}

function buildGrammarAnnotationPrompt(item) {
  const promptItems = grammarAnnotationPromptItems(item);

  return [
    "You are a German tutor preparing inline grammar hints for a learner.",
    "",
    "Return final JSON only.",
    "Do not output analysis, reasoning, notes, explanations, or status messages.",
    "Do not write prose before or after the JSON.",
    "Do not mention fixes, errors, or line numbers in prose.",
    "Do not wrap the response in markdown code fences.",
    "The first character of your response must be { and the last character must be }.",
    "Your response must be directly parseable by JSON.parse without any cleanup.",
    "Preserve one output item per input item. Do not merge, split, omit, or reorder items.",
    "",
    "Requirements:",
    `- Return exactly ${promptItems.length} annotation items inside {\"annotations\":[...]}.`,
    "- Include every id exactly once.",
    "- Use only the provided token indexes.",
    "- Use noun_gender only for visible noun phrase tokens whose gender is clear in context. Highlight the noun itself and also any article or determiner token in the same phrase that visibly marks the same gender.",
    "- Allowed gender values are masculine, feminine, neuter, and plural.",
    "- For plural noun phrases, use gender plural for the noun itself and any article or determiner token in the same phrase that clearly marks plural. Do not assign masculine, feminine, or neuter to plural noun phrases.",
    "- If a line has no valid noun highlights, return an empty highlights array.",
    "",
    "Output schema example:",
    JSON.stringify(
      {
        annotations: [
          {
            id: 1,
            highlights: [
              {
                type: "noun_gender",
                token_index: 0,
                gender: "plural",
                surface: "Die",
              },
              {
                type: "noun_gender",
                token_index: 1,
                gender: "plural",
                surface: "Kinder",
              },
            ],
          },
        ],
      },
      null,
      2,
    ),
    "",
    `Text title: ${String(item?.title || "").trim()}`,
    `Text slug: ${String(item?.slug || "").trim()}`,
    "",
    "Full text:",
    promptItems.map((line) => line.german).join("\n"),
    "",
    "Line items:",
    JSON.stringify({ annotations_request: promptItems }, null, 2),
  ].join("\n");
}

function recordedTurnForLineIndex(lineIndex) {
  return state.recordedTurns.find((turn) => turn.lineIndex === lineIndex) || null;
}

function transcriptPreviewVisible() {
  return state.vocab.mode !== "vocab";
}

function refreshTranscriptIfVisible({ suppressActiveLineScroll = false } = {}) {
  if (transcriptPreviewVisible()) {
    renderTranscript({ suppressActiveLineScroll });
  }
}

function recordedTurnPreviewPlaying(lineIndex) {
  return state.previewAudioMode === "recorded-line"
    && state.previewAudioLineIndex === lineIndex;
}

function practiceTabIsEnabled() {
  return true;
}

function practiceTabIsVisible() {
  return state.activeTab === "practice" && !practiceTabPanel.hidden;
}

function setupTabIsVisible() {
  return state.activeTab === "setup" && !setupTabPanel.hidden;
}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

function supportsCreateChoiceDialogElement() {
  return supportsDialogElement(createChoiceDialog);
}

function supportsDeleteDialogElement() {
  return supportsDialogElement(deleteSavedDialog);
}

function supportsGrammarLegendDialogElement() {
  return supportsDialogElement(grammarLegendDialog);
}

function supportsSavedPreviewDiscardDialogElement() {
  return supportsDialogElement(discardSavedPreviewDialog);
}

function supportsClearNoteDialogElement() {
  return supportsDialogElement(clearNoteDialog);
}

function vocabBackendUnavailableMessage() {
  if (state.serverStatus?.unreachable) {
    return "Could not reach the local server.";
  }
  return "";
}

function vocabBackendBlocked() {
  return Boolean(vocabBackendUnavailableMessage());
}

function activeTabButton() {
  if (state.activeTab === "practice") {
    return practiceTabButton;
  }
  if (state.activeTab === "vocab") {
    return vocabTabButton;
  }
  if (state.activeTab === "stats") {
    return statsTabButton;
  }
  return setupTabButton;
}

function sessionUsesCompletedLayout() {
  return state.sessionStatus === "ended" || state.completedSessionRevision;
}

function normalizeTheme(theme) {
  return AVAILABLE_THEMES.has(theme) ? theme : DEFAULT_THEME;
}

function storedThemePreference() {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY);
  } catch (_error) {
    return null;
  }
}

function storedBooleanPreference(key, fallback = true) {
  try {
    const value = window.localStorage.getItem(key);
    if (value === "true") {
      return true;
    }
    if (value === "false") {
      return false;
    }
  } catch (_error) {
    return fallback;
  }
  return fallback;
}

function persistBooleanPreference(key, value) {
  try {
    window.localStorage.setItem(key, value ? "true" : "false");
  } catch (_error) {
    // Ignore storage failures and keep the selected setting for this session.
  }
}

function loadPersistedGrammarHintSettings() {
  state.showGrammarHintsMain = storedBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, true);
  state.showGrammarHintsTranscript = storedBooleanPreference(GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY, true);
}

function syncThemeUi() {
  for (const button of themeOptionButtons) {
    const active = button.dataset.themeOption === state.theme;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  }
}

function applyTheme(theme, { persist = true } = {}) {
  const nextTheme = normalizeTheme(theme);
  state.theme = nextTheme;
  document.documentElement.dataset.theme = nextTheme;
  syncThemeUi();

  if (persist) {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
    } catch (_error) {
      // Ignore storage failures and keep the selected theme for this session.
    }
  }

  schedulePracticeLayoutUpdate();
  scheduleSavedLibraryLayoutUpdate();
}

function syncTabUi() {
  if (!practiceTabIsEnabled() && state.activeTab === "practice") {
    state.activeTab = "setup";
  }

  const tabs = [
    { name: "setup", button: setupTabButton, panel: setupTabPanel },
    { name: "practice", button: practiceTabButton, panel: practiceTabPanel },
    { name: "vocab", button: vocabTabButton, panel: vocabTabPanel },
    { name: "stats", button: statsTabButton, panel: statsTabPanel },
  ];

  practiceTabButton.disabled = !practiceTabIsEnabled();

  for (const tab of tabs) {
    const active = state.activeTab === tab.name;
    tab.button.classList.toggle("active", active);
    tab.button.setAttribute("aria-selected", active ? "true" : "false");
    tab.button.tabIndex = active ? 0 : -1;
    tab.panel.hidden = !active;
  }
}

function sentenceCardTextFits() {
  const textContainer = sentenceCard.querySelector(".sentence-card-copy");
  const measuredElement = textContainer instanceof HTMLElement ? textContainer : sentenceCard;
  const styles = window.getComputedStyle(sentenceCard);
  const horizontalPadding = (Number.parseFloat(styles.paddingLeft) || 0)
    + (Number.parseFloat(styles.paddingRight) || 0);
  const verticalPadding = (Number.parseFloat(styles.paddingTop) || 0)
    + (Number.parseFloat(styles.paddingBottom) || 0);
  const availableWidth = Math.max(0, sentenceCard.clientWidth - horizontalPadding);
  const availableHeight = Math.max(
    0,
    sentenceCard.clientHeight - verticalPadding - SENTENCE_TEXT_VERTICAL_SAFETY_PX,
  );

  return measuredElement.scrollHeight <= availableHeight + TEXT_FIT_TOLERANCE_PX
    && measuredElement.scrollWidth <= availableWidth + TEXT_FIT_TOLERANCE_PX;
}

function fitSentenceCardText() {
  sentenceCard.style.fontSize = "";

  if (currentSessionIsSpeech()) {
    return;
  }

  const computedFontSize = Number.parseFloat(window.getComputedStyle(sentenceCard).fontSize);
  if (!Number.isFinite(computedFontSize) || computedFontSize <= 0) {
    return;
  }

  if (sentenceCardTextFits()) {
    return;
  }

  let low = Math.min(MIN_SENTENCE_FONT_SIZE_PX, computedFontSize);
  let high = computedFontSize;
  let best = low;

  while (high - low > 0.25) {
    const mid = (low + high) / 2;
    sentenceCard.style.fontSize = `${mid}px`;

    if (sentenceCardTextFits()) {
      best = mid;
      low = mid;
    } else {
      high = mid;
    }
  }

  sentenceCard.style.fontSize = `${best}px`;
}

function updatePracticePanelHeight() {
  const panel = practicePanel instanceof HTMLElement ? practicePanel : null;
  const layout = practiceLayout instanceof HTMLElement ? practiceLayout : null;

  if (!panel || !layout) {
    return;
  }

  if (!practiceTabIsVisible()) {
    layout.style.height = "";
    panel.style.height = "";
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const panelStyles = window.getComputedStyle(panel);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const panelBottomPadding = Number.parseFloat(panelStyles.paddingBottom) || 0;
  const anchorTop = panel.getBoundingClientRect().top;
  const availableHeight = Math.max(1, Math.floor(window.innerHeight - anchorTop - bottomGap + panelBottomPadding));

  layout.style.height = "";
  panel.style.height = `${availableHeight}px`;
  fitSentenceCardText();
  centerSpeechFocusWord({
    behavior: state.speech.playing ? "smooth" : "auto",
  });
}

function schedulePracticeLayoutUpdate() {
  if (!practiceTabIsVisible()) {
    return;
  }

  if (practiceLayoutFrame) {
    window.cancelAnimationFrame(practiceLayoutFrame);
  }

  practiceLayoutFrame = window.requestAnimationFrame(() => {
    practiceLayoutFrame = null;
    updatePracticePanelHeight();
  });
}

function savedLibraryUsesTwoColumnLayout() {
  return window.innerWidth >= SAVED_LIBRARY_TWO_COLUMN_MIN_WIDTH_PX;
}

function syncSetupViewButtons() {
  const previewEditLocked = state.setupView === "library"
    && (state.savedPreviewEdit.editing || state.savedPreviewEdit.saving);
  if (showCreateTextButton instanceof HTMLButtonElement) {
    showCreateTextButton.disabled = state.creatingText || previewEditLocked || state.speech.loading;
  }
  if (showSpeechModeButton instanceof HTMLButtonElement) {
    showSpeechModeButton.disabled = previewEditLocked || state.speech.loading;
  }

  if (showLibraryButton instanceof HTMLButtonElement) {
    showLibraryButton.disabled = state.creatingText;
  }
  if (showLibraryFromSpeechButton instanceof HTMLButtonElement) {
    showLibraryFromSpeechButton.disabled = state.speech.loading;
  }
}

function renderSetupView() {
  const createViewVisible = state.setupView === "create";
  const speechViewVisible = state.setupView === "speech";

  if (savedLibraryBrowserView instanceof HTMLElement) {
    savedLibraryBrowserView.hidden = createViewVisible || speechViewVisible;
  }

  if (savedLibraryCreateView instanceof HTMLElement) {
    savedLibraryCreateView.hidden = !createViewVisible;
  }
  if (savedLibrarySpeechView instanceof HTMLElement) {
    savedLibrarySpeechView.hidden = !speechViewVisible;
  }

  syncSpeechComposer();
  syncSetupViewButtons();
  scheduleSavedLibraryLayoutUpdate();
}

function setSetupView(nextView, { focus = false } = {}) {
  const normalizedView = nextView === "create"
    ? "create"
    : (nextView === "speech" ? "speech" : "library");
  const viewChanged = state.setupView !== normalizedView;
  state.setupView = normalizedView;

  if (viewChanged) {
    renderSetupView();
  } else {
    syncSetupViewButtons();
  }

  if (!focus || !setupTabIsVisible()) {
    return;
  }

  window.requestAnimationFrame(() => {
    if (normalizedView === "create") {
      titleInput.focus();
      return;
    }

    if (normalizedView === "speech") {
      speechTitleInput?.focus();
      return;
    }

    savedSearchInput.focus();
  });
}

function focusCreateChoiceDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (
      chooseAudioTextButton instanceof HTMLButtonElement
      && !chooseAudioTextButton.disabled
    ) {
      chooseAudioTextButton.focus();
    }
  });
}

function closeCreateChoiceDialog({ restoreFocus = true } = {}) {
  const returnFocusTarget = restoreFocus ? state.createChoiceDialog.returnFocus : null;
  state.createChoiceDialog.open = false;
  state.createChoiceDialog.returnFocus = null;

  if (supportsCreateChoiceDialogElement() && createChoiceDialog.open) {
    createChoiceDialog.close();
  }

  if (!(returnFocusTarget instanceof HTMLElement)) {
    return;
  }

  window.requestAnimationFrame(() => {
    if (!document.contains(returnFocusTarget) || returnFocusTarget.hidden) {
      return;
    }
    if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
      return;
    }
    returnFocusTarget.focus();
  });
}

function openCreateChoiceDialog() {
  if (state.creatingText || state.speech.loading || state.savedPreviewEdit.editing || state.savedPreviewEdit.saving) {
    return;
  }

  state.createChoiceDialog.open = true;
  state.createChoiceDialog.returnFocus = showCreateTextButton instanceof HTMLButtonElement
    ? showCreateTextButton
    : null;

  if (!supportsCreateChoiceDialogElement()) {
    const speechOnly = window.confirm(
      "Create a text-only speech script? Press Cancel for Audio + Text.",
    );
    closeCreateChoiceDialog({ restoreFocus: false });
    setSetupView(speechOnly ? "speech" : "create", { focus: true });
    return;
  }

  if (!createChoiceDialog.open) {
    createChoiceDialog.showModal();
    focusCreateChoiceDialogPrimaryAction();
    return;
  }

  focusCreateChoiceDialogPrimaryAction();
}

function chooseCreateType(setupView) {
  closeCreateChoiceDialog({ restoreFocus: false });
  setSetupView(setupView, { focus: true });
}

function updateSavedLibraryLayoutHeight() {
  if (!(savedBrowserLayout instanceof HTMLElement)) {
    return;
  }

  const createLayout = savedCreateLayout instanceof HTMLElement ? savedCreateLayout : null;
  const speechLayout = savedSpeechLayout instanceof HTMLElement ? savedSpeechLayout : null;
  const activeSetupLayout = state.setupView === "speech" ? speechLayout : createLayout;

  if (!setupTabIsVisible() || !savedLibraryUsesTwoColumnLayout()) {
    savedBrowserLayout.style.height = "";
    if (createLayout) {
      createLayout.style.height = "";
      createLayout.style.minHeight = "";
    }
    if (speechLayout) {
      speechLayout.style.height = "";
      speechLayout.style.minHeight = "";
    }
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;

  if (state.setupView !== "library") {
    if (activeSetupLayout) {
      const layoutTop = activeSetupLayout.getBoundingClientRect().top;
      const availableHeight = Math.max(1, Math.floor(window.innerHeight - layoutTop - bottomGap));
      activeSetupLayout.style.height = "";
      activeSetupLayout.style.minHeight = `${availableHeight}px`;
    }
    if (createLayout && createLayout !== activeSetupLayout) {
      createLayout.style.height = "";
      createLayout.style.minHeight = "";
    }
    if (speechLayout && speechLayout !== activeSetupLayout) {
      speechLayout.style.height = "";
      speechLayout.style.minHeight = "";
    }
    savedBrowserLayout.style.height = "";
    return;
  }

  if (createLayout) {
    createLayout.style.height = "";
    createLayout.style.minHeight = "";
  }
  if (speechLayout) {
    speechLayout.style.height = "";
    speechLayout.style.minHeight = "";
  }

  const layoutTop = savedBrowserLayout.getBoundingClientRect().top;
  const availableHeight = Math.max(1, Math.floor(window.innerHeight - layoutTop - bottomGap));

  savedBrowserLayout.style.height = `${availableHeight}px`;
}

function scheduleSavedLibraryLayoutUpdate() {
  if (!(savedBrowserLayout instanceof HTMLElement)) {
    return;
  }

  if (savedLibraryLayoutFrame) {
    window.cancelAnimationFrame(savedLibraryLayoutFrame);
  }

  savedLibraryLayoutFrame = window.requestAnimationFrame(() => {
    savedLibraryLayoutFrame = null;
    updateSavedLibraryLayoutHeight();
  });
}

function setActiveTab(nextTab, { focus = false } = {}) {
  if (nextTab === "practice" && !practiceTabIsEnabled()) {
    return;
  }

  if (nextTab !== "setup") {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }

  if (nextTab !== "practice") {
    clearActiveVocabHelp();
  }

  state.activeTab = nextTab;
  syncTabUi();

  const button = activeTabButton();
  if (focus) {
    button.focus();
  }

  if (state.activeTab === "practice") {
    schedulePracticeLayoutUpdate();
    return;
  }

  if (practiceLayout instanceof HTMLElement) {
    practiceLayout.style.height = "";
  }
  if (practicePanel instanceof HTMLElement) {
    practicePanel.style.height = "";
  }

  if (state.activeTab === "setup") {
    scheduleSavedLibraryLayoutUpdate();
  }
}

function handleTabNavigationKey(event) {
  const navigationKeys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!navigationKeys.includes(event.key)) {
    return;
  }

  event.preventDefault();
  const buttons = [setupTabButton, practiceTabButton, vocabTabButton, statsTabButton]
    .filter((button) => !button.disabled);
  const currentIndex = buttons.indexOf(event.currentTarget);
  if (currentIndex === -1) {
    return;
  }

  let nextIndex = currentIndex;
  if (event.key === "Home") {
    nextIndex = 0;
  } else if (event.key === "End") {
    nextIndex = buttons.length - 1;
  } else if (event.key === "ArrowRight") {
    nextIndex = (currentIndex + 1) % buttons.length;
  } else if (event.key === "ArrowLeft") {
    nextIndex = (currentIndex - 1 + buttons.length) % buttons.length;
  }

  const nextButton = buttons[nextIndex];
  const nextTab = nextButton === practiceTabButton
    ? "practice"
    : (nextButton === vocabTabButton ? "vocab" : (nextButton === statsTabButton ? "stats" : "setup"));
  void activateTab(nextTab, { focus: true });
}

function hasOngoingPracticeActivity() {
  return state.sessionStatus === "running"
    || (currentSessionIsSpeech() && state.speech.playing)
    || hasActiveRepeatWindow()
    || state.sessionRecordingMode
    || state.isPlayingSessionRecording;
}

async function terminateActivePracticeSession() {
  if (!currentLines().length || !hasOngoingPracticeActivity()) {
    return false;
  }

  if (currentSessionIsSpeech()) {
    await pauseSpeechWordPlayback();
    return true;
  }

  const hasPartialTake = hasActiveRepeatWindow();
  await interruptCurrentLoop({ persistRecording: hasPartialTake });
  state.paused = true;
  setSessionStatus("paused");
  setPhase("Paused", "Return to Practice and press play to replay this line.");
  return true;
}

async function preserveSessionRecordingModeForTabSwitch() {
  if (!state.sessionRecordingMode) {
    return false;
  }

  if (state.compareSourceAudioPlaying) {
    await cancelCompareSourceAudioPlayback({
      statusPhase: "Recording paused",
      statusDetail: "Return to Practice and press play to hear your stitched session audio.",
    });
    return true;
  }

  if (state.isPlayingSessionRecording) {
    pauseSessionRecordingPlayback();
    return true;
  }

  updateTransportMetadata();
  updateTransportControls();
  return true;
}

async function activateTab(nextTab, options = {}) {
  if (nextTab === state.activeTab) {
    if (nextTab === "stats" && state.statsNeedsRefresh) {
      await refreshStatsSummary({ silent: false });
    }
    if (nextTab === "vocab" && state.vocabDeck.needsRefresh) {
      await refreshVocabDeckData({ silent: false });
    }
    return;
  }

  const leavingPractice = state.activeTab === "practice" && nextTab !== "practice";
  if (leavingPractice) {
    stopVoicePreview();
    if (!await preserveSessionRecordingModeForTabSwitch()) {
      await terminateActivePracticeSession();
    }
  }

  setActiveTab(nextTab, options);

  if (state.activeTab === "stats" && state.statsNeedsRefresh) {
    await refreshStatsSummary({ silent: false });
  }
  if (state.activeTab === "vocab" && state.vocabDeck.needsRefresh) {
    await refreshVocabDeckData({ silent: false });
  }
}

function normalizeUiText(text) {
  if (!text) {
    return "";
  }

  return String(text)
    .trim()
    .replace(/\.{3,}$/u, "")
    .replace(/\.$/u, "");
}

function normalizeSourceText(source) {
  return String(source || "").trim();
}

function sourceLinkHref(source) {
  const candidate = normalizeSourceText(source);
  if (!candidate) {
    return "";
  }

  try {
    const parsed = new URL(candidate);
    const protocol = parsed.protocol.toLowerCase();
    if (protocol !== "http:" && protocol !== "https:") {
      return "";
    }
    return parsed.href;
  } catch (_error) {
    return "";
  }
}

function setSourceStatus(text) {
  sourceStatus.textContent = normalizeUiText(text);
}

function setGenerateButtonLoading(loading) {
  saveTextButton.classList.toggle("button-loading", loading);
  saveTextButton.setAttribute("aria-busy", loading ? "true" : "false");
  saveTextButton.textContent = loading ? GENERATE_BUTTON_LOADING_LABEL : GENERATE_BUTTON_LABEL;
}

function setPreviewLinesButtonLoading(loading) {
  if (!(previewLinesButton instanceof HTMLButtonElement)) {
    return;
  }

  previewLinesButton.classList.toggle("button-loading", loading);
  previewLinesButton.setAttribute("aria-busy", loading ? "true" : "false");
  previewLinesButton.textContent = loading ? PREVIEW_LINES_BUTTON_LOADING_LABEL : PREVIEW_LINES_BUTTON_LABEL;
}

function createPreviewHasLines() {
  return Array.isArray(state.createPreview.lines) && state.createPreview.lines.length > 0;
}

function conversationModeEnabled() {
  return conversationToggle instanceof HTMLInputElement && conversationToggle.checked;
}

function createPreviewEmptySummaryText() {
  return conversationModeEnabled()
    ? EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY
    : EMPTY_CREATE_PREVIEW_SUMMARY;
}

function normalizeCreatePreviewLines(lines) {
  if (!Array.isArray(lines)) {
    return [];
  }

  return lines
    .map((line) => {
      if (line && typeof line === "object" && !Array.isArray(line)) {
        const text = String(line.text ?? line.german ?? "").trim();
        if (!text) {
          return null;
        }
        const speakerSlot = Number(line.speaker_slot);
        return {
          text,
          speakerSlot: speakerSlot === 0 || speakerSlot === 1 ? speakerSlot : null,
          speakerName: String(line.speaker_name || "").trim(),
        };
      }

      const text = String(line || "").trim();
      if (!text) {
        return null;
      }
      return { text, speakerSlot: null, speakerName: "" };
    })
    .filter(Boolean);
}

function normalizeSpeechScriptText(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

function setSpeechStatus(text, { error = false } = {}) {
  state.speech.status = normalizeUiText(text);
  state.speech.error = error && Boolean(state.speech.status);
}

function setStartSpeechButtonLoading(loading) {
  if (!(startSpeechButton instanceof HTMLButtonElement)) {
    return;
  }

  startSpeechButton.classList.toggle("button-loading", loading);
  startSpeechButton.setAttribute("aria-busy", loading ? "true" : "false");
  startSpeechButton.textContent = loading ? START_SPEECH_BUTTON_LOADING_LABEL : START_SPEECH_BUTTON_LABEL;
}

function syncSpeechComposer() {
  const loading = state.speech.loading;
  const hasText = Boolean(state.speech.text.trim());
  const hasTitle = Boolean(speechTitleInput?.value?.trim());

  if (speechTitleInput instanceof HTMLInputElement) {
    speechTitleInput.disabled = loading;
  }
  if (speechSourceInput instanceof HTMLInputElement) {
    speechSourceInput.disabled = loading;
  }
  if (speechTextInput instanceof HTMLTextAreaElement && speechTextInput.value !== state.speech.text) {
    speechTextInput.value = state.speech.text;
  }
  if (speechTextInput instanceof HTMLTextAreaElement) {
    speechTextInput.disabled = loading;
  }
  if (speechStatus instanceof HTMLElement) {
    speechStatus.textContent = state.speech.status;
    speechStatus.classList.toggle("is-error", state.speech.error);
  }

  setStartSpeechButtonLoading(loading);
  if (startSpeechButton instanceof HTMLButtonElement) {
    startSpeechButton.disabled = loading || !hasTitle || !hasText;
  }
  renderTagEditor("speech");
}

function resetSpeechTextComposer() {
  if (speechTitleInput instanceof HTMLInputElement) {
    speechTitleInput.value = "";
  }
  if (speechSourceInput instanceof HTMLInputElement) {
    speechSourceInput.value = "";
  }
  if (speechTagsInput instanceof HTMLInputElement) {
    speechTagsInput.value = "";
  }
  state.speech.text = "";
  setSpeechTags([]);
  setSpeechStatus("");
  syncSpeechComposer();
}

function speechStatsNow() {
  return window.performance?.now ? window.performance.now() : Date.now();
}

function startSpeechStatsTimer() {
  if (!currentSessionIsSpeech() || !state.speech.playing || state.speechStatsStartedAt) {
    return;
  }

  state.speechStatsStartedAt = speechStatsNow();
}

function accrueSpeechStatsTime() {
  if (!state.speechStatsStartedAt) {
    return;
  }

  const elapsedMs = Math.max(0, speechStatsNow() - state.speechStatsStartedAt);
  state.speechStatsUnloggedMs += elapsedMs;
  state.speechStatsStartedAt = 0;
}

function flushSpeechStatsTime({ reset = false } = {}) {
  accrueSpeechStatsTime();

  const speakingSeconds = Math.floor(state.speechStatsUnloggedMs / 1000);
  if (speakingSeconds > 0) {
    state.speechStatsUnloggedMs -= speakingSeconds * 1000;
    void logSpeakingWindow(speakingSeconds);
  }

  if (reset) {
    state.speechStatsStartedAt = 0;
    state.speechStatsUnloggedMs = 0;
  }
}

function resetSpeechPlaybackState({ resetSpeed = false } = {}) {
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }
  cancelSpeechScrollAnimation();
  flushSpeechStatsTime();
  state.speechTickStartedAt = 0;
  state.speech.playing = false;
  state.speech.finalizingTake = false;
  state.speech.wordIndex = -1;
  syncSpeechPlayPauseButtonState();
  if (resetSpeed) {
    state.speech.speed = 1;
  }
}

function speechWordCount(line = currentLine()) {
  return tokenizePracticeGerman(line?.german || "").segments
    .filter((segment) => segment.kind === "word")
    .length;
}

function speechWordProgressValue(totalWords = speechWordCount()) {
  if (!totalWords) {
    return 0;
  }
  if (state.speech.wordIndex >= totalWords) {
    return totalWords;
  }
  return state.speech.wordIndex >= 0
    ? Math.min(totalWords, state.speech.wordIndex + 1)
    : 0;
}

function speechHighlightIntervalMs() {
  const speed = Number.isFinite(state.speech.speed) && state.speech.speed > 0
    ? state.speech.speed
    : 1;
  return Math.max(120, Math.round(380 / speed));
}

function speechWordElements() {
  return Array.from(sentenceCard.querySelectorAll(".sentence-word"));
}

function speechAutoscrollEnabled() {
  return currentSessionIsSpeech() && state.speech.autoscrollEnabled;
}

function normalizeSpeechRecordingMode(mode) {
  if (mode === "video") {
    return "video";
  }
  if (mode === "audio") {
    return "audio";
  }
  return "off";
}

function speechRecordingModeValue() {
  return normalizeSpeechRecordingMode(state.speech.recordingMode);
}

function speechRecordingEnabled() {
  return speechRecordingModeValue() !== "off";
}

function speechRecordingUsesVideo() {
  return speechRecordingModeValue() === "video";
}

function speechDraftUsesVideo() {
  return state.speech.draftKind === "video";
}

function speechRecordingModeLabel(mode = speechRecordingModeValue()) {
  if (mode === "video") {
    return "Video";
  }
  if (mode === "audio") {
    return "Audio";
  }
  return "Off";
}

function nextSpeechRecordingMode(mode = speechRecordingModeValue()) {
  if (mode === "off") {
    return "audio";
  }
  if (mode === "audio") {
    return "video";
  }
  return "off";
}

function streamHasVideoTrack(stream = state.micStream) {
  return stream instanceof MediaStream && stream.getVideoTracks().some((track) => track.readyState === "live");
}

function speechRecordingDraftAvailable(blobs = state.speech.recordingSegments) {
  if (speechDraftUsesVideo()) {
    return speechRecordingActive()
      || (Array.isArray(blobs) && blobs.some((blob) => blob instanceof Blob && blob.size > 0));
  }

  return Array.isArray(blobs) && blobs.some((blob) => blob instanceof Blob && blob.size > 0);
}

function speechRecordingReviewReady() {
  return Boolean(state.sessionRecordingUrl && state.sessionRecordingSegments.length);
}

function speechRecordingStatusText(mode = speechRecordingModeValue()) {
  if (mode === "video") {
    return "Video recording enabled.";
  }
  if (mode === "audio") {
    return "Audio recording enabled.";
  }
  return "";
}

function speechRecordingActive() {
  return currentSessionIsSpeech()
    && state.recordingLineIndex === SPEECH_RECORDING_LINE_INDEX
    && Boolean(state.mediaRecorder);
}

function speechTakeFinalizing() {
  return currentSessionIsSpeech() && state.speech.finalizingTake;
}

function speechScrollContainer() {
  return sentenceCard instanceof HTMLElement ? sentenceCard : null;
}

function speechTextContainer() {
  const copy = sentenceCard.querySelector(".sentence-card-copy");
  return copy instanceof HTMLElement ? copy : null;
}

function speechScrollMetrics(container) {
  const copy = speechTextContainer();
  const containerStyles = window.getComputedStyle(container);
  const copyStyles = copy instanceof HTMLElement ? window.getComputedStyle(copy) : null;
  const paddingTop = Number.parseFloat(containerStyles.paddingTop) || 0;
  const paddingBottom = Number.parseFloat(containerStyles.paddingBottom) || 0;
  const visibleContentHeight = Math.max(0, container.clientHeight - paddingTop - paddingBottom);
  const lineHeight = Number.parseFloat(copyStyles?.lineHeight || "")
    || Number.parseFloat(containerStyles.lineHeight)
    || 0;
  const targetOffset = Math.max(
    0,
    Math.min(visibleContentHeight, lineHeight > 0 ? (lineHeight * 1.5) : (visibleContentHeight / 2)),
  );

  return {
    copy,
    paddingTop,
    paddingBottom,
    visibleContentHeight,
    targetOffset,
  };
}

function cancelSpeechScrollAnimation() {
  if (state.speechScrollFrame) {
    window.cancelAnimationFrame(state.speechScrollFrame);
    state.speechScrollFrame = null;
  }
}

function speechFocusWordElement() {
  const words = speechWordElements();
  if (!words.length) {
    return null;
  }
  if (state.speech.wordIndex < 0) {
    return words[0];
  }
  if (state.speech.wordIndex >= words.length) {
    return words[words.length - 1];
  }
  return words[state.speech.wordIndex];
}

function speechWordElementAt(index) {
  const words = speechWordElements();
  if (!words.length) {
    return null;
  }

  const normalizedIndex = Math.max(0, Math.min(words.length - 1, index));
  return words[normalizedIndex];
}

function syncSpeechScrollPadding() {
  const container = speechScrollContainer();
  sentenceCard.classList.toggle("speech-autoscroll", speechAutoscrollEnabled());
  const metrics = container instanceof HTMLElement ? speechScrollMetrics(container) : null;
  const copy = metrics?.copy || null;

  if (!(container instanceof HTMLElement) || !(copy instanceof HTMLElement) || !speechAutoscrollEnabled()) {
    if (copy instanceof HTMLElement) {
      copy.style.paddingTop = "";
      copy.style.paddingBottom = "";
    }
    return;
  }

  const anchorWord = speechFocusWordElement() || speechWordElements()[0] || null;
  const fallbackLineHeight = Number.parseFloat(window.getComputedStyle(container).lineHeight) || 0;
  const anchorHeight = anchorWord instanceof HTMLElement
    ? anchorWord.offsetHeight
    : fallbackLineHeight;
  const bottomSpacer = Math.max(
    0,
    Math.round(metrics.visibleContentHeight - metrics.targetOffset - (anchorHeight / 2)),
  );

  copy.style.paddingTop = "0px";
  copy.style.paddingBottom = `${bottomSpacer}px`;
}

function speechTargetScrollTop(container, word) {
  const metrics = speechScrollMetrics(container);
  const copy = speechTextContainer();
  if (!(copy instanceof HTMLElement) || !(word instanceof HTMLElement)) {
    return container.scrollTop;
  }

  const wordTop = copy.offsetTop + word.offsetTop;
  const wordHeight = word.offsetHeight;
  const rawTargetScrollTop = wordTop
    + (wordHeight / 2)
    - metrics.targetOffset;
  const maxScrollTop = Math.max(0, container.scrollHeight - container.clientHeight);
  return Math.max(0, Math.min(rawTargetScrollTop, maxScrollTop));
}

function syncSpeechContinuousScroll() {
  cancelSpeechScrollAnimation();

  if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
    return;
  }

  const step = (timestamp) => {
    if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
      state.speechScrollFrame = null;
      return;
    }

    const container = speechScrollContainer();
    const currentWord = speechFocusWordElement();
    if (!(container instanceof HTMLElement) || !(currentWord instanceof HTMLElement)) {
      state.speechScrollFrame = null;
      return;
    }

    const currentTarget = speechTargetScrollTop(container, currentWord);
    let nextTarget = currentTarget;
    const totalWords = speechWordCount();
    if (state.speech.wordIndex >= 0 && state.speech.wordIndex < totalWords - 1) {
      const nextWord = speechWordElementAt(state.speech.wordIndex + 1);
      if (nextWord instanceof HTMLElement) {
        nextTarget = speechTargetScrollTop(container, nextWord);
      }
    }

    const intervalMs = speechHighlightIntervalMs();
    const progress = state.speechTickStartedAt
      ? Math.max(0, Math.min((timestamp - state.speechTickStartedAt) / intervalMs, 1))
      : 0;

    container.scrollTop = currentTarget + ((nextTarget - currentTarget) * progress);
    state.speechScrollFrame = window.requestAnimationFrame(step);
  };

  state.speechScrollFrame = window.requestAnimationFrame(step);
}

function centerSpeechFocusWord({ behavior = "auto", force = false } = {}) {
  if ((!speechAutoscrollEnabled() && !force) || !currentSessionIsSpeech()) {
    return;
  }

  const container = speechScrollContainer();
  syncSpeechScrollPadding();
  const word = speechFocusWordElement();
  if (!(container instanceof HTMLElement) || !(word instanceof HTMLElement)) {
    return;
  }

  const targetScrollTop = speechTargetScrollTop(container, word);
  if (behavior === "smooth" && state.speech.playing) {
    syncSpeechContinuousScroll();
    return;
  }

  cancelSpeechScrollAnimation();
  container.scrollTo({
    top: targetScrollTop,
    behavior: "auto",
  });
}

function resetSpeechScrollPosition() {
  const container = speechScrollContainer();
  if (!(container instanceof HTMLElement) || !currentSessionIsSpeech()) {
    return;
  }

  syncSpeechScrollPadding();

  if (speechAutoscrollEnabled()) {
    centerSpeechFocusWord({ behavior: "auto", force: true });
    return;
  }

  cancelSpeechScrollAnimation();
  container.scrollTo({
    top: 0,
    behavior: "auto",
  });
}

function clearWordHighlightClasses() {
  sentenceCard.querySelectorAll(".sentence-word").forEach((word) => {
    word.classList.remove("active", "spoken");
  });
}

function applySpeechWordHighlight() {
  const words = speechWordElements();
  const totalWords = words.length;
  const completed = totalWords > 0 && state.speech.wordIndex >= totalWords;

  words.forEach((word, index) => {
    const active = !completed
      && state.speech.wordIndex >= 0
      && state.speech.wordIndex < totalWords
      && index === state.speech.wordIndex;
    const spoken = completed || index < state.speech.wordIndex;
    word.classList.toggle("active", active);
    word.classList.toggle("spoken", spoken);
  });
}

function syncSpeechPlaybackTimer() {
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }

  if (!currentSessionIsSpeech() || !state.speech.playing) {
    return;
  }

  state.highlightTimer = window.setInterval(() => {
    advanceSpeechWordPlayback();
  }, speechHighlightIntervalMs());
}

function speechPlaybackComplete(totalWords = speechWordCount()) {
  return totalWords > 0 && state.speech.wordIndex >= totalWords;
}

function setSpeechPracticePhase() {
  const totalWords = speechWordCount();
  const progress = speechWordProgressValue(totalWords);
  if (!totalWords) {
    setPhase("Speech mode", "Paste a script with German words to begin.");
    return;
  }

  if (speechPlaybackComplete(totalWords)) {
    setPhase("Speech complete");
    return;
  }

  if (state.speech.playing) {
    setPhase("Speech mode", `Following word ${Math.max(1, progress)} of ${totalWords}.`);
    return;
  }

  if (progress > 0) {
    setPhase("Speech paused", `Paused at word ${progress} of ${totalWords}.`);
    return;
  }

  setPhase("Speech mode", "Press play to follow your script word by word.");
}

function stopSpeechPlaybackUi({ markComplete = false, focusBehavior = "auto" } = {}) {
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }

  cancelSpeechScrollAnimation();
  flushSpeechStatsTime();
  state.speechTickStartedAt = 0;
  state.speech.playing = false;

  if (markComplete) {
    const totalWords = speechWordCount();
    if (totalWords) {
      state.speech.wordIndex = totalWords;
    }
  }

  applySpeechWordHighlight();
  syncSpeechPlayPauseButtonState();
  centerSpeechFocusWord({ behavior: focusBehavior });
  setSessionStatus("ready");
  setSpeechPracticePhase();
  updateProgress();
  renderPracticeSidebar();
}

async function pauseSpeechWordPlayback({ persistRecording = true } = {}) {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    return;
  }

  stopSpeechPlaybackUi();
  const persisted = speechDraftUsesVideo() && persistRecording
    ? await pauseSpeechVideoTurnRecording()
    : await stopSpeechTurnRecording({ persist: persistRecording });
  if (speechRecordingEnabled() && (persisted || speechRecordingDraftAvailable())) {
    setRecordingStatus(
      persistRecording ? "Speech recording paused." : speechRecordingStatusText(),
    );
  } else if (!speechRecordingEnabled()) {
    setRecordingStatus("");
  }
}

function pauseSpeechPlaybackForBackground() {
  if (!currentSessionIsSpeech() || (!state.speech.playing && !speechRecordingActive())) {
    return;
  }

  void pauseSpeechWordPlayback();
}

async function completeSpeechTakeAfterPlayback() {
  if (!currentSessionIsSpeech() || speechTakeFinalizing()) {
    return false;
  }

  state.speech.finalizingTake = true;
  stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
  setPhase("Finishing speech recording", "Preparing it for review.");
  setRecordingStatus("Finishing your speech recording...");

  let finalized = false;

  try {
    finalized = await finalizeSpeechTake();
    return finalized;
  } finally {
    state.speech.finalizingTake = false;
    if (!finalized) {
      if (state.statusRecording === "Finishing your speech recording...") {
        setRecordingStatus(speechRecordingStatusText());
      }
      setSpeechPracticePhase();
    }
    renderSpeechControls();
  }
}

function advanceSpeechWordPlayback() {
  if (!currentSessionIsSpeech()) {
    resetSpeechPlaybackState();
    return;
  }

  const totalWords = speechWordCount();
  if (!totalWords) {
    void pauseSpeechWordPlayback();
    return;
  }

  if (state.speech.wordIndex >= totalWords - 1) {
    if (speechRecordingEnabled()) {
      void completeSpeechTakeAfterPlayback();
    } else {
      stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
    }
    return;
  }

  state.speech.wordIndex += 1;
  state.speechTickStartedAt = window.performance.now();
  applySpeechWordHighlight();
  centerSpeechFocusWord({ behavior: "smooth" });
  setSpeechPracticePhase();
  updateProgress();
}

async function startSpeechWordPlayback({ restart = false } = {}) {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording...");
    return;
  }

  const totalWords = speechWordCount();
  if (!totalWords) {
    setSpeechPracticePhase();
    updateProgress();
    return;
  }

  const restartingTake = restart || speechPlaybackComplete(totalWords) || state.speech.wordIndex < 0;

  if (restart || speechPlaybackComplete(totalWords)) {
    state.speech.wordIndex = -1;
    clearWordHighlightClasses();
  }

  await startSpeechTurnRecording({ restartTake: restartingTake });
  state.speech.playing = true;
  state.speechTickStartedAt = window.performance.now();
  startSpeechStatsTimer();
  syncSpeechPlayPauseButtonState();
  syncSpeechRecordingPreview();
  setSessionStatus("running");

  if (state.speech.wordIndex < 0) {
    advanceSpeechWordPlayback();
  } else {
    applySpeechWordHighlight();
    centerSpeechFocusWord({ behavior: "smooth" });
    setSpeechPracticePhase();
    updateProgress();
  }

  if (state.speech.playing) {
    syncSpeechPlaybackTimer();
  }
}

async function resetSpeechWordPlayback() {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording...");
    return;
  }

  flushSpeechStatsTime();
  await stopSpeechTurnRecording({ persist: false });
  clearSpeechRecordingDraft();
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }
  cancelSpeechScrollAnimation();
  state.speech.playing = false;
  state.speechTickStartedAt = 0;
  state.speech.wordIndex = -1;
  clearWordHighlightClasses();
  syncSpeechPlayPauseButtonState();
  resetSpeechScrollPosition();
  setSessionStatus("ready");
  setRecordingStatus(speechRecordingStatusText());
  setSpeechPracticePhase();
  updateProgress();
}

function clampSpeechSpeed(value) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue) || numericValue <= 0) {
    return 1;
  }

  const steppedValue = Math.round(numericValue / SPEECH_SPEED_STEP) * SPEECH_SPEED_STEP;
  return Math.max(SPEECH_SPEED_MIN, Math.min(SPEECH_SPEED_MAX, steppedValue));
}

function setSpeechSpeed(nextSpeed) {
  const now = window.performance.now();
  const previousIntervalMs = speechHighlightIntervalMs();
  const inFlightProgress = state.speechTickStartedAt && currentSessionIsSpeech() && state.speech.playing
    ? Math.max(0, Math.min((now - state.speechTickStartedAt) / previousIntervalMs, 1))
    : 0;

  state.speech.speed = clampSpeechSpeed(nextSpeed);
  syncSpeechSpeedControl();
  if (currentSessionIsSpeech() && state.speech.playing) {
    state.speechTickStartedAt = now - (inFlightProgress * speechHighlightIntervalMs());
    syncSpeechPlaybackTimer();
    syncSpeechContinuousScroll();
  }
}

function adjustSpeechSpeed(delta) {
  setSpeechSpeed(state.speech.speed + delta);
}

function syncSpeechAutoscrollToggle() {
  if (!(speechAutoscrollButton instanceof HTMLButtonElement)) {
    return;
  }

  const hasScript = currentSessionIsSpeech() && speechWordCount() > 0;
  speechAutoscrollButton.disabled = !hasScript
    || state.sessionRecordingMode
    || state.compareSourceAudioPlaying
    || speechTakeFinalizing();
  speechAutoscrollButton.textContent = state.speech.autoscrollEnabled ? "On" : "Off";
  speechAutoscrollButton.title = state.speech.autoscrollEnabled
    ? "Keep the highlighted word centered while the script scrolls."
    : "Scroll the script like end credits and keep the highlighted word centered.";
  speechAutoscrollButton.setAttribute("aria-label", "Speech autoscroll");
  speechAutoscrollButton.setAttribute("aria-pressed", state.speech.autoscrollEnabled ? "true" : "false");
}

function setSpeechAutoscrollEnabled(enabled) {
  state.speech.autoscrollEnabled = Boolean(enabled);
  syncSpeechScrollPadding();
  syncSpeechAutoscrollToggle();

  if (!currentSessionIsSpeech() || !state.speech.autoscrollEnabled) {
    return;
  }

  centerSpeechFocusWord({
    behavior: state.speech.playing ? "smooth" : "auto",
    force: true,
  });
}

function syncSpeechSpeedControl() {
  const speed = clampSpeechSpeed(state.speech.speed);
  const controlsEnabled = currentSessionIsSpeech()
    && !state.speech.loading
    && speechWordCount() > 0
    && !state.sessionRecordingMode
    && !state.compareSourceAudioPlaying
    && !speechTakeFinalizing();

  state.speech.speed = speed;

  if (speechSpeedDecreaseButton instanceof HTMLButtonElement) {
    speechSpeedDecreaseButton.disabled = !controlsEnabled || speed <= SPEECH_SPEED_MIN;
  }

  if (speechSpeedValue instanceof HTMLElement) {
    speechSpeedValue.textContent = `${speed.toFixed(1)}x`;
  }

  if (speechSpeedIncreaseButton instanceof HTMLButtonElement) {
    speechSpeedIncreaseButton.disabled = !controlsEnabled || speed >= SPEECH_SPEED_MAX;
  }
}

function syncSpeechRecordingToggle() {
  if (!(speechRecordingToggleButton instanceof HTMLButtonElement)) {
    return;
  }

  const available = currentSessionIsSpeech() && speechWordCount() > 0;
  const mode = speechRecordingModeValue();
  const nextMode = nextSpeechRecordingMode(mode);
  const modeLabel = speechRecordingModeLabel(mode);
  const nextLabel = speechRecordingModeLabel(nextMode);
  speechRecordingToggleButton.disabled = !available
    || state.sessionRecordingMode
    || state.compareSourceAudioPlaying
    || speechTakeFinalizing();
  speechRecordingToggleButton.textContent = modeLabel;
  speechRecordingToggleButton.title = `Speech recording mode: ${modeLabel}. Click to switch to ${nextLabel}.`;
  speechRecordingToggleButton.setAttribute("aria-label", `Speech recording mode ${modeLabel}. Click to switch to ${nextLabel}.`);
  speechRecordingToggleButton.removeAttribute("aria-pressed");
}

function syncEndSpeechButton() {
  if (!(endSpeechButton instanceof HTMLButtonElement)) {
    return;
  }

  const hasScript = currentSessionIsSpeech() && speechWordCount() > 0;
  const controlsBusy = state.sessionRecordingMode || state.compareSourceAudioPlaying || speechTakeFinalizing();
  let actionLabel = "End speech";
  if (speechTakeFinalizing()) {
    actionLabel = "Finishing speech recording";
  } else if (!speechRecordingEnabled() || speechRecordingReviewReady()) {
    actionLabel = "Reset speech";
  }

  endSpeechButton.hidden = !currentSessionIsSpeech();
  endSpeechButton.disabled = !hasScript || controlsBusy;
  endSpeechButton.setAttribute("aria-label", actionLabel);
  endSpeechButton.title = actionLabel;
}

function buildSpeechPracticeItem(text) {
  const script = normalizeSpeechScriptText(text);
  return {
    slug: "",
    title: "Speech Mode",
    line_count: script ? 1 : 0,
    updated_at: "",
    source_type: "speech",
    source: "",
    tags: [],
    favorite: false,
    created_at: "",
    last_practiced_at: "",
    practice_count: 0,
    voice: "",
    secondary_voice: "",
    conversation_enabled: false,
    prompt: "",
    content: script,
    lines: script
      ? [{
        id: 1,
        german: script,
        english: "",
        audio_url: "",
        voice: "",
      }]
      : [],
  };
}

function speechScriptFromSavedItem(item) {
  const content = normalizeSpeechScriptText(item?.content || "").trim();
  const sourceType = String(item?.source_type || "").trim().toLocaleLowerCase();
  if (sourceType === "speech" && content) {
    return content;
  }
  if (!Array.isArray(item?.lines)) {
    return content;
  }
  const scriptFromLines = item.lines
    .map((line) => normalizeSpeechScriptText(line?.german || "").trim())
    .filter(Boolean)
    .join("\n");
  return scriptFromLines || content;
}

function flattenedSpeechMeaningsForSavedItem(item) {
  if (!Array.isArray(item?.lines)) {
    return [];
  }

  const meanings = [];
  const seen = new Set();
  for (const line of item.lines) {
    for (const meaning of normalizePracticeLineSpeechMeanings(line?.speech_meanings)) {
      const key = String(meaning.key || "").trim();
      if (!key || seen.has(key)) {
        continue;
      }
      seen.add(key);
      meanings.push(meaning);
    }
  }
  return meanings;
}

function speechSourceLinesForSavedItem(item) {
  if (!Array.isArray(item?.lines)) {
    return [];
  }
  return item.lines
    .map((line) => ({
      id: Math.max(0, Number(line?.id) || 0),
      german: normalizeSpeechScriptText(line?.german || "").trim(),
      speech_meanings: normalizePracticeLineSpeechMeanings(line?.speech_meanings),
    }))
    .filter((line) => line.id && line.german);
}

function speechSourceLinesFromPracticeItem(item) {
  const speechLine = Array.isArray(item?.lines) ? item.lines[0] : null;
  if (!Array.isArray(speechLine?.speech_source_lines)) {
    return [];
  }

  return speechLine.speech_source_lines
    .map((line) => ({
      id: Math.max(0, Number(line?.id) || 0),
      german: normalizeSpeechScriptText(line?.german || "").trim(),
      speech_meanings: normalizePracticeLineSpeechMeanings(line?.speech_meanings),
    }))
    .filter((line) => line.id && line.german);
}

function speechAnnotationsForSavedItem(item, script) {
  const lines = Array.isArray(item?.lines) ? item.lines : [];
  const scriptTokens = tokenizePracticeGerman(script).tokens;
  if (!lines.length || !scriptTokens.length) {
    return null;
  }

  const highlights = [];
  let sawStoredAnnotations = false;
  let tokenOffset = 0;

  for (const line of lines) {
    const german = normalizeSpeechScriptText(line?.german || "").trim();
    if (!german) {
      continue;
    }

    const lineTokens = tokenizePracticeGerman(german).tokens;
    if (!lineTokens.length) {
      continue;
    }

    for (let index = 0; index < lineTokens.length; index += 1) {
      if (scriptTokens[tokenOffset + index] !== lineTokens[index]) {
        return null;
      }
    }

    if (lineHasStoredGrammarAnnotations(line)) {
      sawStoredAnnotations = true;
      for (const highlight of line.annotations.highlights || []) {
        highlights.push({
          ...highlight,
          token_index: Number(highlight.token_index) + tokenOffset,
        });
      }
    }

    tokenOffset += lineTokens.length;
  }

  if (tokenOffset !== scriptTokens.length || !sawStoredAnnotations) {
    return null;
  }

  return {
    tokens: scriptTokens,
    highlights,
  };
}

function speechPracticeItemFromSavedItem(item) {
  const existingSourceLines = speechSourceLinesFromPracticeItem(item);
  const normalized = normalizeSavedPreviewItem(item);
  const script = speechScriptFromSavedItem(normalized);
  const speechMeanings = flattenedSpeechMeaningsForSavedItem(normalized);
  const speechAnnotations = speechAnnotationsForSavedItem(normalized, script);
  const speechLine = {
    id: 1,
    german: script,
    english: "",
    audio_url: "",
    voice: "",
    speech_source_lines: existingSourceLines.length
      ? existingSourceLines
      : speechSourceLinesForSavedItem(normalized),
  };
  if (speechMeanings.length) {
    speechLine.speech_meanings = speechMeanings;
  }
  if (speechAnnotations) {
    speechLine.annotations = speechAnnotations;
  }

  return {
    ...normalized,
    source_type: normalized.source_type || "speech",
    content: script,
    line_count: script ? 1 : 0,
    lines: script ? [speechLine] : [],
  };
}

function tokenizePracticeGerman(text) {
  const value = String(text || "");
  const segments = [];
  const tokens = [];
  let wordIndex = 0;

  for (const match of value.matchAll(PRACTICE_TEXT_SEGMENT_RE)) {
    const part = match[0];
    if (!part) {
      continue;
    }
    const start = Number.isInteger(match.index) ? match.index : 0;
    const end = start + part.length;

    if (/^\s+$/u.test(part)) {
      segments.push({
        text: part,
        kind: "whitespace",
        tokenIndex: -1,
        wordIndex: null,
        start,
        end,
      });
      continue;
    }

    const isWord = /[\p{L}\d]/u.test(part);
    const tokenIndex = tokens.length;
    tokens.push(part);
    segments.push({
      text: part,
      kind: isWord ? "word" : "punctuation",
      tokenIndex,
      wordIndex: isWord ? wordIndex : null,
      start,
      end,
    });
    if (isWord) {
      wordIndex += 1;
    }
  }

  return { segments, tokens };
}

function sentenceContextForSegment(text, segment) {
  const value = String(text || "");
  if (!value || !segment || !Number.isInteger(segment.start) || !Number.isInteger(segment.end)) {
    return value.trim();
  }

  let start = 0;
  for (let index = Math.max(0, segment.start - 1); index >= 0; index -= 1) {
    const char = value[index];
    if (char === "\n" || SENTENCE_END_RE.test(char)) {
      start = index + 1;
      break;
    }
  }

  let end = value.length;
  for (let index = Math.min(value.length, segment.end); index < value.length; index += 1) {
    const char = value[index];
    if (char === "\n") {
      end = index;
      break;
    }
    if (SENTENCE_END_RE.test(char)) {
      end = index + 1;
      while (end < value.length && SENTENCE_CLOSER_RE.test(value[end])) {
        end += 1;
      }
      break;
    }
  }

  return value.slice(start, end).trim() || value.trim();
}

function normalizeAnnotationTokens(tokens) {
  if (!Array.isArray(tokens)) {
    return [];
  }

  return tokens
    .map((token) => String(token ?? ""))
    .filter((token) => token && !/^\s+$/u.test(token));
}

function normalizeGrammarHighlight(value, tokens) {
  if (!value || typeof value !== "object") {
    return null;
  }

  const type = String(value.type || "").trim();
  if (!GRAMMAR_HIGHLIGHT_TYPES.has(type)) {
    return null;
  }

  const tokenIndex = Number.parseInt(value.token_index, 10);
  if (!Number.isInteger(tokenIndex) || tokenIndex < 0 || tokenIndex >= tokens.length) {
    return null;
  }

  const tokenText = tokens[tokenIndex];
  const normalized = {
    type,
    token_index: tokenIndex,
    surface: String(value.surface || "").trim() || tokenText,
  };

  const groupId = String(value.group_id || "").trim();
  if (groupId) {
    normalized.group_id = groupId;
  }

  if (type === "noun_gender") {
    const gender = String(value.gender || "").trim().toLocaleLowerCase();
    if (!GRAMMAR_GENDER_VALUES.has(gender)) {
      return null;
    }
    normalized.gender = gender;
    const article = String(value.article || "").trim();
    if (article) {
      normalized.article = article;
    }
    return normalized;
  }
  return normalized;
}

function normalizePracticeLineAnnotations(value, german) {
  if (!value || typeof value !== "object") {
    return null;
  }

  const tokenized = tokenizePracticeGerman(german);
  const providedTokens = normalizeAnnotationTokens(value.tokens);
  const tokens = providedTokens.length ? providedTokens : tokenized.tokens;
  if (!tokens.length || tokens.length !== tokenized.tokens.length) {
    return null;
  }

  for (let index = 0; index < tokens.length; index += 1) {
    if (tokens[index] !== tokenized.tokens[index]) {
      return null;
    }
  }

  if (!Array.isArray(value.highlights)) {
    return null;
  }

  const highlights = [];
  const seen = new Set();
  for (const item of value.highlights) {
    const normalized = normalizeGrammarHighlight(item, tokens);
    if (!normalized) {
      continue;
    }

    const dedupeKey = JSON.stringify(normalized);
    if (seen.has(dedupeKey)) {
      continue;
    }
    seen.add(dedupeKey);
    highlights.push(normalized);
  }

  return { tokens, highlights };
}

function normalizePracticeLineNote(value) {
  return String(value || "")
    .replace(/\r\n?/gu, "\n")
    .trim();
}

function normalizePracticeLineSpeechMeanings(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const meanings = [];
  const seen = new Set();
  for (const item of items) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const key = String(item.key || "").trim();
    const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
    const context = String(item.context || "").trim();
    if (!key || !meaningMarkdown || !context) {
      continue;
    }
    const dedupeKey = key.toLocaleLowerCase();
    if (seen.has(dedupeKey)) {
      continue;
    }
    seen.add(dedupeKey);
    meanings.push({
      key,
      token_index: normalizeSpeechMeaningTokenIndex(item.token_index),
      occurrence_index: normalizeSpeechMeaningOccurrenceIndex(item.occurrence_index),
      word: String(item.word || "").trim(),
      surface_word: String(item.surface_word || item.word || "").trim(),
      context,
      lemma: normalizeVocabLemma(item.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
      meaning_markdown: meaningMarkdown,
      updated_at: String(item.updated_at || "").trim(),
    });
  }

  meanings.sort((left, right) => {
    const updatedComparison = right.updated_at.localeCompare(left.updated_at);
    if (updatedComparison !== 0) {
      return updatedComparison;
    }
    return right.key.localeCompare(left.key);
  });
  return meanings;
}

function normalizePracticeLine(line, fallbackId = 0, defaultVoice = "") {
  if (!line || typeof line !== "object" || Array.isArray(line)) {
    return null;
  }

  const german = String(line.german || "").trim();
  if (!german) {
    return null;
  }

  const normalizedLine = {
    id: Math.max(0, Number(line.id) || fallbackId),
    german,
    english: String(line.english || "").trim(),
    audio_url: String(line.audio_url || "").trim(),
    voice: String(line.voice || defaultVoice || "").trim(),
  };

  const speakerSlot = Number(line.speaker_slot);
  if (speakerSlot === 0 || speakerSlot === 1) {
    normalizedLine.speaker_slot = speakerSlot;
  }

  const speakerName = String(line.speaker_name || "").trim();
  if (speakerName) {
    normalizedLine.speaker_name = speakerName;
  }

  const annotations = normalizePracticeLineAnnotations(line.annotations, german);
  if (annotations) {
    normalizedLine.annotations = annotations;
  }

  const noteMarkdown = normalizePracticeLineNote(line.note_markdown);
  if (noteMarkdown) {
    normalizedLine.note_markdown = noteMarkdown;
  }
  const speechMeanings = normalizePracticeLineSpeechMeanings(line.speech_meanings);
  if (speechMeanings.length) {
    normalizedLine.speech_meanings = speechMeanings;
  }

  return normalizedLine;
}

function normalizePracticeLines(lines, defaultVoice = "") {
  if (!Array.isArray(lines)) {
    return [];
  }

  const normalized = [];
  for (let index = 0; index < lines.length; index += 1) {
    const line = normalizePracticeLine(lines[index], index + 1, defaultVoice);
    if (line) {
      normalized.push(line);
    }
  }
  return normalized;
}

function createPreviewCanMergeLines() {
  return !conversationModeEnabled()
    && createPreviewHasLines()
    && !state.createPreview.loading
    && !state.createPreview.stale;
}

function createPreviewCanUndoMerge() {
  return !conversationModeEnabled()
    && Array.isArray(state.createPreview.undoStack)
    && state.createPreview.undoStack.length > 0
    && !state.createPreview.loading
    && !state.createPreview.stale;
}

function shouldReuseCreatePreviewLines() {
  return !conversationModeEnabled()
    && createPreviewHasLines()
    && !state.createPreview.loading
    && !state.createPreview.stale;
}

function clearCreatePreviewUndoHistory() {
  state.createPreview.undoStack = [];
}

function serializeCreatePreviewLines(lines = state.createPreview.lines) {
  if (!Array.isArray(lines)) {
    return "";
  }

  return lines
    .map((line) => String(line?.text || "").trim())
    .filter(Boolean)
    .join("\n");
}

function applyCreatePreviewMerge(index) {
  if (!createPreviewCanMergeLines()) {
    return;
  }

  const mergeIndex = Number(index);
  if (!Number.isInteger(mergeIndex) || mergeIndex < 0) {
    return;
  }

  const current = state.createPreview.lines[mergeIndex];
  const next = state.createPreview.lines[mergeIndex + 1];
  if (!current || !next) {
    return;
  }

  const mergedText = [current.text, next.text]
    .map((value) => String(value || "").trim())
    .filter(Boolean)
    .join(" ");
  if (!mergedText) {
    return;
  }

  state.createPreview.undoStack.push({
    lines: state.createPreview.lines.map((line) => ({
      text: String(line?.text || "").trim(),
      speakerSlot: line?.speakerSlot === 0 || line?.speakerSlot === 1 ? line.speakerSlot : null,
      speakerName: String(line?.speakerName || "").trim(),
    })),
    lineCount: state.createPreview.lineCount || state.createPreview.lines.length,
    textareaValue: textInput.value,
  });

  const nextLines = [...state.createPreview.lines];
  nextLines.splice(mergeIndex, 2, {
    text: mergedText,
    speakerSlot: null,
    speakerName: "",
  });

  clearCreatePreviewDebounce();
  state.createPreview.lines = nextLines;
  state.createPreview.lineCount = nextLines.length;
  state.createPreview.message = "";
  state.createPreview.stale = false;
  textInput.value = serializeCreatePreviewLines(nextLines);
  renderCreatePreview();
  syncCreateButtonState();
}

function undoCreatePreviewMerge() {
  if (!createPreviewCanUndoMerge()) {
    return;
  }

  const previousState = state.createPreview.undoStack.pop();
  if (!previousState || !Array.isArray(previousState.lines)) {
    clearCreatePreviewUndoHistory();
    renderCreatePreview();
    syncCreateButtonState();
    return;
  }

  clearCreatePreviewDebounce();
  state.createPreview.lines = previousState.lines;
  state.createPreview.lineCount = Math.max(0, Number(previousState.lineCount) || previousState.lines.length);
  state.createPreview.message = "";
  state.createPreview.stale = false;
  textInput.value = typeof previousState.textareaValue === "string"
    ? previousState.textareaValue
    : serializeCreatePreviewLines(previousState.lines);
  renderCreatePreview();
  syncCreateButtonState();
}

function createPreviewBadgeLabel(speakerSlot, speakerName = "") {
  const normalizedSpeakerName = String(speakerName || "").trim();
  if (normalizedSpeakerName) {
    return normalizedSpeakerName;
  }
  return speakerSlot === 1 ? "Voice 2" : "Voice 1";
}

function availableVoiceOptions(source = secondaryVoiceSelect) {
  if (Array.isArray(source)) {
    return source
      .map((option) => String(option || "").trim())
      .filter(Boolean);
  }
  if (!(source instanceof HTMLSelectElement)) {
    return [];
  }
  return Array.from(source.options)
    .map((option) => String(option.value || "").trim())
    .filter(Boolean);
}

function firstAlternativeVoice(primaryVoice, preferredVoice = "", optionsSource = secondaryVoiceSelect) {
  const options = availableVoiceOptions(optionsSource);
  if (!options.length) {
    return "";
  }
  if (preferredVoice && preferredVoice !== primaryVoice && options.includes(preferredVoice)) {
    return preferredVoice;
  }
  return options.find((voice) => voice !== primaryVoice) || options[0];
}

function syncConversationCreateState() {
  const enabled = conversationModeEnabled();

  if (conversationDetails instanceof HTMLElement) {
    conversationDetails.hidden = !enabled;
  }
  if (secondaryVoiceField instanceof HTMLElement) {
    secondaryVoiceField.hidden = false;
  }
  if (conversationHelpText instanceof HTMLElement) {
    conversationHelpText.hidden = false;
  }
  if (secondaryVoiceSelect instanceof HTMLSelectElement) {
    const nextSecondaryVoice = firstAlternativeVoice(
      voiceSelect.value,
      secondaryVoiceSelect.value || state.defaultSecondaryVoice,
      secondaryVoiceSelect,
    );
    if (nextSecondaryVoice) {
      secondaryVoiceSelect.value = nextSecondaryVoice;
    }
    secondaryVoiceSelect.disabled = !enabled || availableVoiceOptions(secondaryVoiceSelect).length <= 1;
  }
}

function populateVoiceOptions(selectElement, voices, selectedVoice = "") {
  if (!(selectElement instanceof HTMLSelectElement)) {
    return;
  }

  const voiceOptions = Array.isArray(voices) ? voices : [];
  const resolvedSelection = voiceOptions.includes(selectedVoice) ? selectedVoice : (voiceOptions[0] || "");
  selectElement.innerHTML = "";
  for (const voice of voiceOptions) {
    const option = document.createElement("option");
    option.value = voice;
    option.textContent = voice.charAt(0).toUpperCase() + voice.slice(1);
    option.selected = voice === resolvedSelection;
    selectElement.append(option);
  }
}

function renderCreatePreview() {
  if (
    !(createPreviewPanel instanceof HTMLElement)
    || !(createPreviewSummary instanceof HTMLElement)
    || !(createPreviewUndoButton instanceof HTMLButtonElement)
    || !(createPreviewStatus instanceof HTMLElement)
    || !(createPreviewList instanceof HTMLOListElement)
  ) {
    return;
  }

  const hasLines = createPreviewHasLines();
  const lineCount = Math.max(0, Number(state.createPreview.lineCount) || state.createPreview.lines.length);
  createPreviewPanel.classList.toggle("is-stale", state.createPreview.stale && hasLines);
  createPreviewSummary.textContent = hasLines
    ? (conversationModeEnabled()
      ? `${lineCount} ${lineCount === 1 ? "turn" : "turns"} • alternating voices`
      : `${lineCount} ${lineCount === 1 ? "line" : "lines"}`)
    : createPreviewEmptySummaryText();
  createPreviewUndoButton.disabled = !createPreviewCanUndoMerge();
  createPreviewStatus.textContent = String(state.createPreview.message || "").trim();
  createPreviewList.replaceChildren();

  if (hasLines) {
    const mergeEnabled = createPreviewCanMergeLines();
    for (const [index, line] of state.createPreview.lines.entries()) {
      const item = document.createElement("li");
      const lineNumber = document.createElement("span");
      lineNumber.className = "create-preview-line-index";
      lineNumber.textContent = `${index + 1}.`;
      if (conversationModeEnabled() && (line?.speakerSlot === 0 || line?.speakerSlot === 1)) {
        const wrapper = document.createElement("div");
        wrapper.className = "create-preview-line";

        const badge = document.createElement("span");
        badge.className = "create-preview-line-badge";
        if (line.speakerName) {
          badge.classList.add("create-preview-line-badge-name");
        }
        badge.textContent = createPreviewBadgeLabel(line.speakerSlot, line.speakerName);

        const text = document.createElement("span");
        text.className = "create-preview-line-text";
        text.textContent = line.text;

        wrapper.append(lineNumber, badge, text);
        item.append(wrapper);
      } else {
        const wrapper = document.createElement("div");
        wrapper.className = "create-preview-line create-preview-line-mergeable";

        wrapper.append(lineNumber);

        const text = document.createElement("span");
        text.className = "create-preview-line-text";
        text.textContent = line?.text || "";
        wrapper.append(text);

        if (mergeEnabled && index < state.createPreview.lines.length - 1) {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "create-preview-merge-button";
          button.dataset.action = "merge-create-preview-line";
          button.dataset.lineIndex = String(index);
          button.setAttribute("aria-label", `Merge line ${index + 1} with line ${index + 2}`);
          button.title = `Merge line ${index + 1} with line ${index + 2}`;
          button.innerHTML = `
            <span class="create-preview-merge-button-label">Merge</span>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M6.2 8.2h7.4v8.1"
                fill="none"
                stroke="currentColor"
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="1.8"
              ></path>
              <path
                d="m10.9 13.5 2.7 2.8 2.8-2.8"
                fill="none"
                stroke="currentColor"
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="1.8"
              ></path>
            </svg>
          `;
          wrapper.append(button);
        }

        item.append(wrapper);
      }
      createPreviewList.append(item);
    }
  }

  scheduleSavedLibraryLayoutUpdate();
}

function clearCreatePreviewDebounce() {
  if (!createPreviewDebounceTimer) {
    return;
  }

  window.clearTimeout(createPreviewDebounceTimer);
  createPreviewDebounceTimer = null;
}

function resetCreatePreview({ render = true, syncButtons = true } = {}) {
  clearCreatePreviewDebounce();
  state.createPreview.requestId += 1;
  state.createPreview.loading = false;
  state.createPreview.lines = [];
  state.createPreview.lineCount = 0;
  clearCreatePreviewUndoHistory();
  state.createPreview.message = "";
  state.createPreview.stale = false;

  if (render) {
    setPreviewLinesButtonLoading(false);
    renderCreatePreview();
  }
  if (syncButtons) {
    syncCreateButtonState();
  }
}

function invalidateCreatePreview() {
  const text = textInput.value.trim();
  clearCreatePreviewDebounce();
  if (!text) {
    resetCreatePreview();
    return;
  }

  const hasExistingLines = createPreviewHasLines();
  state.createPreview.requestId += 1;
  state.createPreview.loading = false;
  clearCreatePreviewUndoHistory();
  state.createPreview.stale = hasExistingLines;
  state.createPreview.message = CREATE_PREVIEW_QUEUED_MESSAGE;
  if (!hasExistingLines) {
    state.createPreview.lines = [];
    state.createPreview.lineCount = 0;
  }

  setPreviewLinesButtonLoading(false);
  renderCreatePreview();
  syncCreateButtonState();
  createPreviewDebounceTimer = window.setTimeout(() => {
    createPreviewDebounceTimer = null;
    void previewLinesFromText();
  }, CREATE_PREVIEW_DEBOUNCE_MS);
}

function createFormIsComplete() {
  return Boolean(titleInput.value.trim() && textInput.value.trim());
}

function syncCreateButtonState() {
  if (previewLinesButton instanceof HTMLButtonElement) {
    previewLinesButton.disabled = state.creatingText
      || state.createPreview.loading
      || !textInput.value.trim();
    setPreviewLinesButtonLoading(state.createPreview.loading);
  }
  saveTextButton.disabled = state.creatingText
    || !state.serverStatus?.api_key_present
    || !createFormIsComplete();
  renderSuggestedTagPicker(
    tagSuggestionSelect,
    addSuggestedTagButton,
    state.createTags,
    state.creatingText,
  );
  syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
  syncSetupViewButtons();
}

function resetCreateTextComposer() {
  titleInput.value = "";
  textInput.value = "";
  tagsInput.value = "";
  if (sourceInput instanceof HTMLInputElement) {
    sourceInput.value = "";
  }
  setCreateTags([]);
  resetCreatePreview({ render: true, syncButtons: false });
  promptInput.value = state.defaultVoicePrompt;
  if (conversationToggle instanceof HTMLInputElement) {
    conversationToggle.checked = false;
  }

  if (Array.from(voiceSelect.options).some((option) => option.value === state.defaultVoice)) {
    voiceSelect.value = state.defaultVoice;
  } else if (voiceSelect.options.length) {
    voiceSelect.selectedIndex = 0;
  }
  if (secondaryVoiceSelect instanceof HTMLSelectElement) {
    const nextSecondaryVoice = firstAlternativeVoice(
      voiceSelect.value,
      state.defaultSecondaryVoice,
      secondaryVoiceSelect,
    );
    if (nextSecondaryVoice) {
      secondaryVoiceSelect.value = nextSecondaryVoice;
    }
  }

  syncConversationCreateState();
  setSourceStatus("");
  syncCreateButtonState();
}

function libraryTagKey(tag) {
  return String(tag || "")
    .trim()
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "");
}

function normalizeLibraryTags(value) {
  const rawItems = Array.isArray(value)
    ? value
    : (typeof value === "string" ? value.split(/[,\n]/) : []);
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
    : (typeof value === "string" ? value.split(/[,\n]/) : []);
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

function legacyLibraryTagFromItem(item) {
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

function syncTagAddButtonState(input, button, disabled = false) {
  if (!(input instanceof HTMLInputElement) || !(button instanceof HTMLButtonElement)) {
    return;
  }
  button.disabled = disabled || !String(input.value || "").trim();
}

function syncSelectAddButtonState(select, button, disabled = false) {
  if (!(select instanceof HTMLSelectElement) || !(button instanceof HTMLButtonElement)) {
    return;
  }
  button.disabled = disabled || !String(select.value || "").trim();
}

function renderTagChipList(list, tags, action, disabled = false, emptyText = "No tags yet.") {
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
    removeButton.textContent = "×";
    removeButton.disabled = disabled;

    chip.append(label, removeButton);
    list.append(chip);
  });
}

function renderCreateTagsEditor() {
  renderTagEditor("create");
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

  if (kind === "saved-preview") {
    return {
      tags: state.savedPreviewEdit.tags,
      setTags: setSavedPreviewEditTags,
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

function renderSavedTagFilter(editorDisabled = false) {
  if (!(savedTagPicker instanceof HTMLSelectElement)) {
    return;
  }

  const availableTags = libraryTagOptions();
  const selectedTag = libraryTagKey(state.savedLibrary.tag);
  const hasSelectedTag = selectedTag && availableTags.some((tag) => libraryTagKey(tag) === selectedTag);
  setSelectOptions(
    savedTagPicker,
    ["", ...availableTags],
    (value) => (value ? value : "All tags"),
    hasSelectedTag ? state.savedLibrary.tag : "",
  );
  savedTagPicker.disabled = editorDisabled || !availableTags.length;
}

function setCreateTags(tags) {
  state.createTags = canonicalizeLibraryTags(tags);
  renderCreateTagsEditor();
}

function setSpeechTags(tags) {
  state.speechTags = canonicalizeLibraryTags(tags);
  renderTagEditor("speech");
  syncSpeechComposer();
}

function setSavedPreviewEditTags(tags) {
  state.savedPreviewEdit.tags = canonicalizeLibraryTags(tags);
  renderSavedPreview();
}

function setSavedLibraryFilterTag(tag) {
  state.savedLibrary.tag = canonicalizeLibraryTags(tag)[0] || "";
  renderSavedLibraryList();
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

function normalizeSavedLibraryItem(item, { catalog = null } = {}) {
  const legacyFormatTag = legacyLibraryTagFromItem(item);
  const rawTags = normalizeLibraryTags([
    ...(Array.isArray(item?.tags) ? item.tags : []),
    ...(Array.isArray(item?.topics) ? item.topics : []),
    ...(legacyFormatTag ? [legacyFormatTag] : []),
  ]);
  const defaultVoice = String(item?.voice || "").trim();
  const lines = normalizePracticeLines(item?.lines, defaultVoice);
  const hasAudio = Object.prototype.hasOwnProperty.call(item || {}, "has_audio")
    ? Boolean(item?.has_audio)
    : lines.some((line) => Boolean(String(line.audio_url || "").trim()));
  return {
    slug: String(item?.slug || "").trim(),
    title: String(item?.title || "").trim() || "Untitled text",
    line_count: Math.max(0, Number(item?.line_count) || lines.length),
    updated_at: String(item?.updated_at || "").trim(),
    source_type: String(item?.source_type || "").trim() || "manual",
    source: normalizeSourceText(item?.source),
    tags: catalog ? canonicalizeLibraryTags(rawTags, { catalog }) : rawTags,
    has_audio: hasAudio,
    favorite: Boolean(item?.favorite),
    created_at: String(item?.created_at || "").trim(),
    last_practiced_at: String(item?.last_practiced_at || "").trim(),
    practice_count: Math.max(0, Number(item?.practice_count) || 0),
    voice: String(item?.voice || "").trim(),
    secondary_voice: String(item?.secondary_voice || "").trim(),
    conversation_enabled: Boolean(item?.conversation_enabled),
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

function savedItemHasAudio(item) {
  if (Object.prototype.hasOwnProperty.call(item || {}, "has_audio")) {
    return Boolean(item?.has_audio);
  }
  return savedItemAudioUrls(item).length > 0;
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

function savedPreviewEditHasChanges() {
  const sourceChanged = normalizeSourceText(state.savedPreviewEdit.source)
    !== normalizeSourceText(state.savedPreviewEdit.initialSource);
  const tagsChanged = tagListSignature(state.savedPreviewEdit.tags)
    !== tagListSignature(state.savedPreviewEdit.initialTags);
  return state.savedPreviewEdit.editing
    && (sourceChanged || tagsChanged);
}

function resetSavedPreviewEditState({ closeDiscardDialog = true } = {}) {
  state.savedPreviewEdit.editing = false;
  state.savedPreviewEdit.saving = false;
  state.savedPreviewEdit.source = "";
  state.savedPreviewEdit.initialSource = "";
  state.savedPreviewEdit.tags = [];
  state.savedPreviewEdit.initialTags = [];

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
  window.requestAnimationFrame(() => {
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

  window.requestAnimationFrame(() => {
    if (!document.contains(returnFocusTarget) || returnFocusTarget.hidden) {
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
    const confirmed = window.confirm("Discard your unsaved source and tag changes?");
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
  state.savedPreviewEdit.initialSource = normalizeSourceText(activeItem.source);
  state.savedPreviewEdit.source = normalizeSourceText(activeItem.source);
  state.savedPreviewEdit.initialTags = canonicalizeLibraryTags(activeItem.tags);
  state.savedPreviewEdit.tags = canonicalizeLibraryTags(activeItem.tags);
  state.savedPreview.message = "";
  renderSavedLibraryList();
  renderSavedPreview();

  window.requestAnimationFrame(() => {
    if (savedPreviewSourceInput instanceof HTMLInputElement && !savedPreviewSourceInput.disabled) {
      savedPreviewSourceInput.focus();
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
      window.requestAnimationFrame(() => {
        if (document.contains(focusTarget) && !focusTarget.hidden && !focusTarget.disabled) {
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

function deleteDialogTextForItem(title, audioCount) {
  const safeTitle = String(title || "").trim() || "this text";
  if (audioCount <= 0) {
    return `This will remove "${safeTitle}" from your library.`;
  }

  return `This will remove "${safeTitle}" from your library and also delete the associated audio.`;
}

function deleteSuccessMessage(title, relatedAudioCount, deletedAudioCount) {
  const safeTitle = String(title || "").trim() || "Untitled text";
  if (relatedAudioCount <= 0) {
    return `Deleted "${safeTitle}".`;
  }

  if (deletedAudioCount >= relatedAudioCount) {
    return `Deleted "${safeTitle}" and ${deletedAudioCount} audio file${deletedAudioCount === 1 ? "" : "s"}.`;
  }

  if (deletedAudioCount > 0) {
    const keptAudioCount = Math.max(0, relatedAudioCount - deletedAudioCount);
    return `Deleted "${safeTitle}". Removed ${deletedAudioCount} audio file${deletedAudioCount === 1 ? "" : "s"} and kept ${keptAudioCount} shared audio file${keptAudioCount === 1 ? "" : "s"}.`;
  }

  return `Deleted "${safeTitle}". Kept ${relatedAudioCount} shared audio file${relatedAudioCount === 1 ? "" : "s"}.`;
}

function savedPreviewMetadataSuccessMessage() {
  return "Updated source and tags.";
}

function syncSavedPreviewSaveButtonState() {
  if (!(saveSavedPreviewButton instanceof HTMLButtonElement)) {
    return;
  }

  const activeItem = activeSavedPreviewItem();
  const editing = Boolean(activeItem && state.savedPreviewEdit.editing);
  saveSavedPreviewButton.disabled = !editing
    || state.savedPreviewEdit.saving
    || state.savedLibrary.disabled
    || !savedPreviewEditHasChanges();
  saveSavedPreviewButton.classList.toggle("button-loading", state.savedPreviewEdit.saving);
  saveSavedPreviewButton.textContent = state.savedPreviewEdit.saving ? "Saving" : "Save";
}

function libraryTagOptions() {
  return buildLibraryTagCatalog().map((entry) => entry.label);
}

function setSelectOptions(select, values, formatLabel, currentValue) {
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

function syncSavedLibraryControls() {
  const disabled = state.savedLibrary.disabled || state.savedPreviewEdit.editing || state.savedPreviewEdit.saving;
  const hasItems = Boolean(state.savedLibrary.items.length);
  savedSearchInput.disabled = disabled || !hasItems;
  savedSortSelect.disabled = disabled || !hasItems;
  renderSavedTagFilter(disabled || !hasItems);
}

function syncSavedLibraryFilterOptions() {
  const availableTags = libraryTagOptions();
  const availableTagKeys = new Set(availableTags.map(libraryTagKey));
  if (!availableTagKeys.has(libraryTagKey(state.savedLibrary.tag))) {
    state.savedLibrary.tag = "";
  }
  savedSearchInput.value = state.savedLibrary.query;
  savedSortSelect.value = state.savedLibrary.sort;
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
  const items = state.savedLibrary.items.filter((item) => {
    if (state.savedLibrary.sort === "with-audio" && !savedItemHasAudio(item)) {
      return false;
    }
    if (state.savedLibrary.sort === "without-audio" && savedItemHasAudio(item)) {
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
  const sortMode = ["with-audio", "without-audio"].includes(state.savedLibrary.sort)
    ? "recent"
    : state.savedLibrary.sort;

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
      const practiceDelta = (right.practice_count || 0) - (left.practice_count || 0);
      if (practiceDelta !== 0) {
        return practiceDelta;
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
      const lineDelta = (left.line_count || 0) - (right.line_count || 0);
      if (lineDelta !== 0) {
        return lineDelta;
      }
      return collator.compare(left.title, right.title);
    }
    if (sortMode === "longest") {
      const lineDelta = (right.line_count || 0) - (left.line_count || 0);
      if (lineDelta !== 0) {
        return lineDelta;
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

function renderSavedLibraryList() {
  syncSavedLibraryFilterOptions();
  savedLibraryList.innerHTML = "";

  if (state.savedLibrary.disabled) {
    const copy = document.createElement("p");
    copy.className = "saved-library-empty";
    copy.textContent = "Library unavailable.";
    savedLibraryList.append(copy);
    scheduleSavedLibraryLayoutUpdate();
    return;
  }

  if (!state.savedLibrary.items.length) {
    const copy = document.createElement("p");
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
    const copy = document.createElement("p");
    copy.className = "saved-library-empty";
    copy.textContent = "No library texts match the current filters.";
    savedLibraryList.append(copy);
    scheduleSavedLibraryLayoutUpdate();
    return;
  }

  for (const item of visibleItems) {
    const card = document.createElement("article");
    card.className = "saved-library-item";
    card.dataset.savedSlug = item.slug;
    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.setAttribute("aria-label", `Open ${item.title}`);
    if (item.slug === currentSavedLibrarySelection()) {
      card.classList.add("active");
    }

    const head = document.createElement("div");
    head.className = "saved-library-head";

    const titleGroup = document.createElement("div");
    titleGroup.className = "saved-library-title-group";

    const title = document.createElement("strong");
    title.className = "saved-library-title";
    title.textContent = item.title;

    const hasAudio = savedItemHasAudio(item);
    const lineCount = document.createElement("span");
    lineCount.className = "saved-library-count";
    lineCount.textContent = `${item.line_count || (item.lines?.length || 0)} lines`;

    const mediaBadge = document.createElement("span");
    mediaBadge.className = `saved-library-media-badge${hasAudio ? " has-audio" : " speech-only"}`;
    mediaBadge.title = hasAudio ? "Text with audio" : "Speech text without audio";
    mediaBadge.setAttribute("aria-label", mediaBadge.title);
    mediaBadge.innerHTML = hasAudio
      ? `
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M5 9.5v5h3.3l4.2 3.3c.55.43 1.35.04 1.35-.67V6.87c0-.71-.8-1.1-1.35-.67L8.3 9.5H5z" fill="currentColor"></path>
          <path d="M16.2 8.3a5 5 0 0 1 0 7.4" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
        </svg>
      `
      : `
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M6 5.5h12M6 9.5h12M6 13.5h9M6 17.5h7" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
        </svg>
      `;

    titleGroup.append(title);
    if (hasAudio) {
      titleGroup.append(lineCount);
    }

    const favoriteButton = document.createElement("button");
    favoriteButton.type = "button";
    favoriteButton.className = `saved-library-favorite${item.favorite ? " active" : ""}`;
    favoriteButton.dataset.action = "toggle-saved-favorite";
    favoriteButton.dataset.savedSlug = item.slug;
    favoriteButton.setAttribute("aria-pressed", item.favorite ? "true" : "false");
    favoriteButton.setAttribute("aria-label", item.favorite ? "Remove favorite" : "Add favorite");
    favoriteButton.title = item.favorite ? "Remove favorite" : "Add favorite";
    favoriteButton.textContent = item.favorite ? "★" : "☆";
    favoriteButton.disabled = state.savedPreviewEdit.editing || state.savedPreviewEdit.saving;

    const headSide = document.createElement("div");
    headSide.className = "saved-library-head-side";
    headSide.append(favoriteButton);

    head.append(titleGroup, headSide);
    card.append(head);

    const chips = document.createElement("div");
    chips.className = "saved-library-chips";

    for (const tag of item.tags.slice(0, 4)) {
      const tagChip = document.createElement("span");
      tagChip.className = "saved-library-chip";
      tagChip.textContent = tag;
      chips.append(tagChip);
    }

    if (chips.childElementCount) {
      card.append(chips);
    }

    const meta = document.createElement("p");
    meta.className = "saved-library-meta";
    const metaParts = [];
    if (item.practice_count > 0) {
      metaParts.push(`Practiced ${item.practice_count} time${item.practice_count === 1 ? "" : "s"}`);
    }
    const practicedAt = formatSavedLibraryTimestamp(item.last_practiced_at);
    if (practicedAt) {
      metaParts.push(`Last practiced ${practicedAt}`);
    }
    if (!metaParts.length) {
      metaParts.push("Not practiced yet");
    }
    meta.textContent = metaParts.join(" • ");

    const footer = document.createElement("div");
    footer.className = "saved-library-footer";
    footer.append(meta, mediaBadge);
    card.append(footer);

    savedLibraryList.append(card);
  }

  scheduleSavedLibraryLayoutUpdate();
}

function renderSavedPreview() {
  const activeItem = activeSavedPreviewItem();
  const message = normalizeUiText(state.savedPreview.message);
  const editing = Boolean(activeItem && state.savedPreviewEdit.editing);
  const previewDisabled = !activeItem || state.savedPreview.loading || state.savedLibrary.disabled;

  syncSavedLibraryControls();
  syncSetupViewButtons();
  savedPreviewStatus.textContent = message;
  savedPreviewSection.hidden = editing;
  if (savedPreviewEditSection instanceof HTMLElement) {
    savedPreviewEditSection.hidden = !activeItem || !editing;
  }
  if (savedPreviewActions instanceof HTMLElement) {
    savedPreviewActions.hidden = editing;
  }
  const activeItemHasAudio = activeItem ? savedItemHasAudio(activeItem) : false;
  loadSavedButton.disabled = previewDisabled || !activeItemHasAudio;
  loadSavedButton.title = activeItem && !activeItemHasAudio
    ? "No audio available for this text"
    : "Open in practice";
  loadSavedButton.setAttribute("aria-label", loadSavedButton.title);
  if (openSavedSpeechButton instanceof HTMLButtonElement) {
    openSavedSpeechButton.disabled = previewDisabled;
    openSavedSpeechButton.hidden = !activeItem;
    openSavedSpeechButton.title = "Open in speech mode";
    openSavedSpeechButton.setAttribute("aria-label", "Open in speech mode");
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
    if (savedPreviewEditTitle instanceof HTMLElement) {
      savedPreviewEditTitle.textContent = "";
    }
    savedPreviewTitle.textContent = "";
    savedPreviewText.textContent = "";
    renderTagEditor("saved-preview");
    scheduleSavedLibraryLayoutUpdate();
    return;
  }

  const source = normalizeSourceText(activeItem.source);
  const sourceHref = sourceLinkHref(source);
  savedPreviewTitle.textContent = activeItem.title || "Untitled text";
  savedPreviewText.textContent = previewContentForItem(activeItem);
  if (savedPreviewSourceButtonWrap instanceof HTMLElement) {
    savedPreviewSourceButtonWrap.hidden = !source;
    savedPreviewSourceButtonWrap.title = source;
  }
  if (savedPreviewSourceButton instanceof HTMLButtonElement) {
    savedPreviewSourceButton.disabled = previewDisabled || !sourceHref;
    savedPreviewSourceButton.dataset.href = sourceHref;
    savedPreviewSourceButton.title = source;
    savedPreviewSourceButton.setAttribute("aria-label", sourceHref ? "Open source link" : "Source information");
  }
  if (savedPreviewEditTitle instanceof HTMLElement) {
    savedPreviewEditTitle.textContent = activeItem.title || "Untitled text";
  }
  if (editing) {
    renderTagEditor("saved-preview");
  }
  scheduleSavedLibraryLayoutUpdate();
}

function renderDeleteSavedDialog() {
  if (!(deleteSavedDialogTitle instanceof HTMLElement) || !(deleteSavedDialogText instanceof HTMLElement)) {
    return;
  }

  deleteSavedDialogTitle.textContent = state.deleteDialog.title
    ? `Delete "${state.deleteDialog.title}"?`
    : "Delete this text?";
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

function clearSavedPreview({ preserveMessage = false } = {}) {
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
  resetSavedPreviewEditState();
  state.savedPreview.item = normalizeSavedPreviewItem(item);
  state.savedPreview.loading = false;
  state.savedPreview.message = message;
  renderSavedPreview();
}

function focusDeleteDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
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

  window.requestAnimationFrame(() => {
    if (!document.contains(returnFocusTarget) || returnFocusTarget.hidden) {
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
    const confirmed = window.confirm(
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

function resetLoadedPracticeItem(detail = "") {
  closeClearNoteDialog({ restoreFocus: false });
  stopEverything();
  clearSessionRecordingState();
  resetSpeechPlaybackState();
  resetStatsSessionTracking();
  setRecordingStatus("");
  state.practiceSessionType = "saved";
  state.currentItem = null;
  state.currentIndex = 0;
  state.practiceSidebarMode = "control";
  clearAllNotesDrafts();
  syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  syncTabUi();
  updateSliderLabels();
  setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true);
  setSessionStatus("idle");
  setPhase("Idle", detail);
  updateProgress();
  renderPracticeSidebar();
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
    payload = await fetchJson("/api/library/delete", { slug }, "POST");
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
    renderSavedPreview();
    return;
  }

  state.savedPreview.message = successMessage;
  renderSavedPreview();

  window.requestAnimationFrame(() => {
    if (savedSearchInput instanceof HTMLInputElement) {
      savedSearchInput.focus();
    }
  });
}

function renderClearNoteDialog() {
  const status = normalizeUiText(state.clearNoteDialog.status);

  if (clearNoteDialogStatus instanceof HTMLElement) {
    clearNoteDialogStatus.textContent = status;
    clearNoteDialogStatus.hidden = !status;
  }

  if (cancelClearNoteButton instanceof HTMLButtonElement) {
    cancelClearNoteButton.disabled = state.clearNoteDialog.pending;
  }

  if (confirmClearNoteButton instanceof HTMLButtonElement) {
    confirmClearNoteButton.disabled = state.clearNoteDialog.pending || !state.clearNoteDialog.lineId;
    confirmClearNoteButton.classList.toggle("button-loading", state.clearNoteDialog.pending);
    confirmClearNoteButton.textContent = state.clearNoteDialog.pending ? "Clearing" : "Clear";
  }
}

function focusClearNoteDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (cancelClearNoteButton instanceof HTMLButtonElement && !cancelClearNoteButton.disabled) {
      cancelClearNoteButton.focus();
    }
  });
}

function closeClearNoteDialog({ restoreFocus = true } = {}) {
  const returnFocusTarget = restoreFocus ? state.clearNoteDialog.returnFocus : null;
  state.clearNoteDialog.open = false;
  state.clearNoteDialog.pending = false;
  state.clearNoteDialog.slug = "";
  state.clearNoteDialog.lineId = 0;
  state.clearNoteDialog.persisted = false;
  state.clearNoteDialog.status = "";
  state.clearNoteDialog.returnFocus = null;
  renderClearNoteDialog();

  if (supportsClearNoteDialogElement() && clearNoteDialog.open) {
    clearNoteDialog.close();
  }

  if (!(returnFocusTarget instanceof HTMLElement)) {
    return;
  }

  window.requestAnimationFrame(() => {
    if (!document.contains(returnFocusTarget) || returnFocusTarget.hidden) {
      return;
    }
    if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
      return;
    }
    returnFocusTarget.focus();
  });
}

function openClearNoteDialog() {
  const line = currentLine();
  const slug = String(state.currentItem?.slug || "").trim();
  const savedNote = currentLineNoteMarkdown();
  const draftNote = normalizePracticeLineNote(state.notes.draftMarkdown);
  const hasAnythingToClear = Boolean(savedNote || draftNote);
  if (!line || !hasAnythingToClear || state.notes.saving) {
    return;
  }

  state.clearNoteDialog.open = true;
  state.clearNoteDialog.pending = false;
  state.clearNoteDialog.slug = slug;
  state.clearNoteDialog.lineId = line.id;
  state.clearNoteDialog.persisted = Boolean(savedNote);
  state.clearNoteDialog.status = "";
  state.clearNoteDialog.returnFocus = clearNoteButton instanceof HTMLButtonElement
    ? clearNoteButton
    : notesTextarea;

  if (!supportsClearNoteDialogElement()) {
    const confirmed = window.confirm("Clear this note? This will remove the note for the current line.");
    if (!confirmed) {
      closeClearNoteDialog();
      return;
    }
    void confirmClearNote();
    return;
  }

  renderClearNoteDialog();

  if (!clearNoteDialog.open) {
    clearNoteDialog.showModal();
    focusClearNoteDialogPrimaryAction();
    return;
  }

  focusClearNoteDialogPrimaryAction();
}

async function confirmClearNote() {
  const slug = String(state.clearNoteDialog.slug || "").trim();
  const lineId = Number(state.clearNoteDialog.lineId) || 0;
  if (!lineId || state.clearNoteDialog.pending) {
    return;
  }

  if (!state.clearNoteDialog.persisted) {
    state.notes.draftMarkdown = "";
    syncNotesDraftCache(lineId, "");
    state.notes.viewMode = "edit";
    state.notes.status = "";
    state.notes.error = false;
    closeClearNoteDialog({ restoreFocus: false });
    renderPracticeSidebar();
    return;
  }

  state.clearNoteDialog.pending = true;
  state.clearNoteDialog.status = "";
  state.notes.saving = true;
  renderClearNoteDialog();
  renderPracticeNotes();

  try {
    const updatedItem = await fetchJson("/api/library/line-note", {
      slug,
      line_id: lineId,
      note_markdown: "",
    }, "POST");
    applyUpdatedLineNoteItem(updatedItem);
    state.notes.lineDrafts.delete(lineId);
    closeClearNoteDialog({ restoreFocus: false });
    syncNotesDraftForCurrentLine({
      preserveViewMode: false,
      resetStatus: false,
      persistCurrentDraft: false,
    });
    state.notes.viewMode = "edit";
    state.notes.status = "Note cleared";
    state.notes.error = false;
  } catch (error) {
    state.clearNoteDialog.pending = false;
    state.clearNoteDialog.status = error?.message || "Could not clear note";
    state.notes.error = true;
    renderClearNoteDialog();
    return;
  } finally {
    state.notes.saving = false;
    renderPracticeSidebar();
  }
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

  if (!savedPreviewEditHasChanges()) {
    resetSavedPreviewEditState();
    renderSavedLibraryList();
    renderSavedPreview();
    return;
  }

  state.savedPreviewEdit.saving = true;
  state.savedPreview.message = "";
  renderSavedLibraryList();
  renderSavedPreview();

  let updatedItem;
  try {
    updatedItem = normalizeSavedPreviewItem(
      await fetchJson("/api/library/update", {
        slug: activeItem.slug,
        source: normalizeSourceText(state.savedPreviewEdit.source),
        tags: state.savedPreviewEdit.tags,
      }, "POST"),
    );
  } catch (error) {
    state.savedPreviewEdit.saving = false;
    state.savedPreview.message = error?.message || "Could not update source and tags.";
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

function normalizePracticeNoteDraftValue(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

function noteDraftDirty() {
  const line = currentLine();
  if (!line || state.notes.draftLineId !== line.id) {
    return false;
  }
  return normalizePracticeLineNote(state.notes.draftMarkdown) !== currentLineNoteMarkdown();
}

function normalizeMarkdownHref(href) {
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
        itemLines.push(nextTrimmedLine);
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

function stripMarkdownOuterWrappers(text) {
  let value = String(text || "").trim();
  let changed = true;
  while (changed && value) {
    changed = false;
    const wrappedPatterns = [
      /^\*\*(.+)\*\*$/u,
      /^__(.+)__$/u,
      /^\*(.+)\*$/u,
      /^_(.+)_$/u,
      /^`(.+)`$/u,
    ];
    for (const pattern of wrappedPatterns) {
      const match = value.match(pattern);
      if (match) {
        value = match[1].trim();
        changed = true;
        break;
      }
    }
  }
  return value;
}

function createMarkdownListItemContent(lines) {
  const paragraphs = markdownParagraphGroupsFromLines(lines);

  const fragment = document.createDocumentFragment();
  if (!paragraphs.length) {
    return fragment;
  }

  if (paragraphs.length === 1 && paragraphs[0].length === 1) {
    appendInlineMarkdown(fragment, paragraphs[0][0]);
    return fragment;
  }

  for (const paragraphLines of paragraphs) {
    fragment.append(createMarkdownParagraph(paragraphLines));
  }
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

function renderMarkdownPreview(container, markdown, { emptyMessage = "No note saved for this line yet." } = {}) {
  if (!(container instanceof HTMLElement)) {
    return;
  }

  const source = normalizePracticeNoteDraftValue(markdown);
  const trimmed = normalizePracticeLineNote(source);
  container.replaceChildren();

  if (!trimmed) {
    const empty = document.createElement("p");
    empty.className = "notes-empty";
    empty.textContent = emptyMessage;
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

function syncNotesDraftForCurrentLine({
  preserveViewMode = false,
  resetStatus = true,
  persistCurrentDraft = true,
} = {}) {
  if (persistCurrentDraft) {
    syncNotesDraftCache(state.notes.draftLineId, state.notes.draftMarkdown);
  }

  const line = currentLine();
  const lineId = line?.id || 0;
  const savedNote = normalizePracticeLineNote(line?.note_markdown);
  const hasCachedDraft = Boolean(lineId) && state.notes.lineDrafts.has(lineId);
  state.notes.draftLineId = lineId;
  state.notes.draftMarkdown = hasCachedDraft
    ? state.notes.lineDrafts.get(lineId) || ""
    : savedNote;
  if (!preserveViewMode) {
    state.notes.viewMode = hasCachedDraft ? "edit" : (savedNote ? "preview" : "edit");
  }
  if (resetStatus) {
    state.notes.status = "";
    state.notes.error = false;
  }
}

function renderPracticeNotes() {
  const line = currentLine();
  const hasActiveLine = Boolean(state.currentItem && line);
  const previewMode = state.notes.viewMode === "preview";
  const dirty = noteDraftDirty();
  const savedNote = currentLineNoteMarkdown();
  const draftNote = normalizePracticeLineNote(state.notes.draftMarkdown);
  const requiresClearAction = !draftNote && Boolean(savedNote);

  if (notesTextarea instanceof HTMLTextAreaElement) {
    const nextValue = hasActiveLine ? state.notes.draftMarkdown : "";
    if (notesTextarea.value !== nextValue) {
      notesTextarea.value = nextValue;
    }
    notesTextarea.disabled = !hasActiveLine || state.notes.saving || previewMode;
  }
  if (notesEditModeButton instanceof HTMLButtonElement) {
    notesEditModeButton.classList.toggle("active", !previewMode);
    notesEditModeButton.setAttribute("aria-selected", previewMode ? "false" : "true");
    notesEditModeButton.disabled = !hasActiveLine || state.notes.saving;
  }
  if (notesPreviewModeButton instanceof HTMLButtonElement) {
    notesPreviewModeButton.classList.toggle("active", previewMode);
    notesPreviewModeButton.setAttribute("aria-selected", previewMode ? "true" : "false");
    notesPreviewModeButton.disabled = !hasActiveLine || state.notes.saving;
  }
  if (notesEditorField instanceof HTMLElement) {
    notesEditorField.hidden = previewMode;
  }
  if (notesPreviewSection instanceof HTMLElement) {
    notesPreviewSection.hidden = !previewMode;
  }
  if (notesActions instanceof HTMLElement) {
    notesActions.hidden = previewMode;
  }
  if (saveNoteButton instanceof HTMLButtonElement) {
    saveNoteButton.disabled = !hasActiveLine || state.notes.saving || !dirty || requiresClearAction;
    saveNoteButton.textContent = state.notes.saving
      ? "Saving..."
      : (savedNote ? "Update note" : "Save note");
  }
  if (clearNoteButton instanceof HTMLButtonElement) {
    clearNoteButton.disabled = !hasActiveLine || state.notes.saving || (!draftNote && !savedNote);
  }
  if (notesStatus instanceof HTMLElement) {
    const helperStatus = !state.notes.status
      ? (requiresClearAction ? "Use Clear note to remove this note" : (dirty ? "Unsaved changes" : ""))
      : "";
    notesStatus.textContent = normalizeUiText(state.notes.status || helperStatus);
    notesStatus.classList.toggle("is-error", state.notes.error);
  }

  renderMarkdownPreview(notesPreview, hasActiveLine ? state.notes.draftMarkdown : "", {
    emptyMessage: hasActiveLine
      ? "No note saved for this line yet."
      : "Open or create a practice set first.",
  });
}

function syncSpeechPlayPauseButtonState() {
  if (!(speechPlayPauseButton instanceof HTMLButtonElement)) {
    return;
  }

  if (speechTakeFinalizing()) {
    speechPlayPauseButton.disabled = true;
    speechPlayPauseButton.dataset.mode = "play";
    speechPlayPauseButton.setAttribute("data-mode", "play");
    speechPlayPauseButton.setAttribute("aria-label", "Finishing speech recording");
    speechPlayPauseButton.title = "Finishing speech recording";

    const finalizingPlayIcon = speechPlayPauseButton.querySelector(".transport-icon-play");
    const finalizingPauseIcon = speechPlayPauseButton.querySelector(".transport-icon-pause");
    if (finalizingPlayIcon instanceof SVGElement) {
      finalizingPlayIcon.hidden = false;
    }
    if (finalizingPauseIcon instanceof SVGElement) {
      finalizingPauseIcon.hidden = true;
    }
    return;
  }

  if (currentSessionIsSpeech() && state.sessionRecordingMode) {
    const recordingLabel = currentPracticeRecordingLabel();
    const actionLabel = state.isPlayingSessionRecording
      ? `Pause ${recordingLabel}`
      : (sessionRecordingPlaybackComplete() ? `Replay ${recordingLabel}` : `Resume ${recordingLabel}`);
    const mode = state.isPlayingSessionRecording ? "pause" : "play";

    speechPlayPauseButton.disabled = !state.sessionRecordingUrl
      || !state.sessionRecordingSegments.length
      || state.compareSourceAudioPlaying;
    speechPlayPauseButton.dataset.mode = mode;
    speechPlayPauseButton.setAttribute("data-mode", mode);
    speechPlayPauseButton.setAttribute("aria-label", actionLabel);
    speechPlayPauseButton.title = actionLabel;

    const recordingPlayIcon = speechPlayPauseButton.querySelector(".transport-icon-play");
    const recordingPauseIcon = speechPlayPauseButton.querySelector(".transport-icon-pause");
    if (recordingPlayIcon instanceof SVGElement) {
      recordingPlayIcon.hidden = mode !== "play";
    }
    if (recordingPauseIcon instanceof SVGElement) {
      recordingPauseIcon.hidden = mode !== "pause";
    }
    return;
  }

  const totalWords = speechWordCount();
  const progress = speechWordProgressValue(totalWords);
  const sessionReady = currentSessionIsSpeech() && totalWords > 0;
  const completed = speechPlaybackComplete(totalWords);
  const unavailable = state.compareSourceAudioPlaying;
  const actionLabel = unavailable
    ? "Speech highlight unavailable during recording playback"
    : (state.speech.playing
      ? "Pause speech highlight"
      : (completed ? "Play speech highlight again" : (progress > 0 ? "Resume speech highlight" : "Play speech highlight")));
  const mode = state.speech.playing ? "pause" : "play";

  speechPlayPauseButton.disabled = !sessionReady || unavailable;
  speechPlayPauseButton.dataset.mode = mode;
  speechPlayPauseButton.setAttribute("data-mode", mode);
  speechPlayPauseButton.setAttribute("aria-label", actionLabel);
  speechPlayPauseButton.title = actionLabel;

  const playIcon = speechPlayPauseButton.querySelector(".transport-icon-play");
  const pauseIcon = speechPlayPauseButton.querySelector(".transport-icon-pause");
  if (playIcon instanceof SVGElement) {
    playIcon.hidden = mode !== "play";
  }
  if (pauseIcon instanceof SVGElement) {
    pauseIcon.hidden = mode !== "pause";
  }
}

function renderSpeechControls() {
  syncSpeechPlayPauseButtonState();
  if (exitSpeechButton instanceof HTMLButtonElement) {
    exitSpeechButton.disabled = !currentSessionIsSpeech() || speechTakeFinalizing();
  }
  syncSpeechAutoscrollToggle();
  syncSpeechSpeedControl();
  syncSpeechRecordingToggle();
  syncEndSpeechButton();
  renderSpeechMeaningTransportControls();
}

function renderPracticeReadingLayout() {
  const speechSession = currentSessionIsSpeech();
  const showTranscriptPanel = !speechSession;

  if (practiceReadingColumn instanceof HTMLElement) {
    practiceReadingColumn.classList.toggle("speech-mode", speechSession);
  }
  sentenceCard.classList.toggle("speech-session", speechSession);
  if (translationCard instanceof HTMLElement) {
    translationCard.hidden = speechSession;
  }
  if (turnProgress instanceof HTMLElement) {
    turnProgress.hidden = speechSession;
  }
  if (transcriptPanel instanceof HTMLElement) {
    transcriptPanel.hidden = !showTranscriptPanel;
  }
  syncSpeechScrollPadding();
}

function renderPracticeSidebar() {
  const speechSession = currentSessionIsSpeech();
  const speechMeaningMode = speechMeaningActive();
  const notesMode = !speechSession && state.practiceSidebarMode === "notes";
  const hasCurrentLineNote = Boolean(currentLineDisplayNoteMarkdown());

  if (practiceSidebarLabel instanceof HTMLElement) {
    practiceSidebarLabel.hidden = notesMode || speechMeaningMode;
    practiceSidebarLabel.textContent = speechMeaningMode
      ? "Meaning"
      : (speechSession ? "Speech Mode" : "Control Panel");
  }
  if (openNotesButton instanceof HTMLButtonElement) {
    openNotesButton.hidden = notesMode || speechSession;
    openNotesButton.disabled = speechSession || !currentLine() || state.notes.saving;
    openNotesButton.textContent = hasCurrentLineNote ? "Show note" : "Add note";
    openNotesButton.setAttribute("aria-label", hasCurrentLineNote ? "Show note" : "Add note");
    openNotesButton.title = hasCurrentLineNote ? "Show note" : "Add note";
  }
  if (notesModeToggle instanceof HTMLElement) {
    notesModeToggle.hidden = !notesMode && !speechMeaningMode;
  }
  if (transportNotesDivider instanceof HTMLElement) {
    transportNotesDivider.hidden = speechSession || !notesMode;
  }
  if (copySentenceButton instanceof HTMLButtonElement) {
    copySentenceButton.hidden = speechSession || !notesMode;
    copySentenceButton.disabled = !currentLine();
  }
  if (copySentencePromptButton instanceof HTMLButtonElement) {
    copySentencePromptButton.hidden = speechSession || !notesMode;
    copySentencePromptButton.disabled = !currentLine();
  }
  if (backToControlsButton instanceof HTMLButtonElement) {
    backToControlsButton.hidden = !notesMode && !speechMeaningMode;
    backToControlsButton.disabled = false;
    backToControlsButton.textContent = speechMeaningMode ? "Back to controls" : "Back to Control Panel";
  }
  if (transportBar instanceof HTMLElement) {
    transportBar.hidden = speechSession;
  }
  if (controlPanelContent instanceof HTMLElement) {
    controlPanelContent.hidden = speechSession || notesMode;
  }
  if (speechControlPanel instanceof HTMLElement) {
    speechControlPanel.hidden = !speechSession || notesMode;
    speechControlPanel.classList.toggle("meaning-mode", speechMeaningMode);
    if (!speechMeaningMode) {
      speechControlPanel.querySelector(".speech-meaning-sidebar")?.remove();
    }
  }
  if (notesPanelContent instanceof HTMLElement) {
    notesPanelContent.hidden = speechSession || !notesMode;
  }
  controlPanel.classList.toggle("notes-mode", !speechSession && notesMode);
  controlPanel.classList.toggle("meaning-mode", speechMeaningMode);
  controlPanel.classList.toggle("speech-mode", speechSession);
  renderPracticeReadingLayout();
  renderSpeechControls();
  if (!speechMeaningMode) {
    renderPracticeNotes();
  }
  renderSpeechMeaningHeaderControls();
  syncSpeechRecordingPreview();
}

function setPracticeSidebarMode(mode) {
  if (currentSessionIsSpeech()) {
    state.practiceSidebarMode = "control";
    renderPracticeSidebar();
    return;
  }

  const nextMode = mode === "notes" ? "notes" : "control";
  if (nextMode === "notes") {
    syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  } else {
    state.notes.status = "";
    state.notes.error = false;
  }
  state.practiceSidebarMode = nextMode;
  renderPracticeSidebar();
}

function setSpeechMeaningViewMode(mode) {
  if (!vocabMeaningActive()) {
    return;
  }
  const nextMode = mode === "preview" ? "preview" : "edit";
  if (state.vocab.meaning.viewMode === nextMode) {
    return;
  }
  state.vocab.meaning.viewMode = nextMode;
  saveSpeechMeaningDraftForActiveWord();
  if (currentSessionIsSpeech()) {
    renderPracticeSidebar();
    renderSpeechMeaningPanel();
    return;
  }
  renderContextPanel();
}

function renderSpeechMeaningHeaderControls() {
  if (!speechMeaningActive()) {
    return;
  }

  const previewMode = state.vocab.meaning.viewMode === "preview";
  if (notesEditModeButton instanceof HTMLButtonElement) {
    notesEditModeButton.classList.toggle("active", !previewMode);
    notesEditModeButton.setAttribute("aria-selected", previewMode ? "false" : "true");
    notesEditModeButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
  }
  if (notesPreviewModeButton instanceof HTMLButtonElement) {
    notesPreviewModeButton.classList.toggle("active", previewMode);
    notesPreviewModeButton.setAttribute("aria-selected", previewMode ? "true" : "false");
    notesPreviewModeButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
  }
}

function setPracticeNotesViewMode(mode) {
  const nextMode = mode === "preview" ? "preview" : "edit";
  if (state.notes.viewMode === nextMode) {
    return;
  }
  state.notes.viewMode = nextMode;
  renderPracticeNotes();
}

function applyUpdatedSavedItem(item, { rerenderPractice = false } = {}) {
  const updatedItem = normalizeSavedPreviewItem(item);
  updateSavedLibraryItemMeta(updatedItem.slug, updatedItem);

  if (state.savedPreview.item?.slug === updatedItem.slug) {
    state.savedPreview.item = updatedItem;
  }

  if (state.currentItem?.slug === updatedItem.slug) {
    const currentLineId = Number(currentLine()?.id) || 0;
    const speechSession = currentSessionIsSpeech();
    state.currentItem = speechSession ? speechPracticeItemFromSavedItem(updatedItem) : updatedItem;
    if (speechSession) {
      state.currentIndex = 0;
    } else {
      const nextIndex = updatedItem.lines.findIndex((line) => line.id === currentLineId);
      if (nextIndex >= 0) {
        state.currentIndex = nextIndex;
      } else if (updatedItem.lines.length) {
        state.currentIndex = Math.min(state.currentIndex, updatedItem.lines.length - 1);
      } else {
        state.currentIndex = 0;
      }
    }
  }

  renderSavedLibraryList();
  renderSavedPreview();

  if (!rerenderPractice || state.currentItem?.slug !== updatedItem.slug) {
    return updatedItem;
  }

  const activeLine = currentLine();
  if (activeLine) {
    setSentenceCardFromLine(activeLine, sentenceCard.classList.contains("muted"), { preserveVocabHelp: true });
  } else {
    setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true, null, { preserveVocabHelp: true });
  }
  updateProgress();
  renderPracticeSidebar();
  return updatedItem;
}

function applyUpdatedLineNoteItem(item) {
  applyUpdatedSavedItem(item, { rerenderPractice: false });
}

async function saveCurrentLineNote() {
  const line = currentLine();
  const slug = String(state.currentItem?.slug || "").trim();
  if (!line || !slug) {
    state.notes.status = "Open or create a practice set first";
    state.notes.error = true;
    renderPracticeNotes();
    return;
  }

  state.notes.saving = true;
  state.notes.status = "";
  state.notes.error = false;
  renderPracticeNotes();

  try {
    const updatedItem = await fetchJson("/api/library/line-note", {
      slug,
      line_id: line.id,
      note_markdown: state.notes.draftMarkdown,
    }, "POST");
    applyUpdatedLineNoteItem(updatedItem);
    state.notes.lineDrafts.delete(line.id);
    syncNotesDraftForCurrentLine({
      preserveViewMode: state.notes.viewMode === "preview",
      resetStatus: false,
      persistCurrentDraft: false,
    });
    state.notes.status = normalizePracticeLineNote(state.notes.draftMarkdown)
      ? "Note saved"
      : "Note cleared";
    state.notes.error = false;
  } catch (error) {
    state.notes.status = error?.message || "Could not save note";
    state.notes.error = true;
  } finally {
    state.notes.saving = false;
    renderPracticeSidebar();
  }
}

function clearCurrentLineNoteDraft() {
  openClearNoteDialog();
}

async function copyCurrentLineSentence() {
  const line = currentLine();
  if (!line?.german) {
    state.notes.status = "No active sentence to copy";
    state.notes.error = true;
    renderPracticeNotes();
    return;
  }

  try {
    await writeClipboardText(line.german);
    state.notes.status = "Sentence copied";
    state.notes.error = false;
  } catch (error) {
    state.notes.status = error?.message || "Could not copy sentence";
    state.notes.error = true;
  }

  renderPracticeNotes();
}

async function copyCurrentLineSentenceWithPrompt() {
  const line = currentLine();
  if (!line?.german) {
    state.notes.status = "No active sentence to copy";
    state.notes.error = true;
    renderPracticeNotes();
    return;
  }

  try {
    await writeClipboardText(buildSentenceNotesPrompt(line.german));
    state.notes.status = "Sentence prompt copied";
    state.notes.error = false;
  } catch (error) {
    state.notes.status = error?.message || "Could not copy sentence prompt";
    state.notes.error = true;
  }

  renderPracticeNotes();
}

function renderHeaderStatus() {
  const parts = [state.statusPhase, state.statusDetail, state.statusRecording].filter(Boolean);
  practiceTitle.textContent = parts.join(" • ");
}

function setRecordingStatus(text) {
  state.statusRecording = normalizeUiText(text);
  renderHeaderStatus();
}

function currentPracticeRecordingLabel({ capitalize = false } = {}) {
  const label = currentSessionIsSpeech() ? "speech recording" : "session recording";
  return capitalize ? `${label.charAt(0).toUpperCase()}${label.slice(1)}` : label;
}

function sessionRecordingPlaybackComplete() {
  return Boolean(state.sessionRecordingUrl && state.sessionRecordingPlaybackComplete);
}

function sessionRecordingUsesVideo() {
  return state.sessionRecordingKind === "video";
}

function sessionRecordingPlaybackElement() {
  if (sessionRecordingUsesVideo()) {
    return sessionRecordingVideo instanceof HTMLVideoElement ? sessionRecordingVideo : null;
  }

  return state.audio;
}

function sessionRecordingPlaybackCurrentTime() {
  const element = sessionRecordingPlaybackElement();
  if (!(element instanceof HTMLMediaElement)) {
    return 0;
  }

  return Number.isFinite(element.currentTime) ? element.currentTime : 0;
}

function sessionRecordingDownloadExtension() {
  const type = String(state.sessionRecordingBlob?.type || "").toLowerCase();
  if (sessionRecordingUsesVideo()) {
    return type.includes("mp4") ? "mp4" : "webm";
  }
  if (type.includes("mpeg") || type.includes("mp3")) {
    return "mp3";
  }
  if (type.includes("mp4")) {
    return "m4a";
  }
  return "wav";
}

function syncSessionRecordingMediaDisplay() {
  if (!(sessionRecordingVideo instanceof HTMLVideoElement)) {
    return;
  }

  const showVideo = Boolean(state.sessionRecordingUrl) && sessionRecordingUsesVideo();
  sessionRecordingVideo.hidden = !showVideo;
  if (!showVideo) {
    sessionRecordingVideo.pause();
    sessionRecordingVideo.removeAttribute("src");
    sessionRecordingVideo.load();
    return;
  }

  if (sessionRecordingVideo.src !== state.sessionRecordingUrl) {
    sessionRecordingVideo.src = state.sessionRecordingUrl;
    sessionRecordingVideo.load();
  }
}

function updateSessionRecordingButtonState() {
  const recordingLabel = currentPracticeRecordingLabel();
  let label = `Play ${recordingLabel}`;

  if (state.compareSourceAudioPlaying) {
    label = "Playing original line audio";
  } else if (state.sessionRecordingMode && state.isPlayingSessionRecording) {
    label = `Playing ${recordingLabel}`;
  } else if (sessionRecordingPlaybackComplete()) {
    label = `Replay ${recordingLabel}`;
  } else if (
    state.sessionRecordingMode
    && state.sessionRecordingUrl
    && sessionRecordingPlaybackCurrentTime() > 0
  ) {
    label = `Restart ${recordingLabel}`;
  }

  playSessionRecordingButton.textContent = label;
  playSessionRecordingButton.setAttribute("aria-label", label);
  playSessionRecordingButton.title = label;
  playSessionRecordingButton.disabled = !state.sessionRecordingUrl
    || !state.sessionRecordingSegments.length
    || state.compareSourceAudioPlaying
    || state.completedSessionRevision
    || (state.sessionRecordingMode && state.isPlayingSessionRecording);
  renderSpeechControls();
}

function setRecordingIndicator(active) {
  recordingIndicator.classList.toggle("active", active);
  recordingIndicator.setAttribute("aria-hidden", active ? "false" : "true");
}

function sessionRecordingSummaryText(durationSeconds) {
  if (currentSessionIsSpeech()) {
    const mediaLabel = sessionRecordingUsesVideo() ? "Video speech take" : "Speech take";
    return `${mediaLabel} • Length: ${formatDuration(durationSeconds)}`;
  }

  return `Recorded ${state.recordedTurns.length} lines • Session length: ${formatDuration(durationSeconds)}\nSave it or discard it`;
}

function formatDuration(seconds) {
  const totalSeconds = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(totalSeconds / 60);
  const remainder = totalSeconds % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

function formatDurationStat(seconds) {
  const totalSeconds = Math.max(0, Math.round(seconds));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const remainder = totalSeconds % 60;

  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, "0")}m`;
  }

  if (minutes > 0) {
    return `${minutes}m ${String(remainder).padStart(2, "0")}s`;
  }

  return totalSeconds > 0 ? `${totalSeconds}s` : "0m";
}

function statsDateKey(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function statsDateFromKey(value) {
  return new Date(`${value}T12:00:00`);
}

function normalizeStatsSummary(summary) {
  const selectedYear = Number(summary?.selected_year) || state.statsSelectedYear || currentCalendarYear();
  const base = emptyStatsSummary(selectedYear);
  const periods = summary?.periods || {};
  const week = periods.week || {};
  const month = periods.month || {};
  const year = periods.year || {};
  const streaks = summary?.streaks || {};
  const heatmap = summary?.heatmap || {};
  const relativeDays = summary?.relative_days || {};
  const availableYears = Array.isArray(summary?.available_years) && summary.available_years.length
    ? [...new Set(summary.available_years.map((value) => Number(value)).filter(Number.isFinite))].sort((left, right) => right - left)
    : [selectedYear];

  return {
    ...base,
    ...summary,
    selected_year: selectedYear,
    available_years: availableYears,
    total_speaking_seconds: Number(summary?.total_speaking_seconds) || 0,
    total_sessions: Number(summary?.total_sessions) || 0,
    active_days: Number(summary?.active_days) || 0,
    relative_days: {
      today: {
        ...base.relative_days.today,
        ...(relativeDays.today || {}),
        speaking_seconds: Number(relativeDays?.today?.speaking_seconds) || 0,
        session_count: Number(relativeDays?.today?.session_count) || 0,
        date: String(relativeDays?.today?.date || ""),
        is_today: true,
      },
      yesterday: {
        ...base.relative_days.yesterday,
        ...(relativeDays.yesterday || {}),
        speaking_seconds: Number(relativeDays?.yesterday?.speaking_seconds) || 0,
        session_count: Number(relativeDays?.yesterday?.session_count) || 0,
        date: String(relativeDays?.yesterday?.date || ""),
        is_today: false,
      },
    },
    streaks: {
      ...base.streaks,
      threshold_seconds: Number(streaks.threshold_seconds) || base.streaks.threshold_seconds,
      current_days: Number(streaks.current_days) || 0,
      longest_days: Number(streaks.longest_days) || 0,
    },
    periods: {
      week: {
        ...base.periods.week,
        ...week,
        speaking_seconds: Number(week.speaking_seconds) || 0,
        active_days: Number(week.active_days) || 0,
        session_count: Number(week.session_count) || 0,
        days: Array.isArray(week.days) ? week.days : [],
      },
      month: {
        ...base.periods.month,
        ...month,
        year: Number(month.year) || base.periods.month.year,
        month: Number(month.month) || base.periods.month.month,
        speaking_seconds: Number(month.speaking_seconds) || 0,
        active_days: Number(month.active_days) || 0,
        session_count: Number(month.session_count) || 0,
        days: Array.isArray(month.days) ? month.days : [],
      },
      year: {
        ...base.periods.year,
        ...year,
        year: Number(year.year) || selectedYear,
        speaking_seconds: Number(year.speaking_seconds) || 0,
        active_days: Number(year.active_days) || 0,
        session_count: Number(year.session_count) || 0,
        months: Array.isArray(year.months) ? year.months : [],
      },
    },
    heatmap: {
      ...base.heatmap,
      ...heatmap,
      year: Number(heatmap.year) || selectedYear,
      week_count: Number(heatmap.week_count) || base.heatmap.week_count,
      month_labels: Array.isArray(heatmap.month_labels) ? heatmap.month_labels : [],
      days: Array.isArray(heatmap.days) ? heatmap.days : [],
    },
    updated_at: String(summary?.updated_at || ""),
  };
}

function setStatsError(message = "") {
  state.statsError = normalizeUiText(message);
  statsError.textContent = state.statsError;
  statsError.classList.toggle("hidden", !state.statsError);
}

function resetStatsSessionTracking() {
  flushSpeechStatsTime({ reset: true });
  state.statsSessionCounted = false;
  state.libraryPracticeTracked = false;
  state.libraryPracticeTracking = false;
}

function populateStatsYearOptions(summary) {
  const years = Array.isArray(summary.available_years) && summary.available_years.length
    ? summary.available_years.filter((value) => Number(value) >= STATS_MIN_YEAR)
    : [];
  if (!years.length) {
    years.push(Math.max(Number(summary.selected_year) || currentCalendarYear(), STATS_MIN_YEAR));
  }
  statsYearSelect.innerHTML = "";

  for (const year of years) {
    const option = document.createElement("option");
    option.value = String(year);
    option.textContent = String(year);
    statsYearSelect.append(option);
  }

  statsYearSelect.value = String(summary.selected_year);
}

function normalizeStatsMonthValue(value, fallback = currentCalendarMonth()) {
  const month = Number(value);
  if (!Number.isFinite(month)) {
    return fallback;
  }
  return Math.min(12, Math.max(1, Math.trunc(month)));
}

function normalizeStatsMonthSelection(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
  let targetYear = Number(year) || currentCalendarYear();
  let targetMonth = normalizeStatsMonthValue(month, currentCalendarMonth());

  if (targetYear < STATS_MIN_YEAR) {
    targetYear = STATS_MIN_YEAR;
    targetMonth = 1;
  }

  if (targetYear === currentCalendarYear() && targetMonth > currentCalendarMonth()) {
    targetMonth = currentCalendarMonth();
  }

  return { year: targetYear, month: targetMonth };
}

function shiftStatsMonthSelection(year, month, delta) {
  const selection = normalizeStatsMonthSelection(year, month);
  const shifted = new Date(selection.year, selection.month - 1 + Number(delta || 0), 1);
  return normalizeStatsMonthSelection(shifted.getFullYear(), shifted.getMonth() + 1);
}

function canAdvanceStatsMonth(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
  const selection = normalizeStatsMonthSelection(year, month);
  return selection.year < currentCalendarYear()
    || (selection.year === currentCalendarYear() && selection.month < currentCalendarMonth());
}

function canRetreatStatsMonth(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
  const selection = normalizeStatsMonthSelection(year, month);
  return selection.year > STATS_MIN_YEAR
    || (selection.year === STATS_MIN_YEAR && selection.month > 1);
}

function syncStatsSelectionFromSummary(summary = state.statsSummary) {
  const monthPeriod = summary?.periods?.month || {};
  const selection = normalizeStatsMonthSelection(
    Number(monthPeriod.year) || Number(summary?.selected_year) || currentCalendarYear(),
    monthPeriod.month,
  );
  state.statsSelectedYear = selection.year;
  state.statsSelectedMonth = selection.month;
  return selection;
}

function syncStatsMonthNavigation(selection = normalizeStatsMonthSelection()) {
  if (statsYearSelect instanceof HTMLSelectElement) {
    const targetValue = String(selection.year);
    if (!Array.from(statsYearSelect.options).some((option) => option.value === targetValue)) {
      const option = document.createElement("option");
      option.value = targetValue;
      option.textContent = targetValue;
      statsYearSelect.append(option);
      const sortedYears = Array.from(statsYearSelect.options)
        .map((optionNode) => Number(optionNode.value))
        .filter(Number.isFinite)
        .sort((left, right) => right - left);
      statsYearSelect.innerHTML = "";
      for (const yearValue of sortedYears) {
        const sortedOption = document.createElement("option");
        sortedOption.value = String(yearValue);
        sortedOption.textContent = String(yearValue);
        statsYearSelect.append(sortedOption);
      }
    }
    statsYearSelect.value = targetValue;
  }

  if (statsPreviousMonthButton instanceof HTMLButtonElement) {
    statsPreviousMonthButton.disabled = !canRetreatStatsMonth(selection.year, selection.month);
  }
  if (statsNextMonthButton instanceof HTMLButtonElement) {
    statsNextMonthButton.disabled = !canAdvanceStatsMonth(selection.year, selection.month);
  }
}

function formatStatsUpdatedAt(value) {
  if (!value) {
    return "No stats yet";
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "Stats updated";
  }

  return `Updated ${new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(parsed)}`;
}

function formatStatsDateLabel(dateKey) {
  const parsed = statsDateFromKey(dateKey);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(parsed);
}

function formatStatsRange(startDateKey, endDateKey) {
  if (!startDateKey || !endDateKey) {
    return "";
  }

  const start = statsDateFromKey(startDateKey);
  const end = statsDateFromKey(endDateKey);
  const sameMonth = start.getMonth() === end.getMonth() && start.getFullYear() === end.getFullYear();
  const startLabel = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(start);
  const endLabel = new Intl.DateTimeFormat(undefined, sameMonth ? {
    day: "numeric",
  } : {
    month: "short",
    day: "numeric",
  }).format(end);
  return `${startLabel} - ${endLabel}`;
}

function formatStatsMonthName(year, month) {
  const parsed = new Date(Number(year) || currentCalendarYear(), Math.max(0, Number(month) - 1), 1);
  if (Number.isNaN(parsed.getTime())) {
    return "Month";
  }

  return new Intl.DateTimeFormat(undefined, {
    month: "long",
  }).format(parsed);
}

function statsBarIntensity(speakingSeconds, peakSeconds) {
  if (speakingSeconds <= 0) {
    return 0;
  }

  return Math.min(4, Math.max(1, Math.ceil((speakingSeconds / Math.max(peakSeconds, 1)) * 4)));
}

function renderBarChart(container, items, {
  compact = false,
  labelStep = 1,
  alwaysShowLast = true,
} = {}) {
  container.innerHTML = "";
  container.style.setProperty("--bar-count", String(Math.max(items.length, 1)));
  const peakSeconds = Math.max(1, ...items.map((item) => Number(item.speaking_seconds) || 0));

  for (let index = 0; index < items.length; index += 1) {
    const item = items[index];
    const speakingSeconds = Number(item.speaking_seconds) || 0;
    const bar = document.createElement("div");
    bar.className = `stats-bar${compact ? " stats-bar-compact" : ""}`;
    if (item.in_future) {
      bar.classList.add("stats-bar-future");
    }
    if (item.is_today || item.is_current_month) {
      bar.classList.add("stats-bar-current");
    }

    const track = document.createElement("div");
    track.className = "stats-bar-track";

    const fill = document.createElement("div");
    fill.className = `stats-bar-fill stats-bar-fill-level-${statsBarIntensity(speakingSeconds, peakSeconds)}`;
    fill.style.height = `${speakingSeconds <= 0 ? 6 : Math.max(6, (speakingSeconds / peakSeconds) * 100)}%`;
    track.append(fill);

    const label = document.createElement("span");
    label.className = "stats-bar-label";
    const shouldShowLabel = !compact || index % labelStep === 0 || (alwaysShowLast && index === items.length - 1);
    label.textContent = shouldShowLabel ? String(item.short_label || item.label || "") : "";

    bar.title = `${item.label || item.short_label || ""} • ${formatDurationStat(speakingSeconds)} speaking`;
    bar.setAttribute(
      "aria-label",
      `${item.label || item.short_label || ""}: ${formatDurationStat(speakingSeconds)} speaking`,
    );

    bar.append(track, label);
    container.append(bar);
  }
}

function renderStatsHeatmap(heatmap) {
  statsHeatmap.innerHTML = "";
  statsHeatmapMonthLabels.innerHTML = "";

  const weekCount = Math.max(1, Number(heatmap.week_count) || 1);
  statsHeatmap.style.setProperty("--week-count", String(weekCount));
  statsHeatmapMonthLabels.style.setProperty("--week-count", String(weekCount));

  const inYearDays = heatmap.days.filter((day) => day.in_year);
  const peakSeconds = Math.max(1, ...inYearDays.map((day) => Number(day.speaking_seconds) || 0));

  for (const month of heatmap.month_labels) {
    const label = document.createElement("span");
    label.textContent = month.label;
    label.style.gridColumn = `${Number(month.week_index) + 1}`;
    statsHeatmapMonthLabels.append(label);
  }

  for (const day of heatmap.days) {
    const speakingSeconds = Number(day.speaking_seconds) || 0;
    const cell = document.createElement("div");
    cell.className = `stats-day stats-day-level-${statsBarIntensity(speakingSeconds, peakSeconds)}`;
    cell.style.gridColumn = `${Number(day.week_index) + 1}`;
    cell.style.gridRow = `${Number(day.weekday_index) + 1}`;

    if (!day.in_year) {
      cell.classList.add("stats-day-outside");
    }
    if (day.qualifies_for_streak) {
      cell.classList.add("stats-day-streak");
    }
    if (day.is_today) {
      cell.classList.add("stats-day-today");
    }

    if (day.in_year) {
      cell.title = `${formatStatsDateLabel(day.date)} • ${formatDurationStat(speakingSeconds)} speaking`;
      cell.setAttribute(
        "aria-label",
        `${formatStatsDateLabel(day.date)}: ${formatDurationStat(speakingSeconds)} speaking`,
      );
    } else {
      cell.setAttribute("aria-hidden", "true");
    }

    statsHeatmap.append(cell);
  }
}

function renderStatsSummary() {
  const summary = state.statsSummary;
  const week = summary.periods.week;
  const month = summary.periods.month;
  const year = summary.periods.year;
  const todayBucket = summary.relative_days.today || week.days.find((day) => day.is_today) || null;
  const yesterdayBucket = summary.relative_days.yesterday || null;
  const todaySpeakingSeconds = Number(todayBucket?.speaking_seconds) || 0;
  const yesterdaySpeakingSeconds = Number(yesterdayBucket?.speaking_seconds) || 0;

  syncStatsSelectionFromSummary(summary);
  populateStatsYearOptions(summary);
  syncStatsMonthNavigation({ year: month.year, month: month.month });

  totalSpeakingValue.textContent = formatDurationStat(summary.total_speaking_seconds);
  todaySpeakingValue.textContent = formatDurationStat(todaySpeakingSeconds);
  yesterdaySpeakingValue.textContent = formatDurationStat(yesterdaySpeakingSeconds);
  weeklySpeakingValue.textContent = formatDurationStat(week.speaking_seconds);
  monthlySpeakingValue.textContent = formatDurationStat(month.speaking_seconds);
  yearlySpeakingValue.textContent = formatDurationStat(year.speaking_seconds);
  monthlyChartLabel.textContent = formatStatsMonthName(month.year, month.month);
  yearlyChartLabel.textContent = String(year.year || summary.selected_year);
  currentStreakValue.textContent = `${summary.streaks.current_days} day${summary.streaks.current_days === 1 ? "" : "s"}`;
  longestStreakValue.textContent = `${summary.streaks.longest_days} day${summary.streaks.longest_days === 1 ? "" : "s"}`;

  todayPeriodMeta.textContent = todayBucket?.date
    ? `${formatStatsDateLabel(todayBucket.date)}${todaySpeakingSeconds > 0 ? ` • ${todayBucket.session_count} session${todayBucket.session_count === 1 ? "" : "s"}` : ""}`
    : "Today";
  yesterdayPeriodMeta.textContent = yesterdayBucket?.date
    ? `${formatStatsDateLabel(yesterdayBucket.date)}${yesterdaySpeakingSeconds > 0 ? ` • ${yesterdayBucket.session_count} session${yesterdayBucket.session_count === 1 ? "" : "s"}` : ""}`
    : "Yesterday";
  weeklyPeriodMeta.textContent = formatStatsRange(week.start_date, week.end_date) || "Calendar week";
  monthlyPeriodMeta.textContent = `${month.year || currentCalendarYear()}${month.active_days ? ` • ${month.active_days} active days` : ""}`;
  yearlyPeriodMeta.textContent = year.active_days ? `${year.active_days} active days` : "Calendar year";

  const hasStats = summary.total_speaking_seconds > 0;
  statsUpdatedAt.textContent = hasStats ? formatStatsUpdatedAt(summary.updated_at) : "No stats yet";
  heatmapSubtitle.textContent = hasStats
    ? `${summary.selected_year} at a glance with ${year.active_days} active days and ${formatDurationStat(year.speaking_seconds)} of speaking.`
    : `GitHub-style daily activity view for ${summary.selected_year}.`;
  statsEmpty.hidden = hasStats;

  renderBarChart(monthlyBarChart, month.days, {
    labelStep: month.days.length > 28 ? 6 : 5,
  });
  renderBarChart(yearlyBarChart, year.months);
  renderStatsHeatmap(summary.heatmap);
}

async function shiftVisibleStatsMonth(delta) {
  const direction = Number(delta) || 0;
  if (!direction) {
    return;
  }
  if (direction < 0 && !canRetreatStatsMonth()) {
    return;
  }
  if (direction > 0 && !canAdvanceStatsMonth()) {
    return;
  }

  const selection = shiftStatsMonthSelection(state.statsSelectedYear, state.statsSelectedMonth, direction);
  await refreshStatsSummary({ year: selection.year, month: selection.month });
}

async function refreshStatsSummary({
  silent = false,
  year = state.statsSelectedYear,
  month = state.statsSelectedMonth,
} = {}) {
  const requestId = ++state.statsRequestId;
  const selection = normalizeStatsMonthSelection(year, month);
  state.statsSelectedYear = selection.year;
  state.statsSelectedMonth = selection.month;
  syncStatsMonthNavigation(selection);

  if (!silent) {
    statsUpdatedAt.textContent = "Loading stats...";
  }

  try {
    const today = statsDateKey();
    const summary = await fetchJson(
      `/api/stats/summary?year=${encodeURIComponent(String(selection.year))}&month=${encodeURIComponent(String(selection.month))}&today=${encodeURIComponent(today)}`,
    );
    if (requestId !== state.statsRequestId) {
      return;
    }

    state.statsSummary = normalizeStatsSummary(summary);
    syncStatsSelectionFromSummary(state.statsSummary);
    state.statsNeedsRefresh = false;
    setStatsError("");
  } catch (error) {
    if (requestId !== state.statsRequestId) {
      return;
    }
    syncStatsSelectionFromSummary(state.statsSummary);
    setStatsError(error?.message || "Could not load stats.");
  }

  renderStatsSummary();
}

async function logSpeakingWindow(seconds) {
  const speakingSeconds = Math.max(0, Math.round(Number(seconds) || 0));
  if (!speakingSeconds) {
    return;
  }

  const sessionIncrement = state.statsSessionCounted ? 0 : 1;
  if (sessionIncrement) {
    state.statsSessionCounted = true;
  }

  try {
    await fetchJson("/api/stats/log", {
      date: statsDateKey(),
      speaking_seconds: speakingSeconds,
      session_increment: sessionIncrement,
    }, "POST");
    void markCurrentItemPracticed();
    state.statsNeedsRefresh = true;
    if (state.activeTab === "stats") {
      void refreshStatsSummary({ silent: true, year: state.statsSelectedYear });
    }
  } catch (error) {
    if (sessionIncrement) {
      state.statsSessionCounted = false;
    }
    if (state.activeTab === "stats") {
      setStatsError(error?.message || "Could not log speaking stats.");
    }
  }
}

async function markCurrentItemPracticed() {
  const slug = String(state.currentItem?.slug || "").trim();
  if (!slug || state.libraryPracticeTracked || state.libraryPracticeTracking) {
    return;
  }

  state.libraryPracticeTracking = true;

  try {
    const payload = await fetchJson("/api/library/practice", { slug }, "POST");
    const nextMeta = {
      last_practiced_at: String(payload?.last_practiced_at || ""),
      practice_count: Math.max(0, Number(payload?.practice_count) || 0),
    };
    if (state.currentItem?.slug === slug) {
      state.libraryPracticeTracked = true;
      state.currentItem.last_practiced_at = nextMeta.last_practiced_at;
      state.currentItem.practice_count = nextMeta.practice_count;
    }

    if (state.savedPreview.item?.slug === slug) {
      state.savedPreview.item.last_practiced_at = nextMeta.last_practiced_at;
      state.savedPreview.item.practice_count = nextMeta.practice_count;
    }
    updateSavedLibraryItemMeta(slug, nextMeta);
  } catch (_error) {
    // Ignore metadata sync failures and retry on the next speaking window.
  } finally {
    state.libraryPracticeTracking = false;
  }
}

function normalizeVocabSummary(summary) {
  return {
    total: Math.max(0, Number(summary?.total) || 0),
    due: Math.max(0, Number(summary?.due) || 0),
    new: Math.max(0, Number(summary?.new) || 0),
    learning: Math.max(0, Number(summary?.learning) || 0),
    review: Math.max(0, Number(summary?.review) || 0),
  };
}

function normalizeVocabContexts(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const contexts = [];
  const seen = new Set();

  for (const item of items) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const context = String(item.context || "").trim();
    const sourceTitle = String(item.source_title || "").trim();
    const contextMeaning = String(item.context_meaning || "").trim();
    const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
    const surfaceWord = String(item.surface_word || "").trim();
    const savedAt = String(item.saved_at || "").trim();
    if (!context) {
      continue;
    }

    const key = `${context}\n${sourceTitle}`.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    contexts.push({
      context,
      source_title: sourceTitle,
      context_meaning: contextMeaning,
      meaning_markdown: meaningMarkdown,
      surface_word: surfaceWord,
      saved_at: savedAt,
    });
  }

  return contexts;
}

function normalizeSavedVocabCard(card) {
  const word = String(card?.word || "").trim();
  const surfaceWord = String(card?.surface_word || "").trim() || word;
  const srs = card?.srs && typeof card.srs === "object" ? card.srs : {};
  const status = ["new", "learning", "review", "relearning"].includes(String(srs.status || "").trim())
    ? String(srs.status || "").trim()
    : "new";
  const bucket = status === "new" ? "new" : (status === "review" ? "review" : "learning");

  return {
    key: String(card?.key || word).trim() || word,
    word,
    surface_word: surfaceWord,
    usage: normalizeVocabUsageDetail(card?.usage),
    grammar: normalizeVocabGrammar(card?.grammar),
    contexts: normalizeVocabContexts(card?.contexts),
    saved_count: Math.max(0, Number(card?.saved_count) || 0),
    created_at: String(card?.created_at || "").trim(),
    updated_at: String(card?.updated_at || "").trim(),
    is_due: Boolean(card?.is_due),
    bucket,
    srs: {
      status,
      due_at: String(srs.due_at || "").trim(),
      interval_days: Math.max(0, Number(srs.interval_days) || 0),
      ease: Math.max(1.3, Number(srs.ease) || 2.5),
      step_index: Math.max(0, Number(srs.step_index) || 0),
      review_count: Math.max(0, Number(srs.review_count) || 0),
      lapse_count: Math.max(0, Number(srs.lapse_count) || 0),
      last_reviewed_at: String(srs.last_reviewed_at || "").trim(),
      last_rating: String(srs.last_rating || "").trim(),
    },
  };
}

function setVocabDeckStatus(text, tone = "") {
  const message = String(text || "").trim();
  vocabDeckStatus.hidden = !message;
  vocabDeckStatus.textContent = message;
  if (tone) {
    vocabDeckStatus.dataset.tone = tone;
  } else {
    delete vocabDeckStatus.dataset.tone;
  }
}

function currentVocabReviewCard() {
  if (!state.vocabDeck.review.active) {
    return null;
  }
  return state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null;
}

function endVocabReviewSession({ cancelPending = false } = {}) {
  if (cancelPending) {
    state.vocabDeck.review.requestId += 1;
  }
  state.vocabDeck.review.active = false;
  state.vocabDeck.review.loading = false;
  state.vocabDeck.review.error = "";
  state.vocabDeck.review.cards = [];
  state.vocabDeck.review.currentIndex = 0;
  state.vocabDeck.review.revealed = false;
}

function formatVocabDueLabel(value) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }

  const deltaMs = parsed.getTime() - Date.now();
  const absMinutes = Math.max(1, Math.round(Math.abs(deltaMs) / 60000));

  if (Math.abs(deltaMs) < 60000) {
    return "Due now";
  }
  if (deltaMs < 0) {
    if (absMinutes < 60) {
      return `${absMinutes}m overdue`;
    }
    const overdueHours = Math.round(absMinutes / 60);
    if (overdueHours < 48) {
      return `${overdueHours}h overdue`;
    }
    return `${Math.round(overdueHours / 24)}d overdue`;
  }
  if (absMinutes < 60) {
    return `Due in ${absMinutes}m`;
  }
  const hours = Math.round(absMinutes / 60);
  if (hours < 48) {
    return `Due in ${hours}h`;
  }
  return `Due in ${Math.round(hours / 24)}d`;
}

function formatVocabContextMeta(context) {
  return normalizeVocabText(context?.source_title);
}

function markdownPreviewText(markdown, limit = 180) {
  const source = normalizePracticeLineNote(markdown);
  if (!source) {
    return "";
  }

  const text = source
    .replace(/```[\s\S]*?```/gu, " ")
    .replace(/`([^`]+)`/gu, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/gu, "$1")
    .replace(/^[#>\s-]*[-*+]?\s*/gmu, "")
    .replace(/[*_~|]/gu, "")
    .replace(/\s+/gu, " ")
    .trim();

  if (text.length <= limit) {
    return text;
  }
  return `${text.slice(0, Math.max(0, limit - 1)).trim()}...`;
}

function firstVocabMarkdownMeaning(contexts) {
  if (!Array.isArray(contexts)) {
    return "";
  }
  const context = contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown));
  return normalizePracticeLineNote(context?.meaning_markdown);
}

function firstVocabMarkdownMeaningContext(contexts) {
  if (!Array.isArray(contexts)) {
    return null;
  }
  return contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown)) || null;
}

function formatVocabMeaningPreview(card) {
  const markdownMeaning = markdownPreviewText(firstVocabMarkdownMeaning(card?.contexts));
  if (markdownMeaning) {
    return markdownMeaning;
  }

  const usage = card?.usage || {};
  const otherMeanings = normalizeVocabTextList(usage?.other_meanings, 12);
  if (otherMeanings.length) {
    return otherMeanings.join(" • ");
  }
  return normalizeVocabText(usage?.context_meaning);
}

function createVocabReviewSection(label) {
  const section = document.createElement("div");
  section.className = "vocab-review-section";

  const sectionLabel = document.createElement("p");
  sectionLabel.className = "field-label";
  sectionLabel.textContent = label;

  section.append(sectionLabel);
  return section;
}

function syncVocabFilterUi() {
  for (const button of vocabFilterButtons) {
    const active = button.dataset.vocabBucket === state.vocabDeck.bucket;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  }
}

function renderVocabSummary() {
  const summary = state.vocabDeck.summary;
  vocabTotalValue.textContent = String(summary.total);
  vocabDueValue.textContent = String(summary.due);
  vocabNewValue.textContent = String(summary.new);
  vocabLearningValue.textContent = String(summary.learning);
  vocabReviewValue.textContent = String(summary.review);
}

function renderVocabReviewCard() {
  const review = state.vocabDeck.review;
  const card = currentVocabReviewCard();
  const backendBlocked = vocabBackendBlocked();
  vocabReviewCard.innerHTML = "";
  vocabReviewCard.classList.toggle("vocab-review-card-empty", !card || review.loading || Boolean(review.error));

  if (backendBlocked) {
    vocabReviewMeta.textContent = "Server restart required.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = vocabBackendUnavailableMessage();
    vocabReviewCard.append(copy);
  } else if (!review.active) {
    vocabReviewMeta.textContent = state.vocabDeck.summary.due
      ? `${state.vocabDeck.summary.due} due now.`
      : "No cards due right now.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = state.vocabDeck.summary.due
      ? "Start Review to begin a focused session. Browse will be hidden until you end the session."
      : "Nothing is due right now. Save more words or come back when review cards are due.";
    vocabReviewCard.append(copy);
  } else if (review.loading) {
    vocabReviewMeta.textContent = "Loading due cards...";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = "Loading review queue...";
    vocabReviewCard.append(copy);
  } else if (review.error) {
    vocabReviewMeta.textContent = "Could not load review cards.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = review.error;
    vocabReviewCard.append(copy);
  } else if (!card) {
    vocabReviewMeta.textContent = state.vocabDeck.summary.total
      ? "Nothing is due right now."
      : "No cards saved yet.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = state.vocabDeck.summary.total
      ? "You are caught up. Save more words or come back when cards are due."
      : "Save a few words in Practice to start your review deck.";
    vocabReviewCard.append(copy);
  } else {
    vocabReviewMeta.textContent = `${review.currentIndex + 1} of ${review.cards.length} due cards`;

    const eyebrow = document.createElement("span");
    eyebrow.className = "vocab-card-kicker";
    eyebrow.textContent = review.revealed ? "Answer" : "Prompt";

    const word = document.createElement("strong");
    word.className = "vocab-review-word";
    word.textContent = card.word || card.surface_word;

    const due = document.createElement("p");
    due.className = "vocab-review-due";
    due.textContent = card.is_due ? "Due now" : (formatVocabDueLabel(card.srs.due_at) || "Ready");

    vocabReviewCard.append(eyebrow, word);
    if (card.surface_word && card.word && card.surface_word.toLocaleLowerCase() !== card.word.toLocaleLowerCase()) {
      const surface = document.createElement("p");
      surface.className = "vocab-review-due";
      surface.textContent = `Seen as ${card.surface_word}`;
      vocabReviewCard.append(surface);
    }
    vocabReviewCard.append(due);

    if (!review.revealed) {
      const hint = document.createElement("p");
      hint.className = "vocab-review-hint";
      hint.textContent = "Recall the meaning before revealing the answer.";
      vocabReviewCard.append(hint);
    } else {
      const usage = card.usage;
      const grammar = card.grammar;
      const contexts = card.contexts.slice(0, 2);
      const examples = usage.examples.slice(0, 2);
      const otherMeanings = normalizeVocabTextList(usage.other_meanings, 12);
      const promotedMeaningContext = firstVocabMarkdownMeaningContext(contexts);
      const promotedMeaningMarkdown = normalizePracticeLineNote(promotedMeaningContext?.meaning_markdown);
      const reviewContexts = promotedMeaningContext
        ? contexts.filter((context) => context !== promotedMeaningContext)
        : contexts;

      if (promotedMeaningContext) {
        const sentenceSection = createVocabReviewSection("Sentence");
        const sentenceBlock = document.createElement("div");
        sentenceBlock.className = "vocab-review-context";

        const sentence = document.createElement("p");
        sentence.className = "vocab-review-context-text";
        sentence.textContent = promotedMeaningContext.context;
        sentenceBlock.append(sentence);

        const sourceTitle = formatVocabContextMeta(promotedMeaningContext);
        if (sourceTitle) {
          const sourceBlock = document.createElement("div");
          sourceBlock.className = "vocab-review-context-meaning";
          const sourceLabel = document.createElement("p");
          sourceLabel.className = "field-label vocab-review-context-label";
          sourceLabel.textContent = "Source";
          const sourceText = document.createElement("p");
          sourceText.className = "vocab-review-context-meta";
          sourceText.textContent = sourceTitle;
          sourceBlock.append(sourceLabel, sourceText);
          sentenceBlock.append(sourceBlock);
        }

        sentenceSection.append(sentenceBlock);
        vocabReviewCard.append(sentenceSection);
      }

      if (promotedMeaningMarkdown) {
        const markdownMeaningSection = createVocabReviewSection("Meaning");
        const markdownMeaningPreview = document.createElement("div");
        markdownMeaningPreview.className = "notes-preview vocab-review-markdown";
        renderMarkdownPreview(markdownMeaningPreview, promotedMeaningMarkdown, {
          emptyMessage: "No meaning saved for this card.",
        });
        markdownMeaningSection.append(markdownMeaningPreview);
        vocabReviewCard.append(markdownMeaningSection);
      } else if (otherMeanings.length) {
        const otherMeaningsSection = createVocabReviewSection("Meaning");
        const otherMeaningsList = document.createElement("ul");
        otherMeaningsList.className = "vocab-review-meaning-list";

        for (const item of otherMeanings) {
          const meaningItem = document.createElement("li");
          meaningItem.className = "vocab-review-meaning-item";
          meaningItem.textContent = item;
          otherMeaningsList.append(meaningItem);
        }

        otherMeaningsSection.append(otherMeaningsList);
        vocabReviewCard.append(otherMeaningsSection);
      }

      if (grammar.part_of_speech || grammar.grammar_explanation) {
        const grammarSection = createVocabReviewSection("Grammar");

        const grammarText = document.createElement("p");
        grammarText.className = "vocab-review-copy";
        grammarText.textContent = [grammar.part_of_speech, grammar.grammar_explanation]
          .filter(Boolean)
          .join(" • ");
        grammarSection.append(grammarText);
        vocabReviewCard.append(grammarSection);
      }

      if (reviewContexts.length) {
        const contextSection = createVocabReviewSection("Contexts");

        for (const context of reviewContexts) {
          const block = document.createElement("div");
          block.className = "vocab-review-context";

          const sentence = document.createElement("p");
          sentence.className = "vocab-review-context-text";
          sentence.textContent = context.context;

          const contextMeaning = normalizeVocabText(context.context_meaning);
          const meaningMarkdown = normalizePracticeLineNote(context.meaning_markdown);
          const contextMeaningBlock = document.createElement("div");
          contextMeaningBlock.className = "vocab-review-context-meaning";
          const contextMeaningLabel = document.createElement("p");
          contextMeaningLabel.className = "field-label vocab-review-context-label";
          contextMeaningLabel.textContent = meaningMarkdown ? "Meaning" : "Meaning in this context";

          const sourceTitle = formatVocabContextMeta(context);
          const sourceBlock = document.createElement("div");
          sourceBlock.className = "vocab-review-context-meaning";
          const sourceLabel = document.createElement("p");
          sourceLabel.className = "field-label vocab-review-context-label";
          sourceLabel.textContent = "Source";
          const sourceText = document.createElement("p");
          sourceText.className = "vocab-review-context-meta";
          sourceText.textContent = sourceTitle;

          block.append(sentence);
          if (meaningMarkdown) {
            const contextMeaningPreview = document.createElement("div");
            contextMeaningPreview.className = "notes-preview vocab-review-markdown";
            renderMarkdownPreview(contextMeaningPreview, meaningMarkdown, {
              emptyMessage: "No meaning saved for this context.",
            });
            contextMeaningBlock.append(contextMeaningLabel, contextMeaningPreview);
            block.append(contextMeaningBlock);
          } else if (contextMeaning) {
            const contextMeaningText = document.createElement("p");
            contextMeaningText.className = "vocab-review-copy";
            contextMeaningText.textContent = contextMeaning;
            contextMeaningBlock.append(contextMeaningLabel, contextMeaningText);
            block.append(contextMeaningBlock);
          }
          if (sourceTitle) {
            sourceBlock.append(sourceLabel, sourceText);
            block.append(sourceBlock);
          }
          contextSection.append(block);
        }

        vocabReviewCard.append(contextSection);
      }

      if (examples.length) {
        const examplesSection = createVocabReviewSection("Examples");

        for (const example of examples) {
          const block = document.createElement("div");
          block.className = "vocab-review-example";

          const german = document.createElement("p");
          german.className = "vocab-review-context-text";
          german.textContent = example.german;

          const english = document.createElement("p");
          english.className = "vocab-review-context-meta";
          english.textContent = example.english;

          block.append(german, english);
          examplesSection.append(block);
        }

        vocabReviewCard.append(examplesSection);
      }
    }
  }

  vocabRevealButton.disabled = backendBlocked || !review.active || !card || review.loading || review.revealed;
  vocabRatingButtons.hidden = backendBlocked || !review.active || !card || !review.revealed;
  for (const button of vocabRatingButtonList) {
    button.disabled = backendBlocked || !review.active || !card || review.loading || !review.revealed;
  }
  vocabEndReviewButton.hidden = !review.active;
  vocabEndReviewButton.disabled = backendBlocked || !review.active;
  vocabStartReviewButton.disabled = backendBlocked || review.loading || review.active || state.vocabDeck.summary.due === 0;
}

function renderVocabCardList() {
  vocabCardList.innerHTML = "";
  const cards = state.vocabDeck.cards;
  const backendBlocked = vocabBackendBlocked();
  const reviewActive = state.vocabDeck.review.active;

  if (reviewActive) {
    vocabBrowseMeta.textContent = "Browse is hidden during review.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = "End the current review session to browse saved cards again.";
    vocabCardList.append(copy);
    return;
  }

  if (backendBlocked) {
    vocabBrowseMeta.textContent = "Server restart required.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = vocabBackendUnavailableMessage();
    vocabCardList.append(copy);
    return;
  }

  if (state.vocabDeck.loading) {
    vocabBrowseMeta.textContent = "Loading saved cards...";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = "Loading vocabulary...";
    vocabCardList.append(copy);
    return;
  }

  if (state.vocabDeck.error) {
    vocabBrowseMeta.textContent = "Could not load saved cards.";
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = state.vocabDeck.error;
    vocabCardList.append(copy);
    return;
  }

  const bucketLabel = VOCAB_BUCKET_LABELS[state.vocabDeck.bucket] || "All";
  vocabBrowseMeta.textContent = `${cards.length} ${bucketLabel.toLowerCase()} card${cards.length === 1 ? "" : "s"} shown • ${state.vocabDeck.summary.due} due now`;

  if (!cards.length) {
    const copy = document.createElement("p");
    copy.className = "vocab-empty-copy";
    copy.textContent = state.vocabDeck.summary.total
      ? "No cards match the current search or filter."
      : "No saved vocabulary yet.";
    vocabCardList.append(copy);
    return;
  }

  for (const card of cards) {
    const item = document.createElement("article");
    item.className = "vocab-card-item";
    if (card.is_due) {
      item.classList.add("is-due");
    }

    const head = document.createElement("div");
    head.className = "vocab-card-head";

    const titleWrap = document.createElement("div");
    const title = document.createElement("strong");
    title.className = "vocab-card-word";
    title.textContent = card.word || card.surface_word;
    titleWrap.append(title);

    const sub = document.createElement("p");
    sub.className = "vocab-card-subtitle";
    sub.textContent = card.is_due ? "Due now" : (formatVocabDueLabel(card.srs.due_at) || "Ready");
    titleWrap.append(sub);

    const badge = document.createElement("span");
    badge.className = "vocab-card-badge";
    badge.textContent = card.is_due ? "Due" : (VOCAB_BUCKET_LABELS[card.bucket] || "Card");

    head.append(titleWrap, badge);
    item.append(head);

    const meaningPreview = formatVocabMeaningPreview(card);
    if (meaningPreview) {
      const meaning = document.createElement("p");
      meaning.className = "vocab-card-meaning";
      meaning.textContent = meaningPreview;
      item.append(meaning);
    }

    const metaRow = [];
    if (card.surface_word && card.word && card.surface_word.toLocaleLowerCase() !== card.word.toLocaleLowerCase()) {
      metaRow.push(`Seen as ${card.surface_word}`);
    }
    if (card.grammar.part_of_speech) {
      metaRow.push(card.grammar.part_of_speech);
    }
    if (metaRow.length) {
      const meta = document.createElement("p");
      meta.className = "vocab-card-meta";
      meta.textContent = metaRow.join(" • ");
      item.append(meta);
    }

    if (card.contexts.length) {
      const contexts = document.createElement("div");
      contexts.className = "vocab-card-contexts";
      for (const context of card.contexts.slice(0, 2)) {
        const contextBlock = document.createElement("div");
        contextBlock.className = "vocab-card-context";

        const sentence = document.createElement("p");
        sentence.className = "vocab-card-context-text";
        sentence.textContent = context.context;

        const contextMeta = document.createElement("p");
        contextMeta.className = "vocab-card-context-meta";
        contextMeta.textContent = formatVocabContextMeta(context);

        contextBlock.append(sentence);
        if (contextMeta.textContent) {
          contextBlock.append(contextMeta);
        }
        contexts.append(contextBlock);
      }
      item.append(contexts);
    }

    vocabCardList.append(item);
  }
}

function renderVocabDeck() {
  const backendBlocked = vocabBackendBlocked();
  const reviewActive = state.vocabDeck.review.active;
  renderVocabSummary();
  syncVocabFilterUi();
  renderVocabReviewCard();
  renderVocabCardList();
  vocabRefreshButton.disabled = backendBlocked;
  vocabExportButton.disabled = backendBlocked;
  vocabBrowserControls.hidden = reviewActive;
  vocabSearchInput.disabled = backendBlocked || reviewActive;
  for (const button of vocabFilterButtons) {
    button.disabled = backendBlocked || reviewActive;
  }
}

async function loadVocabDeck({ silent = false } = {}) {
  if (vocabBackendBlocked()) {
    state.vocabDeck.loading = false;
    state.vocabDeck.error = "";
    state.vocabDeck.cards = [];
    if (!silent) {
      setVocabDeckStatus(vocabBackendUnavailableMessage(), "error");
    }
    renderVocabDeck();
    return;
  }

  const requestId = ++state.vocabDeck.requestId;
  state.vocabDeck.loading = true;
  state.vocabDeck.error = "";
  if (!silent) {
    setVocabDeckStatus("Loading saved vocabulary...");
  }
  renderVocabDeck();

  try {
    const payload = await fetchJson(
      `/api/vocab/deck?q=${encodeURIComponent(state.vocabDeck.query)}&bucket=${encodeURIComponent(state.vocabDeck.bucket)}`,
    );
    if (requestId !== state.vocabDeck.requestId) {
      return;
    }

    state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
    state.vocabDeck.cards = Array.isArray(payload.cards)
      ? payload.cards.map((card) => normalizeSavedVocabCard(card))
      : [];
    state.vocabDeck.error = "";
    state.vocabDeck.loading = false;
    state.vocabDeck.needsRefresh = false;
    if (!state.vocabDeck.review.loading && !state.vocabDeck.review.error) {
      setVocabDeckStatus("");
    }
  } catch (error) {
    if (requestId !== state.vocabDeck.requestId) {
      return;
    }
    state.vocabDeck.loading = false;
    state.vocabDeck.error = error?.message || "Could not load saved cards.";
    if (!silent) {
      setVocabDeckStatus(state.vocabDeck.error, "error");
    }
  }

  renderVocabDeck();
}

async function loadVocabReviewQueue({ silent = false } = {}) {
  if (vocabBackendBlocked()) {
    state.vocabDeck.review.loading = false;
    state.vocabDeck.review.error = "";
    state.vocabDeck.review.cards = [];
    state.vocabDeck.review.currentIndex = 0;
    state.vocabDeck.review.revealed = false;
    if (!silent) {
      setVocabDeckStatus(vocabBackendUnavailableMessage(), "error");
    }
    renderVocabDeck();
    return;
  }

  const requestId = ++state.vocabDeck.review.requestId;
  state.vocabDeck.review.loading = true;
  state.vocabDeck.review.error = "";
  renderVocabDeck();

  try {
    const payload = await fetchJson("/api/vocab/review?limit=20");
    if (requestId !== state.vocabDeck.review.requestId) {
      return;
    }

    state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
    state.vocabDeck.review.cards = Array.isArray(payload.cards)
      ? payload.cards.map((card) => normalizeSavedVocabCard(card))
      : [];
    state.vocabDeck.review.currentIndex = 0;
    state.vocabDeck.review.revealed = false;
    state.vocabDeck.review.error = "";
    state.vocabDeck.review.loading = false;
    state.vocabDeck.needsRefresh = false;
    if (!state.vocabDeck.loading) {
      setVocabDeckStatus("");
    }
    if (state.vocabDeck.review.active && !state.vocabDeck.review.cards.length) {
      endVocabReviewSession({ cancelPending: false });
    }
  } catch (error) {
    if (requestId !== state.vocabDeck.review.requestId) {
      return;
    }
    state.vocabDeck.review.loading = false;
    state.vocabDeck.review.error = error?.message || "Could not load review cards.";
    if (!silent) {
      setVocabDeckStatus(state.vocabDeck.review.error, "error");
    }
  }

  renderVocabDeck();
}

async function refreshVocabDeckData({ silent = false } = {}) {
  if (vocabBackendBlocked()) {
    if (!silent) {
      setVocabDeckStatus(vocabBackendUnavailableMessage(), "error");
    }
    state.vocabDeck.needsRefresh = true;
    renderVocabDeck();
    return;
  }

  await Promise.all([
    loadVocabDeck({ silent }),
    loadVocabReviewQueue({ silent }),
  ]);
  state.vocabDeck.needsRefresh = false;
  renderVocabDeck();
}

async function saveCurrentVocabCard() {
  if (state.vocab.mode !== "vocab" || !state.vocab.word || !state.vocab.context) {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.saveState = "error";
    state.vocab.saveMessage = vocabBackendUnavailableMessage();
    renderContextPanel();
    return;
  }

  const meaningMarkdown = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);

  if (currentSessionIsSpeech() && !meaningMarkdown) {
    state.vocab.saveState = "error";
    state.vocab.saveMessage = "Add a meaning or ask AI before saving.";
    state.vocab.meaning.status = state.vocab.saveMessage;
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  if (currentSessionIsSpeech() && state.vocab.meaning.saving) {
    return;
  }

  if (!currentSessionIsSpeech() && !vocabDetailLoaded("usage")) {
    await ensureVocabDetail("usage");
    if (!vocabDetailLoaded("usage")) {
      return;
    }
  }

  state.vocab.savingCard = true;
  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
  renderContextPanel();

  const entry = currentVocabEntry();
  const usage = normalizeVocabUsageDetail(entry?.usage || state.vocab.sections.usage);
  const grammar = normalizeVocabGrammar(entry?.grammar || state.vocab.sections.grammar);
  const saveWord = vocabSaveWord(usage, meaningMarkdown);
  const surfaceWord = state.vocab.surfaceWord || state.vocab.word;
  const persistedMeaning = persistedSpeechMeaningForActiveWord();
  const sharedMeaningPayload = normalizePracticeLineNote(meaningMarkdown)
    ? {
      slug: String(state.currentItem?.slug || "").trim(),
      line_id: speechMeaningSourceLineIdForContext(state.vocab.context),
      key: String(persistedMeaning?.key || "").trim() || speechMeaningPersistenceKey({
        lineId: speechMeaningSourceLineIdForContext(state.vocab.context),
        tokenIndex: state.vocab.tokenIndex,
        surfaceWord,
        context: state.vocab.context,
      }),
      token_index: state.vocab.tokenIndex,
      occurrence_index: currentSpeechMeaningOccurrenceIndex(),
      word: state.vocab.word,
      surface_word: surfaceWord,
      context: state.vocab.context,
      lemma: normalizeVocabLemma(state.vocab.meaning.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
      meaning_markdown: meaningMarkdown,
    }
    : null;

  try {
    await fetchJson("/api/vocab/save", {
      word: saveWord,
      surface_word: surfaceWord,
      context: state.vocab.context,
      source_title: state.currentItem?.title || "",
      usage,
      grammar,
      meaning_markdown: meaningMarkdown,
    }, "POST");

    state.vocab.savingCard = false;
    state.vocab.saveState = "saved";
    state.vocab.saveMessage = "Saved to Vocab";
    state.vocab.meaning.status = "Saved to Vocab";
    state.vocab.meaning.error = false;
    state.vocabDeck.needsRefresh = true;
    if (sharedMeaningPayload) {
      applySpeechMeaningPayloadLocally(sharedMeaningPayload);
      if (sharedMeaningPayload.slug) {
        void persistSpeechMeaningPayload(sharedMeaningPayload);
      }
    }
    if (state.activeTab === "vocab") {
      void refreshVocabDeckData({ silent: true });
    }
  } catch (error) {
    state.vocab.savingCard = false;
    state.vocab.saveState = "error";
    state.vocab.saveMessage = error?.message || "Could not save word.";
    state.vocab.meaning.status = state.vocab.saveMessage;
    state.vocab.meaning.error = true;
  }

  renderContextPanel();
}

async function copySpeechMeaningPrompt() {
  if (!vocabMeaningActive()) {
    return;
  }

  try {
    await writeClipboardText(currentSpeechMeaningPrompt());
    state.vocab.meaning.status = "Prompt copied";
    state.vocab.meaning.error = false;
  } catch (error) {
    state.vocab.meaning.status = error?.message || "Could not copy prompt.";
    state.vocab.meaning.error = true;
  }

  renderContextPanel();
}

async function askSpeechMeaningAi() {
  if (
    !vocabMeaningActive()
    || state.vocab.meaning.asking
    || state.vocab.meaning.saving
  ) {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.meaning.status = vocabBackendUnavailableMessage();
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  const prompt = currentSpeechMeaningPrompt();
  const requestWord = state.vocab.word;
  const requestSurfaceWord = state.vocab.surfaceWord;
  const requestContext = state.vocab.context;
  const key = currentSpeechMeaningRequestKey(prompt);
  let entry = state.vocab.meaningRequests.get(key);

  if (!entry || entry.status === "rejected") {
    entry = createSpeechMeaningRequest({
      key,
      word: requestWord,
      surfaceWord: requestSurfaceWord,
      context: requestContext,
      prompt,
    });
  }

  state.vocab.meaning.lemma = "";
  watchSpeechMeaningRequest(entry, key);
}

async function submitCurrentVocabAsk() {
  if (state.vocab.mode !== "vocab" || !state.vocab.word || !state.vocab.context) {
    return;
  }

  const question = state.vocab.ask.question.trim();
  if (!question || state.vocab.ask.submitting) {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.ask.error = vocabBackendUnavailableMessage();
    state.vocab.ask.message = "";
    renderContextPanel();
    return;
  }

  state.vocab.ask.submitting = true;
  state.vocab.ask.error = "";
  state.vocab.ask.message = "";
  renderContextPanel();

  const requestId = state.vocab.requestId;
  const requestWord = state.vocab.word;
  const requestContext = state.vocab.context;

  try {
    const payload = await fetchJson("/api/vocab/ask", {
      word: requestWord,
      surface_word: state.vocab.surfaceWord,
      context: requestContext,
      question,
    }, "POST");
    const entry = mergeVocabEntry(payload);
    if (!currentVocabRequestMatches(requestId, requestWord, requestContext)) {
      return;
    }
    const history = normalizeVocabAskHistory(entry?.ask_history);
    state.vocab.ask.submitting = false;
    state.vocab.ask.question = "";
    state.vocab.ask.error = "";
    state.vocab.ask.message = "";
    state.vocab.ask.latestEntryId = normalizeVocabText(payload?.latest_ask_id) || history[0]?.id || "";
  } catch (error) {
    if (!currentVocabRequestMatches(requestId, requestWord, requestContext)) {
      return;
    }
    state.vocab.ask.submitting = false;
    state.vocab.ask.error = error?.message || "Could not save answer.";
    state.vocab.ask.message = "";
  }

  renderContextPanel();
}

async function discardCurrentVocabAsk(askId) {
  const normalizedAskId = normalizeVocabText(askId);
  if (
    state.vocab.mode !== "vocab"
    || !state.vocab.word
    || !state.vocab.context
    || !normalizedAskId
    || state.vocab.ask.discardingId
  ) {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.ask.error = vocabBackendUnavailableMessage();
    state.vocab.ask.message = "";
    renderContextPanel();
    return;
  }

  state.vocab.ask.discardingId = normalizedAskId;
  state.vocab.ask.error = "";
  state.vocab.ask.message = "";
  renderContextPanel();

  const requestId = state.vocab.requestId;
  const requestWord = state.vocab.word;
  const requestContext = state.vocab.context;

  try {
    const payload = await fetchJson("/api/vocab/ask/discard", {
      word: requestWord,
      surface_word: state.vocab.surfaceWord,
      context: requestContext,
      ask_id: normalizedAskId,
    }, "POST");
    const entry = mergeVocabEntry(payload);
    if (!currentVocabRequestMatches(requestId, requestWord, requestContext)) {
      return;
    }
    const history = normalizeVocabAskHistory(entry?.ask_history);
    state.vocab.ask.discardingId = "";
    state.vocab.ask.error = "";
    state.vocab.ask.message = "Saved answer discarded.";
    state.vocab.ask.latestEntryId = history[0]?.id || "";
  } catch (error) {
    if (!currentVocabRequestMatches(requestId, requestWord, requestContext)) {
      return;
    }
    state.vocab.ask.discardingId = "";
    state.vocab.ask.error = error?.message || "Could not discard saved answer.";
    state.vocab.ask.message = "";
  }

  renderContextPanel();
}

async function submitCurrentVocabReview(rating) {
  const card = currentVocabReviewCard();
  if (!card) {
    return;
  }

  if (vocabBackendBlocked()) {
    setVocabDeckStatus(vocabBackendUnavailableMessage(), "error");
    renderVocabDeck();
    return;
  }

  state.vocabDeck.review.loading = true;
  renderVocabDeck();

  try {
    const payload = await fetchJson("/api/vocab/review", {
      card_key: card.key,
      rating,
    }, "POST");
    state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
    state.vocabDeck.review.cards.splice(state.vocabDeck.review.currentIndex, 1);
    if (state.vocabDeck.review.currentIndex >= state.vocabDeck.review.cards.length) {
      state.vocabDeck.review.currentIndex = Math.max(0, state.vocabDeck.review.cards.length - 1);
    }
    state.vocabDeck.review.revealed = false;
    state.vocabDeck.review.error = "";
    state.vocabDeck.review.loading = false;
    state.vocabDeck.needsRefresh = true;
    await loadVocabDeck({ silent: true });
    if (!state.vocabDeck.review.cards.length) {
      await loadVocabReviewQueue({ silent: true });
    }
  } catch (error) {
    state.vocabDeck.review.loading = false;
    state.vocabDeck.review.error = error?.message || "Could not save review rating.";
    setVocabDeckStatus(state.vocabDeck.review.error, "error");
  }

  renderVocabDeck();
}

function resetSessionRecordingPrompt() {
  sessionRecordingPanel.classList.add("hidden");
  sessionRecordingSummary.textContent = "";
  syncSessionRecordingMediaDisplay();
  updateSessionRecordingButtonState();
  saveSessionRecordingButton.disabled = true;
  discardSessionRecordingButton.disabled = true;
}

function revokeSessionRecordingUrl() {
  if (state.sessionRecordingUrl) {
    URL.revokeObjectURL(state.sessionRecordingUrl);
    state.sessionRecordingUrl = "";
  }
}

function clearAudioListeners() {
  if (!state.audioCleanup) {
    return;
  }

  const cleanup = state.audioCleanup;
  state.audioCleanup = null;
  cleanup();
}

function clearSessionRecordingVideoListeners() {
  if (!state.sessionRecordingVideoCleanup) {
    return;
  }

  const cleanup = state.sessionRecordingVideoCleanup;
  state.sessionRecordingVideoCleanup = null;
  cleanup();
}

function revokePreviewAudioObjectUrl() {
  if (state.previewAudioObjectUrl) {
    URL.revokeObjectURL(state.previewAudioObjectUrl);
    state.previewAudioObjectUrl = "";
  }
}

function clearPreviewAudioListeners() {
  if (!state.previewAudioCleanup) {
    return;
  }

  const cleanup = state.previewAudioCleanup;
  state.previewAudioCleanup = null;
  cleanup();
}

function syncPreviewAudioPlayback(mode = "", lineIndex = null) {
  const nextMode = String(mode || "");
  const nextLineIndex = Number.isInteger(lineIndex) ? lineIndex : null;
  const changed = state.previewAudioMode !== nextMode
    || state.previewAudioLineIndex !== nextLineIndex;

  state.previewAudioMode = nextMode;
  state.previewAudioLineIndex = nextLineIndex;

  if (changed) {
    refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
  }
}

function stopPreviewAudio() {
  clearPreviewAudioListeners();
  state.previewAudio.pause();
  state.previewAudio.currentTime = 0;
  state.previewAudio.removeAttribute("src");
  state.previewAudio.load();
  revokePreviewAudioObjectUrl();
  syncPreviewAudioPlayback();
}

function stopVoicePreview() {
  state.voicePreviewRequestId += 1;
  stopPreviewAudio();
}

function previewPlaybackInterrupted(error) {
  const message = String(error?.message || "");
  return error?.name === "AbortError" || /interrupted|aborted/i.test(message);
}

async function startPreviewAudio(url, { mode = "", lineIndex = null, objectUrl = "" } = {}) {
  stopPreviewAudio();

  if (objectUrl) {
    state.previewAudioObjectUrl = objectUrl;
  }

  const previewIsCurrent = () => state.previewAudioCleanup === cleanup;

  const cleanup = () => {
    state.previewAudio.removeEventListener("ended", onEnded);
    state.previewAudio.removeEventListener("error", onError);
    if (state.previewAudioCleanup === cleanup) {
      state.previewAudioCleanup = null;
    }
  };

  const reset = () => {
    if (!previewIsCurrent()) {
      return;
    }

    cleanup();
    state.previewAudio.pause();
    state.previewAudio.currentTime = 0;
    state.previewAudio.removeAttribute("src");
    state.previewAudio.load();
    revokePreviewAudioObjectUrl();
    syncPreviewAudioPlayback();
  };

  const onEnded = () => {
    reset();
  };

  const onError = () => {
    reset();
  };

  state.previewAudio.src = url;
  state.previewAudio.load();
  state.previewAudio.defaultPlaybackRate = 1;
  state.previewAudio.playbackRate = 1;
  state.previewAudio.addEventListener("ended", onEnded, { once: true });
  state.previewAudio.addEventListener("error", onError, { once: true });
  state.previewAudioCleanup = cleanup;
  syncPreviewAudioPlayback(mode, lineIndex);

  try {
    await state.previewAudio.play();
    return true;
  } catch (error) {
    if (previewIsCurrent()) {
      reset();
    }
    throw error;
  }
}

function clearSessionPlaybackTimer() {
  if (state.sessionPlaybackTimer) {
    window.clearInterval(state.sessionPlaybackTimer);
    state.sessionPlaybackTimer = null;
  }

  state.isPlayingSessionRecording = false;
}

function clearSessionRecordingState() {
  stopVoicePreview();
  clearSessionPlaybackTimer();
  clearAudioListeners();
  clearSessionRecordingVideoListeners();
  state.audio.pause();
  state.audio.currentTime = 0;
  if (sessionRecordingVideo instanceof HTMLVideoElement) {
    sessionRecordingVideo.pause();
    sessionRecordingVideo.currentTime = 0;
    sessionRecordingVideo.removeAttribute("src");
    sessionRecordingVideo.load();
  }
  state.sessionRecordingMode = false;
  state.sessionRecordingPlaybackComplete = false;
  state.compareSourceAudioRequestId += 1;
  state.compareSourceAudioPlaying = false;
  state.completedSessionRevision = false;
  revokeSessionRecordingUrl();
  state.sessionRecordingBlob = null;
  state.sessionRecordingKind = "audio";
  state.sessionRecordingSegments = [];
  state.recordedTurns = [];
  state.recordingLineIndex = null;
  state.speech.finalizingTake = false;
  state.speech.draftKind = "off";
  state.speech.recordingSegments = [];
  resetSessionRecordingPrompt();
  updateTransportMetadata();
  updateTransportControls();
  refreshTranscriptIfVisible();
}

function clearWordHighlight() {
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }

  clearWordHighlightClasses();
}

function clearTurnProgress() {
  if (state.turnProgressFrame) {
    window.cancelAnimationFrame(state.turnProgressFrame);
    state.turnProgressFrame = null;
  }

  turnProgress.classList.remove("active");
  turnProgressFill.style.transition = "none";
  turnProgressFill.style.transform = "scaleX(0)";
}

function startTurnProgress(seconds, loopId) {
  clearTurnProgress();

  turnProgress.classList.add("active");
  turnProgressFill.style.transition = "none";
  turnProgressFill.style.transform = "scaleX(1)";
  void turnProgressFill.offsetWidth;

  state.turnProgressFrame = window.requestAnimationFrame(() => {
    state.turnProgressFrame = null;
    if (loopId !== state.activeLoopId) {
      clearTurnProgress();
      return;
    }

    turnProgressFill.style.transition = `transform ${seconds}s linear`;
    turnProgressFill.style.transform = "scaleX(0)";
  });
}

function grammarHintsEnabledForLine(line, showGrammarHints = false) {
  return showGrammarHints && lineHasGrammarAnnotations(line);
}

function grammarHighlightMap(annotations) {
  const map = new Map();
  if (!annotations?.highlights?.length) {
    return map;
  }

  for (const highlight of annotations.highlights) {
    if (highlight.type === "noun_gender" && !map.has(highlight.token_index)) {
      map.set(highlight.token_index, highlight);
    }
  }

  return map;
}

function createAnnotatedTokenContent(tokenText, tokenHighlight) {
  if (!tokenHighlight?.gender) {
    return document.createTextNode(tokenText);
  }

  const copy = document.createElement("span");
  copy.className = "grammar-token";
  copy.classList.add(
    "grammar-token-gender",
    `grammar-token-gender-${tokenHighlight.gender}`,
  );
  copy.textContent = tokenText;
  return copy;
}

function createPracticeGermanFragment(
  german,
  line,
  { interactive = false, className = "", showGrammarHints = false } = {},
) {
  const fragment = document.createDocumentFragment();
  const tokenized = tokenizePracticeGerman(german);
  const annotations = grammarHintsEnabledForLine(line, showGrammarHints) ? line.annotations : null;
  const highlightMap = grammarHighlightMap(annotations);

  for (const segment of tokenized.segments) {
    if (segment.kind === "whitespace") {
      fragment.append(document.createTextNode(segment.text));
      continue;
    }

    if (interactive && segment.kind === "word") {
      const span = document.createElement("span");
      span.className = "sentence-word";
      span.dataset.surfaceWord = segment.text;
      span.dataset.tokenIndex = String(segment.wordIndex);
      const contextSentence = sentenceContextForSegment(german, segment);
      const { occurrenceIndex, occurrenceCount } = speechMeaningOccurrenceStatsForLine(line, {
        tokenIndex: segment.wordIndex,
        surfaceWord: segment.text,
        context: contextSentence,
      });
      span.dataset.contextSentence = contextSentence;
      const hasMeaning = Boolean(findPersistedSpeechMeaningInLine(line, {
        key: speechMeaningPersistenceKey({
          lineId: speechMeaningSourceLineIdForLineContext(line, contextSentence),
          tokenIndex: segment.wordIndex,
          surfaceWord: segment.text,
          context: contextSentence,
        }),
        normalizedContext: normalizedSpeechMeaningContext(contextSentence),
        surface: normalizeSpeechMeaningSurface(segment.text),
        tokenIndex: segment.wordIndex,
        occurrenceIndex,
        occurrenceCount,
      }));
      if (hasMeaning) {
        span.classList.add("has-meaning");
      }
      span.append(createAnnotatedTokenContent(segment.text, highlightMap.get(segment.tokenIndex)));
      fragment.append(span);
      continue;
    }

    if (!className && !highlightMap.has(segment.tokenIndex)) {
      fragment.append(document.createTextNode(segment.text));
      continue;
    }

    const span = document.createElement("span");
    if (className) {
      span.className = className;
    }
    span.append(createAnnotatedTokenContent(segment.text, highlightMap.get(segment.tokenIndex)));
    fragment.append(span);
  }

  return fragment;
}

function focusGrammarLegendDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (
      currentItemCanImportGrammarAnnotations()
      && !currentItemHasGrammarAnnotations()
      && grammarCopyPromptButton instanceof HTMLButtonElement
      && !grammarCopyPromptButton.disabled
    ) {
      grammarCopyPromptButton.focus();
      return;
    }

    if (
      grammarMainToggleButton instanceof HTMLButtonElement
      && !grammarMainToggleButton.disabled
    ) {
      grammarMainToggleButton.focus();
      return;
    }

    if (
      grammarTranscriptToggleButton instanceof HTMLButtonElement
      && !grammarTranscriptToggleButton.disabled
    ) {
      grammarTranscriptToggleButton.focus();
      return;
    }

    if (
      grammarImportButton instanceof HTMLButtonElement
      && !grammarImportButton.disabled
    ) {
      grammarImportButton.focus();
    }
  });
}

function renderGrammarHintDialogControls() {
  const hintsAvailable = currentItemHasGrammarAnnotations();
  const speechSession = currentSessionIsSpeech();

  if (grammarMainToggleButton instanceof HTMLButtonElement) {
    const mainSetting = grammarMainToggleButton.closest(".grammar-dialog-setting");
    const mainLabel = mainSetting?.querySelector(".grammar-dialog-setting-label");
    const mainNote = mainSetting?.querySelector(".grammar-dialog-setting-note");
    if (mainLabel instanceof HTMLElement) {
      mainLabel.textContent = speechSession ? "Speech Script" : "Main Text";
    }
    if (mainNote instanceof HTMLElement) {
      mainNote.textContent = speechSession ? "Speech mode text" : "Top German sentence card";
    }
    grammarMainToggleButton.textContent = state.showGrammarHintsMain ? "On" : "Off";
    grammarMainToggleButton.disabled = !hintsAvailable;
    grammarMainToggleButton.title = hintsAvailable
      ? (speechSession ? "Show grammar hints in the speech script." : "Show grammar hints in the main text.")
      : "Grammar hints not available for this text";
    grammarMainToggleButton.setAttribute(
      "aria-label",
      speechSession ? "Speech script grammar hints" : "Main text grammar hints",
    );
    grammarMainToggleButton.setAttribute("aria-pressed", state.showGrammarHintsMain ? "true" : "false");
  }

  if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
    const transcriptSetting = grammarTranscriptToggleButton.closest(".grammar-dialog-setting");
    if (transcriptSetting instanceof HTMLElement) {
      transcriptSetting.hidden = speechSession;
    }
    grammarTranscriptToggleButton.textContent = state.showGrammarHintsTranscript ? "On" : "Off";
    grammarTranscriptToggleButton.disabled = speechSession || !hintsAvailable;
    grammarTranscriptToggleButton.title = hintsAvailable
      ? "Show grammar hints in the context and script transcript."
      : "Grammar hints not available for this text";
    grammarTranscriptToggleButton.setAttribute("aria-label", "Context and script grammar hints");
    grammarTranscriptToggleButton.setAttribute("aria-pressed", state.showGrammarHintsTranscript ? "true" : "false");
  }
}

function renderGrammarLegendDialog() {
  const hasCurrentItem = currentItemCanImportGrammarAnnotations();
  const needsImport = currentItemNeedsGrammarImport();
  const hasStoredHints = currentItemHasStoredGrammarAnnotations();
  const hasVisibleHints = currentItemHasGrammarAnnotations();
  const speechSession = currentSessionIsSpeech();

  if (grammarLegendDialogTitle instanceof HTMLElement) {
    grammarLegendDialogTitle.textContent = needsImport
      ? "Import grammar hints"
      : (hasVisibleHints ? "Grammar hints and legend" : "Replace grammar hints");
  }

  if (grammarLegendDialogText instanceof HTMLElement) {
    if (!hasCurrentItem) {
      grammarLegendDialogText.textContent = "Open or create a practice set first.";
    } else if (needsImport) {
      grammarLegendDialogText.textContent = "This text has no grammar hints yet. Copy the prompt, ask any LLM, and paste the JSON response here.";
    } else if (hasStoredHints && !hasVisibleHints) {
      grammarLegendDialogText.textContent = "Imported annotations for this text did not produce any inline grammar hints. Paste new JSON below to replace them.";
    } else if (speechSession) {
      grammarLegendDialogText.textContent = "The legend shows what each highlight means. Choose whether grammar hints appear in the speech script, or paste new JSON to replace the current annotations.";
    } else {
      grammarLegendDialogText.textContent = "The legend shows what each highlight means. Choose where grammar hints appear below, or paste new JSON to replace the current annotations.";
    }
  }

  if (grammarImportPanel instanceof HTMLElement) {
    grammarImportPanel.hidden = !hasCurrentItem;
  }
  if (grammarExistingPanel instanceof HTMLElement) {
    grammarExistingPanel.hidden = !hasVisibleHints;
  }

  if (grammarCopyPromptButton instanceof HTMLButtonElement) {
    grammarCopyPromptButton.disabled = !hasCurrentItem || state.grammarImport.importing;
  }
  if (grammarImportTextarea instanceof HTMLTextAreaElement) {
    if (grammarImportTextarea.value !== state.grammarImport.text) {
      grammarImportTextarea.value = state.grammarImport.text;
    }
    grammarImportTextarea.disabled = !hasCurrentItem || state.grammarImport.importing;
  }
  if (grammarImportButton instanceof HTMLButtonElement) {
    grammarImportButton.disabled = !hasCurrentItem
      || state.grammarImport.importing
      || !state.grammarImport.text.trim();
    grammarImportButton.classList.toggle("button-loading", state.grammarImport.importing);
    grammarImportButton.textContent = state.grammarImport.importing
      ? "Importing..."
      : (hasStoredHints ? "Replace Annotations" : "Import Annotations");
  }
  if (grammarDialogStatus instanceof HTMLElement) {
    const status = String(state.grammarImport.status || "").trim();
    grammarDialogStatus.textContent = status;
    grammarDialogStatus.hidden = !status;
    grammarDialogStatus.classList.toggle("is-success", Boolean(status) && !state.grammarImport.error);
  }

  renderGrammarHintDialogControls();
}

async function copyGrammarAnnotationPrompt() {
  const item = state.currentItem;
  if (!currentItemSupportsGrammarHints() || !item) {
    setGrammarImportStatus("Open or create a practice set first.", { error: true });
    renderGrammarLegendDialog();
    return;
  }

  try {
    await writeClipboardText(buildGrammarAnnotationPrompt(item));
    setGrammarImportStatus("Grammar prompt copied");
  } catch (error) {
    setGrammarImportStatus(error?.message || "Could not copy grammar prompt.", { error: true });
  }

  renderGrammarLegendDialog();
}

async function importGrammarAnnotations() {
  const slug = String(state.currentItem?.slug || "").trim();
  if (!currentItemCanImportGrammarAnnotations() || !slug) {
    setGrammarImportStatus("Open a saved text with lines first.", { error: true });
    renderGrammarLegendDialog();
    return;
  }

  if (!state.grammarImport.text.trim()) {
    setGrammarImportStatus("Paste the annotation JSON first.", { error: true });
    renderGrammarLegendDialog();
    return;
  }

  const annotationText = state.grammarImport.text;
  const replacingExistingAnnotations = currentItemHasStoredGrammarAnnotations();
  const requestId = state.grammarImport.requestId + 1;
  state.grammarImport.requestId = requestId;
  state.grammarImport.importing = true;
  setGrammarImportStatus("");
  renderGrammarLegendDialog();

  try {
    const updatedItem = await fetchJson("/api/library/annotations/import", {
      slug,
      annotation_text: annotationText,
      speech_mode: currentSessionIsSpeech(),
    }, "POST");
    if (
      requestId !== state.grammarImport.requestId
      || String(state.currentItem?.slug || "").trim() !== slug
    ) {
      return;
    }
    applyUpdatedSavedItem(updatedItem, { rerenderPractice: true });
    state.grammarImport.text = "";
    setGrammarImportStatus(replacingExistingAnnotations ? "Grammar hints replaced." : "Grammar hints imported.");
  } catch (error) {
    if (
      requestId !== state.grammarImport.requestId
      || String(state.currentItem?.slug || "").trim() !== slug
    ) {
      return;
    }
    setGrammarImportStatus(error?.message || "Could not import grammar hints.", { error: true });
  } finally {
    if (
      requestId !== state.grammarImport.requestId
      || String(state.currentItem?.slug || "").trim() !== slug
    ) {
      return;
    }
    state.grammarImport.importing = false;
    renderGrammarLegendDialog();
  }
}

function closeGrammarLegendDialog({ restoreFocus = true } = {}) {
  if (supportsGrammarLegendDialogElement() && grammarLegendDialog.open) {
    grammarLegendDialog.close();
  }

  if (!state.grammarImport.importing) {
    setGrammarImportStatus("");
    if (!currentItemCanImportGrammarAnnotations()) {
      state.grammarImport.text = "";
    }
  }

  if (
    !restoreFocus
    || !(grammarLegendButton instanceof HTMLButtonElement)
    || grammarLegendButton.hidden
    || grammarLegendButton.disabled
  ) {
    return;
  }

  window.requestAnimationFrame(() => {
    if (!document.contains(grammarLegendButton)) {
      return;
    }
    grammarLegendButton.focus();
  });
}

function openGrammarLegendDialog() {
  if (
    !(grammarLegendButton instanceof HTMLButtonElement)
    || grammarLegendButton.hidden
    || grammarLegendButton.disabled
  ) {
    return;
  }

  if (!supportsGrammarLegendDialogElement()) {
    window.alert(
      currentItemCanImportGrammarAnnotations() && !currentItemHasGrammarAnnotations()
        ? "This text has no visible grammar hints yet. Open Sprechly in a browser with dialog support to copy a prompt, paste JSON from an LLM, and import or replace annotations."
        : "Masculine: solid blue underline\n"
          + "Feminine: dotted pink underline\n"
          + "Neuter: solid green underline\n"
          + "Plural: dashed amber underline",
    );
    return;
  }

  renderGrammarLegendDialog();
  if (!grammarLegendDialog.open) {
    grammarLegendDialog.showModal();
  }
  focusGrammarLegendDialogPrimaryAction();
}

function renderGrammarLegendButton(_line, muted = false) {
  if (!(grammarLegendButton instanceof HTMLButtonElement)) {
    return;
  }

  const visible = currentItemSupportsGrammarHints();
  grammarLegendButton.hidden = !visible;
  grammarLegendButton.disabled = !visible;
  grammarLegendButton.title = currentItemHasGrammarAnnotations()
    ? "Grammar hints settings"
    : (currentItemHasStoredGrammarAnnotations() ? "Replace grammar hints" : "Import grammar hints");
  grammarLegendButton.setAttribute(
    "aria-label",
    currentItemHasGrammarAnnotations()
      ? "Grammar hints settings"
      : (currentItemHasStoredGrammarAnnotations() ? "Replace grammar hints" : "Import grammar hints"),
  );

  if (!visible) {
    closeGrammarLegendDialog({ restoreFocus: false });
  }
}

function renderSentenceWords(german, line = null) {
  sentenceCard.innerHTML = "";
  const copy = document.createElement("div");
  copy.className = "sentence-card-copy";
  copy.append(createPracticeGermanFragment(german, line, {
    interactive: true,
    showGrammarHints: state.showGrammarHintsMain,
  }));
  sentenceCard.append(copy);
}

function normalizeVocabText(text) {
  return String(text || "").trim();
}

function normalizeVocabTextList(items, limit = 6) {
  if (!Array.isArray(items)) {
    return [];
  }

  const values = [];
  const seen = new Set();

  for (const item of items) {
    const value = normalizeVocabText(item);
    if (!value) {
      continue;
    }

    const key = value.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }

    seen.add(key);
    values.push(value);

    if (values.length >= limit) {
      break;
    }
  }

  return values;
}

function normalizeVocabExampleItems(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const examples = [];
  const seen = new Set();

  for (const item of items) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const german = normalizeVocabText(item.german);
    const english = normalizeVocabText(item.english);
    const tense = normalizeVocabText(item.tense) || "Example";
    if (!german || !english) {
      continue;
    }

    const key = `${german}\n${english}\n${tense}`.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }

    seen.add(key);
    examples.push({ german, english, tense });

    if (examples.length >= 5) {
      break;
    }
  }

  return examples;
}

function normalizeVocabForms(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const forms = [];
  const seen = new Set();

  for (const item of items) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const label = normalizeVocabText(item.label);
    const value = normalizeVocabText(item.value);
    if (!label || !value) {
      continue;
    }

    const key = `${label}\n${value}`.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }

    seen.add(key);
    forms.push({ label, value });

    if (forms.length >= 16) {
      break;
    }
  }

  return forms;
}

function normalizeVocabFormGroups(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const groups = [];
  const seen = new Set();

  for (const item of items) {
    if (!item || typeof item !== "object") {
      continue;
    }

    const title = normalizeVocabText(item.title);
    const forms = normalizeVocabForms(item.forms);
    if (!title || !forms.length) {
      continue;
    }

    const key = title.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }

    seen.add(key);
    groups.push({ title, forms });

    if (groups.length >= 8) {
      break;
    }
  }

  return groups;
}

function normalizeGrammarGroupTitle(title) {
  return normalizeVocabText(title)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase();
}

function grammarGroupRank(title) {
  const normalized = normalizeGrammarGroupTitle(title);

  if (normalized.includes("plusquamperfekt")) {
    return 3;
  }
  if (normalized.includes("prasens") || normalized.includes("praesens")) {
    return 0;
  }
  if (normalized.includes("prateritum")) {
    return 1;
  }
  if (normalized === "perfekt" || normalized.startsWith("perfekt ")) {
    return 2;
  }
  if (normalized.includes("futur") && (normalized.includes(" ii") || normalized.includes(" 2"))) {
    return 5;
  }
  if (normalized.includes("futur")) {
    return 4;
  }
  if (
    normalized.includes("konjunktiv")
    && (normalized.includes(" ii") || normalized.includes(" 2"))
  ) {
    return 7;
  }
  if (normalized.includes("konjunktiv")) {
    return 6;
  }
  return 100;
}

function emptyVocabUsageDetail() {
  return {
    lemma: "",
    context_meaning: "",
    other_meanings: [],
    noun_info: {},
    examples: [],
  };
}

function emptyVocabAskState() {
  return {
    question: "",
    submitting: false,
    discardingId: "",
    message: "",
    error: "",
    latestEntryId: "",
  };
}

function emptyVocabMeaningState() {
  return {
    draftMarkdown: "",
    lemma: "",
    viewMode: "edit",
    asking: false,
    saving: false,
    requestId: 0,
    status: "",
    error: false,
  };
}

function normalizeVocabAskItem(item) {
  if (!item || typeof item !== "object") {
    return null;
  }

  const id = normalizeVocabText(item.id);
  const question = normalizeVocabText(item.question);
  const answer = normalizeVocabText(item.answer);
  const savedAt = normalizeVocabText(item.saved_at);
  if (!id || !question || !answer) {
    return null;
  }

  return {
    id,
    question,
    answer,
    saved_at: savedAt,
  };
}

function normalizeVocabAskHistory(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  const history = [];
  const seen = new Set();

  for (const item of items) {
    const normalized = normalizeVocabAskItem(item);
    if (!normalized) {
      continue;
    }

    const key = normalized.id.toLocaleLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    history.push(normalized);
  }

  history.sort((left, right) => {
    const savedAtComparison = right.saved_at.localeCompare(left.saved_at);
    if (savedAtComparison !== 0) {
      return savedAtComparison;
    }
    return right.id.localeCompare(left.id);
  });

  return history;
}

function emptyVocabNounInfo() {
  return {
    lemma: "",
    article: "",
    gender: "",
    plural: "",
  };
}

function normalizeVocabNounInfo(value) {
  if (!value || typeof value !== "object") {
    return emptyVocabNounInfo();
  }

  return {
    lemma: normalizeVocabText(value.lemma),
    article: normalizeVocabText(value.article),
    gender: normalizeVocabText(value.gender),
    plural: normalizeVocabText(value.plural),
  };
}

function emptyVocabGrammar() {
  return {
    part_of_speech: "",
    grammar_explanation: "",
    form_groups: [],
  };
}

function emptyVocabSections() {
  return {
    usage: emptyVocabUsageDetail(),
    grammar: emptyVocabGrammar(),
  };
}

function normalizeVocabUsageDetail(section) {
  if (!section || typeof section !== "object") {
    return emptyVocabUsageDetail();
  }

  const nounInfo = normalizeVocabNounInfo(section.noun_info);
  return {
    lemma: normalizeVocabLemma(section.lemma) || normalizeVocabLemma(nounInfo.lemma),
    context_meaning: normalizeVocabText(section.context_meaning),
    other_meanings: normalizeVocabTextList(section.other_meanings),
    noun_info: nounInfo,
    examples: normalizeVocabExampleItems(section.examples),
  };
}

function normalizeVocabGrammar(section) {
  if (!section || typeof section !== "object") {
    return emptyVocabGrammar();
  }

  return {
    part_of_speech: normalizeVocabText(section.part_of_speech),
    grammar_explanation: normalizeVocabText(section.grammar_explanation),
    form_groups: normalizeVocabFormGroups(section.form_groups),
  };
}

function currentContextSentence() {
  return currentLine()?.german || "";
}

function shouldShowSentenceCompareControl() {
  return state.sessionRecordingMode
    && !sentenceCard.classList.contains("muted")
    && Boolean(currentLine()?.audio_url);
}

function renderSentenceCompareControl() {
  sentenceCard.querySelector(".sentence-card-compare-button")?.remove();

  if (!shouldShowSentenceCompareControl()) {
    return;
  }

  const playing = state.compareSourceAudioPlaying;
  const label = playing ? "Playing original line audio" : "Play original line audio";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "sentence-card-compare-button";
  button.dataset.action = "compare-line-audio";
  button.disabled = playing;
  button.setAttribute("aria-label", label);
  button.title = label;
  if (playing) {
    button.classList.add("is-playing");
  }
  button.innerHTML = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M5 9.5v5h3.3l4.2 3.3c.55.43 1.35.04 1.35-.67V6.87c0-.71-.8-1.1-1.35-.67L8.3 9.5H5z" fill="currentColor"></path>
      <path d="M16.2 8.3a5 5 0 0 1 0 7.4" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      <path d="M18.9 5.9a8.3 8.3 0 0 1 0 12.2" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
    </svg>
  `;
  sentenceCard.append(button);
}

function vocabCacheKey(word, context) {
  return JSON.stringify([word, context]);
}

function vocabLookupKey(word, context, detail) {
  return JSON.stringify([word, context, detail]);
}

function normalizeVocabWord(token) {
  const normalized = String(token || "")
    .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "")
    .trim();

  if (!normalized || !/[\p{L}]/u.test(normalized)) {
    return "";
  }

  return normalized;
}

function normalizeVocabLemma(value) {
  const cleaned = String(value || "")
    .replace(/\([^)]*\)|\[[^\]]*\]/gu, "")
    .split(/\s+[–—-]\s+|[;,|\/]/u)[0]
    .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "")
    .trim();

  if (!cleaned || !/[\p{L}]/u.test(cleaned)) {
    return "";
  }
  return cleaned;
}

function lemmaFromMeaningMarkdown(markdown) {
  const source = normalizePracticeLineNote(markdown);
  if (!source) {
    return "";
  }

  const match = source.match(/^\s*(?:[-*]\s*)?(?:\*\*)?\s*(?:dictionary form|lemma|base form|infinitive)\s*(?:\*\*)?\s*[:：]\s*(.+?)\s*$/imu);
  return normalizeVocabLemma(match?.[1] || "");
}

function vocabSaveWord(usage, meaningMarkdown = "") {
  const details = normalizeVocabUsageDetail(usage);
  return normalizeVocabLemma(
    state.vocab.meaning.lemma
    || lemmaFromMeaningMarkdown(meaningMarkdown)
    || details.lemma
    || details.noun_info.lemma
  ) || state.vocab.word;
}

function vocabDetailLoaded(detail, sections = state.vocab.sections) {
  if (detail === "meaning") {
    return true;
  }
  if (detail === "usage") {
    const usage = normalizeVocabUsageDetail(sections.usage);
    return Boolean(usage.examples.length);
  }
  if (detail === "grammar") {
    const grammar = normalizeVocabGrammar(sections.grammar);
    return Boolean(
      grammar.part_of_speech
      || grammar.grammar_explanation
      || grammar.form_groups.length
    );
  }
  if (detail === "ask") {
    return true;
  }
  return false;
}

function syncSelectedSentenceWord() {
  sentenceCard.querySelectorAll(".sentence-word").forEach((word) => {
    const selected = state.vocab.mode === "vocab"
      && word instanceof HTMLElement
      && word.dataset.tokenIndex === state.vocab.tokenIndex;
    word.classList.toggle("selected", selected);
  });
}

function setContextPanelMode(mode) {
  const vocabMode = mode === "vocab";
  const hideLabel = vocabMode && !currentSessionIsSpeech();
  transcriptPanel.classList.toggle("vocab-mode", vocabMode);
  contextPanelLabel.hidden = hideLabel;
  if (!hideLabel) {
    contextPanelLabel.textContent = vocabMode
      ? "Meaning"
      : (currentSessionIsSpeech() ? "Script" : "Context");
  }
}

function clearContextHeaderActions() {
  contextHeaderActions.innerHTML = "";
  contextHeaderActions.hidden = true;
}

function currentVocabEntry() {
  if (!state.vocab.word || !state.vocab.context) {
    return null;
  }
  return cachedVocabEntry(state.vocab.word, state.vocab.context);
}

function currentVocabRequestMatches(requestId, word, context) {
  return requestId === state.vocab.requestId
    && state.vocab.mode === "vocab"
    && state.vocab.word === word
    && state.vocab.context === context;
}

function cachedVocabEntry(word, context) {
  return state.vocab.cache.get(vocabCacheKey(word, context)) || null;
}

function currentVocabAskHistory() {
  return normalizeVocabAskHistory(currentVocabEntry()?.ask_history);
}

function pendingVocabLookup(word, context, detail) {
  return state.vocab.pendingLookups.get(vocabLookupKey(word, context, detail)) || null;
}

function shouldShowVocabRetry(word, context, detail) {
  const pending = pendingVocabLookup(word, context, detail);
  return Boolean(pending && Date.now() - pending.startedAt >= VOCAB_RETRY_REVEAL_MS);
}

function scheduleVocabRetryReveal(word, context, detail, pendingLookup) {
  const delay = Math.max(0, VOCAB_RETRY_REVEAL_MS - (Date.now() - pendingLookup.startedAt));
  pendingLookup.retryRevealTimer = window.setTimeout(() => {
    pendingLookup.retryRevealTimer = 0;
    if (state.vocab.pendingLookups.get(vocabLookupKey(word, context, detail)) !== pendingLookup) {
      return;
    }
    if (
      state.vocab.mode !== "vocab"
      || state.vocab.word !== word
      || state.vocab.context !== context
      || state.vocab.activeDetail !== detail
      || state.vocab.loadingDetail !== detail
      || vocabDetailLoaded(detail)
    ) {
      return;
    }
    renderContextPanel();
  }, delay);
}

function requestVocabDetail(word, surfaceWord, context, detail, { force = false } = {}) {
  const key = vocabLookupKey(word, context, detail);
  const existing = pendingVocabLookup(word, context, detail);
  if (existing && !force) {
    return existing.promise;
  }
  if (existing?.retryRevealTimer) {
    window.clearTimeout(existing.retryRevealTimer);
    existing.retryRevealTimer = 0;
  }

  const pendingLookup = {
    startedAt: Date.now(),
    promise: null,
    retryRevealTimer: 0,
  };
  const lookup = fetchJson("/api/vocab/lookup", {
    word,
    surface_word: surfaceWord,
    context,
    detail,
  }, "POST")
    .then((payload) => mergeVocabEntry(payload))
    .finally(() => {
      if (pendingLookup.retryRevealTimer) {
        window.clearTimeout(pendingLookup.retryRevealTimer);
        pendingLookup.retryRevealTimer = 0;
      }
      if (state.vocab.pendingLookups.get(key) === pendingLookup) {
        state.vocab.pendingLookups.delete(key);
      }
    });

  pendingLookup.promise = lookup;
  state.vocab.pendingLookups.set(key, pendingLookup);
  scheduleVocabRetryReveal(word, context, detail, pendingLookup);
  return lookup;
}

function createVocabRetryButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "vocab-retry-button";
  button.dataset.action = "retry-vocab-detail";
  button.textContent = "Retry";
  return button;
}

function syncVocabSections(entry = null) {
  state.vocab.sections = {
    usage: normalizeVocabUsageDetail(entry?.usage),
    grammar: normalizeVocabGrammar(entry?.grammar),
  };
}

function mergeVocabEntry(payload) {
  const key = vocabCacheKey(payload.word, payload.context);
  const existing = cachedVocabEntry(payload.word, payload.context) || {
    word: payload.word,
    surfaceWord: payload.surface_word || payload.word,
    context: payload.context,
    ask_history: [],
    ...emptyVocabSections(),
  };
  const nextUsage = payload.usage
    ? normalizeVocabUsageDetail(payload.usage)
    : normalizeVocabUsageDetail(existing.usage);
  const nextGrammar = payload.grammar
    ? normalizeVocabGrammar(payload.grammar)
    : normalizeVocabGrammar(existing.grammar);
  const nextAskHistory = Object.prototype.hasOwnProperty.call(payload, "ask_history")
    ? normalizeVocabAskHistory(payload.ask_history)
    : normalizeVocabAskHistory(existing.ask_history);
  const next = {
    ...existing,
    surfaceWord: payload.surface_word || existing.surfaceWord,
    usage: nextUsage,
    grammar: nextGrammar,
    ask_history: nextAskHistory,
  };
  state.vocab.cache.set(key, next);
  return next;
}

function appendVocabStatus(container, text) {
  const status = document.createElement("p");
  status.className = "vocab-status";
  status.textContent = text;
  container.append(status);
}

function createVocabSection(title) {
  const section = document.createElement("section");
  section.className = "vocab-section";

  if (title) {
    const heading = document.createElement("h4");
    heading.className = "vocab-section-title";
    heading.textContent = title;
    section.append(heading);
  }

  return section;
}

function appendVocabTextSection(container, title, copy) {
  const value = normalizeVocabText(copy);
  if (!value) {
    return;
  }

  const section = createVocabSection(title);
  const paragraph = document.createElement("p");
  paragraph.className = "vocab-copy";
  paragraph.textContent = value;
  section.append(paragraph);
  container.append(section);
}

function appendOtherMeaningsSection(container, values) {
  const meanings = normalizeVocabTextList(values);
  if (!meanings.length) {
    return;
  }

  const section = createVocabSection("Other meanings");
  const list = document.createElement("ul");
  list.className = "vocab-meaning-list";

  for (const meaning of meanings) {
    const item = document.createElement("li");
    item.className = "vocab-meaning-item";
    item.textContent = meaning;
    list.append(item);
  }

  section.append(list);
  container.append(section);
}

function appendMeaningSummary(container, summary, emptyMessage) {
  const data = {
    context_meaning: normalizeVocabText(summary?.context_meaning),
    other_meanings: normalizeVocabTextList(summary?.other_meanings),
  };

  if (!data.context_meaning && !data.other_meanings.length) {
    if (emptyMessage) {
      appendVocabStatus(container, emptyMessage);
    }
    return false;
  }

  appendVocabTextSection(container, "Meaning in this sentence", data.context_meaning);
  appendOtherMeaningsSection(container, data.other_meanings);
  return true;
}

function createVocabExampleList(examples) {
  const list = document.createElement("div");
  list.className = "vocab-usage-list";

  for (const example of normalizeVocabExampleItems(examples)) {
    const item = document.createElement("article");
    item.className = "vocab-usage-item";

    const meta = document.createElement("div");
    meta.className = "vocab-usage-meta";

    const tense = document.createElement("span");
    tense.className = "vocab-usage-tense";
    tense.textContent = example.tense;

    const german = document.createElement("p");
    german.className = "vocab-usage-german";
    german.textContent = example.german;

    const english = document.createElement("p");
    english.className = "vocab-usage-english";
    english.textContent = example.english;

    meta.append(tense);
    item.append(meta, german, english);
    list.append(item);
  }

  return list;
}

function appendNounInfoSection(container, nounInfo) {
  const details = normalizeVocabNounInfo(nounInfo);
  const hasNounInfo = details.article || details.lemma || details.gender || details.plural;
  if (!hasNounInfo) {
    return;
  }

  const section = createVocabSection("Noun details");
  const rows = document.createElement("div");
  rows.className = "vocab-noun-info";

  if (details.article || details.lemma) {
    const formRow = document.createElement("div");
    formRow.className = "vocab-noun-row";

    const formLabel = document.createElement("span");
    formLabel.className = "vocab-noun-label";
    formLabel.textContent = "Form";

    const formValue = document.createElement("span");
    formValue.className = "vocab-noun-value";
    formValue.textContent = [details.article, details.lemma].filter(Boolean).join(" ");

    formRow.append(formLabel, formValue);
    rows.append(formRow);
  }

  if (details.gender) {
    const genderRow = document.createElement("div");
    genderRow.className = "vocab-noun-row";

    const genderLabel = document.createElement("span");
    genderLabel.className = "vocab-noun-label";
    genderLabel.textContent = "Gender";

    const genderValue = document.createElement("span");
    genderValue.className = "vocab-noun-value";
    genderValue.textContent = details.gender;

    genderRow.append(genderLabel, genderValue);
    rows.append(genderRow);
  }

  if (details.plural) {
    const pluralRow = document.createElement("div");
    pluralRow.className = "vocab-noun-row";

    const pluralLabel = document.createElement("span");
    pluralLabel.className = "vocab-noun-label";
    pluralLabel.textContent = "Plural";

    const pluralValue = document.createElement("span");
    pluralValue.className = "vocab-noun-value";
    pluralValue.textContent = details.plural;

    pluralRow.append(pluralLabel, pluralValue);
    rows.append(pluralRow);
  }

  section.append(rows);
  container.append(section);
}

function renderUsageContent(container) {
  const details = normalizeVocabUsageDetail(state.vocab.sections.usage);
  appendVocabTextSection(container, "Dictionary form", details.lemma);
  appendNounInfoSection(container, details.noun_info);
  appendMeaningSummary(container, details, "");

  if (!details.examples.length) {
    appendVocabStatus(container, "No AI answer available yet.");
    return;
  }

  const section = createVocabSection("Examples");
  section.append(createVocabExampleList(details.examples));
  container.append(section);
}

function renderGrammarContent(container) {
  const grammar = normalizeVocabGrammar(state.vocab.sections.grammar);

  if (!grammar.part_of_speech && !grammar.grammar_explanation && !grammar.form_groups.length) {
    appendVocabStatus(container, "No grammar details available yet.");
    return;
  }

  if (grammar.part_of_speech) {
    const part = document.createElement("p");
    part.className = "vocab-grammar-part";
    part.textContent = grammar.part_of_speech;
    container.append(part);
  }

  if (grammar.grammar_explanation) {
    const copy = document.createElement("p");
    copy.className = "vocab-copy";
    copy.textContent = grammar.grammar_explanation;
    container.append(copy);
  }

  if (!grammar.form_groups.length) {
    return;
  }

  const groups = document.createElement("div");
  groups.className = "vocab-form-groups";
  const orderedGroups = [...grammar.form_groups]
    .map((group, index) => ({ ...group, originalIndex: index }))
    .sort((left, right) => {
      const rankDifference = grammarGroupRank(left.title) - grammarGroupRank(right.title);
      if (rankDifference !== 0) {
        return rankDifference;
      }
      return left.originalIndex - right.originalIndex;
    });

  for (const group of orderedGroups) {
    const section = createVocabSection(group.title);
    section.classList.add("vocab-form-group");

    const list = document.createElement("div");
    list.className = "vocab-forms";

    for (const form of group.forms) {
      const item = document.createElement("div");
      item.className = "vocab-form";

      const label = document.createElement("span");
      label.className = "vocab-form-label";
      label.textContent = form.label;

      const value = document.createElement("span");
      value.className = "vocab-form-value";
      value.textContent = form.value;

      item.append(label, value);
      list.append(item);
    }

    section.append(list);
    groups.append(section);
  }

  container.append(groups);
}

function formatVocabAskSavedAt(value) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }

  return parsed.toLocaleString([], {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function renderAskContent(container) {
  const askState = state.vocab.ask;
  const history = currentVocabAskHistory();
  const backendBlocked = vocabBackendBlocked();

  const intro = createVocabSection("Ask about this sentence");
  intro.classList.add("vocab-ask-section");

  const contextCard = document.createElement("div");
  contextCard.className = "vocab-ask-context";

  const wordLabel = document.createElement("p");
  wordLabel.className = "field-label vocab-ask-context-label";
  wordLabel.textContent = "Word";

  const wordValue = document.createElement("p");
  wordValue.className = "vocab-ask-word";
  wordValue.textContent = state.vocab.surfaceWord || state.vocab.word;

  const sentenceLabel = document.createElement("p");
  sentenceLabel.className = "field-label vocab-ask-context-label";
  sentenceLabel.textContent = "Sentence";

  const sentenceValue = document.createElement("p");
  sentenceValue.className = "vocab-ask-sentence";
  sentenceValue.textContent = state.vocab.context;

  contextCard.append(wordLabel, wordValue, sentenceLabel, sentenceValue);
  intro.append(contextCard);

  const form = document.createElement("div");
  form.className = "vocab-ask-form";

  const questionLabel = document.createElement("label");
  questionLabel.className = "vocab-ask-field";

  const questionText = document.createElement("span");
  questionText.className = "field-label";
  questionText.textContent = "Question";

  const textarea = document.createElement("textarea");
  textarea.className = "vocab-ask-input";
  textarea.dataset.action = "vocab-ask-input";
  textarea.rows = 3;
  textarea.placeholder = "Ask anything about how this word works in this sentence.";
  textarea.value = askState.question;
  textarea.disabled = backendBlocked || askState.submitting;

  questionLabel.append(questionText, textarea);
  form.append(questionLabel);

  const controls = document.createElement("div");
  controls.className = "vocab-ask-controls";

  const submitButton = document.createElement("button");
  submitButton.type = "button";
  submitButton.className = "vocab-save-button";
  submitButton.dataset.action = "submit-vocab-ask";
  submitButton.disabled = backendBlocked || askState.submitting || !askState.question.trim();
  submitButton.textContent = askState.submitting ? "Asking..." : "Ask";

  controls.append(submitButton);
  form.append(controls);
  intro.append(form);
  container.append(intro);

  const feedbackMessage = askState.error || askState.message || (backendBlocked ? vocabBackendUnavailableMessage() : "");
  if (feedbackMessage) {
    const feedback = document.createElement("p");
    feedback.className = "vocab-status";
    if (askState.error || backendBlocked) {
      feedback.classList.add("vocab-status-error");
    }
    feedback.textContent = feedbackMessage;
    container.append(feedback);
  }

  const historySection = createVocabSection("Previous Questions");
  historySection.classList.add("vocab-ask-history");

  if (!history.length) {
    const empty = document.createElement("p");
    empty.className = "vocab-status";
    empty.textContent = "No saved questions yet.";
    historySection.append(empty);
    container.append(historySection);
    return;
  }

  const list = document.createElement("div");
  list.className = "vocab-ask-history-list";

  for (const item of history) {
    const card = document.createElement("article");
    card.className = "vocab-ask-item";
    if (item.id === askState.latestEntryId) {
      card.classList.add("is-latest");
    }

    const head = document.createElement("div");
    head.className = "vocab-ask-item-head";

    const savedAt = document.createElement("span");
    savedAt.className = "vocab-usage-tense";
    savedAt.textContent = formatVocabAskSavedAt(item.saved_at) || "Saved";

    const discardButton = document.createElement("button");
    discardButton.type = "button";
    discardButton.className = "vocab-retry-button";
    discardButton.dataset.action = "discard-vocab-ask";
    discardButton.dataset.askId = item.id;
    discardButton.disabled = backendBlocked || askState.submitting || askState.discardingId === item.id;
    discardButton.textContent = askState.discardingId === item.id ? "Discarding..." : "Discard";

    head.append(savedAt, discardButton);
    card.append(head);

    const questionLabelText = document.createElement("p");
    questionLabelText.className = "field-label vocab-ask-context-label";
    questionLabelText.textContent = "Question";

    const questionValue = document.createElement("p");
    questionValue.className = "vocab-copy vocab-ask-question";
    questionValue.textContent = item.question;

    const answerLabelText = document.createElement("p");
    answerLabelText.className = "field-label vocab-ask-context-label";
    answerLabelText.textContent = "Answer";

    const answerValue = document.createElement("p");
    answerValue.className = "vocab-copy vocab-ask-answer";
    answerValue.textContent = item.answer;

    card.append(questionLabelText, questionValue, answerLabelText, answerValue);
    list.append(card);
  }

  historySection.append(list);
  container.append(historySection);
}

function currentSpeechMeaningPrompt() {
  if (!state.vocab.word || !state.vocab.context) {
    return "";
  }
  return buildSpeechMeaningPrompt({
    word: state.vocab.word,
    surfaceWord: state.vocab.surfaceWord,
    context: state.vocab.context,
  });
}

function normalizeSpeechMeaningTokenIndex(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

function normalizeSpeechMeaningOccurrenceIndex(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

function speechMeaningOccurrenceStatsForLine(
  line,
  {
    tokenIndex = "",
    word = "",
    surfaceWord = "",
    context = "",
  } = {},
) {
  const german = String(line?.german || "");
  const normalizedContext = normalizedSpeechMeaningContext(context);
  const surface = normalizeSpeechMeaningSurface(surfaceWord || word);
  const normalizedTokenIndex = normalizeSpeechMeaningTokenIndex(tokenIndex);
  if (!german || !normalizedContext || !surface) {
    return {
      occurrenceIndex: "",
      occurrenceCount: 0,
    };
  }

  const tokenized = tokenizePracticeGerman(german);
  let occurrenceCount = 0;
  let occurrenceIndex = "";

  for (const segment of tokenized.segments) {
    if (segment.kind !== "word") {
      continue;
    }
    if (normalizeSpeechMeaningSurface(segment.text) !== surface) {
      continue;
    }
    if (normalizedSpeechMeaningContext(sentenceContextForSegment(german, segment)) !== normalizedContext) {
      continue;
    }
    if (normalizeSpeechMeaningTokenIndex(segment.wordIndex) === normalizedTokenIndex) {
      occurrenceIndex = String(occurrenceCount);
    }
    occurrenceCount += 1;
  }

  return {
    occurrenceIndex,
    occurrenceCount,
  };
}

function currentSpeechMeaningOccurrenceStats() {
  return speechMeaningOccurrenceStatsForLine(currentLine(), {
    tokenIndex: state.vocab.tokenIndex,
    word: state.vocab.word,
    surfaceWord: state.vocab.surfaceWord,
    context: state.vocab.context,
  });
}

function currentSpeechMeaningOccurrenceIndex() {
  return currentSpeechMeaningOccurrenceStats().occurrenceIndex;
}

function currentSpeechMeaningOccurrenceCount() {
  return currentSpeechMeaningOccurrenceStats().occurrenceCount;
}

function speechMeaningRequestKey({
  word = "",
  surfaceWord = "",
  context = "",
  prompt = "",
  lineId = speechMeaningSourceLineIdForContext(context),
  tokenIndex = "",
} = {}) {
  return JSON.stringify([
    Math.max(0, Number(lineId) || 0),
    normalizeSpeechMeaningTokenIndex(tokenIndex),
    normalizeSpeechMeaningSurface(surfaceWord || word),
    normalizedSpeechMeaningContext(context),
    String(prompt || "").trim(),
  ]);
}

function currentSpeechMeaningRequestKey(prompt = currentSpeechMeaningPrompt()) {
  return speechMeaningRequestKey({
    lineId: speechMeaningSourceLineIdForContext(state.vocab.context),
    tokenIndex: state.vocab.tokenIndex,
    word: state.vocab.word,
    surfaceWord: state.vocab.surfaceWord,
    context: state.vocab.context,
    prompt,
  });
}

function normalizedSpeechMeaningContext(value) {
  return String(value || "").replace(/\s+/gu, " ").trim();
}

function normalizeSpeechMeaningSurface(value) {
  return normalizeVocabWord(value).toLocaleLowerCase();
}

function speechMeaningSourceLineIdForLineContext(line, context = "") {
  const fallbackLineId = Math.max(0, Number(line?.id) || 0);
  const normalizedContext = normalizedSpeechMeaningContext(context);
  const sourceLines = Array.isArray(line?.speech_source_lines)
    ? line.speech_source_lines
    : [];
  if (!normalizedContext || !sourceLines.length) {
    return fallbackLineId;
  }

  const sourceLine = sourceLines.find((line) => (
    Math.max(0, Number(line?.id) || 0)
    && normalizedSpeechMeaningContext(line?.german).includes(normalizedContext)
  ));
  return Math.max(0, Number(sourceLine?.id) || fallbackLineId);
}

function speechMeaningSourceLineIdForContext(context = state.vocab.context) {
  return speechMeaningSourceLineIdForLineContext(currentLine(), context);
}

function speechMeaningPersistenceKey({
  lineId = speechMeaningSourceLineIdForContext(),
  tokenIndex = state.vocab.tokenIndex,
  surfaceWord = state.vocab.surfaceWord,
  context = state.vocab.context,
} = {}) {
  return JSON.stringify([
    Math.max(0, Number(lineId) || 0),
    normalizeSpeechMeaningTokenIndex(tokenIndex),
    String(surfaceWord || "").trim(),
    String(context || "").trim(),
  ]);
}

function currentSpeechMeaningPersistenceKey() {
  return speechMeaningPersistenceKey();
}

function upsertLineSpeechMeaning(line, payload) {
  if (!line || typeof line !== "object") {
    return;
  }

  const normalizedKey = String(payload?.key || "").trim();
  if (!normalizedKey) {
    return;
  }

  const meanings = normalizePracticeLineSpeechMeanings(line.speech_meanings).filter((item) => (
    String(item.key || "").trim().toLocaleLowerCase() !== normalizedKey.toLocaleLowerCase()
  ));

  const meaningMarkdown = normalizePracticeLineNote(payload?.meaning_markdown);
  if (meaningMarkdown) {
    meanings.unshift({
      key: normalizedKey,
      token_index: normalizeSpeechMeaningTokenIndex(payload?.token_index),
      occurrence_index: normalizeSpeechMeaningOccurrenceIndex(payload?.occurrence_index),
      word: String(payload?.word || "").trim(),
      surface_word: String(payload?.surface_word || payload?.word || "").trim(),
      context: String(payload?.context || "").trim(),
      lemma: normalizeVocabLemma(payload?.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
      meaning_markdown: meaningMarkdown,
      updated_at: new Date().toISOString(),
    });
  }

  if (meanings.length) {
    line.speech_meanings = meanings;
    return;
  }

  delete line.speech_meanings;
}

function applySpeechMeaningPayloadLocally(payload) {
  if (!payload) {
    return;
  }

  const activeLine = currentLine();
  if (!activeLine) {
    return;
  }

  if (currentSessionIsSpeech()) {
    const sourceLineId = Math.max(0, Number(payload.line_id) || 0);
    const sourceLines = Array.isArray(activeLine.speech_source_lines)
      ? activeLine.speech_source_lines
      : [];
    const sourceLine = sourceLines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId);
    if (sourceLine) {
      upsertLineSpeechMeaning(sourceLine, payload);
    }
    upsertLineSpeechMeaning(activeLine, payload);
    return;
  }

  upsertLineSpeechMeaning(activeLine, payload);
}

function findPersistedSpeechMeaningInLine(
  line,
  {
    key = currentSpeechMeaningPersistenceKey(),
    normalizedContext = normalizedSpeechMeaningContext(state.vocab.context),
    surface = normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word),
    tokenIndex = normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex),
    occurrenceIndex = currentSpeechMeaningOccurrenceIndex(),
    occurrenceCount = currentSpeechMeaningOccurrenceCount(),
  } = {},
) {
  if (!line || !Array.isArray(line.speech_meanings)) {
    return null;
  }

  const exact = line.speech_meanings.find((item) => item.key === key);
  if (exact) {
    return exact;
  }

  if (!normalizedContext || !surface) {
    return null;
  }

  const matchingItems = line.speech_meanings.filter((item) => (
    normalizedSpeechMeaningContext(item.context) === normalizedContext
    && normalizeSpeechMeaningSurface(item.surface_word || item.word) === surface
  ));
  if (!matchingItems.length) {
    return null;
  }

  const normalizedOccurrenceIndex = normalizeSpeechMeaningOccurrenceIndex(occurrenceIndex);
  if (normalizedOccurrenceIndex) {
    const exactOccurrenceMatch = matchingItems.find((item) => (
      normalizeSpeechMeaningOccurrenceIndex(item.occurrence_index) === normalizedOccurrenceIndex
    ));
    if (exactOccurrenceMatch) {
      return exactOccurrenceMatch;
    }
  }

  if (tokenIndex) {
    const exactTokenMatch = matchingItems.find((item) => (
      normalizeSpeechMeaningTokenIndex(item.token_index) === tokenIndex
    ));
    if (exactTokenMatch) {
      return exactTokenMatch;
    }
  }

  return occurrenceCount === 1 && matchingItems.length === 1 ? matchingItems[0] : null;
}

function candidateLinesForPersistedSpeechMeaning() {
  const candidates = [];
  const seen = new Set();
  const pushLine = (line) => {
    if (!line || typeof line !== "object") {
      return;
    }
    if (seen.has(line)) {
      return;
    }
    seen.add(line);
    candidates.push(line);
  };

  const activeLine = currentLine();
  pushLine(activeLine);

  const sourceLineId = speechMeaningSourceLineIdForContext(state.vocab.context);
  if (Array.isArray(activeLine?.speech_source_lines)) {
    pushLine(activeLine.speech_source_lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId));
  }

  const slug = String(state.currentItem?.slug || "").trim();
  if (!slug) {
    return candidates;
  }

  const currentItemLine = Array.isArray(state.currentItem?.lines)
    ? state.currentItem.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
    : null;
  pushLine(currentItemLine);

  const previewLine = Array.isArray(state.savedPreview.item?.lines) && state.savedPreview.item?.slug === slug
    ? state.savedPreview.item.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
    : null;
  pushLine(previewLine);

  const savedItem = state.savedLibrary.items.find((item) => item.slug === slug);
  const libraryLine = Array.isArray(savedItem?.lines)
    ? savedItem.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
    : null;
  pushLine(libraryLine);

  return candidates;
}

function persistedSpeechMeaningForActiveWord() {
  const key = currentSpeechMeaningPersistenceKey();
  const normalizedContext = normalizedSpeechMeaningContext(state.vocab.context);
  const surface = normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word);
  const tokenIndex = normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex);
  const { occurrenceIndex, occurrenceCount } = currentSpeechMeaningOccurrenceStats();
  for (const line of candidateLinesForPersistedSpeechMeaning()) {
    const match = findPersistedSpeechMeaningInLine(line, {
      key,
      normalizedContext,
      surface,
      tokenIndex,
      occurrenceIndex,
      occurrenceCount,
    });
    if (match) {
      return match;
    }
  }
  return null;
}

function restorePersistedSpeechMeaningForActiveWord() {
  if (!vocabMeaningActive()) {
    return false;
  }

  const meaning = persistedSpeechMeaningForActiveWord();
  if (!meaning || !normalizePracticeLineNote(meaning.meaning_markdown)) {
    return false;
  }

  const draftMarkdown = normalizePracticeNoteDraftValue(meaning.meaning_markdown);
  state.vocab.meaning.draftMarkdown = draftMarkdown;
  state.vocab.meaning.lemma = normalizeVocabLemma(meaning.lemma)
    || lemmaFromMeaningMarkdown(draftMarkdown);
  state.vocab.meaning.viewMode = "preview";
  state.vocab.meaning.asking = false;
  state.vocab.meaning.status = "";
  state.vocab.meaning.error = false;
  saveSpeechMeaningDraftForActiveWord();
  return true;
}

function currentSpeechMeaningSavedMarkdown() {
  return normalizePracticeLineNote(persistedSpeechMeaningForActiveWord()?.meaning_markdown);
}

function speechMeaningDraftDirty() {
  const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  return draft !== currentSpeechMeaningSavedMarkdown();
}

function speechMeaningHasSavableChange() {
  const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  const saved = currentSpeechMeaningSavedMarkdown();
  return draft !== saved && (Boolean(draft) || Boolean(saved));
}

function currentSpeechMeaningPersistPayload() {
  const line = currentLine();
  const slug = String(state.currentItem?.slug || "").trim();
  if (!vocabMeaningActive() || !line || !slug) {
    return null;
  }

  const meaningMarkdown = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  const lineId = speechMeaningSourceLineIdForContext(state.vocab.context);
  const persistedMeaning = persistedSpeechMeaningForActiveWord();
  const key = String(persistedMeaning?.key || "").trim() || speechMeaningPersistenceKey({
    lineId,
    tokenIndex: state.vocab.tokenIndex,
    surfaceWord: state.vocab.surfaceWord || state.vocab.word,
    context: state.vocab.context,
  });
  return {
    slug,
    line_id: lineId,
    key,
    token_index: state.vocab.tokenIndex,
    occurrence_index: currentSpeechMeaningOccurrenceIndex(),
    word: state.vocab.word,
    surface_word: state.vocab.surfaceWord || state.vocab.word,
    context: state.vocab.context,
    lemma: normalizeVocabLemma(state.vocab.meaning.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
    meaning_markdown: meaningMarkdown,
  };
}

function currentSpeechMeaningStillMatchesPersistPayload(payload) {
  if (
    !vocabMeaningActive()
    || String(state.currentItem?.slug || "").trim() !== String(payload?.slug || "").trim()
  ) {
    return false;
  }

  if (currentSpeechMeaningPersistenceKey() === String(payload?.key || "")) {
    return true;
  }

  if (
    Math.max(0, Number(payload?.line_id) || 0) !== speechMeaningSourceLineIdForContext(state.vocab.context)
    || normalizedSpeechMeaningContext(payload?.context) !== normalizedSpeechMeaningContext(state.vocab.context)
    || normalizeSpeechMeaningSurface(payload?.surface_word || payload?.word)
      !== normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word)
  ) {
    return false;
  }

  const occurrenceIndex = currentSpeechMeaningOccurrenceIndex();
  const payloadOccurrenceIndex = normalizeSpeechMeaningOccurrenceIndex(payload?.occurrence_index);
  if (occurrenceIndex && payloadOccurrenceIndex) {
    return occurrenceIndex === payloadOccurrenceIndex;
  }

  const tokenIndex = normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex);
  const payloadTokenIndex = normalizeSpeechMeaningTokenIndex(payload?.token_index);
  if (tokenIndex && payloadTokenIndex) {
    return tokenIndex === payloadTokenIndex;
  }

  return currentSpeechMeaningOccurrenceCount() === 1;
}

async function persistSpeechMeaningPayload(payload) {
  if (!payload) {
    return false;
  }

  try {
    const updatedItem = await fetchJson("/api/library/speech-meaning", payload, "POST");
    applyUpdatedSavedItem(updatedItem, { rerenderPractice: false });
    if (currentSpeechMeaningStillMatchesPersistPayload(payload) && !state.vocab.meaning.asking) {
      const activeLine = currentLine();
      if (activeLine) {
        setSentenceCardFromLine(activeLine, sentenceCard.classList.contains("muted"), { preserveVocabHelp: true });
      }
      state.vocab.meaning.status = payload.meaning_markdown ? "Meaning saved" : "Meaning cleared";
      state.vocab.meaning.error = false;
      renderContextPanel();
    }
    return true;
  } catch (error) {
    if (currentSpeechMeaningStillMatchesPersistPayload(payload)) {
      state.vocab.meaning.status = error?.message || "Could not save meaning.";
      state.vocab.meaning.error = true;
      renderContextPanel();
    }
    return false;
  }
}

async function saveSpeechMeaningForActiveWord() {
  if (!vocabMeaningActive()) {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.meaning.status = vocabBackendUnavailableMessage();
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  const payload = currentSpeechMeaningPersistPayload();
  const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  const savedMeaning = currentSpeechMeaningSavedMarkdown();
  if (!payload || (!draft && !savedMeaning)) {
    state.vocab.meaning.status = "Add a meaning before saving.";
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  if (!speechMeaningHasSavableChange()) {
    state.vocab.meaning.status = "Meaning already saved";
    state.vocab.meaning.error = false;
    renderContextPanel();
    return;
  }

  state.vocab.meaning.saving = true;
  state.vocab.meaning.status = "";
  state.vocab.meaning.error = false;
  renderContextPanel();

  const saved = await persistSpeechMeaningPayload(payload);

  if (!currentSpeechMeaningStillMatchesPersistPayload(payload)) {
    return;
  }

  state.vocab.meaning.saving = false;
  if (saved) {
    state.vocab.meaning.viewMode = "preview";
  }
  renderContextPanel();
}

function schedulePersistSpeechMeaningForActiveWord({ delay = 600 } = {}) {
  const payload = currentSpeechMeaningPersistPayload();
  if (!payload) {
    return;
  }

  const timerKey = `${payload.slug}\n${payload.key}`;
  const existingTimer = speechMeaningPersistTimers.get(timerKey);
  if (existingTimer) {
    window.clearTimeout(existingTimer);
  }

  const run = () => {
    speechMeaningPersistTimers.delete(timerKey);
    void persistSpeechMeaningPayload(payload);
  };

  if (delay <= 0) {
    run();
    return;
  }

  speechMeaningPersistTimers.set(timerKey, window.setTimeout(run, delay));
}

function saveSpeechMeaningDraftForActiveWord() {
  if (!vocabMeaningActive()) {
    return "";
  }

  const key = currentSpeechMeaningRequestKey();
  const draftMarkdown = normalizePracticeNoteDraftValue(state.vocab.meaning.draftMarkdown);
  const draft = normalizePracticeLineNote(draftMarkdown);
  if (!draft) {
    state.vocab.meaningDrafts.delete(key);
    return key;
  }

  const lemma = normalizeVocabLemma(state.vocab.meaning.lemma)
    || lemmaFromMeaningMarkdown(draftMarkdown);
  state.vocab.meaningDrafts.set(key, {
    draftMarkdown,
    lemma,
    viewMode: state.vocab.meaning.viewMode === "preview" ? "preview" : "edit",
  });
  return key;
}

function restoreSpeechMeaningDraftForActiveWord() {
  if (!vocabMeaningActive()) {
    return false;
  }

  const entry = state.vocab.meaningDrafts.get(currentSpeechMeaningRequestKey());
  if (!entry || !normalizePracticeLineNote(entry.draftMarkdown)) {
    return false;
  }

  const draftMarkdown = normalizePracticeNoteDraftValue(entry.draftMarkdown);
  state.vocab.meaning.draftMarkdown = draftMarkdown;
  state.vocab.meaning.lemma = normalizeVocabLemma(entry.lemma)
    || lemmaFromMeaningMarkdown(draftMarkdown);
  state.vocab.meaning.viewMode = entry.viewMode === "preview" ? "preview" : "edit";
  state.vocab.meaning.asking = false;
  state.vocab.meaning.status = "";
  state.vocab.meaning.error = false;
  return true;
}

function restoreSpeechMeaningForSpeechActivation() {
  const restoredDraft = restoreSpeechMeaningDraftForActiveWord();
  const restoredPersisted = !restoredDraft && restorePersistedSpeechMeaningForActiveWord();
  if (!restoredPersisted) {
    state.vocab.meaning.viewMode = "edit";
    if (restoredDraft) {
      saveSpeechMeaningDraftForActiveWord();
    }
  }
  return { restoredPersisted, restoredDraft };
}

function createSpeechMeaningRequest({ key, word, surfaceWord, context, prompt }) {
  const entry = {
    key,
    word,
    surfaceWord,
    context,
    prompt,
    status: "pending",
    payload: null,
    error: null,
    promise: null,
  };

  entry.promise = fetchJson("/api/vocab/meaning", {
    word,
    surface_word: surfaceWord,
    context,
    prompt,
  }, "POST")
    .then((payload) => {
      entry.status = "fulfilled";
      entry.payload = payload;
      return payload;
    })
    .catch((error) => {
      entry.status = "rejected";
      entry.error = error;
      throw error;
    });

  state.vocab.meaningRequests.set(key, entry);
  return entry;
}

function currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId) {
  return vocabMeaningActive()
    && state.vocab.requestId === vocabRequestId
    && state.vocab.meaning.requestId === requestId
    && currentSpeechMeaningRequestKey() === key;
}

function applySpeechMeaningPayload(payload) {
  const draftMarkdown = normalizePracticeNoteDraftValue(payload?.meaning_markdown);
  state.vocab.meaning.draftMarkdown = draftMarkdown;
  state.vocab.meaning.lemma = normalizeVocabLemma(payload?.lemma) || lemmaFromMeaningMarkdown(draftMarkdown);
  state.vocab.meaning.status = "AI meaning ready to review";
  state.vocab.meaning.error = false;
  saveSpeechMeaningDraftForActiveWord();
}

function syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId) {
  if (!currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId)) {
    return false;
  }

  if (entry.status === "fulfilled") {
    state.vocab.meaning.asking = false;
    state.vocab.meaning.viewMode = currentSessionIsSpeech() ? "edit" : "preview";
    applySpeechMeaningPayload(entry.payload);
    return true;
  }

  if (entry.status === "rejected") {
    state.vocab.meaning.asking = false;
    state.vocab.meaning.status = entry.error?.message || "Could not ask AI.";
    state.vocab.meaning.error = true;
    return true;
  }

  state.vocab.meaning.asking = true;
  state.vocab.meaning.viewMode = "edit";
  state.vocab.meaning.status = "";
  state.vocab.meaning.error = false;
  return true;
}

function watchSpeechMeaningRequest(entry, key) {
  const vocabRequestId = state.vocab.requestId;
  const requestId = state.vocab.meaning.requestId + 1;
  state.vocab.meaning.requestId = requestId;

  const changed = syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId);
  if (changed) {
    renderContextPanel();
  }

  if (entry.status !== "pending") {
    return;
  }

  entry.promise
    .catch(() => null)
    .finally(() => {
      if (syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId)) {
        renderContextPanel();
      }
    });
}

function resumeSpeechMeaningRequestForActiveWord() {
  if (!vocabMeaningActive()) {
    return false;
  }

  const prompt = currentSpeechMeaningPrompt();
  const key = currentSpeechMeaningRequestKey(prompt);
  const entry = state.vocab.meaningRequests.get(key);
  if (!entry || entry.status === "rejected") {
    return false;
  }

  watchSpeechMeaningRequest(entry, key);
  return true;
}

function syncSpeechMeaningInputDependentUi() {
  const root = currentSessionIsSpeech()
    ? (speechControlPanel instanceof HTMLElement ? speechControlPanel : transcriptPanel)
    : transcriptPanel;
  const actionRoot = currentSessionIsSpeech() ? root : contextHeaderActions;
  const preview = root.querySelector("[data-role='speech-meaning-preview']");
  if (preview instanceof HTMLElement) {
    renderMarkdownPreview(preview, state.vocab.meaning.draftMarkdown, {
      emptyMessage: "Meaning preview will appear here.",
    });
  }

  const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  const hasSavableChange = speechMeaningHasSavableChange();
  const meaningSaveButton = actionRoot.querySelector("[data-action='save-speech-meaning']");
  if (meaningSaveButton instanceof HTMLButtonElement) {
    meaningSaveButton.disabled = vocabBackendBlocked()
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !hasSavableChange;
    meaningSaveButton.textContent = state.vocab.meaning.saving ? "Saving..." : "Save meaning";
  }

  const saveButton = actionRoot.querySelector("[data-action='save-vocab']");
  if (saveButton instanceof HTMLButtonElement) {
    saveButton.disabled = vocabBackendBlocked()
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !draft;
  }

  const statusRoot = currentSessionIsSpeech()
    ? root
    : contextHeaderActions;
  const status = statusRoot.querySelector("[data-role='speech-meaning-status']");
  if (status instanceof HTMLElement) {
    status.textContent = "";
    status.classList.add("is-empty");
    status.classList.remove("is-error", "vocab-status-error");
    status.setAttribute("aria-hidden", "true");
  }
}

function createSpeechMeaningTransportDivider() {
  const divider = document.createElement("span");
  divider.className = "speech-meaning-control-divider";
  divider.dataset.speechMeaningControl = "true";
  divider.setAttribute("aria-hidden", "true");
  return divider;
}

function createSpeechMeaningTransportButton({ action, label, title, disabled, icon, loading = false }) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "transport-button speech-meaning-icon-button";
  button.dataset.action = action;
  button.dataset.speechMeaningControl = "true";
  button.disabled = disabled;
  button.setAttribute("aria-label", label);
  button.title = title || label;
  button.innerHTML = loading
    ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
    : icon;
  return button;
}

function renderSpeechMeaningTransportControls() {
  if (!(speechControlActions instanceof HTMLElement)) {
    return;
  }

  speechControlActions.querySelectorAll("[data-speech-meaning-control='true']").forEach((element) => {
    element.remove();
  });

  if (!speechMeaningActive()) {
    return;
  }

  const meaningState = state.vocab.meaning;
  const insertBeforeNode = endSpeechButton instanceof HTMLElement && speechControlActions.contains(endSpeechButton)
    ? endSpeechButton
    : null;
  const fragment = document.createDocumentFragment();

  const copyButton = createSpeechMeaningTransportButton({
    action: "copy-speech-meaning-prompt",
    label: "Copy meaning prompt",
    disabled: meaningState.asking
      || meaningState.saving
      || state.vocab.savingCard
      || !currentSpeechMeaningPrompt(),
    icon: `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="8" y="7" width="10" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"></rect>
        <path d="M6 15.5H5.8A1.8 1.8 0 0 1 4 13.7V5.8A1.8 1.8 0 0 1 5.8 4h7.9A1.8 1.8 0 0 1 15.5 5.8V6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      </svg>
    `,
  });
  copyButton.addEventListener("click", () => {
    void copySpeechMeaningPrompt();
  });

  const askButton = createSpeechMeaningTransportButton({
    action: "ask-speech-meaning",
    label: meaningState.asking ? "Asking AI" : "Ask AI",
    title: meaningState.asking ? SPEECH_MEANING_LOADING_MESSAGE : "Ask AI",
    disabled: vocabBackendBlocked() || meaningState.asking || meaningState.saving || state.vocab.savingCard,
    loading: meaningState.asking,
    icon: `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 3.8 13.6 8l4.2 1.6-4.2 1.6L12 15.4l-1.6-4.2-4.2-1.6L10.4 8 12 3.8z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7"></path>
        <path d="m17.8 14.2.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8z" fill="currentColor"></path>
      </svg>
    `,
  });
  askButton.addEventListener("click", () => {
    void askSpeechMeaningAi();
  });

  fragment.append(
    createSpeechMeaningTransportDivider(),
    copyButton,
    askButton,
    createSpeechMeaningTransportDivider(),
  );
  speechControlActions.insertBefore(fragment, insertBeforeNode);
}

function renderSpeechMeaningPanel() {
  if (!(speechControlPanel instanceof HTMLElement)) {
    return;
  }

  speechControlPanel.querySelector(".speech-meaning-sidebar")?.remove();
  if (!speechMeaningActive()) {
    return;
  }

  const meaningState = state.vocab.meaning;
  const backendBlocked = vocabBackendBlocked();
  const selectedWord = state.vocab.surfaceWord || state.vocab.word;
  const draft = normalizePracticeLineNote(meaningState.draftMarkdown);
  const draftDirty = speechMeaningDraftDirty();
  const savedMeaning = currentSpeechMeaningSavedMarkdown();
  const previewMode = meaningState.viewMode === "preview" && !meaningState.asking;

  const body = document.createElement("div");
  body.className = "notes-panel speech-meaning-content speech-meaning-sidebar";

  const contextSection = createVocabSection("");
  const contextCard = document.createElement("div");
  contextCard.className = "vocab-ask-context speech-meaning-context";

  const wordLabel = document.createElement("p");
  wordLabel.className = "field-label vocab-ask-context-label";
  wordLabel.textContent = "Word";

  const wordValue = document.createElement("p");
  wordValue.className = "vocab-ask-word";
  wordValue.textContent = selectedWord;

  const sentenceLabel = document.createElement("p");
  sentenceLabel.className = "field-label vocab-ask-context-label";
  sentenceLabel.textContent = "Sentence";

  const sentenceValue = document.createElement("p");
  sentenceValue.className = "vocab-ask-sentence";
  sentenceValue.textContent = state.vocab.context;

  contextCard.append(wordLabel, wordValue, sentenceLabel, sentenceValue);
  contextSection.append(contextCard);
  body.append(contextSection);

  const editorSection = document.createElement("label");
  editorSection.className = "notes-editor-field speech-meaning-field";

  const textarea = document.createElement("textarea");
  textarea.className = "notes-textarea speech-meaning-input";
  textarea.dataset.action = "speech-meaning-input";
  textarea.rows = 8;
  textarea.placeholder = "Enter the meaning as a Markdown by copying the prompt or just ask AI.";
  textarea.value = meaningState.asking ? SPEECH_MEANING_LOADING_MESSAGE : meaningState.draftMarkdown;
  textarea.disabled = meaningState.asking || meaningState.saving || state.vocab.savingCard;
  textarea.setAttribute("aria-label", "Meaning markdown");
  if (meaningState.asking) {
    textarea.setAttribute("aria-busy", "true");
  }
  textarea.addEventListener("input", () => {
    state.vocab.meaning.draftMarkdown = normalizePracticeNoteDraftValue(textarea.value);
    state.vocab.meaning.lemma = lemmaFromMeaningMarkdown(state.vocab.meaning.draftMarkdown);
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    state.vocab.saveState = "";
    state.vocab.saveMessage = "";
    saveSpeechMeaningDraftForActiveWord();
    syncSpeechMeaningInputDependentUi();
  });
  editorSection.append(textarea);

  if (meaningState.asking) {
    const loading = document.createElement("p");
    loading.className = "vocab-status vocab-status-loading speech-meaning-loading";

    const spinner = document.createElement("span");
    spinner.className = "vocab-loading-spinner";
    spinner.setAttribute("aria-hidden", "true");

    const text = document.createElement("span");
    text.textContent = SPEECH_MEANING_LOADING_MESSAGE;

    loading.append(spinner, text);
    editorSection.append(loading);
  }

  editorSection.hidden = previewMode;
  body.append(editorSection);

  if (!meaningState.asking) {
    const previewSection = document.createElement("section");
    previewSection.className = "notes-preview-section speech-meaning-preview-section";
    previewSection.hidden = !previewMode;
    const preview = document.createElement("div");
    preview.className = "notes-preview speech-meaning-preview";
    preview.dataset.role = "speech-meaning-preview";
    renderMarkdownPreview(preview, meaningState.draftMarkdown, {
      emptyMessage: "Meaning preview will appear here.",
    });
    previewSection.append(preview);
    body.append(previewSection);
  }

  const statusMessage = meaningState.status || (backendBlocked ? vocabBackendUnavailableMessage() : "");
  const status = document.createElement("p");
  status.className = "notes-status speech-meaning-status";
  status.dataset.role = "speech-meaning-status";
  status.textContent = statusMessage;
  if (meaningState.error || backendBlocked) {
    status.classList.add("is-error");
  }
  body.append(status);

  const controls = document.createElement("div");
  controls.className = "notes-actions speech-meaning-controls";

  const saveMeaningButton = document.createElement("button");
  saveMeaningButton.type = "button";
  saveMeaningButton.className = "primary speech-meaning-library-save-button";
  saveMeaningButton.dataset.action = "save-speech-meaning";
  saveMeaningButton.disabled = backendBlocked
    || meaningState.asking
    || meaningState.saving
    || state.vocab.savingCard
    || !speechMeaningHasSavableChange();
  saveMeaningButton.textContent = meaningState.saving
    ? "Saving..."
    : "Save meaning";
  saveMeaningButton.addEventListener("click", () => {
    void saveSpeechMeaningForActiveWord();
  });

  const saveButton = document.createElement("button");
  saveButton.type = "button";
  saveButton.className = "primary speech-meaning-save-button";
  saveButton.dataset.action = "save-vocab";
  saveButton.disabled = backendBlocked
    || meaningState.asking
    || meaningState.saving
    || state.vocab.savingCard
    || !draft;
  saveButton.textContent = state.vocab.savingCard
    ? "Saving..."
    : (state.vocab.saveState === "saved" ? "Saved" : "Save as flash card");
  saveButton.addEventListener("click", () => {
    void saveCurrentVocabCard();
  });

  controls.append(saveMeaningButton, saveButton);
  controls.hidden = previewMode;
  body.append(controls);
  speechControlPanel.append(body);
}

function renderVocabContent(detail, container) {
  if (detail === "meaning") {
    renderVocabMeaningContent(container);
    return;
  }

  if (detail === "usage") {
    renderUsageContent(container);
  }
}

function renderVocabMeaningContent(container) {
  const meaningState = state.vocab.meaning;
  const backendBlocked = vocabBackendBlocked();
  const draft = normalizePracticeLineNote(meaningState.draftMarkdown);
  const draftDirty = speechMeaningDraftDirty();
  const savedMeaning = currentSpeechMeaningSavedMarkdown();
  const previewMode = meaningState.viewMode === "preview" && !meaningState.asking;

  const body = document.createElement("div");
  body.className = "notes-panel speech-meaning-content";

  const editorSection = document.createElement("label");
  editorSection.className = "notes-editor-field speech-meaning-field";

  const textarea = document.createElement("textarea");
  textarea.className = "notes-textarea speech-meaning-input";
  textarea.dataset.action = "speech-meaning-input";
  textarea.rows = 8;
  textarea.placeholder = "Enter the meaning as Markdown or copy the prompt to use in any AI.";
  textarea.value = meaningState.asking ? SPEECH_MEANING_LOADING_MESSAGE : meaningState.draftMarkdown;
  textarea.disabled = meaningState.asking || meaningState.saving || state.vocab.savingCard;
  textarea.setAttribute("aria-label", "Meaning markdown");
  if (meaningState.asking) {
    textarea.setAttribute("aria-busy", "true");
  }
  editorSection.append(textarea);

  if (meaningState.asking) {
    const loading = document.createElement("p");
    loading.className = "vocab-status vocab-status-loading speech-meaning-loading";

    const spinner = document.createElement("span");
    spinner.className = "vocab-loading-spinner";
    spinner.setAttribute("aria-hidden", "true");

    const text = document.createElement("span");
    text.textContent = SPEECH_MEANING_LOADING_MESSAGE;

    loading.append(spinner, text);
    editorSection.append(loading);
  }

  editorSection.hidden = previewMode;
  body.append(editorSection);

  if (!meaningState.asking) {
    const previewSection = document.createElement("section");
    previewSection.className = "notes-preview-section speech-meaning-preview-section";
    previewSection.hidden = !previewMode;

    const preview = document.createElement("div");
    preview.className = "notes-preview speech-meaning-preview";
    preview.dataset.role = "speech-meaning-preview";
    renderMarkdownPreview(preview, meaningState.draftMarkdown, {
      emptyMessage: "Meaning preview will appear here.",
    });

    previewSection.append(preview);
    body.append(previewSection);
  }

  textarea.addEventListener("input", () => {
    state.vocab.meaning.draftMarkdown = normalizePracticeNoteDraftValue(textarea.value);
    state.vocab.meaning.lemma = lemmaFromMeaningMarkdown(state.vocab.meaning.draftMarkdown);
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    state.vocab.saveState = "";
    state.vocab.saveMessage = "";
    saveSpeechMeaningDraftForActiveWord();
    syncSpeechMeaningInputDependentUi();
    renderVocabHeaderActions();
  });

  container.append(body);
}

function renderVocabHeaderActions() {
  contextHeaderActions.innerHTML = "";
  contextHeaderActions.hidden = false;
  const backendBlocked = vocabBackendBlocked();
  const showingMeaningDetail = state.vocab.activeDetail === "meaning";
  const previewMode = state.vocab.meaning.viewMode === "preview" && !state.vocab.meaning.asking;

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "vocab-close-button";
  closeButton.dataset.action = "close-vocab";
  closeButton.textContent = "Back to context";

  const tabs = document.createElement("div");
  tabs.className = "vocab-tabs";
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "Word help actions");

  for (const detail of Object.keys(VOCAB_TAB_LABELS).filter((detail) => detail !== "meaning")) {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.className = "vocab-tab";
    tab.dataset.detail = detail;
    if (detail === "usage") {
      tab.classList.add("vocab-tab-icon");
      tab.dataset.action = "ask-speech-meaning";
      tab.setAttribute("aria-label", VOCAB_TAB_LABELS[detail]);
      tab.title = VOCAB_TAB_LABELS[detail];
      tab.disabled = state.vocab.meaning.asking
        || state.vocab.meaning.saving
        || state.vocab.savingCard;
      tab.innerHTML = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3.8 13.6 8l4.2 1.6-4.2 1.6L12 15.4l-1.6-4.2-4.2-1.6L10.4 8 12 3.8z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7"></path>
          <path d="m17.8 14.2.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8z" fill="currentColor"></path>
        </svg>
      `;
    } else {
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-selected", state.vocab.activeDetail === detail ? "true" : "false");
      tab.textContent = VOCAB_TAB_LABELS[detail];
      if (state.vocab.activeDetail === detail) {
        tab.classList.add("active");
      }
    }
    tabs.append(tab);
  }

  const tabsGroup = document.createElement("div");
  tabsGroup.className = "vocab-header-tabs";
  tabsGroup.append(tabs);

  let meaningViewToggle = null;
  if (showingMeaningDetail) {
    meaningViewToggle = document.createElement("div");
    meaningViewToggle.className = "notes-mode-toggle";
    meaningViewToggle.setAttribute("role", "tablist");
    meaningViewToggle.setAttribute("aria-label", "Meaning view");

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.textContent = "Edit";
    editButton.classList.toggle("active", !previewMode);
    editButton.setAttribute("role", "tab");
    editButton.setAttribute("aria-selected", previewMode ? "false" : "true");
    editButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
    editButton.addEventListener("click", () => {
      setSpeechMeaningViewMode("edit");
    });

    const previewButton = document.createElement("button");
    previewButton.type = "button";
    previewButton.textContent = "Preview";
    previewButton.classList.toggle("active", previewMode);
    previewButton.setAttribute("role", "tab");
    previewButton.setAttribute("aria-selected", previewMode ? "true" : "false");
    previewButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
    previewButton.addEventListener("click", () => {
      setSpeechMeaningViewMode("preview");
    });

    meaningViewToggle.append(editButton, previewButton);
  }

  let meaningStatus = null;
  if (showingMeaningDetail) {
    const statusMessage = state.vocab.meaning.status
      || (backendBlocked ? vocabBackendUnavailableMessage() : "")
      || (speechMeaningHasSavableChange() ? "Unsaved changes" : "");
    meaningStatus = document.createElement("span");
    meaningStatus.className = "vocab-meaning-status";
    meaningStatus.dataset.role = "speech-meaning-status";
    if (statusMessage) {
      meaningStatus.textContent = statusMessage;
      if (state.vocab.meaning.error || backendBlocked) {
        meaningStatus.classList.add("is-error");
      }
    } else {
      meaningStatus.classList.add("is-empty");
      meaningStatus.setAttribute("aria-hidden", "true");
    }
  }

  const showCopyPromptButton = state.vocab.activeDetail === "meaning";
  let copyButton = null;
  if (showCopyPromptButton) {
    copyButton = document.createElement("button");
    copyButton.type = "button";
    copyButton.className = "transport-button speech-meaning-icon-button vocab-header-icon-button";
    copyButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !currentSpeechMeaningPrompt();
    copyButton.setAttribute("aria-label", "Copy meaning prompt");
    copyButton.title = "Copy meaning prompt";
    copyButton.innerHTML = `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="8" y="7" width="10" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"></rect>
        <path d="M6 15.5H5.8A1.8 1.8 0 0 1 4 13.7V5.8A1.8 1.8 0 0 1 5.8 4h7.9A1.8 1.8 0 0 1 15.5 5.8V6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      </svg>
    `;
    copyButton.addEventListener("click", () => {
      void copySpeechMeaningPrompt();
    });
  }

  const saveButton = document.createElement("button");
  saveButton.type = "button";
  saveButton.className = "transport-button speech-meaning-icon-button vocab-header-icon-button";
  saveButton.dataset.action = "save-vocab";
  saveButton.disabled = backendBlocked
    || state.vocab.savingCard
    || state.vocab.meaning.asking
    || state.vocab.meaning.saving;
  saveButton.setAttribute("aria-label", "Save as Flashcard");
  saveButton.title = state.vocab.savingCard
    ? "Saving flashcard"
    : (state.vocab.saveState === "saved" ? "Saved as flashcard" : "Save as Flashcard");
  saveButton.innerHTML = state.vocab.savingCard
    ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
    : `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M7.2 4.5h9.6A1.7 1.7 0 0 1 18.5 6.2v13.1l-6.5-5.1-6.5 5.1V6.2A1.7 1.7 0 0 1 7.2 4.5Z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8"></path>
      </svg>
    `;

  const utility = document.createElement("div");
  utility.className = "vocab-header-utility";
  if (copyButton instanceof HTMLButtonElement) {
    utility.append(copyButton);
  }
  utility.append(saveButton, closeButton);

  const status = document.createElement("span");
  status.className = "vocab-save-status";
  if (state.vocab.saveMessage) {
    status.textContent = state.vocab.saveMessage;
    if (state.vocab.saveState === "error") {
      status.classList.add("is-error");
    }
  } else {
    status.classList.add("is-empty");
    status.setAttribute("aria-hidden", "true");
  }
  tabsGroup.append(status, tabs);

  if (meaningViewToggle instanceof HTMLElement) {
    contextHeaderActions.append(meaningViewToggle);
  }
  if (meaningStatus instanceof HTMLElement) {
    contextHeaderActions.append(meaningStatus);
  }
  if (showingMeaningDetail) {
    const meaningSaveButton = document.createElement("button");
    meaningSaveButton.type = "button";
    meaningSaveButton.className = "vocab-save-button vocab-meaning-save-button";
    meaningSaveButton.dataset.action = "save-speech-meaning";
    meaningSaveButton.disabled = backendBlocked
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !speechMeaningHasSavableChange();
    meaningSaveButton.textContent = state.vocab.meaning.saving
      ? "Saving..."
      : "Save meaning";
    meaningSaveButton.addEventListener("click", () => {
      void saveSpeechMeaningForActiveWord();
    });
    tabsGroup.insertBefore(meaningSaveButton, tabs);
  }
  contextHeaderActions.append(tabsGroup, utility);
}

function renderVocabPanel() {
  if (currentSessionIsSpeech()) {
    renderSpeechMeaningPanel();
    return;
  }

  transcriptList.innerHTML = "";
  renderVocabHeaderActions();

  const body = document.createElement("div");
  body.className = state.vocab.activeDetail === "meaning"
    ? "vocab-content vocab-content-meaning"
    : "vocab-content";

  const activeDetail = state.vocab.activeDetail;
  const error = state.vocab.errors[activeDetail];

  if (state.vocab.loadingDetail === activeDetail && !vocabDetailLoaded(activeDetail)) {
    const loadingState = document.createElement("div");
    loadingState.className = "vocab-status-group";

    const loading = document.createElement("p");
    loading.className = "vocab-status vocab-status-loading";

    const spinner = document.createElement("span");
    spinner.className = "vocab-loading-spinner";
    spinner.setAttribute("aria-hidden", "true");

    const text = document.createElement("span");
    text.textContent = activeDetail === "usage"
      ? "Asking AI..."
      : `Loading ${VOCAB_TAB_LABELS[activeDetail].toLowerCase()}...`;

    loading.append(spinner, text);
    loadingState.append(loading);
    if (shouldShowVocabRetry(state.vocab.word, state.vocab.context, activeDetail)) {
      loadingState.append(createVocabRetryButton());
    }
    body.append(loadingState);
  } else if (error && !vocabDetailLoaded(activeDetail)) {
    const errorState = document.createElement("div");
    errorState.className = "vocab-status-group";

    const errorCopy = document.createElement("p");
    errorCopy.className = "vocab-status vocab-status-error";
    errorCopy.textContent = error;

    errorState.append(errorCopy, createVocabRetryButton());
    body.append(errorState);
  } else {
    renderVocabContent(activeDetail, body);
  }

  transcriptList.append(body);
}

function renderContextPanel() {
  const showVocab = state.vocab.mode === "vocab"
    && Boolean(state.vocab.word)
    && Boolean(state.vocab.context);

  setContextPanelMode(showVocab ? "vocab" : "transcript");
  renderPracticeReadingLayout();
  if (currentSessionIsSpeech()) {
    renderPracticeSidebar();
  }

  if (showVocab) {
    renderVocabPanel();
    return;
  }

  clearContextHeaderActions();
  renderTranscript();
}

function resetVocabState() {
  state.vocab.requestId += 1;
  state.vocab.mode = "transcript";
  state.vocab.word = "";
  state.vocab.surfaceWord = "";
  state.vocab.tokenIndex = "";
  state.vocab.context = "";
  state.vocab.activeDetail = "usage";
  syncVocabSections();
  state.vocab.errors = {};
  state.vocab.loadingDetail = "";
  state.vocab.savingCard = false;
  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
  state.vocab.ask = emptyVocabAskState();
  state.vocab.meaning = emptyVocabMeaningState();
  syncSelectedSentenceWord();
}

function clearActiveVocabHelp() {
  if (state.vocab.mode !== "vocab") {
    return;
  }

  resetVocabState();
  renderContextPanel();
}

async function ensureVocabDetail(detail, { force = false } = {}) {
  if (
    !VOCAB_TAB_LABELS[detail]
    || detail === "meaning"
    || detail === "ask"
    || !state.vocab.word
    || !state.vocab.context
  ) {
    return;
  }

  const cacheEntry = cachedVocabEntry(state.vocab.word, state.vocab.context);
  if (cacheEntry && vocabDetailLoaded(detail, cacheEntry)) {
    syncVocabSections(cacheEntry);
    renderContextPanel();
    return;
  }

  const requestId = state.vocab.requestId;
  const requestWord = state.vocab.word;
  const requestSurfaceWord = state.vocab.surfaceWord;
  const requestContext = state.vocab.context;

  state.vocab.loadingDetail = detail;
  delete state.vocab.errors[detail];
  renderContextPanel();

  try {
    const entry = await requestVocabDetail(
      requestWord,
      requestSurfaceWord,
      requestContext,
      detail,
      { force },
    );

    if (
      requestId !== state.vocab.requestId
      || state.vocab.mode !== "vocab"
      || state.vocab.word !== requestWord
      || state.vocab.context !== requestContext
    ) {
      return;
    }

    syncVocabSections(entry);
    if (state.vocab.loadingDetail === detail) {
      state.vocab.loadingDetail = "";
    }
    renderContextPanel();
  } catch (error) {
    if (
      requestId !== state.vocab.requestId
      || state.vocab.mode !== "vocab"
      || state.vocab.word !== requestWord
      || state.vocab.context !== requestContext
    ) {
      return;
    }

    const latestEntry = cachedVocabEntry(requestWord, requestContext);
    if (latestEntry && vocabDetailLoaded(detail, latestEntry)) {
      syncVocabSections(latestEntry);
      if (state.vocab.loadingDetail === detail) {
        state.vocab.loadingDetail = "";
      }
      renderContextPanel();
      return;
    }

    if (state.vocab.loadingDetail === detail) {
      state.vocab.loadingDetail = "";
    }
    state.vocab.errors = {
      ...state.vocab.errors,
      [detail]: error?.message || String(error),
    };
    renderContextPanel();
  }
}

async function setActiveVocabDetail(detail) {
  if (!VOCAB_TAB_LABELS[detail] || state.vocab.mode !== "vocab") {
    return;
  }

  state.vocab.activeDetail = detail;
  if (detail === "meaning" || detail === "ask") {
    state.vocab.loadingDetail = "";
    renderContextPanel();
    return;
  }
  if (!vocabDetailLoaded(detail)) {
    state.vocab.loadingDetail = detail;
  }
  renderContextPanel();
  await ensureVocabDetail(detail);
}

async function retryActiveVocabDetail() {
  if (
    !VOCAB_TAB_LABELS[state.vocab.activeDetail]
    || state.vocab.activeDetail === "meaning"
    || state.vocab.activeDetail === "ask"
    || state.vocab.mode !== "vocab"
  ) {
    return;
  }

  await ensureVocabDetail(state.vocab.activeDetail, { force: true });
}

async function activateVocabWord(surfaceWord, tokenIndex, word, context) {
  if (
    state.vocab.mode === "vocab"
    && state.vocab.word === word
    && state.vocab.context === context
    && state.vocab.tokenIndex === tokenIndex
  ) {
    if (state.vocab.activeDetail !== "meaning") {
      state.vocab.activeDetail = "meaning";
      state.vocab.loadingDetail = "";
      renderContextPanel();
    }
    return;
  }

  state.vocab.requestId += 1;
  state.vocab.mode = "vocab";
  state.vocab.word = word;
  state.vocab.surfaceWord = surfaceWord;
  state.vocab.tokenIndex = tokenIndex;
  state.vocab.context = context;
  state.vocab.activeDetail = "meaning";
  state.vocab.errors = {};
  state.vocab.savingCard = false;
  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
  state.vocab.ask = emptyVocabAskState();
  state.vocab.meaning = emptyVocabMeaningState();
  syncVocabSections(cachedVocabEntry(word, context));
  state.vocab.loadingDetail = "";
  syncSelectedSentenceWord();
  const restoredDraft = restoreSpeechMeaningDraftForActiveWord();
  const restoredPersisted = !restoredDraft && restorePersistedSpeechMeaningForActiveWord();
  if (restoredDraft || restoredPersisted || !resumeSpeechMeaningRequestForActiveWord()) {
    renderContextPanel();
  }
}

function activateSpeechMeaningWord(surfaceWord, tokenIndex, word, context) {
  if (
    state.vocab.mode === "vocab"
    && state.vocab.word === word
    && state.vocab.context === context
    && state.vocab.tokenIndex === tokenIndex
  ) {
    state.vocab.activeDetail = "meaning";
    state.vocab.loadingDetail = "";
    restoreSpeechMeaningForSpeechActivation();
    renderContextPanel();
    return;
  }

  state.vocab.requestId += 1;
  state.vocab.mode = "vocab";
  state.vocab.word = word;
  state.vocab.surfaceWord = surfaceWord;
  state.vocab.tokenIndex = tokenIndex;
  state.vocab.context = context;
  state.vocab.activeDetail = "meaning";
  state.vocab.errors = {};
  state.vocab.loadingDetail = "";
  state.vocab.savingCard = false;
  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
  state.vocab.ask = emptyVocabAskState();
  state.vocab.meaning = emptyVocabMeaningState();
  syncVocabSections(cachedVocabEntry(word, context));
  syncSelectedSentenceWord();
  const { restoredPersisted, restoredDraft } = restoreSpeechMeaningForSpeechActivation();
  if (restoredDraft || restoredPersisted || !resumeSpeechMeaningRequestForActiveWord()) {
    renderContextPanel();
  }
}

async function pausePlaybackForVocabLookup() {
  if (currentSessionIsSpeech() && state.speech.playing) {
    await pauseSpeechWordPlayback();
    return;
  }

  if (state.sessionRecordingMode && state.isPlayingSessionRecording) {
    pauseSessionRecordingPlayback();
    return;
  }

  if (state.sessionStatus === "running") {
    await pauseCurrentSession();
  }
}

async function pausePlaybackForRecordedTurnPreview() {
  if (state.compareSourceAudioPlaying) {
    await cancelCompareSourceAudioPlayback();
    return;
  }

  if (state.sessionRecordingMode && state.isPlayingSessionRecording) {
    pauseSessionRecordingPlayback();
    return;
  }

  if (state.sessionStatus === "running") {
    await pauseCurrentSession();
  }
}

async function pausePlaybackForGrammarDialog() {
  if (currentSessionIsSpeech() && state.speech.playing) {
    await pauseSpeechWordPlayback();
    return;
  }

  if (state.compareSourceAudioPlaying) {
    await cancelCompareSourceAudioPlayback();
    return;
  }

  if (state.sessionRecordingMode && state.isPlayingSessionRecording) {
    pauseSessionRecordingPlayback();
    return;
  }

  if (state.sessionStatus === "running") {
    await pauseCurrentSession();
  }
}

function setSentenceCard(german, english, muted = false, line = null, { preserveVocabHelp = false } = {}) {
  if (!preserveVocabHelp) {
    clearActiveVocabHelp();
  }
  clearWordHighlight();
  renderSentenceWords(german, line);
  if (currentSessionIsSpeech()) {
    applySpeechWordHighlight();
    syncSpeechScrollPadding();
    if (state.speech.playing) {
      syncSpeechPlaybackTimer();
    }
  }
  translationCard.textContent = english;
  sentenceCard.classList.toggle("muted", muted);
  translationCard.classList.toggle("muted", muted);
  sentenceCard.classList.toggle("vocab-ready", Boolean(currentContextSentence()) && !muted);
  renderGrammarLegendButton(line, muted);
  renderSentenceCompareControl();
  syncSelectedSentenceWord();
  schedulePracticeLayoutUpdate();
}

function setSentenceCardFromLine(line, muted = false, options = {}) {
  if (!line) {
    setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true, null, options);
    return;
  }
  setSentenceCard(line.german, line.english, muted, line, options);
}

function setPhase(text, detail = "") {
  state.statusPhase = text;
  state.statusDetail = normalizeUiText(detail);
  renderHeaderStatus();
}

function transportReadyStatus() {
  return currentLines().length ? "ready" : "idle";
}

function sessionRecordingSegmentIndexAtTime(seconds) {
  const segments = state.sessionRecordingSegments;
  if (!segments.length) {
    return -1;
  }

  const normalizedSeconds = Number.isFinite(seconds) ? Math.max(0, seconds) : 0;
  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (normalizedSeconds < segment.endSeconds || index === segments.length - 1) {
      return index;
    }
  }

  return segments.length - 1;
}

function currentSessionRecordingSegmentIndex() {
  return sessionRecordingSegmentIndexAtTime(sessionRecordingPlaybackCurrentTime());
}

function updateTransportMetadata() {
  const recordingMode = state.sessionRecordingMode;
  const playMode = recordingMode
    ? (state.isPlayingSessionRecording ? "pause" : "play")
    : (state.sessionStatus === "running" ? "pause" : "play");
  const playLabel = recordingMode
    ? (state.isPlayingSessionRecording ? "Pause recording" : "Resume recording")
    : (state.sessionStatus === "running" ? "Pause session" : "Play session");
  const previousLabel = recordingMode ? "Previous recorded line" : "Previous line";
  const nextLabel = recordingMode ? "Next recorded line" : "Next line";
  const endLabel = recordingMode
    ? "End session unavailable during recording playback"
    : "End session";

  playPauseButton.dataset.mode = playMode;
  playPauseButton.setAttribute("aria-label", playLabel);
  playPauseButton.title = `${playLabel} (Space)`;
  previousButton.setAttribute("aria-label", previousLabel);
  previousButton.title = `${previousLabel} (Left Arrow)`;
  nextButton.setAttribute("aria-label", nextLabel);
  nextButton.title = `${nextLabel} (Right Arrow)`;
  restartButton.setAttribute("aria-label", "Restart session");
  restartButton.title = "Restart session";
  endSessionButton.setAttribute("aria-label", endLabel);
  endSessionButton.title = endLabel;
  renderSentenceCompareControl();
  updateSessionRecordingButtonState();
}

function setSessionStatus(status) {
  state.sessionStatus = status;
  controlPanel.classList.toggle("session-ended", sessionUsesCompletedLayout());
  updateTransportMetadata();
  updateTransportControls();
}

function setCompletedSessionRevision(active) {
  state.completedSessionRevision = active;
  if (active) {
    saveSessionRecordingButton.disabled = true;
    discardSessionRecordingButton.disabled = true;
  }
  controlPanel.classList.toggle("session-ended", sessionUsesCompletedLayout());
  updateTransportMetadata();
  updateTransportControls();
}

function finishRepeatWindowWait({ interrupted = false } = {}) {
  if (!state.repeatWindowResolve) {
    if (state.repeatWindowTimer) {
      window.clearTimeout(state.repeatWindowTimer);
      state.repeatWindowTimer = null;
    }
    state.repeatWindowStartedAt = 0;
    state.repeatWindowSeconds = 0;
    return null;
  }

  const resolve = state.repeatWindowResolve;
  const startedAt = state.repeatWindowStartedAt;
  const allottedSeconds = state.repeatWindowSeconds;
  const elapsedSeconds = startedAt
    ? Math.min(allottedSeconds, Math.max(0, (Date.now() - startedAt) / 1000))
    : 0;

  state.repeatWindowResolve = null;
  if (state.repeatWindowTimer) {
    window.clearTimeout(state.repeatWindowTimer);
    state.repeatWindowTimer = null;
  }
  state.repeatWindowStartedAt = 0;
  state.repeatWindowSeconds = 0;

  const result = {
    interrupted,
    allottedSeconds,
    elapsedSeconds,
  };
  resolve(result);
  return result;
}

function clearRepeatWindowWait() {
  return finishRepeatWindowWait({ interrupted: true });
}

function waitForRepeatWindow(seconds) {
  clearRepeatWindowWait();

  return new Promise((resolve) => {
    state.repeatWindowResolve = resolve;
    state.repeatWindowStartedAt = Date.now();
    state.repeatWindowSeconds = seconds;
    state.repeatWindowTimer = window.setTimeout(() => {
      finishRepeatWindowWait({ interrupted: false });
    }, seconds * 1000);
  });
}

function hasActiveRepeatWindow() {
  return Boolean(state.mediaRecorder || state.repeatWindowResolve);
}

function partialSpeakingSecondsForRepeatWindow(waitResult) {
  if (!waitResult?.interrupted) {
    return 0;
  }

  const elapsedSeconds = Number(waitResult.elapsedSeconds) || 0;
  if (elapsedSeconds < MIN_PARTIAL_REPEAT_WINDOW_SECONDS) {
    return 0;
  }

  const allottedSeconds = Number(waitResult.allottedSeconds) || 0;
  return Math.min(allottedSeconds, Math.max(1, Math.round(elapsedSeconds)));
}

async function interruptCurrentLoop({ persistRecording = false, countPartialRepeatWindow = false } = {}) {
  state.activeLoopId += 1;
  clearTurnProgress();
  const repeatWindowResult = clearRepeatWindowWait();
  const partialSpeakingSeconds = countPartialRepeatWindow
    ? partialSpeakingSecondsForRepeatWindow(repeatWindowResult)
    : 0;
  if (partialSpeakingSeconds > 0) {
    void logSpeakingWindow(partialSpeakingSeconds);
  }
  stopAudioPlayback();
  await stopTurnRecording({ persist: persistRecording });
}

function releaseMicStream() {
  if (speechRecordingPreviewVideo instanceof HTMLVideoElement) {
    speechRecordingPreviewVideo.pause();
    speechRecordingPreviewVideo.srcObject = null;
  }

  if (!state.micStream) {
    state.captureStreamMode = "off";
    syncSpeechRecordingPreview();
    return;
  }

  state.micStream.getTracks().forEach((track) => track.stop());
  state.micStream = null;
  state.captureStreamMode = "off";
  syncSpeechRecordingPreview();
}

function stopAudioPlayback() {
  clearAudioListeners();
  clearSessionRecordingVideoListeners();
  clearWordHighlight();
  clearSessionPlaybackTimer();
  state.audio.pause();
  state.audio.currentTime = 0;
  if (sessionRecordingVideo instanceof HTMLVideoElement) {
    sessionRecordingVideo.pause();
    sessionRecordingVideo.currentTime = 0;
  }
  state.sessionRecordingMode = false;
  state.compareSourceAudioRequestId += 1;
  state.compareSourceAudioPlaying = false;
  updateTransportMetadata();
  updateTransportControls();
}

function stopEverything() {
  state.activeLoopId += 1;
  state.paused = true;
  clearTurnProgress();
  clearRepeatWindowWait();
  stopVoicePreview();
  stopAudioPlayback();
  if (currentSessionIsSpeech()) {
    resetSpeechPlaybackState();
  }
  stopTurnRecording({ persist: false });
}

function updateSliderLabels() {
  rateValue.textContent = `${Number(rateInput.value).toFixed(2)}x`;
  pauseValue.textContent = `${Number(pauseInput.value).toFixed(1)}x`;
  repeatToggleButton.textContent = state.repeatPlayback ? "On" : "Off";
  highlightToggleButton.textContent = state.highlightPlayback ? "On" : "Off";
  recordingToggleButton.textContent = state.recordingEnabled ? "On" : "Off";
  autoplayToggleButton.textContent = state.autoplayEnabled ? "On" : "Off";

  repeatToggleButton.title = "Play each sentence twice.";
  repeatToggleButton.setAttribute("aria-label", "Play Twice");
  repeatToggleButton.setAttribute("aria-pressed", state.repeatPlayback ? "true" : "false");

  highlightToggleButton.title = "Highlight words during playback.";
  highlightToggleButton.setAttribute("aria-label", "Word Highlight");
  highlightToggleButton.setAttribute("aria-pressed", state.highlightPlayback ? "true" : "false");

  recordingToggleButton.title = "Record your first repeat pass.";
  recordingToggleButton.setAttribute("aria-label", "Recording");
  recordingToggleButton.setAttribute("aria-pressed", state.recordingEnabled ? "true" : "false");

  autoplayToggleButton.title = "Advance to the next sentence automatically.";
  autoplayToggleButton.setAttribute("aria-label", "Autoplay");
  autoplayToggleButton.setAttribute("aria-pressed", state.autoplayEnabled ? "true" : "false");
  syncSpeechRecordingToggle();
  syncEndSpeechButton();
  syncSpeechSpeedControl();
  renderGrammarHintDialogControls();
}

function updateSliderInteractivity() {
  const slidersDisabled = state.compareSourceAudioPlaying
    || (state.sessionRecordingMode && state.isPlayingSessionRecording);
  rateInput.disabled = slidersDisabled;
  pauseInput.disabled = slidersDisabled;
}

function updateTransportControls() {
  const lines = currentLines();
  const hasLines = Boolean(lines.length);
  const recordingMode = state.sessionRecordingMode;
  const atStart = state.currentIndex <= 0;
  const atEnd = !hasLines || state.currentIndex >= lines.length - 1;
  const ended = sessionUsesCompletedLayout();

  updateSliderInteractivity();

  if (currentSessionIsSpeech()) {
    previousButton.disabled = true;
    restartButton.disabled = true;
    playPauseButton.disabled = true;
    nextButton.disabled = true;
    endSessionButton.disabled = true;
    return;
  }

  if (recordingMode) {
    const hasSegments = Boolean(state.sessionRecordingSegments.length);
    if (state.compareSourceAudioPlaying) {
      previousButton.disabled = true;
      restartButton.disabled = true;
      playPauseButton.disabled = true;
      nextButton.disabled = true;
      endSessionButton.disabled = true;
      return;
    }

    const segmentIndex = currentSessionRecordingSegmentIndex();

    previousButton.disabled = !hasSegments || segmentIndex <= 0;
    restartButton.disabled = !hasLines;
    playPauseButton.disabled = !hasSegments;
    nextButton.disabled = !hasSegments || segmentIndex >= state.sessionRecordingSegments.length - 1;
    endSessionButton.disabled = true;
    return;
  }

  previousButton.disabled = !hasLines || atStart;
  restartButton.disabled = !hasLines;
  playPauseButton.disabled = !hasLines;
  nextButton.disabled = !hasLines || atEnd;
  endSessionButton.disabled = !hasLines || ended;
}

function scrollActiveTranscriptLine({ immediate = false } = {}) {
  if (!(transcriptList instanceof HTMLElement)) {
    return;
  }

  const activeLine = transcriptList.querySelector(".transcript-line.active");
  if (!(activeLine instanceof HTMLElement)) {
    return;
  }

  const listRect = transcriptList.getBoundingClientRect();
  const lineRect = activeLine.getBoundingClientRect();
  const rawTargetScrollTop = transcriptList.scrollTop
    + (lineRect.top - listRect.top)
    - ((transcriptList.clientHeight - activeLine.offsetHeight) / 2);
  const maxScrollTop = Math.max(0, transcriptList.scrollHeight - transcriptList.clientHeight);
  const targetScrollTop = Math.max(0, Math.min(rawTargetScrollTop, maxScrollTop));

  transcriptList.scrollTo({
    top: targetScrollTop,
    behavior: immediate ? "auto" : "smooth",
  });
}

function createTranscriptRecordingButton(lineIndex) {
  const button = document.createElement("button");
  const playing = recordedTurnPreviewPlaying(lineIndex);
  const label = playing
    ? `Playing recording for line ${lineIndex + 1}`
    : `Play recording for line ${lineIndex + 1}`;

  button.type = "button";
  button.className = "transcript-recording-button";
  if (playing) {
    button.classList.add("active");
  }
  button.dataset.action = "play-recorded-turn";
  button.dataset.lineIndex = String(lineIndex);
  button.setAttribute("aria-label", label);
  button.title = label;
  button.innerHTML = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4.8 14.5h3.4l4.1 3.7a.8.8 0 0 0 1.34-.59V6.42a.8.8 0 0 0-1.34-.6L8.2 9.5H4.8A1.8 1.8 0 0 0 3 11.3v1.4a1.8 1.8 0 0 0 1.8 1.8z" fill="currentColor"></path>
      <path d="M16.5 9a4.7 4.7 0 0 1 0 6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.7"></path>
      <path d="M18.95 6.65a8 8 0 0 1 0 10.7" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.7"></path>
    </svg>
  `;

  return button;
}

function renderTranscript({ suppressActiveLineScroll = false } = {}) {
  const lines = currentLines();
  const previousScrollTop = transcriptList.scrollTop;

  transcriptList.innerHTML = "";

  if (!lines.length) {
    const empty = document.createElement("p");
    empty.className = "transcript-empty";
    empty.textContent = EMPTY_PRACTICE_TRANSCRIPT;
    transcriptList.append(empty);
    return;
  }
  const fragment = document.createDocumentFragment();

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const item = document.createElement("div");
    item.className = "transcript-line";
    item.dataset.lineIndex = String(index);
    if (currentSessionIsSpeech()) {
      item.classList.add("clickable");
    }

    if (index === state.currentIndex) {
      item.classList.add("active");
    } else if (index < state.currentIndex) {
      item.classList.add("past");
    }

    const meta = document.createElement("div");
    meta.className = "transcript-meta";

    const lineNumber = document.createElement("span");
    lineNumber.className = "transcript-index";
    lineNumber.textContent = `${index + 1}`;
    meta.append(lineNumber);

    if (recordedTurnForLineIndex(index)) {
      meta.append(createTranscriptRecordingButton(index));
    }

    const content = document.createElement("div");
    content.className = "transcript-copy";

    const german = document.createElement("p");
    german.className = "transcript-text";
    german.append(createPracticeGermanFragment(line.german, line, {
      className: "transcript-token",
      showGrammarHints: state.showGrammarHintsTranscript,
    }));

    const english = document.createElement("p");
    english.className = "transcript-translation";
    english.textContent = line.english;

    content.append(german);
    if (line.english) {
      content.append(english);
    }
    item.append(meta, content);
    fragment.append(item);
  }

  transcriptList.append(fragment);
  transcriptList.scrollTop = previousScrollTop;

  const activeLine = transcriptList.querySelector(".transcript-line.active");
  if (!(activeLine instanceof HTMLElement) || transcriptList.clientHeight <= 0) {
    return;
  }

  const listRect = transcriptList.getBoundingClientRect();
  const lineRect = activeLine.getBoundingClientRect();
  const lineFullyVisible = lineRect.top >= listRect.top && lineRect.bottom <= listRect.bottom;

  if (!suppressActiveLineScroll && !lineFullyVisible) {
    scrollActiveTranscriptLine({ immediate: true });
  }
}

function focusLine(index, { muted = false } = {}) {
  const line = currentLines()[index];
  if (!line) {
    return;
  }

  state.currentIndex = index;
  if (currentSessionIsSpeech()) {
    setSpeechPracticePhase();
  }
  updateProgress();
  setSentenceCardFromLine(line, muted);
  syncNotesDraftForCurrentLine({
    preserveViewMode: state.practiceSidebarMode === "notes",
    resetStatus: true,
  });
  renderPracticeSidebar();
}

function updateProgress() {
  const lines = currentLines();
  if (!lines.length) {
    progressPill.textContent = "0 / 0";
    renderContextPanel();
    renderSpeechControls();
    updateTransportControls();
    return;
  }

  if (currentSessionIsSpeech()) {
    const totalWords = speechWordCount();
    const progress = speechWordProgressValue(totalWords);
    progressPill.textContent = totalWords ? `${progress} / ${totalWords} words` : "Speech";
    renderSpeechControls();
    updateTransportControls();
    return;
  }

  progressPill.textContent = `${Math.min(state.currentIndex + 1, lines.length)} / ${lines.length}`;
  renderContextPanel();
  updateTransportControls();
}

async function fetchJson(path, payload = null, method = "GET") {
  const options = { method };
  if (payload) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }

  const response = await fetch(path, options);
  const rawText = await response.text();
  let body = {};
  if (rawText) {
    try {
      body = JSON.parse(rawText);
    } catch (_error) {
      body = {};
    }
  }
  if (!response.ok) {
    const message = body.error || response.statusText || "Request failed.";
    throw new Error(message);
  }
  return body;
}

function attachSessionRecordingAudioListeners() {
  const cleanup = () => {
    state.audio.removeEventListener("ended", onEnded);
    state.audio.removeEventListener("error", onError);
    if (state.audioCleanup === cleanup) {
      state.audioCleanup = null;
    }
  };

  const onEnded = () => {
    cleanup();
    clearSessionPlaybackTimer();
    if (currentSessionIsSpeech()) {
      state.sessionRecordingMode = false;
    }
    state.sessionRecordingPlaybackComplete = true;
    const lastSegment = state.sessionRecordingSegments[state.sessionRecordingSegments.length - 1];
    if (lastSegment) {
      focusLine(lastSegment.lineIndex);
    }
    setPhase(
      currentSessionIsSpeech() ? "Speech recording complete" : "Session recording complete",
      currentSessionIsSpeech()
        ? "Use the recording button to hear it again."
        : "Use play to hear it again.",
    );
    setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} is ready.`);
    updateTransportMetadata();
    updateTransportControls();
  };

  const onError = () => {
    cleanup();
    clearSessionPlaybackTimer();
    state.sessionRecordingMode = false;
    state.sessionRecordingPlaybackComplete = false;
    state.compareSourceAudioPlaying = false;
    updateTransportMetadata();
    updateTransportControls();
    setRecordingStatus(`Could not play the ${currentPracticeRecordingLabel()}.`);
  };

  state.audio.addEventListener("ended", onEnded, { once: true });
  state.audio.addEventListener("error", onError, { once: true });
  state.audioCleanup = cleanup;
}

function attachSessionRecordingVideoListeners() {
  if (!(sessionRecordingVideo instanceof HTMLVideoElement)) {
    return;
  }

  const cleanup = () => {
    sessionRecordingVideo.removeEventListener("ended", onEnded);
    sessionRecordingVideo.removeEventListener("error", onError);
    if (state.sessionRecordingVideoCleanup === cleanup) {
      state.sessionRecordingVideoCleanup = null;
    }
  };

  const onEnded = () => {
    cleanup();
    clearSessionPlaybackTimer();
    if (currentSessionIsSpeech()) {
      state.sessionRecordingMode = false;
    }
    state.sessionRecordingPlaybackComplete = true;
    const lastSegment = state.sessionRecordingSegments[state.sessionRecordingSegments.length - 1];
    if (lastSegment) {
      focusLine(lastSegment.lineIndex);
    }
    setPhase("Speech recording complete", "Use play to watch it again.");
    setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} is ready.`);
    updateTransportMetadata();
    updateTransportControls();
  };

  const onError = () => {
    cleanup();
    clearSessionPlaybackTimer();
    state.sessionRecordingMode = false;
    state.sessionRecordingPlaybackComplete = false;
    state.compareSourceAudioPlaying = false;
    updateTransportMetadata();
    updateTransportControls();
    setRecordingStatus(`Could not play the ${currentPracticeRecordingLabel()}.`);
  };

  sessionRecordingVideo.addEventListener("ended", onEnded, { once: true });
  sessionRecordingVideo.addEventListener("error", onError, { once: true });
  state.sessionRecordingVideoCleanup = cleanup;
}

function waitForMediaMetadata(mediaElement) {
  if (!(mediaElement instanceof HTMLMediaElement)) {
    return Promise.reject(new Error("Could not prepare the session recording."));
  }

  if (mediaElement.readyState >= 1) {
    return Promise.resolve();
  }

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      mediaElement.removeEventListener("loadedmetadata", onLoadedMetadata);
      mediaElement.removeEventListener("error", onError);
    };

    const onLoadedMetadata = () => {
      cleanup();
      resolve();
    };

    const onError = () => {
      cleanup();
      reject(new Error("Could not prepare the session recording."));
    };

    mediaElement.addEventListener("loadedmetadata", onLoadedMetadata, { once: true });
    mediaElement.addEventListener("error", onError, { once: true });
  });
}

function waitForAudioMetadata(audioElement) {
  return waitForMediaMetadata(audioElement);
}

function sessionRecordingRestoreTimeForLineIndex(lineIndex, fallbackTime = 0) {
  const segment = state.sessionRecordingSegments.find((entry) => entry.lineIndex === lineIndex);
  if (segment) {
    return segment.startSeconds;
  }
  return Number.isFinite(fallbackTime) ? Math.max(0, fallbackTime) : 0;
}

async function prepareSessionRecordingAudio(currentTime = 0) {
  if (!state.sessionRecordingUrl) {
    throw new Error("Session recording unavailable.");
  }

  clearAudioListeners();
  clearSessionRecordingVideoListeners();
  clearSessionPlaybackTimer();
  state.audio.pause();
  state.audio.currentTime = 0;
  state.audio.src = state.sessionRecordingUrl;
  state.audio.load();
  state.audio.defaultPlaybackRate = 1;
  state.audio.playbackRate = 1;

  const targetTime = Number.isFinite(currentTime) ? Math.max(0, currentTime) : 0;
  if (targetTime > 0) {
    await waitForAudioMetadata(state.audio);
    const maxSeekTime = Number.isFinite(state.audio.duration) && state.audio.duration > 0
      ? Math.max(0, state.audio.duration - 0.05)
      : targetTime;
    state.audio.currentTime = Math.min(targetTime, maxSeekTime);
  }

  attachSessionRecordingAudioListeners();
}

async function prepareSessionRecordingVideo(currentTime = 0) {
  if (!state.sessionRecordingUrl || !(sessionRecordingVideo instanceof HTMLVideoElement)) {
    throw new Error("Session recording unavailable.");
  }

  clearAudioListeners();
  clearSessionRecordingVideoListeners();
  clearSessionPlaybackTimer();
  sessionRecordingVideo.pause();
  sessionRecordingVideo.currentTime = 0;

  if (sessionRecordingVideo.src !== state.sessionRecordingUrl) {
    sessionRecordingVideo.src = state.sessionRecordingUrl;
    sessionRecordingVideo.load();
  }

  const targetTime = Number.isFinite(currentTime) ? Math.max(0, currentTime) : 0;
  if (targetTime > 0) {
    await waitForMediaMetadata(sessionRecordingVideo);
    const maxSeekTime = Number.isFinite(sessionRecordingVideo.duration) && sessionRecordingVideo.duration > 0
      ? Math.max(0, sessionRecordingVideo.duration - 0.05)
      : targetTime;
    sessionRecordingVideo.currentTime = Math.min(targetTime, maxSeekTime);
  }

  attachSessionRecordingVideoListeners();
}

async function cancelCompareSourceAudioPlayback({
  statusPhase = "Recording paused",
  statusDetail = "Press play to resume your stitched session audio.",
} = {}) {
  if (!state.compareSourceAudioPlaying) {
    return false;
  }

  state.compareSourceAudioRequestId += 1;
  const restoreTime = sessionRecordingRestoreTimeForLineIndex(
    state.currentIndex,
    Number.isFinite(state.audio.currentTime) ? state.audio.currentTime : 0,
  );

  clearAudioListeners();
  clearWordHighlight();
  clearSessionPlaybackTimer();
  state.audio.pause();
  state.audio.currentTime = 0;
  state.compareSourceAudioPlaying = false;

  try {
    await prepareSessionRecordingAudio(restoreTime);
    state.sessionRecordingPlaybackComplete = false;
    setPhase(statusPhase, statusDetail);
  } catch (error) {
    state.sessionRecordingMode = false;
    state.sessionRecordingPlaybackComplete = false;
    setPhase("Playback failed", "Could not restore your session recording.");
    setRecordingStatus(error?.message || "Could not restore the session recording.");
  } finally {
    updateTransportMetadata();
    updateTransportControls();
  }

  return true;
}

async function loadVoicePreviews({ silent = false } = {}) {
  if (state.voicePreviewPromise) {
    return state.voicePreviewPromise;
  }

  state.voicePreviewPromise = fetchJson("/api/voice-previews")
    .then((payload) => {
      state.voicePreviewUrls = payload.preview_urls || {};
      return state.voicePreviewUrls;
    })
    .catch((error) => {
      state.voicePreviewPromise = null;
      if (!silent) {
        throw error;
      }
      return {};
    });

  return state.voicePreviewPromise;
}

async function playVoicePreview(voice) {
  const selectedVoice = String(voice || "").trim().toLowerCase();
  if (!selectedVoice) {
    return;
  }

  const requestId = ++state.voicePreviewRequestId;

  try {
    const previewUrls = Object.keys(state.voicePreviewUrls).length
      ? state.voicePreviewUrls
      : await loadVoicePreviews();
    if (requestId !== state.voicePreviewRequestId) {
      return;
    }

    const previewUrl = previewUrls[selectedVoice];
    if (!previewUrl) {
      return;
    }

    await startPreviewAudio(previewUrl, { mode: "voice" });
  } catch (error) {
    if (requestId !== state.voicePreviewRequestId) {
      return;
    }
    if (previewPlaybackInterrupted(error)) {
      return;
    }
    setSourceStatus(error?.message || String(error));
  }
}

async function playRecordedTurnForLine(lineIndex) {
  await pausePlaybackForRecordedTurnPreview();
  const turn = recordedTurnForLineIndex(lineIndex);
  if (!turn?.blob) {
    return;
  }

  stopVoicePreview();

  try {
    const previewUrl = URL.createObjectURL(turn.blob);
    await startPreviewAudio(previewUrl, {
      mode: "recorded-line",
      lineIndex,
      objectUrl: previewUrl,
    });
  } catch (error) {
    if (previewPlaybackInterrupted(error)) {
      return;
    }
    setRecordingStatus(error?.message || `Could not play line ${lineIndex + 1}.`);
  }
}

async function ensureCaptureStream({ video = false } = {}) {
  if (state.micStream?.active) {
    const currentMode = streamHasVideoTrack(state.micStream) ? "video" : "audio";
    if ((video && currentMode === "video") || (!video && currentMode === "audio")) {
      state.captureStreamMode = currentMode;
      syncSpeechRecordingPreview();
      return state.micStream;
    }

    releaseMicStream();
  }

  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error(video
      ? "This browser does not support camera and microphone recording."
      : "This browser does not support microphone recording.");
  }

  state.micStream = await navigator.mediaDevices.getUserMedia(
    video
      ? {
        audio: true,
        video: {
          facingMode: "user",
        },
      }
      : { audio: true },
  );
  state.captureStreamMode = video ? "video" : "audio";
  syncSpeechRecordingPreview();
  return state.micStream;
}

async function ensureMicStream() {
  return ensureCaptureStream({ video: false });
}

async function ensureSpeechCaptureStream() {
  return ensureCaptureStream({ video: speechRecordingUsesVideo() });
}

function mediaRecorderOptions({ video = false } = {}) {
  const candidates = video
    ? [
      "video/mp4",
      "video/webm;codecs=vp9,opus",
      "video/webm;codecs=vp8,opus",
      "video/webm",
    ]
    : [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/mp4",
    ];

  for (const mimeType of candidates) {
    if (window.MediaRecorder?.isTypeSupported?.(mimeType)) {
      return { mimeType };
    }
  }

  return {};
}

function syncSpeechRecordingPreview() {
  if (!(speechRecordingPreviewCard instanceof HTMLElement) || !(speechRecordingPreviewVideo instanceof HTMLVideoElement)) {
    return;
  }

  const showPreview = currentSessionIsSpeech()
    && !speechMeaningActive()
    && speechRecordingUsesVideo()
    && state.captureStreamMode === "video"
    && state.micStream?.active
    && !speechTakeFinalizing()
    && !speechPlaybackComplete()
    && !speechRecordingReviewReady();
  const showVideo = showPreview && !state.speech.previewMinimized;
  const freezePreview = showVideo
    && speechDraftUsesVideo()
    && !state.speech.playing
    && speechRecordingDraftAvailable();

  speechRecordingPreviewCard.hidden = !showPreview;
  if (speechRecordingPreviewToggleButton instanceof HTMLButtonElement) {
    const actionLabel = state.speech.previewMinimized ? "Show" : "Minimize";
    speechRecordingPreviewToggleButton.textContent = state.speech.previewMinimized ? "+" : "−";
    speechRecordingPreviewToggleButton.disabled = !showPreview;
    speechRecordingPreviewToggleButton.setAttribute("aria-label", `${actionLabel} video preview`);
    speechRecordingPreviewToggleButton.title = `${actionLabel} video preview`;
  }

  speechRecordingPreviewVideo.hidden = !showVideo;
  if (!showVideo) {
    speechRecordingPreviewVideo.pause();
    if (!showPreview) {
      speechRecordingPreviewVideo.srcObject = null;
    }
    return;
  }

  if (speechRecordingPreviewVideo.srcObject !== state.micStream) {
    speechRecordingPreviewVideo.srcObject = state.micStream;
  }

  if (freezePreview) {
    speechRecordingPreviewVideo.pause();
    return;
  }

  const previewPlayback = speechRecordingPreviewVideo.play();
  if (previewPlayback?.catch) {
    previewPlayback.catch(() => {});
  }
}

function toggleSpeechRecordingPreviewMinimized() {
  state.speech.previewMinimized = !state.speech.previewMinimized;
  syncSpeechRecordingPreview();
}

function clearSavedSessionRecordingArtifacts() {
  clearSessionPlaybackTimer();
  clearAudioListeners();
  clearSessionRecordingVideoListeners();
  state.audio.pause();
  state.audio.currentTime = 0;
  if (sessionRecordingVideo instanceof HTMLVideoElement) {
    sessionRecordingVideo.pause();
    sessionRecordingVideo.currentTime = 0;
    sessionRecordingVideo.removeAttribute("src");
    sessionRecordingVideo.load();
  }
  state.sessionRecordingMode = false;
  state.sessionRecordingPlaybackComplete = false;
  revokeSessionRecordingUrl();
  state.sessionRecordingBlob = null;
  state.sessionRecordingKind = "audio";
  state.sessionRecordingSegments = [];
  state.recordedTurns = [];
  resetSessionRecordingPrompt();
  updateTransportMetadata();
  updateTransportControls();
  refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
}

function clearSpeechRecordingDraft({ preserveReview = false } = {}) {
  state.speech.recordingSegments = [];
  state.speech.draftKind = "off";
  if (!preserveReview) {
    clearSavedSessionRecordingArtifacts();
  }
}

async function buildMergedAudioBlob(blobs) {
  if (!Array.isArray(blobs) || !blobs.length) {
    return null;
  }

  const context = await audioContextInstance();
  const buffers = [];

  for (const blob of blobs) {
    if (!(blob instanceof Blob) || !blob.size) {
      continue;
    }
    const audioData = await blob.arrayBuffer();
    const decoded = await context.decodeAudioData(audioData.slice(0));
    buffers.push(trimAudioBuffer(decoded));
  }

  if (!buffers.length) {
    return null;
  }

  const merged = mergeAudioBuffers(buffers);
  return {
    blob: audioBufferToWavBlob(merged),
    durationSeconds: merged.duration,
  };
}

async function mediaBlobDurationSeconds(blob, tagName = "audio") {
  if (!(blob instanceof Blob) || !blob.size) {
    return 0;
  }

  const mediaElement = document.createElement(tagName);
  mediaElement.preload = "metadata";
  if (mediaElement instanceof HTMLVideoElement) {
    mediaElement.playsInline = true;
    mediaElement.muted = true;
  }

  const objectUrl = URL.createObjectURL(blob);
  mediaElement.src = objectUrl;
  mediaElement.load();

  try {
    await waitForMediaMetadata(mediaElement);
    return Number.isFinite(mediaElement.duration) && mediaElement.duration > 0
      ? mediaElement.duration
      : 0;
  } finally {
    mediaElement.pause();
    mediaElement.removeAttribute("src");
    mediaElement.load();
    URL.revokeObjectURL(objectUrl);
  }
}

async function buildSpeechRecordingResult({
  blobs = state.speech.recordingSegments,
  kind = state.speech.draftKind,
} = {}) {
  if (!speechRecordingDraftAvailable(blobs)) {
    return;
  }

  if (kind === "video") {
    const [blob] = blobs.filter((entry) => entry instanceof Blob && entry.size > 0);
    if (!blob) {
      return;
    }

    const durationSeconds = await mediaBlobDurationSeconds(blob, "video");
    return {
      kind: "video",
      blob,
      durationSeconds,
      segments: [{
        lineIndex: SPEECH_RECORDING_LINE_INDEX,
        startSeconds: 0,
        endSeconds: durationSeconds,
      }],
    };
  }

  const merged = await buildMergedAudioBlob(blobs);
  if (!merged) {
    return;
  }

  return {
    kind: "audio",
    ...merged,
    segments: [{
      lineIndex: SPEECH_RECORDING_LINE_INDEX,
      startSeconds: 0,
      endSeconds: merged.durationSeconds,
    }],
  };
}

async function finalizeSpeechDraftRecording({
  blobs = state.speech.recordingSegments,
  kind = state.speech.draftKind,
} = {}) {
  try {
    const result = await buildSpeechRecordingResult({ blobs, kind });
    if (!result) {
      clearSavedSessionRecordingArtifacts();
      return false;
    }

    state.recordedTurns = [{
      lineIndex: SPEECH_RECORDING_LINE_INDEX,
      blob: result.blob,
    }];

    await finalizeSessionRecording({ preparedResult: result });
    if (kind === "video" || state.captureStreamMode === "video") {
      releaseMicStream();
    }
    return true;
  } catch (error) {
    clearSavedSessionRecordingArtifacts();
    setRecordingStatus(error?.message || `Could not build the ${currentPracticeRecordingLabel()}.`);
    return false;
  }
}

function pauseSpeechVideoTurnRecording() {
  if (!speechDraftUsesVideo() || !speechRecordingActive()) {
    return Promise.resolve(false);
  }

  const recorder = state.mediaRecorder;
  if (!recorder || recorder.state !== "recording") {
    setRecordingIndicator(false);
    return Promise.resolve(recorder?.state === "paused");
  }

  return new Promise((resolve) => {
    const cleanup = () => {
      recorder.removeEventListener("pause", onPause);
      recorder.removeEventListener("error", onError);
    };

    const onPause = () => {
      cleanup();
      setRecordingIndicator(false);
      resolve(true);
    };

    const onError = () => {
      cleanup();
      setRecordingIndicator(false);
      resolve(false);
    };

    recorder.addEventListener("pause", onPause, { once: true });
    recorder.addEventListener("error", onError, { once: true });
    try {
      recorder.requestData?.();
    } catch (_error) {
      // Ignore: some browsers reject requestData() during transitions.
    }
    try {
      recorder.pause();
    } catch (_error) {
      cleanup();
      resolve(false);
    }
  });
}

function resumeSpeechVideoTurnRecording() {
  if (!speechDraftUsesVideo() || !speechRecordingActive()) {
    return Promise.resolve(false);
  }

  const recorder = state.mediaRecorder;
  if (!recorder) {
    return Promise.resolve(false);
  }

  if (recorder.state === "recording") {
    setRecordingIndicator(true);
    return Promise.resolve(true);
  }

  if (recorder.state !== "paused") {
    return Promise.resolve(false);
  }

  return new Promise((resolve) => {
    const cleanup = () => {
      recorder.removeEventListener("resume", onResume);
      recorder.removeEventListener("error", onError);
    };

    const onResume = () => {
      cleanup();
      setRecordingIndicator(true);
      resolve(true);
    };

    const onError = () => {
      cleanup();
      setRecordingIndicator(false);
      resolve(false);
    };

    recorder.addEventListener("resume", onResume, { once: true });
    recorder.addEventListener("error", onError, { once: true });
    try {
      recorder.resume();
    } catch (_error) {
      cleanup();
      resolve(false);
    }
  });
}

async function finalizeSpeechTake() {
  const draftKind = state.speech.draftKind;
  if (speechRecordingActive()) {
    await stopSpeechTurnRecording({ persist: true });
  }

  const recordedBlobs = state.speech.recordingSegments.filter(
    (blob) => blob instanceof Blob && blob.size > 0,
  );

  if (!recordedBlobs.length) {
    return false;
  }

  return finalizeSpeechDraftRecording({ blobs: recordedBlobs, kind: draftKind });
}

async function startSpeechTurnRecording({ restartTake = false } = {}) {
  if (!currentSessionIsSpeech() || !speechRecordingEnabled()) {
    return false;
  }

  const recordingMode = speechRecordingModeValue();

  if (recordingMode === "video" && speechDraftUsesVideo() && speechRecordingActive()) {
    const resumed = await resumeSpeechVideoTurnRecording();
    if (resumed) {
      setRecordingStatus("Recording your speech take...");
    }
    return resumed;
  }

  if (speechRecordingActive()) {
    return false;
  }

  const started = await startTurnRecording(SPEECH_RECORDING_LINE_INDEX, {
    enabled: true,
    video: recordingMode === "video",
    statusText: "Recording your speech take...",
  });
  if (!started) {
    return false;
  }

  if (restartTake) {
    clearSpeechRecordingDraft();
  }

  state.speech.draftKind = recordingMode;
  setRecordingStatus("Recording your speech take...");
  return true;
}

async function stopSpeechTurnRecording({ persist = true } = {}) {
  if (!speechRecordingActive()) {
    return false;
  }

  const result = await stopTurnRecording({ persist: false, suppressStatus: true });
  if (!persist || !result.blob?.size) {
    state.speech.draftKind = "off";
    return false;
  }

  if (speechDraftUsesVideo()) {
    state.speech.recordingSegments = [result.blob];
  } else {
    state.speech.recordingSegments.push(result.blob);
  }
  return true;
}

async function startTurnRecording(lineIndex, {
  enabled = state.recordingEnabled,
  video = false,
  statusText = `Recording your turn for line ${lineIndex + 1}...`,
} = {}) {
  if (!enabled) {
    setRecordingIndicator(false);
    return false;
  }

  if (!window.MediaRecorder) {
    setRecordingIndicator(false);
    setRecordingStatus("Recording unavailable in this browser.");
    return false;
  }

  try {
    const stream = await ensureCaptureStream({ video });
    state.currentRecordingChunks = [];
    state.recordingLineIndex = lineIndex;
    state.mediaRecorder = new MediaRecorder(stream, mediaRecorderOptions({ video }));
    state.mediaRecorder.addEventListener("dataavailable", (event) => {
      if (event.data?.size) {
        state.currentRecordingChunks.push(event.data);
      }
    });
    state.mediaRecorder.start();
    setRecordingIndicator(true);
    setRecordingStatus(statusText);
    return true;
  } catch (error) {
    setRecordingIndicator(false);
    setRecordingStatus(error?.message || (video ? "Camera and microphone access failed." : "Microphone access failed."));
    return false;
  }
}

async function setRecordingEnabled(enabled) {
  if (enabled) {
    if (!window.MediaRecorder) {
      setRecordingStatus("Recording unavailable in this browser.");
      updateSliderLabels();
      return false;
    }

    try {
      await ensureMicStream();
      state.recordingEnabled = true;
      updateSliderLabels();
      setRecordingStatus("Recording enabled.");
      return true;
    } catch (error) {
      state.recordingEnabled = false;
      releaseMicStream();
      setRecordingStatus(error?.message || "Microphone access failed.");
      updateSliderLabels();
      return false;
    }
  }

  state.recordingEnabled = false;
  await stopTurnRecording({ persist: false });
  releaseMicStream();
  setRecordingStatus("Recording off.");
  updateSliderLabels();
  return true;
}

async function setSpeechRecordingMode(mode) {
  if (!currentSessionIsSpeech()) {
    return false;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording...");
    return false;
  }

  const nextMode = normalizeSpeechRecordingMode(mode);
  const previousMode = speechRecordingModeValue();
  if (nextMode === previousMode) {
    renderSpeechControls();
    syncSpeechRecordingPreview();
    return true;
  }

  const wasPlaying = state.speech.playing && !state.sessionRecordingMode && !state.compareSourceAudioPlaying;
  const replacingDraft = speechRecordingDraftAvailable() || speechRecordingActive();
  const shouldRestartTake = replacingDraft
    || speechRecordingReviewReady()
    || speechPlaybackComplete()
    || state.speech.wordIndex < 0;

  await stopSpeechTurnRecording({ persist: false });
  clearSpeechRecordingDraft({ preserveReview: true });

  if (nextMode === "off") {
    state.speech.recordingMode = "off";
    releaseMicStream();
    setRecordingStatus("Recording off.");
    renderSpeechControls();
    return true;
  }

  try {
    state.speech.recordingMode = nextMode;
    await ensureCaptureStream({ video: nextMode === "video" });
    if (wasPlaying) {
      const started = await startSpeechTurnRecording({ restartTake: shouldRestartTake });
      if (!started) {
        throw new Error(`${speechRecordingModeLabel(nextMode)} recording failed.`);
      }
    } else {
      setRecordingStatus(speechRecordingStatusText(nextMode));
    }
    renderSpeechControls();
    syncSpeechRecordingPreview();
    return true;
  } catch (error) {
    state.speech.recordingMode = previousMode;
    if (previousMode === "off") {
      releaseMicStream();
    } else {
      try {
        await ensureCaptureStream({ video: previousMode === "video" });
        if (wasPlaying) {
          await startSpeechTurnRecording({ restartTake: shouldRestartTake });
        }
      } catch (_restoreError) {
        state.speech.recordingMode = "off";
        releaseMicStream();
      }
    }
    renderSpeechControls();
    syncSpeechRecordingPreview();
    setRecordingStatus(error?.message || `${speechRecordingModeLabel(nextMode)} recording failed.`);
    return false;
  }
}

async function cycleSpeechRecordingMode() {
  return setSpeechRecordingMode(nextSpeechRecordingMode());
}

function stopTurnRecording({ persist = true, suppressStatus = false } = {}) {
  const recorder = state.mediaRecorder;
  if (!recorder) {
    setRecordingIndicator(false);
    return Promise.resolve({ persisted: false, blob: null, lineIndex: null });
  }

  return new Promise((resolve) => {
    const lineIndex = state.recordingLineIndex;
    const finalize = () => {
      const fallbackMimeType = recorder.mimeType
        || (streamHasVideoTrack(recorder.stream) ? "video/webm" : "audio/webm");
      const blob = state.currentRecordingChunks.length
        ? new Blob(state.currentRecordingChunks, { type: fallbackMimeType })
        : null;

      state.mediaRecorder = null;
      state.currentRecordingChunks = [];
      state.recordingLineIndex = null;
      setRecordingIndicator(false);

      if (persist && blob?.size) {
        const nextTurn = {
          blob,
          lineIndex,
        };
        const existingIndex = state.recordedTurns.findIndex((turn) => turn.lineIndex === lineIndex);
        if (existingIndex === -1) {
          state.recordedTurns.push(nextTurn);
          setRecordingStatus(`Captured line ${lineIndex + 1}.`);
        } else {
          state.recordedTurns.splice(existingIndex, 1, nextTurn);
          setRecordingStatus(`Updated line ${lineIndex + 1}.`);
        }
        refreshTranscriptIfVisible();
        resolve({ persisted: true, blob, lineIndex });
        return;
      }

      if (!suppressStatus) {
        setRecordingStatus(persist ? "" : "Recording stopped.");
      }
      resolve({ persisted: false, blob, lineIndex });
    };

    if (recorder.state === "inactive") {
      finalize();
      return;
    }

    recorder.addEventListener("stop", finalize, { once: true });
    recorder.stop();
  });
}

async function audioContextInstance() {
  if (!state.audioContext) {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) {
      throw new Error("This browser cannot prepare a session recording.");
    }
    state.audioContext = new AudioContextClass();
  }
  if (state.audioContext.state === "suspended") {
    await state.audioContext.resume();
  }
  return state.audioContext;
}

function trimAudioBuffer(buffer, threshold = 0.01) {
  const channels = Array.from({ length: buffer.numberOfChannels }, (_, index) =>
    buffer.getChannelData(index),
  );
  let start = 0;
  let end = buffer.length - 1;

  while (start < buffer.length) {
    if (channels.some((channel) => Math.abs(channel[start]) > threshold)) {
      break;
    }
    start += 1;
  }

  while (end > start) {
    if (channels.some((channel) => Math.abs(channel[end]) > threshold)) {
      break;
    }
    end -= 1;
  }

  const frameCount = Math.max(1, end - start + 1);
  const trimmed = new AudioBuffer({
    numberOfChannels: buffer.numberOfChannels,
    length: frameCount,
    sampleRate: buffer.sampleRate,
  });

  for (let channelIndex = 0; channelIndex < buffer.numberOfChannels; channelIndex += 1) {
    trimmed.copyToChannel(channels[channelIndex].subarray(start, end + 1), channelIndex, 0);
  }

  return trimmed;
}

function mergeAudioBuffers(buffers) {
  const sampleRate = buffers[0].sampleRate;
  const numberOfChannels = Math.max(...buffers.map((buffer) => buffer.numberOfChannels));
  const totalLength = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
  const merged = new AudioBuffer({
    numberOfChannels,
    length: totalLength,
    sampleRate,
  });

  let offset = 0;
  for (const buffer of buffers) {
    for (let channelIndex = 0; channelIndex < numberOfChannels; channelIndex += 1) {
      const target = merged.getChannelData(channelIndex);
      const source = buffer.getChannelData(
        Math.min(channelIndex, buffer.numberOfChannels - 1),
      );
      target.set(source, offset);
    }
    offset += buffer.length;
  }

  return merged;
}

function audioBufferToWavBlob(buffer) {
  const channelCount = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const sampleCount = buffer.length;
  const bytesPerSample = 2;
  const blockAlign = channelCount * bytesPerSample;
  const dataSize = sampleCount * blockAlign;
  const bytes = new ArrayBuffer(44 + dataSize);
  const view = new DataView(bytes);
  let offset = 0;

  const writeString = (value) => {
    for (let index = 0; index < value.length; index += 1) {
      view.setUint8(offset, value.charCodeAt(index));
      offset += 1;
    }
  };

  writeString("RIFF");
  view.setUint32(offset, 36 + dataSize, true);
  offset += 4;
  writeString("WAVE");
  writeString("fmt ");
  view.setUint32(offset, 16, true);
  offset += 4;
  view.setUint16(offset, 1, true);
  offset += 2;
  view.setUint16(offset, channelCount, true);
  offset += 2;
  view.setUint32(offset, sampleRate, true);
  offset += 4;
  view.setUint32(offset, sampleRate * blockAlign, true);
  offset += 4;
  view.setUint16(offset, blockAlign, true);
  offset += 2;
  view.setUint16(offset, 16, true);
  offset += 2;
  writeString("data");
  view.setUint32(offset, dataSize, true);
  offset += 4;

  const channels = Array.from(
    { length: channelCount },
    (_, index) => buffer.getChannelData(index),
  );

  for (let frameIndex = 0; frameIndex < sampleCount; frameIndex += 1) {
    for (let channelIndex = 0; channelIndex < channelCount; channelIndex += 1) {
      const sample = Math.max(-1, Math.min(1, channels[channelIndex][frameIndex]));
      view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
      offset += 2;
    }
  }

  return new Blob([bytes], { type: "audio/wav" });
}

function recordedLineSegments(buffers, turnsInLineOrder) {
  const segments = [];
  let offsetSeconds = 0;

  for (let index = 0; index < buffers.length; index += 1) {
    const buffer = buffers[index];
    const turn = turnsInLineOrder[index];
    const startSeconds = offsetSeconds;
    offsetSeconds += buffer.duration;
    segments.push({
      lineIndex: turn.lineIndex,
      startSeconds,
      endSeconds: offsetSeconds,
    });
  }

  return segments;
}

async function buildSessionRecording() {
  if (!state.recordedTurns.length) {
    return null;
  }

  const context = await audioContextInstance();
  const buffers = [];
  const turnsInLineOrder = [...state.recordedTurns].sort((left, right) => left.lineIndex - right.lineIndex);

  for (const turn of turnsInLineOrder) {
    const audioData = await turn.blob.arrayBuffer();
    const decoded = await context.decodeAudioData(audioData.slice(0));
    buffers.push(trimAudioBuffer(decoded));
  }

  if (!buffers.length) {
    return null;
  }

  const segments = recordedLineSegments(buffers, turnsInLineOrder);
  const merged = mergeAudioBuffers(buffers);
  return {
    kind: "audio",
    blob: audioBufferToWavBlob(merged),
    durationSeconds: merged.duration,
    segments,
  };
}

async function finalizeSessionRecording({ preparedResult = null } = {}) {
  if (!preparedResult && !state.recordedTurns.length) {
    state.sessionRecordingPlaybackComplete = false;
    resetSessionRecordingPrompt();
    setRecordingStatus("");
    return;
  }

  setRecordingStatus(
    currentSessionIsSpeech() ? "Preparing your speech recording..." : "Preparing your full session recording...",
  );

  try {
    revokeSessionRecordingUrl();
    const result = preparedResult || await buildSessionRecording();
    if (!result) {
      resetSessionRecordingPrompt();
      setRecordingStatus("");
      return;
    }

    state.sessionRecordingBlob = result.blob;
    state.sessionRecordingKind = result.kind || "audio";
    state.sessionRecordingUrl = URL.createObjectURL(state.sessionRecordingBlob);
    state.sessionRecordingSegments = result.segments;
    state.sessionRecordingPlaybackComplete = false;
    syncSessionRecordingMediaDisplay();
    sessionRecordingSummary.textContent = sessionRecordingSummaryText(result.durationSeconds);
    updateSessionRecordingButtonState();
    saveSessionRecordingButton.disabled = false;
    discardSessionRecordingButton.disabled = false;
    sessionRecordingPanel.classList.remove("hidden");
    setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} is ready.`);
  } catch (error) {
    resetSessionRecordingPrompt();
    state.sessionRecordingKind = "audio";
    state.sessionRecordingSegments = [];
    state.sessionRecordingPlaybackComplete = false;
    setRecordingStatus(error?.message || `Could not build the ${currentPracticeRecordingLabel()}.`);
  }
}

async function completeCompletedSessionRevision() {
  const detail = state.recordedTurns.length
    ? "Session recording updated. Use previous/play to revisit a line."
    : "Use previous/play to revisit a line or load another practice set.";
  state.paused = true;
  setSessionStatus("ended");
  setPhase("Session updated", detail);
  await finalizeSessionRecording();
  setCompletedSessionRevision(false);
}

function abortCompletedSessionRevision(message) {
  const hasSessionRecording = Boolean(
    state.sessionRecordingUrl
    && state.sessionRecordingSegments.length,
  );

  state.paused = true;
  setSessionStatus("ended");
  setCompletedSessionRevision(false);

  if (hasSessionRecording) {
    sessionRecordingPanel.classList.remove("hidden");
    saveSessionRecordingButton.disabled = false;
    discardSessionRecordingButton.disabled = false;
    updateSessionRecordingButtonState();
  } else {
    resetSessionRecordingPrompt();
  }

  setPhase("Playback failed", message);
}

async function refreshLibrary() {
  const payload = await fetchJson("/api/library/list");
  state.savedLibrary.items = Array.isArray(payload.items)
    ? normalizeSavedLibraryItems(payload.items)
    : [];
  state.savedLibrary.disabled = false;
  setCreateTags(state.createTags);

  const selectedSlug = currentSavedLibrarySelection();
  if (selectedSlug && !state.savedLibrary.items.some((item) => item.slug === selectedSlug)) {
    state.savedLibrary.selectedSlug = "";
    clearSavedPreview();
  }

  renderSavedLibraryList();
  renderSavedPreview();
}

function loadItemIntoPractice(item, { sessionType = "saved" } = {}) {
  const previousSessionWasSpeech = currentSessionIsSpeech();
  const speechSession = sessionType === "speech";
  const practiceItem = speechSession ? speechPracticeItemFromSavedItem(item) : item;
  closeClearNoteDialog({ restoreFocus: false });
  closeGrammarLegendDialog({ restoreFocus: false });
  stopEverything();
  clearSessionRecordingState();
  resetSpeechPlaybackState();
  resetStatsSessionTracking();
  setRecordingStatus("");
  resetGrammarImportState({ invalidatePending: true });
  state.practiceSessionType = speechSession ? "speech" : "saved";
  if (previousSessionWasSpeech) {
    state.speech.recordingMode = "off";
    releaseMicStream();
  }
  state.currentItem = practiceItem;
  state.currentIndex = 0;
  state.paused = false;
  state.practiceSidebarMode = "control";
  clearAllNotesDrafts();
  syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  syncTabUi();
  updateSliderLabels();

  if (practiceItem.lines?.length) {
    setSentenceCardFromLine(practiceItem.lines[0]);
    if (currentSessionIsSpeech()) {
      setSpeechPracticePhase();
    } else {
      setPhase("Ready", "Press play when you are ready.");
    }
    setSessionStatus("ready");
  } else {
    setSentenceCard("No lines available", "", true);
    setPhase(currentSessionIsSpeech() ? "Speech mode" : "Idle");
    setSessionStatus("idle");
  }

  updateProgress();
  renderPracticeSidebar();
}

function discardSessionRecordingAndResetPractice() {
  const currentItem = state.currentItem;
  const speechSession = currentSessionIsSpeech();
  const statusText = `${currentPracticeRecordingLabel({ capitalize: true })} discarded.`;
  if (!currentItem) {
    clearSessionRecordingState();
    setRecordingStatus(statusText);
    return;
  }

  loadItemIntoPractice(currentItem, { sessionType: speechSession ? "speech" : "saved" });
  setRecordingStatus(statusText);
}

async function playLineLoopAt(index, { countPartialRepeatWindow = false } = {}) {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  if (state.sessionStatus === "ended") {
    setCompletedSessionRevision(true);
  }

  await interruptCurrentLoop({
    persistRecording: hasActiveRepeatWindow(),
    countPartialRepeatWindow,
  });
  await runLineLoop(index);
}

async function restartSessionFromBeginning() {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  await interruptCurrentLoop({ persistRecording: false });
  clearSessionRecordingState();
  resetStatsSessionTracking();
  setRecordingStatus("");
  await runLineLoop(0);
}

async function pauseCurrentSession() {
  if (state.sessionStatus !== "running") {
    return;
  }

  const hasPartialTake = hasActiveRepeatWindow();
  await interruptCurrentLoop({ persistRecording: hasPartialTake });
  state.paused = true;
  setSessionStatus("paused");
  setPhase("Paused", "Press play to run this line again.");
}

async function endCurrentSession() {
  if (!currentLines().length || state.sessionStatus === "ended") {
    return;
  }

  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  state.paused = true;
  state.completedSessionRevision = false;
  setSessionStatus("ended");

  const detail = state.recordedTurns.length
    ? "Review your recording below or revisit a line with the transport controls."
    : "Use the transport controls to revisit a line or load another practice set.";
  setPhase("Session ended", detail);
  await finalizeSessionRecording();
}

function currentPlaybackDurationSeconds(playbackRate = Number(rateInput.value) || 1) {
  const audioDuration = Number(state.audio.duration);
  if (!Number.isFinite(audioDuration) || audioDuration <= 0) {
    return 0;
  }
  return audioDuration / (playbackRate > 0 ? playbackRate : 1);
}

function repeatSecondsForLine(line) {
  const words = line.german.split(/\s+/).filter(Boolean).length;
  const playbackRate = Number(rateInput.value) || 1;
  const allowance = Number(pauseInput.value) || 1;
  const playbackDurationSeconds = currentPlaybackDurationSeconds(playbackRate);
  const wordEstimateSeconds = Math.max(
    MIN_REPEAT_WINDOW_SECONDS,
    Math.ceil((words * REPEAT_WINDOW_WORD_SECONDS) / playbackRate),
  );
  const audioBasedSeconds = playbackDurationSeconds > 0
    ? Math.ceil(playbackDurationSeconds + REPEAT_WINDOW_AUDIO_BUFFER_SECONDS)
    : 0;
  const baselineSeconds = Math.max(wordEstimateSeconds, audioBasedSeconds);
  return Math.max(
    MIN_REPEAT_WINDOW_SECONDS,
    Math.min(MAX_REPEAT_WINDOW_SECONDS, Math.round(baselineSeconds * allowance)),
  );
}

async function runRepeatWindowForLine(index, line, loopId, phaseText, { recordTurn = true } = {}) {
  const pauseSeconds = repeatSecondsForLine(line);
  setPhase(phaseText);
  if (recordTurn) {
    await startTurnRecording(index);
  }
  startTurnProgress(pauseSeconds, loopId);
  const repeatWindowResult = await waitForRepeatWindow(pauseSeconds);
  clearTurnProgress();
  if (recordTurn) {
    await stopTurnRecording();
  }
  const completedWindow = Boolean(repeatWindowResult)
    && !repeatWindowResult.interrupted
    && loopId === state.activeLoopId
    && !state.paused;
  if (completedWindow) {
    void logSpeakingWindow(pauseSeconds);
  }
  return completedWindow;
}

async function playLineAudio(line, { preserveSessionRecordingMode = false } = {}) {
  stopVoicePreview();
  if (preserveSessionRecordingMode) {
    clearAudioListeners();
    clearWordHighlight();
    clearSessionPlaybackTimer();
    state.audio.pause();
    state.audio.currentTime = 0;
    updateTransportMetadata();
    updateTransportControls();
  } else {
    stopAudioPlayback();
  }
  const playbackRate = Number(rateInput.value) || 1;
  const wordSpans = state.highlightPlayback
    ? Array.from(sentenceCard.querySelectorAll(".sentence-word"))
    : [];
  state.audio.src = line.audio_url;
  state.audio.load();
  state.audio.defaultPlaybackRate = playbackRate;
  state.audio.playbackRate = playbackRate;

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      state.audio.removeEventListener("ended", onEnded);
      state.audio.removeEventListener("error", onError);
      if (state.audioCleanup === cleanup) {
        state.audioCleanup = null;
      }
    };

    const onEnded = () => {
      wordSpans.forEach((word) => word.classList.add("spoken"));
      if (wordSpans.length) {
        wordSpans[wordSpans.length - 1].classList.remove("active");
      }
      cleanup();
      clearWordHighlight();
      resolve();
    };

    const onError = () => {
      cleanup();
      clearWordHighlight();
      reject(new Error("Audio playback failed."));
    };

    state.audio.addEventListener("ended", onEnded, { once: true });
    state.audio.addEventListener("error", onError, { once: true });
    state.audioCleanup = cleanup;
    state.audio.defaultPlaybackRate = playbackRate;
    state.audio.playbackRate = playbackRate;
    state.audio.play()
      .then(() => {
        scrollActiveTranscriptLine();
      })
      .catch((error) => {
        cleanup();
        clearWordHighlight();
        reject(error);
      });

    if (wordSpans.length) {
      state.highlightTimer = window.setInterval(() => {
        const duration = state.audio.duration;
        if (!Number.isFinite(duration) || duration <= 0) {
          return;
        }

        const progress = Math.max(0, Math.min(1, state.audio.currentTime / duration));
        const activeIndex = Math.min(
          wordSpans.length - 1,
          Math.floor(progress * wordSpans.length),
        );

        wordSpans.forEach((word, index) => {
          word.classList.toggle("active", index === activeIndex);
          word.classList.toggle("spoken", index < activeIndex);
        });
      }, 40);
    }
  });
}

function sessionRecordingSegmentAtTime(seconds) {
  const segments = state.sessionRecordingSegments;
  if (!segments.length) {
    return null;
  }

  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (seconds < segment.endSeconds || index === segments.length - 1) {
      return segment;
    }
  }

  return segments[segments.length - 1];
}

function syncSessionPlaybackHighlight() {
  const segment = sessionRecordingSegmentAtTime(state.audio.currentTime);
  if (!segment) {
    return;
  }

  const currentLine = currentLines()[segment.lineIndex];
  if (!currentLine) {
    return;
  }

  if (state.currentIndex !== segment.lineIndex || sentenceCard.classList.contains("muted")) {
    focusLine(segment.lineIndex);
    if (state.isPlayingSessionRecording) {
      scrollActiveTranscriptLine();
    }
  }
}

function setSessionRecordingPlaybackState(playing) {
  state.isPlayingSessionRecording = playing;
  updateTransportMetadata();
  updateTransportControls();
  if (playing) {
    scrollActiveTranscriptLine();
  }
}

function pauseSessionRecordingPlayback() {
  if (!state.sessionRecordingMode || !state.isPlayingSessionRecording) {
    return;
  }

  clearSessionPlaybackTimer();
  const playbackElement = sessionRecordingPlaybackElement();
  if (playbackElement instanceof HTMLMediaElement) {
    playbackElement.pause();
  }
  setPhase(
    "Recording paused",
    currentSessionIsSpeech()
      ? "Press play to resume your speech recording."
      : "Press play to resume your stitched session audio.",
  );
  setSessionRecordingPlaybackState(false);
}

async function resumeSessionRecordingPlayback() {
  if (!state.sessionRecordingMode) {
    return;
  }

  stopVoicePreview();
  const playbackElement = sessionRecordingPlaybackElement();
  if (!(playbackElement instanceof HTMLMediaElement)) {
    throw new Error("Session recording unavailable.");
  }

  if (
    Number.isFinite(playbackElement.duration)
    && playbackElement.duration > 0
    && playbackElement.currentTime >= playbackElement.duration - 0.05
  ) {
    playbackElement.currentTime = 0;
  }

  playbackElement.defaultPlaybackRate = 1;
  playbackElement.playbackRate = 1;
  state.sessionRecordingPlaybackComplete = false;
  await playbackElement.play();
  if (!sessionRecordingUsesVideo()) {
    syncSessionPlaybackHighlight();
  }
  clearSessionPlaybackTimer();
  if (!sessionRecordingUsesVideo()) {
    state.sessionPlaybackTimer = window.setInterval(syncSessionPlaybackHighlight, 80);
  }
  setPhase(
    "Playing your recording",
    sessionRecordingUsesVideo()
      ? "Watching your recorded speech take."
      : "The highlight follows your stitched session audio.",
  );
  setSessionRecordingPlaybackState(true);
}

async function playCurrentLineSourceAudioForComparison() {
  const line = currentLine();
  if (!state.sessionRecordingMode || state.compareSourceAudioPlaying || !line?.audio_url) {
    return;
  }

  const compareRequestId = ++state.compareSourceAudioRequestId;
  const restoreTime = sessionRecordingRestoreTimeForLineIndex(
    state.currentIndex,
    Number.isFinite(state.audio.currentTime) ? state.audio.currentTime : 0,
  );

  if (state.isPlayingSessionRecording) {
    pauseSessionRecordingPlayback();
  }

  state.compareSourceAudioPlaying = true;
  updateTransportMetadata();
  updateTransportControls();
  setPhase("Playing original audio", "Your recording is paused so you can compare this line.");

  let comparisonError = null;
  let restoreError = null;

  try {
    await playLineAudio(line, { preserveSessionRecordingMode: true });
  } catch (error) {
    comparisonError = error;
  }

  if (compareRequestId !== state.compareSourceAudioRequestId) {
    return;
  }

  try {
    await prepareSessionRecordingAudio(restoreTime);
    state.sessionRecordingPlaybackComplete = false;
  } catch (error) {
    restoreError = error;
    state.sessionRecordingMode = false;
    state.sessionRecordingPlaybackComplete = false;
  } finally {
    state.compareSourceAudioPlaying = false;
    updateTransportMetadata();
    updateTransportControls();
  }

  if (restoreError) {
    setPhase("Playback failed", "Could not restore your session recording.");
    setRecordingStatus(restoreError?.message || "Could not restore the session recording.");
    return;
  }

  setPhase(
    "Recording paused",
    currentSessionIsSpeech()
      ? "Press play to resume your speech recording."
      : "Press play to resume your stitched session audio.",
  );

  if (comparisonError) {
    setRecordingStatus("Could not play the original line audio.");
  }
}

function seekSessionRecordingSegment(index) {
  const segment = state.sessionRecordingSegments[index];
  if (!segment) {
    return;
  }

  stopVoicePreview();
  const playbackElement = sessionRecordingPlaybackElement();
  if (!(playbackElement instanceof HTMLMediaElement)) {
    return;
  }

  playbackElement.currentTime = segment.startSeconds;
  if (!sessionRecordingUsesVideo()) {
    syncSessionPlaybackHighlight();
  }
  updateTransportControls();
}

async function playSessionRecording() {
  if (!state.sessionRecordingUrl || !state.sessionRecordingSegments.length || state.compareSourceAudioPlaying) {
    return;
  }

  stopVoicePreview();
  if (currentSessionIsSpeech()) {
    await pauseSpeechWordPlayback();
  } else {
    await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  }
  focusLine(state.sessionRecordingSegments[0].lineIndex);

  try {
    stopAudioPlayback();
    state.sessionRecordingMode = true;
    state.sessionRecordingPlaybackComplete = false;
    if (sessionRecordingUsesVideo()) {
      await prepareSessionRecordingVideo();
    } else {
      await prepareSessionRecordingAudio();
    }
    updateTransportMetadata();
    updateTransportControls();
    await resumeSessionRecordingPlayback();
  } catch (error) {
    clearSessionPlaybackTimer();
    clearAudioListeners();
    clearSessionRecordingVideoListeners();
    state.sessionRecordingMode = false;
    state.sessionRecordingPlaybackComplete = false;
    state.compareSourceAudioPlaying = false;
    updateTransportMetadata();
    updateTransportControls();
    setRecordingStatus(error?.message || `Could not play the ${currentPracticeRecordingLabel()}.`);
  }
}

async function completeSession() {
  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  state.paused = true;
  state.completedSessionRevision = false;
  setSessionStatus("ended");
  const completionDetail = state.recordedTurns.length
    ? "Review your recording below or use previous/play to revisit a line."
    : "Use previous/play to revisit a line or load another practice set.";
  setPhase("Session complete", completionDetail);
  setSentenceCard("All sentences completed", "", true);
  await finalizeSessionRecording();
}

async function runLineLoop(index) {
  const lines = currentLines();
  if (!lines.length || index >= lines.length) {
    await completeSession();
    return;
  }

  state.paused = false;
  const loopId = ++state.activeLoopId;
  const currentLine = lines[index];
  setSessionStatus("running");
  focusLine(index);

  try {
    setPhase("Listen");
    await playLineAudio(currentLine);
    if (loopId !== state.activeLoopId || state.paused) {
      return;
    }

    if (!await runRepeatWindowForLine(index, currentLine, loopId, "Repeat aloud")) {
      return;
    }

    if (state.repeatPlayback) {
      setPhase("Listen again");
      await playLineAudio(currentLine);
      if (loopId !== state.activeLoopId || state.paused) {
        return;
      }

      if (!await runRepeatWindowForLine(index, currentLine, loopId, "Repeat aloud again", { recordTurn: false })) {
        return;
      }
    }

    if (state.completedSessionRevision) {
      await completeCompletedSessionRevision();
      return;
    }

    if (index === lines.length - 1) {
      await completeSession();
      return;
    }

    if (state.autoplayEnabled) {
      await runLineLoop(index + 1);
      return;
    }

    setSessionStatus("ready");
    setPhase("Ready for next line", "Use next or play again.");
  } catch (error) {
    if (state.completedSessionRevision) {
      abortCompletedSessionRevision(error?.message || String(error));
      return;
    }

    setSessionStatus(transportReadyStatus());
    setPhase("Playback failed", error?.message || String(error));
  }
}

async function previewLinesFromText() {
  const text = textInput.value.trim();
  const conversationEnabled = conversationModeEnabled();
  const shouldReusePreviewLines = shouldReuseCreatePreviewLines();
  if (!text) {
    state.createPreview.lines = [];
    state.createPreview.lineCount = 0;
    state.createPreview.message = "Paste German text first.";
    state.createPreview.stale = false;
    renderCreatePreview();
    syncCreateButtonState();
    return;
  }

  const requestId = state.createPreview.requestId + 1;
  const preserveExistingLinesOnError = !state.createPreview.stale && createPreviewHasLines();
  state.createPreview.requestId = requestId;
  state.createPreview.loading = true;
  state.createPreview.message = conversationEnabled ? "Checking dialogue turns..." : "Checking line breaks...";
  renderCreatePreview();
  syncCreateButtonState();

  try {
    const payload = await fetchJson("/api/library/preview-lines", {
      text,
      conversation_enabled: conversationEnabled,
      ...(shouldReusePreviewLines
        ? { line_texts: state.createPreview.lines.map((line) => line.text) }
        : {}),
    }, "POST");
    if (requestId !== state.createPreview.requestId) {
      return;
    }

    const lines = normalizeCreatePreviewLines(payload?.lines);
    state.createPreview.lines = lines;
    state.createPreview.lineCount = Math.max(0, Number(payload?.line_count) || lines.length);
    clearCreatePreviewUndoHistory();
    state.createPreview.message = "";
    state.createPreview.stale = false;
  } catch (error) {
    if (requestId !== state.createPreview.requestId) {
      return;
    }

    if (!preserveExistingLinesOnError) {
      state.createPreview.lines = [];
      state.createPreview.lineCount = 0;
      state.createPreview.stale = false;
    }
    state.createPreview.message = error?.message || "Could not preview the line breaks.";
  } finally {
    if (requestId !== state.createPreview.requestId) {
      return;
    }

    state.createPreview.loading = false;
    renderCreatePreview();
    syncCreateButtonState();
  }
}

async function createFromText() {
  const title = titleInput.value.trim();
  const text = textInput.value.trim();
  const conversationEnabled = conversationModeEnabled();
  const shouldUsePreviewLines = shouldReuseCreatePreviewLines();
  if (!title) {
    setSourceStatus("Add a title first.");
    return;
  }
  if (!text) {
    setSourceStatus("Paste German text first.");
    return;
  }
  if (!state.serverStatus?.api_key_present) {
    setSourceStatus("OPENAI_API_KEY is required to create new practice.");
    return;
  }

  state.creatingText = true;
  syncCreateButtonState();
  setGenerateButtonLoading(true);
  setSourceStatus("Saving text, translating it, and generating audio...");

  try {
    const requestedTags = tagEditorValues(state.createTags, tagsInput);
    const requestedSource = normalizeSourceText(sourceInput?.value);
    const payload = {
      title,
      text,
      voice: voiceSelect.value,
      prompt: promptInput.value.trim(),
    };
    if (shouldUsePreviewLines) {
      payload.line_texts = state.createPreview.lines.map((line) => line.text);
    }
    if (conversationEnabled && secondaryVoiceSelect instanceof HTMLSelectElement) {
      payload.conversation_enabled = true;
      payload.secondary_voice = secondaryVoiceSelect.value;
    }
    if (requestedTags.length) {
      payload.tags = requestedTags;
    }
    if (requestedSource) {
      payload.source = requestedSource;
    }

    const item = await fetchJson("/api/library/from-text", payload, "POST");
    state.savedLibrary.query = "";
    state.savedLibrary.tag = "";
    await refreshLibrary();
    state.savedLibrary.selectedSlug = item.slug;
    renderSavedLibraryList();
    const savedItem = normalizeSavedPreviewItem(item);
    setSavedPreviewItem(savedItem);
    loadItemIntoPractice(savedItem);
    setSourceStatus(`Saved "${item.title}" • Future practice will use the saved copy`);
    resetCreateTextComposer();
    setSetupView("library");
    setActiveTab("practice");
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  } finally {
    state.creatingText = false;
    setGenerateButtonLoading(false);
    syncCreateButtonState();
  }
}

async function startSpeechPractice() {
  const title = String(speechTitleInput?.value || "").trim();
  const text = normalizeSpeechScriptText(state.speech.text);
  if (!title) {
    setSpeechStatus("Add a title first.", { error: true });
    syncSpeechComposer();
    return;
  }
  if (!text.trim()) {
    setSpeechStatus("Paste German text first.", { error: true });
    syncSpeechComposer();
    return;
  }

  const requestId = state.speech.requestId + 1;
  state.speech.requestId = requestId;
  state.speech.loading = true;
  setSpeechStatus("Saving speech text...");
  syncSpeechComposer();
  syncSetupViewButtons();

  try {
    const requestedTags = tagEditorValues(state.speechTags, speechTagsInput);
    const requestedSource = normalizeSourceText(speechSourceInput?.value);
    const item = await fetchJson("/api/library/speech-text", {
      title,
      text,
      ...(requestedTags.length ? { tags: requestedTags } : {}),
      ...(requestedSource ? { source: requestedSource } : {}),
    }, "POST");
    if (requestId !== state.speech.requestId) {
      return;
    }
    state.savedLibrary.query = "";
    state.savedLibrary.tag = "";
    await refreshLibrary();
    state.savedLibrary.selectedSlug = item.slug;
    renderSavedLibraryList();
    const speechItem = normalizeSavedPreviewItem(item);
    setSavedPreviewItem(speechItem);
    resetSpeechPlaybackState();
    loadItemIntoPractice(speechItem, { sessionType: "speech" });
    resetSpeechTextComposer();
    setSpeechStatus("Speech session ready.");
    setSetupView("speech");
    setActiveTab("practice");
  } catch (error) {
    if (requestId !== state.speech.requestId) {
      return;
    }
    setSpeechStatus(error?.message || "Could not start speech mode.", { error: true });
  } finally {
    if (requestId !== state.speech.requestId) {
      return;
    }
    state.speech.loading = false;
    syncSpeechComposer();
    syncSetupViewButtons();
    if (currentSessionIsSpeech()) {
      renderPracticeSidebar();
    }
  }
}

async function endSpeechPractice() {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording...");
    return;
  }

  if (!speechRecordingEnabled() || speechRecordingReviewReady()) {
    await resetSpeechWordPlayback();
    return;
  }

  stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
  const finalized = await finalizeSpeechTake();
  if (!finalized) {
    await resetSpeechWordPlayback();
  }
}

async function exitSpeechPractice() {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording...");
    return;
  }

  await pauseSpeechWordPlayback();
  resetSpeechPlaybackState();
  clearWordHighlight();
  if (currentLine()) {
    setSentenceCardFromLine(currentLine(), false, { preserveVocabHelp: true });
    setSpeechPracticePhase();
    updateProgress();
  }
  setSetupView("library");
  await activateTab("setup");
  setSetupView("library", { focus: true });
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
  state.savedPreview.message = "Loading library text...";
  state.savedPreview.item = null;
  renderSavedPreview();

  try {
    const item = await fetchJson("/api/library/load", { slug }, "POST");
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

async function loadServerStatus() {
  try {
    const payload = await fetchJson("/api/status");
    state.serverStatus = payload;
    const previousDefaultPrompt = state.defaultVoicePrompt;
    state.defaultVoicePrompt = payload.default_voice_prompt || state.defaultVoicePrompt;
    if (!promptInput.value.trim() || promptInput.value.trim() === previousDefaultPrompt) {
      promptInput.value = state.defaultVoicePrompt;
    }
    if (Array.isArray(payload.voice_options) && payload.voice_options.length) {
      const previousVoice = voiceSelect.value;
      const previousSecondaryVoice = secondaryVoiceSelect?.value || "";
      const nextPrimaryVoice = payload.voice_options.includes(previousVoice) ? previousVoice : payload.default_voice;
      populateVoiceOptions(voiceSelect, payload.voice_options, nextPrimaryVoice);
      const nextSecondaryVoice = firstAlternativeVoice(
        voiceSelect.value,
        previousSecondaryVoice || state.defaultSecondaryVoice || payload.default_voice,
        payload.voice_options,
      );
      populateVoiceOptions(secondaryVoiceSelect, payload.voice_options, nextSecondaryVoice);
    }
    state.defaultVoice = voiceSelect.value || state.defaultVoice;
    state.defaultSecondaryVoice = firstAlternativeVoice(
      state.defaultVoice,
      secondaryVoiceSelect?.value || state.defaultSecondaryVoice,
      secondaryVoiceSelect,
    );
    syncConversationCreateState();
    if (payload.warning) {
      setSourceStatus(payload.warning);
    } else {
      setSourceStatus("");
    }
    setVocabDeckStatus("");
    renderVocabDeck();
  } catch (_error) {
    state.serverStatus = { api_key_present: false, unreachable: true };
    setSourceStatus("Could not reach the local server.");
    syncCreateButtonState();
    state.savedLibrary.disabled = true;
    renderSavedLibraryList();
    setVocabDeckStatus("Could not reach the local server.", "error");
    renderVocabDeck();
  }
}

function shouldIgnoreTransportShortcuts(target) {
  if (!(target instanceof Element)) {
    return false;
  }

  if (target.isContentEditable) {
    return true;
  }

  return Boolean(target.closest("input, textarea, select, button, [contenteditable='true']"));
}

async function handlePreviousAction() {
  if (state.compareSourceAudioPlaying) {
    return;
  }

  if (state.sessionRecordingMode) {
    const segmentIndex = currentSessionRecordingSegmentIndex();
    if (segmentIndex <= 0) {
      return;
    }

    seekSessionRecordingSegment(segmentIndex - 1);
    return;
  }

  if (currentSessionIsSpeech()) {
    return;
  }

  const previousIndex = state.currentIndex - 1;
  if (previousIndex < 0) {
    return;
  }

  await playLineLoopAt(previousIndex);
}

async function handlePlayPauseAction() {
  if (state.compareSourceAudioPlaying) {
    return;
  }

  if (state.sessionRecordingMode) {
    if (state.isPlayingSessionRecording) {
      pauseSessionRecordingPlayback();
      return;
    }

    try {
      await resumeSessionRecordingPlayback();
    } catch (error) {
      clearSessionPlaybackTimer();
      clearAudioListeners();
      clearSessionRecordingVideoListeners();
      state.sessionRecordingMode = false;
      state.sessionRecordingPlaybackComplete = false;
      updateTransportMetadata();
      updateTransportControls();
      setRecordingStatus(error?.message || `Could not play the ${currentPracticeRecordingLabel()}.`);
    }
    return;
  }

  if (currentSessionIsSpeech()) {
    if (state.speech.playing) {
      await pauseSpeechWordPlayback();
      return;
    }
    await startSpeechWordPlayback();
    return;
  }

  if (state.sessionStatus === "running") {
    await pauseCurrentSession();
    return;
  }

  await playLineLoopAt(state.currentIndex);
}

async function handleNextAction() {
  if (state.compareSourceAudioPlaying) {
    return;
  }

  if (state.sessionRecordingMode) {
    const segmentIndex = currentSessionRecordingSegmentIndex();
    if (segmentIndex === -1 || segmentIndex >= state.sessionRecordingSegments.length - 1) {
      return;
    }

    seekSessionRecordingSegment(segmentIndex + 1);
    return;
  }

  if (currentSessionIsSpeech()) {
    return;
  }

  const lines = currentLines();
  if (!lines.length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  const nextIndex = state.currentIndex + 1;
  if (nextIndex >= lines.length) {
    return;
  }

  await playLineLoopAt(nextIndex, { countPartialRepeatWindow: true });
}

setupTabButton.addEventListener("click", async () => {
  await activateTab("setup", { focus: true });
});

practiceTabButton.addEventListener("click", async () => {
  await activateTab("practice", { focus: true });
});

vocabTabButton.addEventListener("click", async () => {
  await activateTab("vocab", { focus: true });
});

statsTabButton.addEventListener("click", async () => {
  await activateTab("stats", { focus: true });
});

setupTabButton.addEventListener("keydown", handleTabNavigationKey);
practiceTabButton.addEventListener("keydown", handleTabNavigationKey);
vocabTabButton.addEventListener("keydown", handleTabNavigationKey);
statsTabButton.addEventListener("keydown", handleTabNavigationKey);

for (const button of themeOptionButtons) {
  button.addEventListener("click", () => {
    applyTheme(button.dataset.themeOption);
  });
}

if (showCreateTextButton instanceof HTMLButtonElement) {
  showCreateTextButton.addEventListener("click", () => {
    openCreateChoiceDialog();
  });
}

if (showSpeechModeButton instanceof HTMLButtonElement) {
  showSpeechModeButton.addEventListener("click", () => {
    setSetupView("speech", { focus: true });
  });
}

if (chooseAudioTextButton instanceof HTMLButtonElement) {
  chooseAudioTextButton.addEventListener("click", () => {
    chooseCreateType("create");
  });
}

if (chooseSpeechTextButton instanceof HTMLButtonElement) {
  chooseSpeechTextButton.addEventListener("click", () => {
    chooseCreateType("speech");
  });
}

if (cancelCreateChoiceButton instanceof HTMLButtonElement) {
  cancelCreateChoiceButton.addEventListener("click", () => {
    closeCreateChoiceDialog();
  });
}

if (showLibraryButton instanceof HTMLButtonElement) {
  showLibraryButton.addEventListener("click", () => {
    setSetupView("library", { focus: true });
  });
}
if (showLibraryFromSpeechButton instanceof HTMLButtonElement) {
  showLibraryFromSpeechButton.addEventListener("click", () => {
    setSetupView("library", { focus: true });
  });
}
if (speechTitleInput instanceof HTMLInputElement) {
  speechTitleInput.addEventListener("input", () => {
    if (state.speech.error && state.speech.status) {
      setSpeechStatus("");
    }
    syncSpeechComposer();
  });
}
if (speechTextInput instanceof HTMLTextAreaElement) {
  speechTextInput.addEventListener("input", () => {
    state.speech.text = normalizeSpeechScriptText(speechTextInput.value);
    if (state.speech.error && state.speech.status) {
      setSpeechStatus("");
    }
    syncSpeechComposer();
  });
}
if (startSpeechButton instanceof HTMLButtonElement) {
  startSpeechButton.addEventListener("click", async () => {
    await startSpeechPractice();
  });
}
if (speechSpeedDecreaseButton instanceof HTMLButtonElement) {
  speechSpeedDecreaseButton.addEventListener("click", () => {
    adjustSpeechSpeed(-SPEECH_SPEED_STEP);
  });
}
if (speechSpeedIncreaseButton instanceof HTMLButtonElement) {
  speechSpeedIncreaseButton.addEventListener("click", () => {
    adjustSpeechSpeed(SPEECH_SPEED_STEP);
  });
}
if (speechAutoscrollButton instanceof HTMLButtonElement) {
  speechAutoscrollButton.addEventListener("click", () => {
    setSpeechAutoscrollEnabled(!state.speech.autoscrollEnabled);
  });
}
if (speechRecordingToggleButton instanceof HTMLButtonElement) {
  speechRecordingToggleButton.addEventListener("click", async () => {
    await cycleSpeechRecordingMode();
  });
}
if (speechRecordingPreviewToggleButton instanceof HTMLButtonElement) {
  speechRecordingPreviewToggleButton.addEventListener("click", () => {
    toggleSpeechRecordingPreviewMinimized();
  });
}

if (previewLinesButton instanceof HTMLButtonElement) {
  previewLinesButton.addEventListener("click", async () => {
    clearCreatePreviewDebounce();
    await previewLinesFromText();
  });
}
if (createPreviewUndoButton instanceof HTMLButtonElement) {
  createPreviewUndoButton.addEventListener("click", () => {
    undoCreatePreviewMerge();
  });
}

saveTextButton.addEventListener("click", createFromText);
titleInput.addEventListener("input", syncCreateButtonState);
textInput.addEventListener("input", () => {
  invalidateCreatePreview();
});
if (conversationToggle instanceof HTMLInputElement) {
  conversationToggle.addEventListener("input", () => {
    syncConversationCreateState();
    invalidateCreatePreview();
  });
  conversationToggle.addEventListener("change", () => {
    syncConversationCreateState();
    invalidateCreatePreview();
  });
}
tagsInput.addEventListener("input", () => {
  syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
});
if (speechTagsInput instanceof HTMLInputElement) {
  speechTagsInput.addEventListener("input", () => {
    syncTagAddButtonState(speechTagsInput, speechAddTagButton, state.speech.loading);
  });
}
if (savedPreviewTagsInput instanceof HTMLInputElement) {
  savedPreviewTagsInput.addEventListener("input", () => {
    syncTagAddButtonState(
      savedPreviewTagsInput,
      savedPreviewAddTagButton,
      state.savedPreviewEdit.saving || state.savedLibrary.disabled,
    );
  });
}
tagSuggestionSelect.addEventListener("change", () => {
  syncSelectAddButtonState(tagSuggestionSelect, addSuggestedTagButton, state.creatingText);
});
if (speechTagSuggestionSelect instanceof HTMLSelectElement) {
  speechTagSuggestionSelect.addEventListener("change", () => {
    syncSelectAddButtonState(speechTagSuggestionSelect, speechAddSuggestedTagButton, state.speech.loading);
  });
}
if (savedPreviewTagSuggestionSelect instanceof HTMLSelectElement) {
  savedPreviewTagSuggestionSelect.addEventListener("change", () => {
    syncSelectAddButtonState(
      savedPreviewTagSuggestionSelect,
      savedPreviewAddSuggestedTagButton,
      state.savedPreviewEdit.saving || state.savedLibrary.disabled,
    );
  });
}
addSuggestedTagButton.addEventListener("click", () => {
  addSuggestedTagToEditor("create");
});
if (speechAddSuggestedTagButton instanceof HTMLButtonElement) {
  speechAddSuggestedTagButton.addEventListener("click", () => {
    addSuggestedTagToEditor("speech");
  });
}
if (savedPreviewAddSuggestedTagButton instanceof HTMLButtonElement) {
  savedPreviewAddSuggestedTagButton.addEventListener("click", () => {
    addSuggestedTagToEditor("saved-preview");
  });
}
tagsInput.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" && event.key !== ",") {
    return;
  }
  event.preventDefault();
  addTagToEditor("create");
});
if (speechTagsInput instanceof HTMLInputElement) {
  speechTagsInput.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== ",") {
      return;
    }
    event.preventDefault();
    addTagToEditor("speech");
  });
}
if (savedPreviewTagsInput instanceof HTMLInputElement) {
  savedPreviewTagsInput.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== ",") {
      return;
    }
    event.preventDefault();
    addTagToEditor("saved-preview");
  });
}
addTagButton.addEventListener("click", () => {
  addTagToEditor("create");
});
if (speechAddTagButton instanceof HTMLButtonElement) {
  speechAddTagButton.addEventListener("click", () => {
    addTagToEditor("speech");
  });
}
if (savedPreviewAddTagButton instanceof HTMLButtonElement) {
  savedPreviewAddTagButton.addEventListener("click", () => {
    addTagToEditor("saved-preview");
  });
}
savedSearchInput.addEventListener("input", () => {
  state.savedLibrary.query = savedSearchInput.value;
  renderSavedLibraryList();
});
savedTagPicker.addEventListener("change", () => {
  setSavedLibraryFilterTag(savedTagPicker.value);
});
savedSortSelect.addEventListener("change", () => {
  state.savedLibrary.sort = savedSortSelect.value;
  renderSavedLibraryList();
});
tagsList.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) {
    return;
  }
  const button = target.closest("[data-action='remove-create-tag']");
  if (!(button instanceof HTMLButtonElement)) {
    return;
  }
  removeTagFromEditor("create", button.dataset.tagIndex);
});
if (speechTagsList instanceof HTMLElement) {
  speechTagsList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const button = target.closest("[data-action='remove-speech-tag']");
    if (!(button instanceof HTMLButtonElement)) {
      return;
    }
    removeTagFromEditor("speech", button.dataset.tagIndex);
  });
}
if (createPreviewList instanceof HTMLOListElement) {
  createPreviewList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) {
      return;
    }
    const button = target.closest("[data-action='merge-create-preview-line']");
    if (!(button instanceof HTMLButtonElement)) {
      return;
    }
    applyCreatePreviewMerge(button.dataset.lineIndex);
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

    const item = state.savedLibrary.items.find((entry) => entry.slug === slug);
    if (!item) {
      return;
    }

    try {
      const updatedItem = normalizeSavedPreviewItem(
        await fetchJson("/api/library/update", {
          slug,
          favorite: !item.favorite,
        }, "POST"),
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
      renderSavedPreview();
    }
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
      return;
    }

    window.open(sourceHref, "_blank", "noopener,noreferrer");
  });
}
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
if (savedPreviewSourceInput instanceof HTMLInputElement) {
  savedPreviewSourceInput.addEventListener("input", () => {
    state.savedPreviewEdit.source = savedPreviewSourceInput.value;
    syncSavedPreviewSaveButtonState();
  });
}
loadSavedButton.addEventListener("click", loadPreviewedItemIntoPractice);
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
if (cancelClearNoteButton instanceof HTMLButtonElement) {
  cancelClearNoteButton.addEventListener("click", () => {
    closeClearNoteDialog();
  });
}
if (confirmClearNoteButton instanceof HTMLButtonElement) {
  confirmClearNoteButton.addEventListener("click", async () => {
    await confirmClearNote();
  });
}
if (supportsCreateChoiceDialogElement()) {
  createChoiceDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeCreateChoiceDialog();
  });

  createChoiceDialog.addEventListener("click", (event) => {
    if (event.target !== createChoiceDialog) {
      return;
    }
    closeCreateChoiceDialog();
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
if (supportsClearNoteDialogElement()) {
  clearNoteDialog.addEventListener("cancel", (event) => {
    if (state.clearNoteDialog.pending) {
      event.preventDefault();
      return;
    }
    event.preventDefault();
    closeClearNoteDialog();
  });

  clearNoteDialog.addEventListener("click", (event) => {
    if (state.clearNoteDialog.pending || event.target !== clearNoteDialog) {
      return;
    }
    closeClearNoteDialog();
  });
}
if (supportsGrammarLegendDialogElement()) {
  grammarLegendDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeGrammarLegendDialog();
  });

  grammarLegendDialog.addEventListener("click", (event) => {
    if (event.target !== grammarLegendDialog) {
      return;
    }
    closeGrammarLegendDialog();
  });
}
statsYearSelect.addEventListener("change", async () => {
  const selection = normalizeStatsMonthSelection(
    Number(statsYearSelect.value) || currentCalendarYear(),
    state.statsSelectedMonth,
  );
  await refreshStatsSummary({ year: selection.year, month: selection.month });
});
if (statsPreviousMonthButton instanceof HTMLButtonElement) {
  statsPreviousMonthButton.addEventListener("click", async () => {
    await shiftVisibleStatsMonth(-1);
  });
}
if (statsNextMonthButton instanceof HTMLButtonElement) {
  statsNextMonthButton.addEventListener("click", async () => {
    await shiftVisibleStatsMonth(1);
  });
}
voiceSelect.addEventListener("change", async () => {
  syncConversationCreateState();
  await playVoicePreview(voiceSelect.value);
});
if (secondaryVoiceSelect instanceof HTMLSelectElement) {
  secondaryVoiceSelect.addEventListener("change", async () => {
    syncConversationCreateState();
    await playVoicePreview(secondaryVoiceSelect.value);
  });
}

previousButton.addEventListener("click", handlePreviousAction);

restartButton.addEventListener("click", async () => {
  await restartSessionFromBeginning();
});
if (copySentenceButton instanceof HTMLButtonElement) {
  copySentenceButton.addEventListener("click", async () => {
    await copyCurrentLineSentence();
  });
}
if (copySentencePromptButton instanceof HTMLButtonElement) {
  copySentencePromptButton.addEventListener("click", async () => {
    await copyCurrentLineSentenceWithPrompt();
  });
}

playPauseButton.addEventListener("click", handlePlayPauseAction);
if (speechPlayPauseButton instanceof HTMLButtonElement) {
  speechPlayPauseButton.addEventListener("click", async () => {
    await handlePlayPauseAction();
  });
}

nextButton.addEventListener("click", handleNextAction);

endSessionButton.addEventListener("click", async () => {
  await endCurrentSession();
});
if (exitSpeechButton instanceof HTMLButtonElement) {
  exitSpeechButton.addEventListener("click", async () => {
    await exitSpeechPractice();
  });
}
if (endSpeechButton instanceof HTMLButtonElement) {
  endSpeechButton.addEventListener("click", async () => {
    await endSpeechPractice();
  });
}

playSessionRecordingButton.addEventListener("click", async () => {
  await playSessionRecording();
});

saveSessionRecordingButton.addEventListener("click", () => {
  if (!state.sessionRecordingBlob || !state.sessionRecordingUrl) {
    return;
  }

  const baseName = (state.currentItem?.title || "sprechly-session")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "sprechly-session";
  const timestamp = new Date()
    .toISOString()
    .replace(/\.\d{3}Z$/, "Z")
    .replace(/[:T]/g, "-")
    .toLowerCase();
  const link = document.createElement("a");
  link.href = state.sessionRecordingUrl;
  link.download = `${baseName}-session-${timestamp}.${sessionRecordingDownloadExtension()}`;
  document.body.append(link);
  link.click();
  link.remove();
  setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} downloaded.`);
});

discardSessionRecordingButton.addEventListener("click", () => {
  discardSessionRecordingAndResetPractice();
});

if (openNotesButton instanceof HTMLButtonElement) {
  openNotesButton.addEventListener("click", () => {
    setPracticeSidebarMode("notes");
  });
}
if (backToControlsButton instanceof HTMLButtonElement) {
  backToControlsButton.addEventListener("click", () => {
    if (speechMeaningActive()) {
      clearActiveVocabHelp();
      return;
    }
    setPracticeSidebarMode("control");
  });
}
if (notesEditModeButton instanceof HTMLButtonElement) {
  notesEditModeButton.addEventListener("click", () => {
    if (speechMeaningActive()) {
      setSpeechMeaningViewMode("edit");
      return;
    }
    setPracticeNotesViewMode("edit");
  });
}
if (notesPreviewModeButton instanceof HTMLButtonElement) {
  notesPreviewModeButton.addEventListener("click", () => {
    if (speechMeaningActive()) {
      setSpeechMeaningViewMode("preview");
      return;
    }
    setPracticeNotesViewMode("preview");
  });
}
if (notesTextarea instanceof HTMLTextAreaElement) {
  notesTextarea.addEventListener("input", () => {
    state.notes.draftMarkdown = normalizePracticeNoteDraftValue(notesTextarea.value);
    syncNotesDraftCache(state.notes.draftLineId, state.notes.draftMarkdown);
    state.notes.status = "";
    state.notes.error = false;
    renderPracticeNotes();
  });
}
if (saveNoteButton instanceof HTMLButtonElement) {
  saveNoteButton.addEventListener("click", async () => {
    await saveCurrentLineNote();
  });
}
if (clearNoteButton instanceof HTMLButtonElement) {
  clearNoteButton.addEventListener("click", () => {
    clearCurrentLineNoteDraft();
  });
}

vocabStartReviewButton.addEventListener("click", async () => {
  state.vocabDeck.review.active = true;
  state.vocabDeck.review.revealed = false;
  await loadVocabReviewQueue({ silent: false });
});

vocabRefreshButton.addEventListener("click", async () => {
  await refreshVocabDeckData({ silent: false });
});

vocabExportButton.addEventListener("click", () => {
  window.location.href = "/api/vocab/export";
});

vocabRevealButton.addEventListener("click", () => {
  if (!currentVocabReviewCard()) {
    return;
  }
  state.vocabDeck.review.revealed = true;
  renderVocabDeck();
});

vocabEndReviewButton.addEventListener("click", () => {
  endVocabReviewSession({ cancelPending: true });
  renderVocabDeck();
});

for (const button of vocabRatingButtonList) {
  button.addEventListener("click", async () => {
    const rating = button.dataset.vocabRating;
    if (!rating) {
      return;
    }
    await submitCurrentVocabReview(rating);
  });
}

vocabSearchInput.addEventListener("input", () => {
  state.vocabDeck.query = vocabSearchInput.value.trim();
  state.vocabDeck.needsRefresh = true;
  if (vocabSearchDebounceTimer) {
    window.clearTimeout(vocabSearchDebounceTimer);
  }
  vocabSearchDebounceTimer = window.setTimeout(() => {
    vocabSearchDebounceTimer = null;
    void loadVocabDeck({ silent: true });
  }, 180);
});

for (const button of vocabFilterButtons) {
  button.addEventListener("click", async () => {
    const nextBucket = button.dataset.vocabBucket;
    if (!nextBucket || nextBucket === state.vocabDeck.bucket) {
      return;
    }
    state.vocabDeck.bucket = nextBucket;
    state.vocabDeck.needsRefresh = true;
    syncVocabFilterUi();
    await loadVocabDeck({ silent: true });
  });
}

rateInput.addEventListener("input", updateSliderLabels);
pauseInput.addEventListener("input", updateSliderLabels);
repeatToggleButton.addEventListener("click", () => {
  state.repeatPlayback = !state.repeatPlayback;
  updateSliderLabels();
});
highlightToggleButton.addEventListener("click", () => {
  state.highlightPlayback = !state.highlightPlayback;
  const currentLine = currentLines()[state.currentIndex];
  if (currentLine) {
    setSentenceCardFromLine(currentLine);
  }
  updateSliderLabels();
});
if (grammarLegendButton instanceof HTMLButtonElement) {
  grammarLegendButton.addEventListener("click", async () => {
    await pausePlaybackForGrammarDialog();
    openGrammarLegendDialog();
  });
}
if (grammarCopyPromptButton instanceof HTMLButtonElement) {
  grammarCopyPromptButton.addEventListener("click", async () => {
    await copyGrammarAnnotationPrompt();
  });
}
if (grammarImportTextarea instanceof HTMLTextAreaElement) {
  grammarImportTextarea.addEventListener("input", () => {
    state.grammarImport.text = grammarImportTextarea.value;
    if (state.grammarImport.error && state.grammarImport.status) {
      setGrammarImportStatus("");
    }
    renderGrammarLegendDialog();
  });
}
if (grammarImportButton instanceof HTMLButtonElement) {
  grammarImportButton.addEventListener("click", async () => {
    await importGrammarAnnotations();
  });
}
if (grammarMainToggleButton instanceof HTMLButtonElement) {
  grammarMainToggleButton.addEventListener("click", () => {
    if (!currentItemHasGrammarAnnotations()) {
      return;
    }

    state.showGrammarHintsMain = !state.showGrammarHintsMain;
    persistBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, state.showGrammarHintsMain);
    renderGrammarHintDialogControls();

    const line = currentLine();
    if (line && !sentenceCard.classList.contains("muted")) {
      setSentenceCardFromLine(line, false, { preserveVocabHelp: true });
    } else {
      renderGrammarLegendButton(line, sentenceCard.classList.contains("muted"));
    }
  });
}
if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
  grammarTranscriptToggleButton.addEventListener("click", () => {
    if (!currentItemHasGrammarAnnotations()) {
      return;
    }

    state.showGrammarHintsTranscript = !state.showGrammarHintsTranscript;
    persistBooleanPreference(
      GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY,
      state.showGrammarHintsTranscript,
    );
    renderGrammarHintDialogControls();
    refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
  });
}
recordingToggleButton.addEventListener("click", async () => {
  await setRecordingEnabled(!state.recordingEnabled);
});
autoplayToggleButton.addEventListener("click", () => {
  state.autoplayEnabled = !state.autoplayEnabled;
  updateSliderLabels();
});

sentenceCard.addEventListener("click", async (event) => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }

  const compareButton = target.closest("[data-action='compare-line-audio']");
  if (compareButton && sentenceCard.contains(compareButton)) {
    event.preventDefault();
    await playCurrentLineSourceAudioForComparison();
    return;
  }

  if (state.compareSourceAudioPlaying) {
    return;
  }

  const wordElement = target.closest(".sentence-word");
  if (!(wordElement instanceof HTMLElement) || !sentenceCard.contains(wordElement)) {
    return;
  }

  const context = wordElement.dataset.contextSentence || currentContextSentence();
  const surfaceWord = wordElement.dataset.surfaceWord || wordElement.textContent || "";
  const tokenIndex = wordElement.dataset.tokenIndex || "";
  const normalizedWord = normalizeVocabWord(surfaceWord);
  if (!normalizedWord || !context) {
    return;
  }

  await pausePlaybackForVocabLookup();
  if (currentSessionIsSpeech()) {
    const clickedWordIndex = Number.parseInt(tokenIndex, 10);
    if (Number.isInteger(clickedWordIndex) && clickedWordIndex >= 0) {
      state.speech.wordIndex = clickedWordIndex;
      state.speechTickStartedAt = 0;
      clearWordHighlightClasses();
      syncSpeechPlayPauseButtonState();
      setSpeechPracticePhase();
      updateProgress();
    }
    activateSpeechMeaningWord(surfaceWord, tokenIndex, normalizedWord, context);
    return;
  }

  await activateVocabWord(surfaceWord, tokenIndex, normalizedWord, context);
});

transcriptPanel.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }

  const recordedTurnButton = target.closest("[data-action='play-recorded-turn']");
  if (recordedTurnButton instanceof HTMLButtonElement) {
    event.preventDefault();
    const lineIndex = Number.parseInt(recordedTurnButton.dataset.lineIndex || "", 10);
    if (Number.isInteger(lineIndex)) {
      void playRecordedTurnForLine(lineIndex);
    }
    return;
  }

  const transcriptLine = target.closest(".transcript-line");
  if (currentSessionIsSpeech() && transcriptLine instanceof HTMLElement) {
    const lineIndex = Number.parseInt(transcriptLine.dataset.lineIndex || "", 10);
    if (Number.isInteger(lineIndex)) {
      focusLine(lineIndex);
    }
    return;
  }

  const closeButton = target.closest("[data-action='close-vocab']");
  if (closeButton) {
    clearActiveVocabHelp();
    return;
  }

  const saveButton = target.closest("[data-action='save-vocab']");
  if (saveButton) {
    void saveCurrentVocabCard();
    return;
  }

  const copyMeaningPromptButton = target.closest("[data-action='copy-speech-meaning-prompt']");
  if (copyMeaningPromptButton) {
    void copySpeechMeaningPrompt();
    return;
  }

  const askMeaningButton = target.closest("[data-action='ask-speech-meaning']");
  if (askMeaningButton) {
    void askSpeechMeaningAi();
    return;
  }

  const retryButton = target.closest("[data-action='retry-vocab-detail']");
  if (retryButton) {
    void retryActiveVocabDetail();
    return;
  }

  const submitAskButton = target.closest("[data-action='submit-vocab-ask']");
  if (submitAskButton) {
    void submitCurrentVocabAsk();
    return;
  }

  const discardAskButton = target.closest("[data-action='discard-vocab-ask']");
  if (discardAskButton instanceof HTMLElement) {
    void discardCurrentVocabAsk(discardAskButton.dataset.askId || "");
    return;
  }

  const tab = target.closest(".vocab-tab");
  if (!(tab instanceof HTMLElement)) {
    return;
  }

  const detail = tab.dataset.detail;
  if (!detail) {
    return;
  }

  void setActiveVocabDetail(detail);
});

transcriptPanel.addEventListener("input", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLTextAreaElement)) {
    return;
  }

  if (target.dataset.action === "speech-meaning-input") {
    state.vocab.meaning.draftMarkdown = normalizePracticeNoteDraftValue(target.value);
    state.vocab.meaning.lemma = lemmaFromMeaningMarkdown(state.vocab.meaning.draftMarkdown);
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    state.vocab.saveState = "";
    state.vocab.saveMessage = "";
    saveSpeechMeaningDraftForActiveWord();
    syncSpeechMeaningInputDependentUi();
    return;
  }

  if (target.dataset.action !== "vocab-ask-input") {
    return;
  }

  state.vocab.ask.question = target.value;
  const submitButton = transcriptPanel.querySelector("[data-action='submit-vocab-ask']");
  if (submitButton instanceof HTMLButtonElement) {
    submitButton.disabled = vocabBackendBlocked()
      || state.vocab.ask.submitting
      || !state.vocab.ask.question.trim();
  }
});

window.addEventListener("resize", () => {
  schedulePracticeLayoutUpdate();
  scheduleSavedLibraryLayoutUpdate();
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    pauseSpeechPlaybackForBackground();
    return;
  }

  syncSpeechPlayPauseButtonState();
});

window.addEventListener("blur", () => {
  pauseSpeechPlaybackForBackground();
});

window.addEventListener("focus", () => {
  syncSpeechPlayPauseButtonState();
});

window.addEventListener("pagehide", () => {
  pauseSpeechPlaybackForBackground();
});

window.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || state.vocab.mode !== "vocab") {
    return;
  }

  event.preventDefault();
  clearActiveVocabHelp();
});

window.addEventListener("keydown", async (event) => {
  if (event.defaultPrevented || event.repeat) {
    return;
  }

  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
    return;
  }

  if (shouldIgnoreTransportShortcuts(event.target)) {
    return;
  }

  if (!currentLines().length && !state.sessionRecordingMode) {
    return;
  }

  if (event.code === "Space") {
    event.preventDefault();
    await handlePlayPauseAction();
    return;
  }

  if (event.key === "ArrowLeft") {
    event.preventDefault();
    await handlePreviousAction();
    return;
  }

  if (event.key === "ArrowRight") {
    event.preventDefault();
    await handleNextAction();
  }
});

window.addEventListener("beforeunload", () => {
  if (practiceLayoutFrame) {
    window.cancelAnimationFrame(practiceLayoutFrame);
    practiceLayoutFrame = null;
  }
  if (savedLibraryLayoutFrame) {
    window.cancelAnimationFrame(savedLibraryLayoutFrame);
    savedLibraryLayoutFrame = null;
  }
  clearCreatePreviewDebounce();
  stopEverything();
  stopVoicePreview();
  revokeSessionRecordingUrl();
  releaseMicStream();
});

async function init() {
  applyTheme(storedThemePreference() || DEFAULT_THEME, { persist: false });
  loadPersistedGrammarHintSettings();
  updateSliderLabels();
  resetSessionRecordingPrompt();
  clearAllNotesDrafts();
  syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  clearTurnProgress();
  setRecordingIndicator(false);
  setRecordingStatus("");
  syncTabUi();
  renderStatsSummary();
  renderVocabDeck();
  promptInput.value = state.defaultVoicePrompt;
  setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true);
  setSessionStatus("idle");
  setPhase("Idle");
  renderContextPanel();
  setCreateTags([]);
  syncConversationCreateState();
  renderCreatePreview();
  renderSetupView();
  renderSavedLibraryList();
  renderSavedPreview();
  renderPracticeSidebar();
  renderDeleteSavedDialog();
  renderClearNoteDialog();
  await loadServerStatus();
  if (state.serverStatus?.api_key_present) {
    void loadVoicePreviews({ silent: true });
  }
  try {
    await refreshLibrary();
  } catch (error) {
    state.savedLibrary.disabled = true;
    renderSavedLibraryList();
    clearSavedPreview({ preserveMessage: true });
    state.savedPreview.message = error?.message || "Could not reach the local server.";
    renderSavedPreview();
    setSourceStatus(error?.message || "Could not reach the local server.");
  }
  await refreshVocabDeckData({ silent: true });
  await refreshStatsSummary({ silent: true });
  syncCreateButtonState();
  scheduleSavedLibraryLayoutUpdate();
  window.setTimeout(() => {
    syncConversationCreateState();
    renderCreatePreview();
  }, 0);
}

window.addEventListener("pageshow", () => {
  syncConversationCreateState();
  renderCreatePreview();
});

init();
