import * as sprechlyApi from "./api.js";
import { createChatGPTController } from "./chatgpt.js";
import { ANTHROPIC, aiOptions, createClaudeModelSetting, createOpenAiKeyController, openAiSpeechAvailable } from "./openai-key.js";
import { createCardVoiceSetting } from "./vocab/card-voice.js";
import { enhanceSelects } from "./select-menu.js";
import { bindLanguageSelect, uiIsGerman } from "./i18n/language.js";
import { uiError, uiText } from "./i18n/text.js";
import { createSettingsTabs } from "./settings-tabs.js";
import { bindBackupSettings } from "./backup.js";
import { bindPhoneAccess } from "./phone-access.js";
import { createDownloadsController } from "./downloads.js";
import { bindBackgroundSettings } from "./backgrounds.js";
import {
  audioBufferToWavBlob,
  mediaRecorderOptions,
  mergeAudioBuffers,
  recordedLineSegments,
  sessionRecordingFileName,
  trimAudioBuffer,
  versionedMediaUrl,
} from "./audio/media.js";
import { recordingToWav } from "./audio/recognition.js";
import { queryDomRefs } from "./dom.js";
import { createLibraryCreateController } from "./library/create.js";
import {
  createLibrarySpeechCreateController,
  speechAudioGenerationTargetFromItem,
  normalizeSpeechScriptText,
  speechScriptFromSavedItem,
} from "./library/speech-create.js";
import { createLibraryYoutubeCreateController } from "./library/youtube-create.js";
import { createLibraryEasyGermanCreateController } from "./library/easy-german-create.js";
import { createLibraryAiCreateController } from "./library/ai-create.js";
import { createSavedLibraryController } from "./library/saved.js";
import { germanTextMatcher } from "./german-search.js";
import { bindMediaKeys } from "./media-keys.js";
import { createScreenWakeLock } from "./wake-lock.js";
import { itemIsTimedTranscriptImport } from "./library/source-kind.js";
import {
  isSupertonicVoice,
  persistPlaybackSpeed,
  rememberedPlaybackSpeed,
  STANDARD_DEFAULT_PLAYBACK_SPEED,
} from "./library/audio-provider.js";
import { createLibraryTagsController } from "./library/tags.js";
import { renderMarkdownPreview } from "./markdown.js";
import { createSoundEffects } from "./audio/effects.js";
import { animateFeedback, popIcon } from "./motion.js";
import { createReadingSlide } from "./practice/reading-slide.js";
import { createNavigationController } from "./navigation.js";
import { createPracticeGrammarController } from "./practice/grammar.js";
import {
  createPracticeNotesController,
  normalizePracticeLineNote,
  normalizePracticeNoteDraftValue,
} from "./practice/notes.js";
import { createPracticePlaybackController } from "./practice/playback.js";
import { createWordCheckController } from "./practice/word-check.js";
import {
  sentenceContextRangeForSegment as defaultSentenceContextRangeForSegment,
  tokenizePracticeGerman,
  youtubeTranscriptContextRangeForSegment,
} from "./practice/text-context.js";
import {
  DEFAULT_THEME,
  DAILY_GOAL_PROGRESS_STORAGE_KEY,
  GOAL_CARRY_OVER_STORAGE_KEY,
  GRAMMAR_HINTS_MAIN_STORAGE_KEY,
  GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY,
  NOUN_LINE_SHAPES_STORAGE_KEY,
  LISTENING_MODE_STORAGE_KEY,
  REPEAT_AUTOPLAY_STORAGE_KEY,
  REPEAT_PLAY_TWICE_STORAGE_KEY,
  REPEAT_ENGLISH_VISIBLE_STORAGE_KEY,
  WORD_CHECK_STORAGE_KEY,
  loadPersistedGrammarHintSettings,
  normalizeTheme,
  persistBooleanPreference,
  persistNumberPreference,
  persistThemePreference,
  SPEECH_SCROLL_SENSITIVITY_STORAGE_KEY,
  storedBooleanPreference,
  storedNumberPreference,
  storedThemePreference,
  VOCAB_REVIEW_AUDIO_AUTOPLAY_STORAGE_KEY,
  VOCAB_REVIEW_NOTIFICATIONS_STORAGE_KEY,
} from "./preferences.js";
import {
  applyScaledWheelScroll,
  formatSpeechScrollSensitivity,
  normalizeSpeechScrollSensitivity,
  SPEECH_SCROLL_SENSITIVITY_DEFAULT,
  SPEECH_SCROLL_SENSITIVITY_MAX,
  SPEECH_SCROLL_SENSITIVITY_MIN,
  SPEECH_SCROLL_SENSITIVITY_STEP,
} from "./scroll-sensitivity.js";
import {
  createSpeechMeaningHelpers,
  createSpeechMeaningsController,
} from "./speech/meanings.js";
import { createSpeechCheckpointController } from "./speech/checkpoint.js";
import { createSpeechEnglishPaneController } from "./speech/english-pane.js";
import { createSpeechSpeakerLabel, createSpeechSpeakerNamesController } from "./speech/speaker-names.js";
import { createSpeechShortcutHandler } from "./speech/shortcuts.js";
import { createVocabBasketController } from "./vocab/basket.js";
import { createSpeechLayoutController } from "./speech/layout.js";
import { createSpeechPlaybackController } from "./speech/playback.js";
import { createSpeechRoleController } from "./speech/role.js";
import { createYouTubeVideoController } from "./speech/youtube-video.js";
import { createSpeechRecordingController } from "./speech/recording.js";
import {
  carryOverWindowActiveAt,
  nextStatsCreditBoundaryMs,
  parseStatsCreditKey,
  splitCarryOverSeconds,
  statsCreditKey,
} from "./stats/carry-over.js";
import { createStatsDashboardController } from "./stats/dashboard.js";
import { dailyGoalHeaderProgress } from "./stats/goal-header.js";
import { createStatsLogQueue, sendSpeakingWindow, statsLogId } from "./stats/log-queue.js";
import { applyDayBucketToStatsSummary } from "./stats/summary-bucket.js";
import { createSpeakingController } from "./speaking/speaking.js";
import { createTagebuchController } from "./tagebuch/journal.js";
import {
  createAppState,
  emptyVocabMeaningState,
} from "./state.js";
import { createAppShellResizeController } from "./shell-resize.js";
import { createHeaderAutoHideController } from "./header-autohide.js";
import { createServerStatusController } from "./server-status.js";
import { onPhone, playableUrl, setUpPhonePage, withPlayableSounds } from "./phone-view.js";
import {
  createVocabDeckController,
  createVocabDeckHelpers,
  createVocabDeckRenderer,
  vocabDailyWordNotificationState,
  vocabLocalDayKey,
  vocabReviewNotificationState,
} from "./vocab/deck.js";
import { normalizeVocabLemma } from "./vocab/normalization.js";
import { createVocabSourceController } from "./vocab/source.js";

const sprechlyDomRefs = queryDomRefs(document);

const {
  titleInput,
  appHeader,
  appHeaderCollapseButton,
  appHeaderExpandButton,
  dailyGoalProgressSvg,
  dailyGoalProgressPath,
  appBrandButton,
  appBrandLogo,
  appFullscreenClock,
  appFullscreenButton,
  serverOfflineIndicator,
  phoneOfflineNotice,
  phoneSignInNotice,
  appInfoDialog,
  appInfoDialogCloseButton,
  appInfoStreakGoalDecreaseButton,
  appInfoStreakGoalValue,
  appInfoStreakGoalIncreaseButton,
  appInfoStreakGoalStatus,
  appInfoDailyGoalProgressToggle,
  appInfoGoalCarryOverToggle,
  appInfoHeaderAutoHideToggle,
  appInfoFullWidthToggle,
  appInfoVocabReviewNotificationsToggle,
  appInfoVocabReviewAudioAutoplayToggle,
  appInfoScrollSensitivityInput,
  appInfoScrollSensitivityValue,
  appShell,
  setupTabButton,
  practiceTabButton,
  speakingTabButton,
  listeningModeToggles,
  practiceTabListeningModeIcon,
  timePausedNote,
  vocabTabButton,
  vocabTabReviewCount,
  vocabTabDailyWordWarning,
  statsTabButton,
  tagebuchTabButton,
  setupTabPanel,
  practiceTabPanel,
  speakingTabPanel,
  speakingPanel,
  vocabTabPanel,
  statsTabPanel,
  tagebuchTabPanel,
  tagebuchPanel,
  tagebuchEntryList,
  tagebuchEntryListEmpty,
  tagebuchEntryInput,
  tagebuchCopyPromptButton,
  tagebuchResponseInput,
  tagebuchFlip,
  tagebuchWriteFace,
  tagebuchResponseFace,
  tagebuchShowResponseButton,
  tagebuchEditTextButton,
  tagebuchBackToWritingButton,
  tagebuchApplyResponseButton,
  tagebuchReview,
  tagebuchCorrectedTab,
  tagebuchBetterTab,
  tagebuchSpeakButton,
  tagebuchSpeakVoiceMenu,
  tagebuchVoiceDialog,
  tagebuchVoiceDialogStatus,
  cancelTagebuchVoiceButton,
  confirmTagebuchVoiceButton,
  tagebuchCorrectedPreview,
  tagebuchNotesPreview,
  tagebuchNotesPane,
  tagebuchNewEntryButton,
  tagebuchToggleEntriesButton,
  tagebuchSearchInput,
  topicSearchInput,
  tagebuchWeekDays,
  tagebuchDeleteButton,
  tagebuchStatus,
  tagebuchSaveState,
  tagebuchAskChatgptButton,
  tagebuchError,
  deleteTagebuchDialog,
  deleteTagebuchDialogText,
  cancelDeleteTagebuchButton,
  confirmDeleteTagebuchButton,
  statsPanel,
  practiceEmptyState,
  practiceOpenLibraryButton,
  practicePanel,
  practiceLayout,
  practiceReadingColumn,
  createProviderLabel,
  createVoiceField,
  voiceSelect,
  localProviderSetupPanel,
  localProviderSetupTitle,
  localProviderSetupStatus,
  downloadThorstenVoiceButton,
  localProviderSetupProgress,
  localProviderSetupProgressFill,
  localProviderSetupProgressLabel,
  createConversationPanel,
  conversationToggle,
  conversationDetails,
  secondaryVoiceField,
  secondaryVoiceSelect,
  conversationSpeakerList,
  addConversationSpeakerButton,
  conversationHelpText,
  tagsList,
  tagSuggestions,
  tagsInput,
  addTagButton,
  sourceInput,
  createPromptField,
  promptInput,
  textInput,
  createTextCharCount,
  createPreviewPanel,
  createPreviewSummary,
  createPreviewUndoButton,
  createPreviewStatus,
  createPreviewList,
  previewLinesButton,
  saveTextButton,
  createAudioProgress,
  createAudioProgressFill,
  createAudioProgressLabel,
  showCreateTextButton,
  showSpeechModeButton,
  showLibraryButton,
  showLibraryFromSpeechButton,
  showLibraryFromYoutubeButton,
  showLibraryFromEasyGermanButton,
  showLibraryFromAiButton,
  aiDescriptionInput,
  aiAudioLocal,
  aiAudioOpenAi,
  aiAudioNone,
  aiAudioLocalHint,
  aiAudioLocalRetryButton,
  aiAudioOpenAiHint,
  aiAudioNotice,
  startAiTextButton,
  aiTextProgress,
  aiTextProgressFill,
  aiTextProgressLabel,
  aiTextStatus,
  speechTitleInput,
  speechSourceInput,
  speechConversationToggle,
  speechConversationDetails,
  speechConversationHelpText,
  speechTagsList,
  speechTagSuggestions,
  speechTagsInput,
  speechAddTagButton,
  speechTextInput,
  startSpeechButton,
  speechStatus,
  youtubeTitleInput,
  youtubeUrlInput,
  youtubeDownloadVideoSelect,
  youtubeTagsList,
  youtubeTagSuggestions,
  youtubeTagsInput,
  youtubeAddTagButton,
  startYoutubeImportButton,
  youtubeImportProgress,
  youtubeImportProgressFill,
  youtubeImportProgressLabel,
  youtubeImportStatus,
  easyGermanTitleInput,
  easyGermanAudioInput,
  easyGermanTranscriptInput,
  easyGermanTagsList,
  easyGermanTagSuggestions,
  easyGermanTagsInput,
  easyGermanAddTagButton,
  startEasyGermanImportButton,
  easyGermanImportStatus,
  easyGermanFilesMeta,
  easyGermanTranscriptPreview,
  savedSearchInput,
  savedSearchClearButton,
  savedTagPicker,
  savedTagPickerButton,
  savedTagPickerMenu,
  savedSortSelect,
  savedSortSelectButton,
  savedSortSelectMenu,
  savedLibraryBrowserView,
  savedLibraryCreateView,
  savedLibrarySpeechView,
  savedLibraryYoutubeView,
  savedLibraryEasyGermanView,
  savedLibraryAiView,
  savedBrowserLayout,
  savedLibraryList,
  savedPreviewStatus,
  savedPreviewEmpty,
  savedPreviewEmptyHeading,
  savedPreviewEmptyText,
  savedPreviewCreateButton,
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
  savedPreviewTagSuggestions,
  savedPreviewTagsInput,
  savedPreviewAddTagButton,
  backSavedPreviewButton,
  saveSavedPreviewButton,
  loadSavedButton,
  openSavedSpeechButton,
  deleteSavedButton,
  createChoiceDialog,
  chooseAudioTextButton,
  chooseThorstenLibreButton,
  chooseSpeechTextButton,
  chooseYoutubeButton,
  chooseEasyGermanButton,
  closeCreateChoiceButton,
  chooseAiTextButton,
  deleteSavedDialog,
  deleteSavedDialogTitle,
  deleteSavedDialogText,
  deleteSavedDialogStatus,
  cancelDeleteSavedButton,
  confirmDeleteSavedButton,
  discardSavedPreviewDialog,
  cancelDiscardSavedPreviewButton,
  confirmDiscardSavedPreviewButton,
  clearNoteDialog,
  clearNoteDialogStatus,
  cancelClearNoteButton,
  confirmClearNoteButton,
  practiceModeSwitchDialog,
  practiceModeSwitchDialogTitle,
  practiceModeSwitchDialogText,
  cancelPracticeModeSwitchButton,
  confirmPracticeModeSwitchButton,
  generateAudioDialog,
  generateAudioOpenAiProvider,
  generateAudioLocalProvider,
  cancelGenerateAudioButton,
  confirmGenerateAudioButton,
  rateInput,
  rateDecreaseButton,
  rateValue,
  rateIncreaseButton,
  pauseInput,
  pauseDecreaseButton,
  pauseValue,
  pauseIncreaseButton,
  repeatToggleButton,
  highlightToggleButton,
  repeatEnglishCard,
  repeatEnglishToggleButton,
  recordingToggleButton,
  autoplayToggleButton,
  wordCheckToggleButton,
  wordCheckToggleNote,
  wordCheckPanel,
  wordCheckTitle,
  wordCheckSentence,
  wordCheckHeard,
  wordCheckHeardText,
  wordCheckTimeHint,
  wordCheckAgainButton,
  previousButton,
  restartButton,
  playPauseButton,
  nextButton,
  audioMuteDivider,
  audioMuteButton,
  endSessionButton,
  copySentenceButton,
  copySentencePromptButton,
  sentenceCard,
  speechFullscreenButton,
  speechCheckpointButton,
  turnProgress,
  turnProgressFill,
  translationCard,
  recordingIndicator,
  progressPill,
  sourceStatus,
  practiceTitle,
  pendingMeaningsButton,
  transcriptList,
  transcriptPanel,
  contextPanelLabel,
  contextHeaderActions,
  hideAudioContextButton,
  showAudioContextButton,
  controlPanel,
  practiceSidebarLabel,
  openNotesButton,
  switchPracticeModeButton,
  speechSwitchPracticeModeButton,
  notesModeToggle,
  backToControlsButton,
  transportBar,
  controlPanelContent,
  speechControlPanel,
  speechControlActions,
  speechActionsDivider,
  speechSpeedDecreaseButton,
  speechSpeedValue,
  speechSpeedIncreaseButton,
  speechAutoscrollButton,
  speechRecordingToggleButton,
  speechPunctuationToggleButton,
  speechMeaningPauseToggleButton,
  speechAudioToggleButton,
  speechPlayPauseButton,
  endSpeechButton,
  speechRecordingPreviewCard,
  speechRecordingPreviewToggleButton,
  speechRecordingPreviewVideo,
  notesPanelContent,
  transportNotesDivider,
  transportActionsDivider,
  notesEditModeButton,
  notesPreviewModeButton,
  notesEditorField,
  notesTextarea,
  notesPreviewSection,
  notesPreview,
  notesStatus,
  notesActions,
  saveNoteButton,
  clearNoteButton,
  sessionRecordingPanel,
  sessionRecordingSummary,
  sessionRecordingVideo,
  playSessionRecordingButton,
  saveSessionRecordingButton,
  discardSessionRecordingButton,
  vocabDeckPanel,
  vocabDeckStatus,
  vocabStartReviewButton,
  vocabAddButton,
  vocabSummaryGrid,
  vocabTotalValue,
  vocabDueValue,
  vocabNewValue,
  vocabLearningValue,
  vocabReviewValue,
  vocabReviewPanel,
  vocabReviewHeading,
  vocabReviewMeta,
  vocabReviewProgress,
  vocabReviewProgressCount,
  vocabReviewProgressFill,
  vocabReviewNextDue,
  vocabReviewCard,
  vocabReviewCardContent,
  vocabRevealButton,
  vocabUndoButton,
  vocabReviewAudioButton,
  vocabRatingButtons,
  vocabEndReviewButton,
  vocabBrowserPanel,
  vocabBrowseMeta,
  vocabBrowserControls,
  vocabSearchInput,
  vocabSearchClearButton,
  vocabCardList,
  vocabEmptyState,
  vocabEmptyHeading,
  vocabEmptyText,
  vocabEmptyAddButton,
  vocabClearFiltersButton,
  vocabFilterButtons,
  vocabRatingButtonList,
  deleteVocabDialog,
  deleteVocabDialogTitle,
  deleteVocabDialogText,
  deleteVocabDialogStatus,
  cancelDeleteVocabButton,
  confirmDeleteVocabButton,
  addVocabDialog,
  addVocabForm,
  addVocabWordInput,
  addVocabWordLabel,
  addVocabLanguageButton,
  addVocabWordClearButton,
  addVocabSentenceField,
  addVocabSentenceInput,
  addVocabMeaningInput,
  addVocabMeaningPreview,
  addVocabCopyPromptButton,
  addVocabModeAiButton,
  addVocabModeWriteButton,
  addVocabWriteButton,
  addVocabRegenerateButton,
  addVocabGeneratePane,
  addVocabGenerateHint,
  addVocabAskAiButton,
  addVocabAskAiLabel,
  addVocabPreviewButton,
  addVocabDialogStatus,
  addVocabAnnouncer,
  cancelAddVocabButton,
  closeAddVocabButton,
  confirmAddVocabButton,
  vocabCardDialog,
  vocabCardDialogContent,
  vocabCardAudioButton,
  vocabCardAutoplayButton,
  statsError,
  appInfoOpenAiKeyStatus,
  appInfoOpenAiKeyTextToggle,
  appInfoCardVoiceSelect,
  appInfoOpenAiKeyForm,
  appInfoOpenAiKeyInput,
  appInfoOpenAiKeySaveButton,
  appInfoOpenAiKeyRemoveButton,
  appInfoOpenAiKeyReplaceButton,
  appInfoOpenAiKeyEnv,
  appInfoOpenAiKeyMessage,
  statsEmpty,
  statsYearSelect,
  totalSpeakingValue,
  todaySpeakingValue,
  yesterdaySpeakingValue,
  weeklySpeakingValue,
  monthlySpeakingValue,
  yearlySpeakingValue,
  todayPeriodMeta,
  yesterdayPeriodMeta,
  monthlyChartLabel,
  yearlyChartLabel,
  currentStreakValue,
  longestStreakValue,
  currentStreakNote,
  weeklyPeriodMeta,
  monthlyPeriodMeta,
  yearlyPeriodMeta,
  statsPreviousMonthButton,
  statsNextMonthButton,
  heatmapSubtitle,
  monthlyBarChart,
  yearlyBarChart,
  statsHeatmapMonthLabels,
  statsHeatmap,
  themeToggleButton,
} = sprechlyDomRefs;

const state = createAppState(sprechlyDomRefs);
const { play: playEffect, stop: stopEffects } = createSoundEffects(audioContextInstance, () =>
  Boolean(state.mediaRecorder) || sessionRecordingPlaybackActive()
);

function celebrate(effect) {
  playEffect(effect);
  animateFeedback(appBrandLogo, [
    { translate: "0 0" }, { translate: "0 -5px", offset: 0.4 }, { translate: "0 0" },
  ], 320);
}

const chatgptController = createChatGPTController({
  refs: sprechlyDomRefs,
  modelMenu: enhanceSelects(document, [sprechlyDomRefs.chatgptModelSelect]),
  api: sprechlyApi,
  // A connection change only refreshes AI readiness; it must not reset the
  // create form or replace a create message the user is reading.
  onConnectionChanged: () => loadServerStatus({ connectionChange: true }),
  appConnection: () => (state.serverStatus
    // ai_ready is also true with only an API key; this card is about the plan.
    ? {
      connected: state.serverStatus.chatgpt_connected,
      ready: state.serverStatus.ai_ready && state.serverStatus.ai_provider === "chatgpt",
      provider: state.serverStatus.ai_provider,
    }
    : null),
});
const openAiKeyController = createOpenAiKeyController({
  refs: {
    status: appInfoOpenAiKeyStatus,
    textToggle: appInfoOpenAiKeyTextToggle,
    textDescription: sprechlyDomRefs.appInfoOpenAiKeyTextDescription,
    form: appInfoOpenAiKeyForm,
    input: appInfoOpenAiKeyInput,
    saveButton: appInfoOpenAiKeySaveButton,
    removeButton: appInfoOpenAiKeyRemoveButton,
    replaceButton: appInfoOpenAiKeyReplaceButton,
    envDetails: appInfoOpenAiKeyEnv,
    message: appInfoOpenAiKeyMessage,
    card: sprechlyDomRefs.aiOptionPanelOpenAi,
  },
  api: sprechlyApi,
  // Refresh AI readiness and audio options without resetting the create form.
  onChange: () => loadServerStatus({ connectionChange: true }),
});
const anthropicKeyController = createOpenAiKeyController({
  provider: ANTHROPIC,
  refs: {
    status: sprechlyDomRefs.appInfoAnthropicKeyStatus,
    textToggle: sprechlyDomRefs.appInfoAnthropicKeyTextToggle,
    textDescription: sprechlyDomRefs.appInfoAnthropicKeyTextDescription,
    form: sprechlyDomRefs.appInfoAnthropicKeyForm,
    input: sprechlyDomRefs.appInfoAnthropicKeyInput,
    saveButton: sprechlyDomRefs.appInfoAnthropicKeySaveButton,
    removeButton: sprechlyDomRefs.appInfoAnthropicKeyRemoveButton,
    replaceButton: sprechlyDomRefs.appInfoAnthropicKeyReplaceButton,
    envDetails: sprechlyDomRefs.appInfoAnthropicKeyEnv,
    message: sprechlyDomRefs.appInfoAnthropicKeyMessage,
    card: sprechlyDomRefs.aiOptionPanelAnthropic,
  },
  api: {
    saveOpenAiKey: sprechlyApi.saveAnthropicKey,
    setOpenAiKeyTextEnabled: sprechlyApi.setAnthropicKeyTextEnabled,
    removeOpenAiKey: sprechlyApi.removeAnthropicKey,
    getOpenAiKeyStatus: sprechlyApi.getAnthropicKeyStatus,
  },
  onChange: () => loadServerStatus({ connectionChange: true }),
});
const claudeModelSetting = createClaudeModelSetting({
  select: sprechlyDomRefs.appInfoClaudeModelSelect,
  description: sprechlyDomRefs.appInfoClaudeModelDescription,
  api: sprechlyApi,
  onError: () => openAiKeyController.refresh(),
});
bindLanguageSelect(sprechlyDomRefs.appInfoLanguageSelect);
enhanceSelects(document, [
  sprechlyDomRefs.appInfoLanguageSelect,
  sprechlyDomRefs.appInfoClaudeModelSelect,
  voiceSelect,
  ...document.querySelectorAll(".conversation-speaker-voice-select"),
  youtubeDownloadVideoSelect,
]);
const cardVoiceSetting = createCardVoiceSetting({
  select: appInfoCardVoiceSelect,
  playPreview: voice => playVoiceSample(voice).catch(error => setSourceStatus(error?.message || String(error))),
});
const settingsTabs = createSettingsTabs({
  root: appInfoDialog,
  onSelect: name => {
    if (name === "downloads") void downloadsController.refresh();
  },
});
const aiOptionTabs = createSettingsTabs({ root: appInfoDialog, name: "ai" });
const downloadsController = createDownloadsController({
  root: appInfoDialog,
  api: sprechlyApi,
  translationNeeded: !uiIsGerman(),
  onLocalStatus: status => libraryCreateController.refreshLocalProviderStatus(status),
  onFinished: id => {
    if (id !== "nouns") {
      if (state.setupView === "ai") void libraryAiCreateController.refreshLocalStatus();
    } else if (!state.grammarDictionary.downloading) {
      void practiceGrammarController.refreshGrammarStatus({ silent: true });
    }
  },
});
// AI readiness the last time Settings opened with the app status loaded.
let appInfoDialogLastAiReady = null;
state.dailyGoalProgressEnabled = storedBooleanPreference(DAILY_GOAL_PROGRESS_STORAGE_KEY, true);
state.listeningModeEnabled = storedBooleanPreference(LISTENING_MODE_STORAGE_KEY, false);
state.repeatEnglishVisible = storedBooleanPreference(REPEAT_ENGLISH_VISIBLE_STORAGE_KEY, false);
state.repeatPlayback = storedBooleanPreference(REPEAT_PLAY_TWICE_STORAGE_KEY, false);
state.autoplayEnabled = storedBooleanPreference(REPEAT_AUTOPLAY_STORAGE_KEY, false);
state.wordCheckEnabled = storedBooleanPreference(WORD_CHECK_STORAGE_KEY, true);
const screenWakeLock = createScreenWakeLock();
state.goalCarryOverEnabled = storedBooleanPreference(GOAL_CARRY_OVER_STORAGE_KEY, false);
state.vocabReviewNotificationsEnabled = storedBooleanPreference(VOCAB_REVIEW_NOTIFICATIONS_STORAGE_KEY, true);
state.vocabReviewAudioAutoplayEnabled = storedBooleanPreference(VOCAB_REVIEW_AUDIO_AUTOPLAY_STORAGE_KEY, true);
state.speech.scrollSensitivity = storedNumberPreference(
  SPEECH_SCROLL_SENSITIVITY_STORAGE_KEY,
  SPEECH_SCROLL_SENSITIVITY_DEFAULT,
  normalizeSpeechScrollSensitivity,
);

const MIN_SENTENCE_FONT_SIZE_PX = 16;
const TEXT_FIT_TOLERANCE_PX = 1;
const SENTENCE_TEXT_VERTICAL_SAFETY_PX = 2;
const EMPTY_PRACTICE_SENTENCE = uiText("Select a text from the library or create a new one");
const EMPTY_PRACTICE_TRANSLATION = "English translation will appear here";
const EMPTY_PRACTICE_TRANSCRIPT = "Your text will appear here";
const SPEECH_RECORDING_LINE_INDEX = 0;
const SAVED_LIBRARY_TWO_COLUMN_MIN_WIDTH_PX = 721;
const SAVED_CREATE_VIEW_MIN_HEIGHT_PX = 320;
const SPEECH_MEANING_LOADING_MESSAGE = "Asking AI… This may take some time.";
const STREAK_GOAL_MINUTES_MIN = 5;
const STREAK_GOAL_MINUTES_MAX = 120;
const STREAK_GOAL_MINUTES_STEP = 5;
const DEFAULT_STREAK_GOAL_MINUTES = 10;
const SPEECH_CONVERSATION_TURN_BACKGROUNDS = [
  "color-mix(in srgb, var(--accent) 12%, transparent)",
  "color-mix(in srgb, var(--grammar-neuter) 13%, transparent)",
  "color-mix(in srgb, var(--grammar-feminine) 13%, transparent)",
  "color-mix(in srgb, var(--grammar-masculine) 12%, transparent)",
  "color-mix(in srgb, var(--grammar-plural) 13%, transparent)",
  "color-mix(in srgb, var(--stats-heat-2) 12%, transparent)",
  "color-mix(in srgb, var(--recording-color) 12%, transparent)",
  "color-mix(in srgb, var(--muted) 12%, transparent)",
];
// Speaker name colours, in the same order as the turn backgrounds.
const SPEECH_CONVERSATION_SPEAKER_COLORS = [
  "var(--accent)",
  "var(--grammar-neuter)",
  "var(--grammar-feminine)",
  "var(--grammar-masculine)",
  "var(--grammar-plural)",
  "var(--stats-heat-2)",
  "var(--recording-color)",
  "var(--muted)",
].map((color) => `color-mix(in srgb, ${color} 78%, var(--text))`);
const speechMeaningHelpers = createSpeechMeaningHelpers({
  normalizePracticeLineNote,
  normalizeVocabLemma,
  normalizeVocabWord,
  sentenceContextForSegment,
  sentenceContextRangeForSegment,
  tokenizePracticeGerman,
});

const speechMeaningsController = createSpeechMeaningsController({
  state,
  helpers: speechMeaningHelpers,
  refs: {
    controlPanel,
    contextHeaderActions,
    endSpeechButton,
    notesEditModeButton,
    notesPreviewModeButton,
    pendingMeaningsButton,
    sentenceCard,
    speechControlActions,
    speechControlPanel,
    speechPlayPauseButton,
    transcriptList,
    transcriptPanel,
  },
  callbacks: {
    applyUpdatedSavedItem,
    centerSpeechFocusWord,
    clearVocabSaveState,
    clearWordHighlightClasses,
    confirmPracticeLoss,
    currentLine,
    currentPracticeSourceItem,
    currentSessionIsSpeech,
    emptyVocabMeaningState,
    ensureSpeechMode: async () => currentSessionIsSpeech() || await switchCurrentPracticeMode(),
    flashSpeechStatus,
    getApi: getSprechlyApi,
    moveSpeechCursorToWord,
    normalizePracticeLineNote,
    normalizePracticeNoteDraftValue,
    normalizeVocabLemma,
    normalizeVocabWord,
    pausePlaybackForVocabLookup,
    renderContextPanel,
    renderMarkdownPreview,
    renderPracticeSidebar,
    practiceItemIsYouTubeSource,
    saveCurrentVocabCard,
    saveVocabBookmarkIcon,
    seekSpeechSourceAudioToWord,
    setSentenceCardFromLine,
    setSpeechPracticePhase,
    speechWordElements,
    syncActiveVocabSaveState,
    syncSelectedSentenceWord,
    syncSpeechPlayPauseButtonState,
    updateProgress,
    vocabBackendBlocked,
    vocabBackendUnavailableMessage,
    writeClipboardText,
  },
  constants: {
    loadingMessage: SPEECH_MEANING_LOADING_MESSAGE,
  },
});

let practiceLayoutFrame = null;
let savedLibraryLayoutFrame = null;
let vocabDeckLayoutFrame = null;
let statsPanelLayoutFrame = null;
let speakingPanelLayoutFrame = null;
let tagebuchPanelLayoutFrame = null;
let practiceModeSwitchDialogResolve = null;
let playbackProgressSync = Promise.resolve(true);
const unsavedPlaybackPositions = new Map();
let playbackProgressSaveTimer = null;
let lastPlaybackProgressKey = "";
let playbackProgressPositionVersion = Date.now() * 1000;
let appInfoLogoFrame = null;
let appInfoLogoStartTime = 0;
let appInfoLogoTargetCache = null;
let appInfoStreakGoalPending = false;
let dailyGoalHeaderResizeObserver = null;
let dailyGoalHeaderProgressFrame = null;
let lastCompletedGoalDate = "";
const pendingSpeakingByDate = new Map();
let carryOverBoundaryTimer = null;
const statsLogQueue = createStatsLogQueue({
  send: (payload, onLogged) => sendSpeakingWindow(getSprechlyApi(), payload, applyLibraryPractice, onLogged),
  timers: window,
});
let speechStatsRolloverTimer = null;
let appFullscreenClockTimer = null;
let captureStreamRequest = null;
let captureStreamRequestId = 0;
let practiceModeSwitchAnimationToken = 0;

const APP_INFO_LOGO_INTENSITY = 1.2;
const APP_INFO_LOGO_SPEED_SECONDS = 25;
const SPEECH_STATS_ROLLOVER_ARM_WINDOW_MS = 5 * 60 * 1000;
const PLAYBACK_PROGRESS_SAVE_INTERVAL_MS = 10 * 1000;
const VOCAB_DECK_CLOCK_POLL_MS = 5000;
const ADD_NOTE_ICON = `
  <svg viewBox="0 0 48 48" aria-hidden="true" focusable="false">
    <rect width="48" height="48" fill="white" fill-opacity="0.01"></rect>
    <path d="M5.32497 43.4998L13.81 43.5L44.9227 12.3873L36.4374 3.90204L5.32471 35.0147L5.32497 43.4998Z" fill="currentColor" fill-opacity="0.22" stroke="currentColor" stroke-width="4" stroke-linejoin="round"></path>
    <path d="M27.9521 12.3873L36.4374 20.8726" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"></path>
  </svg>
`;
const SHOW_NOTE_ICON = `
  <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <path d="M19.8201 14H15.6001C15.04 14 14.76 14 14.5461 14.109C14.3579 14.2049 14.2049 14.3578 14.1091 14.546C14.0001 14.7599 14.0001 15.0399 14.0001 15.6V19.82M20 12.7269V7.2C20 6.0799 20 5.51984 19.782 5.09202C19.5903 4.71569 19.2843 4.40973 18.908 4.21799C18.4802 4 17.9201 4 16.8 4H7.2C6.0799 4 5.51984 4 5.09202 4.21799C4.71569 4.40973 4.40973 4.71569 4.21799 5.09202C4 5.51984 4 6.0799 4 7.2V16.8C4 17.9201 4 18.4802 4.21799 18.908C4.40973 19.2843 4.71569 19.5903 5.09202 19.782C5.51984 20 6.0799 20 7.2 20H12.9496C13.4578 20 13.7118 20 13.9498 19.9407C14.1608 19.8882 14.3618 19.8016 14.5449 19.6844C14.7515 19.5522 14.926 19.3675 15.2751 18.9983L19.1254 14.9252C19.4486 14.5833 19.6101 14.4124 19.7255 14.2156C19.8278 14.041 19.903 13.8519 19.9486 13.6548C20 13.4325 20 13.1973 20 12.7269Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path>
  </svg>
`;
const APP_INFO_LOGO_BARS = [
  [".app-brand-logo-bar-1", 0.05, 0.0],
  [".app-brand-logo-bar-2", 0.07, 1.8],
  [".app-brand-logo-bar-3", 0.04, 0.6],
  [".app-brand-logo-bar-4", 0.06, 2.4],
  [".app-brand-logo-bar-5", 0.055, 1.1],
  [".app-brand-logo-bar-6", 0.09, 3.0],
  [".app-brand-logo-bar-7", 0.055, 1.5],
  [".app-brand-logo-bar-8", 0.065, 2.0],
  [".app-brand-logo-bar-9", 0.04, 0.3],
  [".app-brand-logo-bar-10", 0.08, 2.7],
  [".app-brand-logo-bar-11", 0.06, 1.2],
];

function currentLines() {
  return state.currentItem?.lines || [];
}

function currentSessionIsSpeech() {
  return state.practiceSessionType === "speech";
}

function bindScaledWheelScroll(root, { active = () => true } = {}) {
  if (!(root instanceof HTMLElement)) {
    return;
  }

  root.addEventListener("wheel", (event) => {
    applyScaledWheelScroll(event, root, state.speech.scrollSensitivity, {
      active: active(),
    });
  }, { passive: false });
}

function practiceItemHasAudio(item) {
  if (Array.isArray(item?.lines) && item.lines.some((line) => String(line?.audio_url || "").trim())) {
    return true;
  }
  if (Object.prototype.hasOwnProperty.call(item || {}, "has_audio")) {
    return Boolean(item?.has_audio);
  }
  return false;
}

// Timed transcript imports (YouTube, Easy German) play source audio and only
// work in speech mode.
function practiceItemIsYouTubeSource(item) {
  return itemIsTimedTranscriptImport(item);
}

function currentPracticeSourceItem() {
  return state.practiceSourceItem || state.currentItem;
}

function currentPracticeTitle() {
  return String(currentPracticeSourceItem()?.title || state.currentItem?.title || "").trim();
}

function timedPlaybackProgressSnapshot({ clear = false } = {}) {
  const item = currentPracticeSourceItem();
  const slug = String(item?.slug || "").trim();
  if (!currentSessionIsSpeech() || !slug || !practiceItemIsYouTubeSource(item)) {
    return null;
  }
  const totalWords = Math.max(0, speechWordCount());
  const wordIndex = clear ? 0 : Math.max(0, Math.trunc(Number(state.speech.wordIndex) || 0));
  return totalWords ? { slug, createdAt: item.created_at, wordIndex, totalWords } : null;
}

function persistTimedPlaybackProgress({ clear = false, force = false, keepalive = false } = {}) {
  if (playbackProgressSaveTimer !== null) {
    window.clearTimeout(playbackProgressSaveTimer);
    playbackProgressSaveTimer = null;
  }
  const snapshot = timedPlaybackProgressSnapshot({ clear });
  if (!snapshot || (state.speech.keepSavedPlaybackProgress && !clear)) {
    return Promise.resolve(true);
  }
  const progressKey = `${snapshot.slug}:${snapshot.wordIndex}:${snapshot.totalWords}`;
  if (!force && progressKey === lastPlaybackProgressKey) {
    return playbackProgressSync;
  }
  lastPlaybackProgressKey = progressKey;
  const sourceItem = currentPracticeSourceItem();
  if (sourceItem) {
    sourceItem.playback_progress = snapshot.wordIndex > 0
      ? { word_index: snapshot.wordIndex, total_words: snapshot.totalWords, updated_at: "" }
      : null;
  }
  playbackProgressPositionVersion = Math.max(
    playbackProgressPositionVersion + 1,
    Date.now() * 1000,
  );
  const positionVersion = playbackProgressPositionVersion;
  const job = { failed: false };
  job.save = async () => {
    const result = await getSprechlyApi().saveLibraryPlaybackProgress(snapshot.slug, {
      createdAt: snapshot.createdAt,
      wordIndex: snapshot.wordIndex,
      totalWords: snapshot.totalWords,
      positionVersion,
      keepalive,
    }).catch(() => null);
    if (unsavedPlaybackPositions.get(snapshot.slug) !== job) return true;
    if (result?.ok) {
      unsavedPlaybackPositions.delete(snapshot.slug);
      return true;
    }
    job.failed = true;
    if (lastPlaybackProgressKey === progressKey) lastPlaybackProgressKey = "";
    return false;
  };
  unsavedPlaybackPositions.set(snapshot.slug, job);
  if (keepalive) {
    // Send immediately on page hide, and let backup wait for both writes.
    const sent = job.save();
    playbackProgressSync = Promise.all([playbackProgressSync, sent]).then(([, ok]) => ok);
    return sent;
  }
  playbackProgressSync = playbackProgressSync.then(job.save);
  return playbackProgressSync;
}

async function flushPlaybackProgress() {
  void persistTimedPlaybackProgress();
  // Switching texts can leave a failed position behind. Retry with its original version.
  for (const job of unsavedPlaybackPositions.values()) {
    if (job.failed) playbackProgressSync = playbackProgressSync.then(job.save);
  }
  await playbackProgressSync;
  return !unsavedPlaybackPositions.size;
}

function scheduleTimedPlaybackProgressSave() {
  if (!state.speech.playing || playbackProgressSaveTimer !== null || !timedPlaybackProgressSnapshot()) {
    return;
  }
  playbackProgressSaveTimer = window.setTimeout(() => {
    playbackProgressSaveTimer = null;
    void persistTimedPlaybackProgress();
  }, PLAYBACK_PROGRESS_SAVE_INTERVAL_MS);
}

function practiceModeSwitchBlockedByRecording() {
  return Boolean(state.mediaRecorder)
    || Boolean(state.currentRecordingChunks.length)
    || Boolean(state.recordedTurns.length)
    || Boolean(state.sessionRecordingBlob)
    || Boolean(state.sessionRecordingUrl)
    || Boolean(state.sessionRecordingSegments.length)
    || Boolean(state.sessionRecordingMode)
    || speechRecordingActive()
    || speechRecordingDraftAvailable()
    || speechRecordingReviewReady();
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

function resolvePracticeLineIndex(lines, { lineId = 0, index = 0 } = {}) {
  if (!Array.isArray(lines) || !lines.length) {
    return 0;
  }

  const requestedLineId = Math.max(0, Number(lineId) || 0);
  if (requestedLineId) {
    const lineIndex = lines.findIndex((line) => (
      Math.max(0, Number(line?.id) || 0) === requestedLineId
    ));
    if (lineIndex >= 0) {
      return lineIndex;
    }
  }

  const requestedIndex = Number(index);
  if (!Number.isFinite(requestedIndex)) {
    return 0;
  }
  return Math.min(Math.max(0, Math.trunc(requestedIndex)), lines.length - 1);
}

function rememberAudioPracticeLineState(item = currentPracticeSourceItem(), index = state.currentIndex) {
  const itemSlug = String(item?.slug || "").trim();
  if (!itemSlug || !Array.isArray(item?.lines) || !item.lines.length) {
    state.audioPracticeLineState = {
      slug: "",
      lineId: 0,
      index: 0,
    };
    return;
  }

  const lineIndex = resolvePracticeLineIndex(item.lines, { index });
  const line = item.lines[lineIndex] || null;
  state.audioPracticeLineState = {
    slug: itemSlug,
    lineId: Math.max(0, Number(line?.id) || 0),
    index: lineIndex,
  };
}

function rememberedAudioPracticeLineStateForItem(item) {
  const itemSlug = String(item?.slug || "").trim();
  if (!itemSlug || state.audioPracticeLineState.slug !== itemSlug) {
    return null;
  }
  return state.audioPracticeLineState;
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

  const previouslyFocused = document.activeElement;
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
    // Only hand focus back if the temporary textarea still holds it.
    const restoreFocus = document.activeElement === input;
    input.remove();
    if (restoreFocus && previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) {
      previouslyFocused.focus({ preventScroll: true });
    }
  }
}

function buildSpeechMeaningPrompt({ word = "", surfaceWord = "", context = "" } = {}) {
  return speechMeaningHelpers.buildSpeechMeaningPrompt({ word, surfaceWord, context });
}

function recordedTurnForLineIndex(lineIndex) {
  return state.recordedTurns.find((turn) => turn.lineIndex === lineIndex) || null;
}

function transcriptPreviewVisible() {
  return !currentSessionIsSpeech() || state.vocab.mode !== "vocab";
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

function lineAudioPreviewPlaying(lineIndex) {
  return state.previewAudioMode === "line-audio"
    && state.previewAudioLineIndex === lineIndex;
}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

function supportsAppInfoDialogElement() {
  return supportsDialogElement(appInfoDialog);
}

function supportsCreateChoiceDialogElement() {
  return supportsDialogElement(createChoiceDialog);
}

function supportsPracticeModeSwitchDialogElement() {
  return supportsDialogElement(practiceModeSwitchDialog);
}

function supportsGenerateAudioDialogElement() {
  return supportsDialogElement(generateAudioDialog);
}

const GENERATE_AUDIO_DIALOG_TEXT = "This text has no audio yet.";
const GENERATE_AUDIO_RECORDING_LOSS_TEXT = "Any unsaved recording will be lost.";
const GENERATE_AUDIO_PROVIDER_LOCAL = "thorsten_libretranslate";
const GENERATE_AUDIO_PROVIDER_OPENAI = "openai";

function vocabBackendUnavailableMessage() {
  if (state.serverStatus?.unreachable) {
    return sprechlyApi.NETWORK_ERROR_MESSAGE;
  }
  return "";
}

function vocabBackendBlocked() {
  return Boolean(vocabBackendUnavailableMessage());
}

function vocabReviewAudioAutoplayReady() {
  if (state.vocabReviewAudioAutoplayEnabled === false) {
    return false;
  }
  if (state.serverStatus?.vocab_review_audio_ready === true || cardVoiceSetting.voice()) {
    return true;
  }

  // Installed since the page loaded: the server plays cards with any ready voice.
  return (state.localProvider?.status?.voices || []).some(voice => voice?.ready);
}

const statsDashboardRefs = {
  statsError,
  statsEmpty,
  statsYearSelect,
  totalSpeakingValue,
  todaySpeakingValue,
  yesterdaySpeakingValue,
  weeklySpeakingValue,
  monthlySpeakingValue,
  yearlySpeakingValue,
  todayPeriodMeta,
  yesterdayPeriodMeta,
  monthlyChartLabel,
  yearlyChartLabel,
  currentStreakValue,
  longestStreakValue,
  currentStreakNote,
  weeklyPeriodMeta,
  monthlyPeriodMeta,
  yearlyPeriodMeta,
  statsPreviousMonthButton,
  statsNextMonthButton,
  heatmapSubtitle,
  monthlyBarChart,
  yearlyBarChart,
  statsHeatmapMonthLabels,
  statsHeatmap,
};

const statsDashboardController = createStatsDashboardController({
  state,
  api: getSprechlyApi(),
  refs: statsDashboardRefs,
  normalizeUiText,
});

const tagebuchController = createTagebuchController({
  state,
  api: getSprechlyApi(),
  refs: {
    tagebuchPanel,
    tagebuchEntryList,
    tagebuchEntryListEmpty,
    tagebuchEntryInput,
    tagebuchCopyPromptButton,
    tagebuchResponseInput,
    tagebuchFlip,
    tagebuchWriteFace,
    tagebuchResponseFace,
    tagebuchShowResponseButton,
    tagebuchEditTextButton,
    tagebuchBackToWritingButton,
    tagebuchApplyResponseButton,
    tagebuchReview,
    tagebuchCorrectedTab,
    tagebuchBetterTab,
    tagebuchSpeakButton,
    tagebuchSpeakVoiceMenu,
    tagebuchVoiceDialog,
    tagebuchVoiceDialogStatus,
    cancelTagebuchVoiceButton,
    confirmTagebuchVoiceButton,
    tagebuchCorrectedPreview,
    tagebuchNotesPreview,
    tagebuchNotesPane,
    tagebuchNewEntryButton,
    tagebuchToggleEntriesButton,
    tagebuchSearchInput,
    tagebuchWeekDays,
    tagebuchDeleteButton,
    tagebuchStatus,
    tagebuchSaveState,
    tagebuchAskChatgptButton,
    tagebuchError,
    deleteTagebuchDialog,
    deleteTagebuchDialogText,
    cancelDeleteTagebuchButton,
    confirmDeleteTagebuchButton,
  },
  writeClipboardText,
  renderMarkdownPreview,
  openInSpeechMode: openTagebuchSpeechItem,
  playVoiceSample,
  stopVoiceSample: stopVoicePreview,
  onEntryDeleted: closeDeletedTagebuchSpeechItem,
  unsavedPracticeWork,
});

const speakingController = createSpeakingController({
  root: document,
  api: sprechlyApi,
  toWav: recordingToWav,
  callbacks: {
    aiReady: () => Boolean(state.serverStatus?.ai_ready) && state.serverStatus?.local_app_request !== false,
    audioUrl: (url) => playableUrl(url, sprechlyApi.fetchBlob),
    copyText: writeClipboardText,
    ensureMicrophone: ensureMicStream,
    logSpeakingTime: (seconds) => void logSpeakingWindow(seconds, { freeSpeaking: true }),
    openDownloads: (opener) => openSettingsTab("downloads", opener),
    recognitionReady: () => Boolean(state.localProvider.status?.recognition?.model),
    releaseMicrophone: releaseMicStream,
    renderMarkdown: renderMarkdownPreview,
    setScreenAwake: (awake) => screenWakeLock.setRunning(awake),
  },
});

// A Tagebuch text spoken by a local voice opens in speech mode the same way
// a library text does, though it is never listed in the library.
async function openTagebuchSpeechItem(item) {
  if (!await confirmOpeningAnotherText()) return;
  const speechItem = normalizeSavedPreviewItem(item);
  loadItemIntoPractice(speechItem, { sessionType: "speech" });
  await activateTab("practice", { focus: true });
}

// Deleting a day deletes its audio, so a practice still playing it is
// closed the way a deleted library text is.
function closeDeletedTagebuchSpeechItem(date) {
  if (date && state.currentItem?.tagebuch_date === date) {
    resetLoadedPracticeItem("This writing was deleted.");
  }
}

async function refreshTagebuchEntries(options = {}) {
  await tagebuchController.refreshEntries(options);
}

function setStatsError(message = "") {
  statsDashboardController.setError(message);
}

function renderStatsSummary() {
  statsDashboardController.renderSummary();
  renderDailyGoalHeaderProgress();
}

async function refreshStatsSummary(options = {}) {
  await statsDashboardController.refreshSummary(options);
  renderDailyGoalHeaderProgress();
}

function todaySpeakingSecondsFromSummary(summary = state.statsSummary) {
  const todayKey = statsDashboardController.statsDateKey();
  const relativeToday = summary?.relative_days?.today;
  const todayBucket = relativeToday?.date === todayKey
    ? relativeToday
    : summary?.periods?.week?.days?.find((day) => day?.date === todayKey)
    || null;
  return Math.max(0, Math.round(Number(todayBucket?.speaking_seconds) || 0));
}

function statsYesterdayDateKey() {
  const date = new Date();
  return statsDashboardController.statsDateKey(new Date(date.getFullYear(), date.getMonth(), date.getDate() - 1));
}

// A summary loaded before midnight still calls yesterday "today", so look
// the day up by date wherever it appears.
function yesterdaySpeakingSecondsFromSummary(summary = state.statsSummary) {
  const yesterdayKey = statsYesterdayDateKey();
  const bucket = [summary?.relative_days?.yesterday, summary?.relative_days?.today]
    .find((day) => day?.date === yesterdayKey)
    || summary?.periods?.week?.days?.find((day) => day?.date === yesterdayKey)
    || null;
  return Math.max(0, Math.round(Number(bucket?.speaking_seconds) || 0));
}

function statsCarryOverActiveAt(wallMs = Date.now()) {
  return carryOverWindowActiveAt(wallMs, state.goalCarryOverEnabled);
}

function dailyGoalThresholdSecondsFromSummary(summary = state.statsSummary) {
  return Math.max(1, Math.round(Number(summary?.streaks?.threshold_seconds) || (DEFAULT_STREAK_GOAL_MINUTES * 60)));
}

function setStatsSummaryDailyGoalThreshold(thresholdSeconds) {
  const normalizedThresholdSeconds = dailyGoalThresholdSecondsFromSummary({
    streaks: { threshold_seconds: thresholdSeconds },
  });
  if (!state.statsSummary || typeof state.statsSummary !== "object") {
    return normalizedThresholdSeconds;
  }
  if (!state.statsSummary.streaks || typeof state.statsSummary.streaks !== "object") {
    state.statsSummary.streaks = {};
  }

  state.statsSummary.streaks.threshold_seconds = normalizedThresholdSeconds;
  return normalizedThresholdSeconds;
}

function formatDailyGoalDuration(seconds) {
  const totalSeconds = Math.max(0, Math.round(Number(seconds) || 0));
  if (totalSeconds <= 0) {
    return "0m";
  }
  if (totalSeconds < 60) {
    return `${totalSeconds}s`;
  }

  const minutes = Math.floor(totalSeconds / 60);
  const remainder = totalSeconds % 60;
  if (!remainder) {
    return `${minutes}m`;
  }
  return `${minutes}m ${remainder}s`;
}

function setDailyGoalHeaderProgressPath() {
  if (!(dailyGoalProgressSvg instanceof SVGElement) || !(dailyGoalProgressPath instanceof SVGPathElement)) {
    return;
  }

  const headerStyle = window.getComputedStyle(appHeader);
  const progressWidth = Number.parseFloat(headerStyle.getPropertyValue("--daily-goal-progress-width")) || 2;
  // The SVG starts inside the border. Align the stroke's outer edge with the header.
  const border = Number.parseFloat(headerStyle.borderTopWidth) || 0;
  const inset = progressWidth / 2 - border;
  const svgStyle = window.getComputedStyle(dailyGoalProgressSvg);
  const width = Number.parseFloat(svgStyle.width);
  const height = Number.parseFloat(svgStyle.height);
  const right = width - inset;
  const bottom = height - inset;
  const radius = Math.max(0, Math.min(
    Number.parseFloat(headerStyle.borderTopLeftRadius) - progressWidth / 2,
    width / 2 - inset,
    height / 2 - inset,
  ));
  const arc = `A ${radius} ${radius} 0 0 1`;
  const pathData = [
    `M ${inset} ${height / 2}`,
    `V ${inset + radius} ${arc} ${inset + radius} ${inset}`,
    `H ${right - radius} ${arc} ${right} ${inset + radius}`,
    `V ${bottom - radius} ${arc} ${right - radius} ${bottom}`,
    `H ${inset + radius} ${arc} ${inset} ${bottom - radius}`,
    "Z",
  ].join(" ");

  dailyGoalProgressPath.setAttribute("d", pathData);
  dailyGoalProgressPath.setAttribute("pathLength", "1");
  dailyGoalProgressPath.style.strokeWidth = `${progressWidth}px`;
}

// A refreshed summary can already include any number of outstanding writes.
function projectedSpeakingSeconds(date, saved) {
  return Math.max(saved, pendingSpeakingByDate.get(date)?.total || 0);
}

function trackPendingSpeaking(date, saved, seconds) {
  if (!seconds) return;
  const pending = pendingSpeakingByDate.get(date) || { count: 0 };
  pending.total = projectedSpeakingSeconds(date, saved) + seconds;
  pending.count++;
  pendingSpeakingByDate.set(date, pending);
  return (failed) => {
    if (failed) pending.total -= seconds;
    pending.count--;
    if (!pending.count) pendingSpeakingByDate.delete(date);
  };
}

function liveSpeechStatsSeconds(todayKey, inWindow) {
  if (state.listeningModeEnabled || !currentSessionIsSpeech()) return { plain: 0, carry: 0 };
  const unlogged = state.speechStatsUnloggedByDate;
  let plain = unlogged[todayKey] || 0;
  let carry = unlogged[statsCreditKey(todayKey, true)] || 0;
  if (state.speechStatsStartedAt && state.speechStatsStartedDate === todayKey) {
    const elapsed = Math.max(0, speechStatsNow() - state.speechStatsStartedAt);
    const start = state.speechStatsStartedWallMs;
    // The animation frame can run before the 01:00 rollover timer.
    if (inWindow) carry += elapsed;
    else if (statsCarryOverActiveAt(start)) {
      const before = elapsed * (nextSpeechStatsBoundaryMs(start) - start) / (speechStatsWallNow() - start);
      carry += before;
      plain += elapsed - before;
    } else plain += elapsed;
  }
  // Each credit key is logged in whole seconds independently.
  return {
    plain: inWindow ? Math.floor(plain / 1000) : plain / 1000,
    carry: inWindow ? carry / 1000 : Math.floor(carry / 1000),
  };
}

function renderDailyGoalHeaderProgress() {
  if (!(appHeader instanceof HTMLElement)) {
    return;
  }

  const todayKey = statsDashboardController.statsDateKey();
  const yesterdayKey = statsYesterdayDateKey();
  const savedToday = todaySpeakingSecondsFromSummary();
  const savedYesterday = yesterdaySpeakingSecondsFromSummary();
  const projectedToday = projectedSpeakingSeconds(todayKey, savedToday);
  const yesterdaySeconds = projectedSpeakingSeconds(yesterdayKey, savedYesterday)
    + Math.floor(unloggedSpeechStatsMs(yesterdayKey) / 1000);
  const inWindow = statsCarryOverActiveAt();
  const repeat = practicePlaybackController.repeatSpeakingSeconds();
  const { plain, carry } = liveSpeechStatsSeconds(todayKey, inWindow);
  const newSeconds = plain + carry + repeat;
  const carrySeconds = carry + (inWindow ? repeat : 0);
  const thresholdSeconds = dailyGoalThresholdSecondsFromSummary();
  const { seconds: todaySeconds, finishingYesterday } = dailyGoalHeaderProgress({
    todaySeconds: projectedToday,
    yesterdaySeconds,
    thresholdSeconds,
    newSeconds,
    carrySeconds,
    carryOverActive: inWindow && (newSeconds > 0 || state.statsSummaryLoaded),
  });

  // One window can finish yesterday and already show today's remaining seconds.
  const completedYesterday = savedYesterday < thresholdSeconds
    && yesterdaySeconds + carrySeconds >= thresholdSeconds;
  const completedToday = !finishingYesterday && savedToday < thresholdSeconds && todaySeconds >= thresholdSeconds;
  const goalDate = completedToday ? todayKey : completedYesterday ? yesterdayKey : "";
  if (state.statsSummaryLoaded && goalDate > lastCompletedGoalDate) {
    lastCompletedGoalDate = goalDate;
    celebrate("goal");
    state.goalFillDate = goalDate;
    if (state.dailyGoalProgressEnabled) {
      animateFeedback(dailyGoalProgressSvg.querySelector(".daily-goal-sweep"), [
        { strokeDashoffset: "0", opacity: 0 },
        { strokeDashoffset: "-0.15", opacity: 1, offset: 0.15 },
        { strokeDashoffset: "-0.85", opacity: 1, offset: 0.85 },
        { strokeDashoffset: "-1", opacity: 0 },
      ], 750);
    }
  }
  if (!state.dailyGoalProgressEnabled) return;

  const goalLabel = finishingYesterday ? "Finishing yesterday's goal" : "Today's goal";
  const progressRatio = Math.min(1, todaySeconds / thresholdSeconds);
  const progressText = `${goalLabel}: ${formatDailyGoalDuration(todaySeconds)} of ${formatDailyGoalDuration(thresholdSeconds)}`;
  appHeader.style.setProperty("--daily-goal-progress-ratio", progressRatio.toFixed(4));
  setDailyGoalHeaderProgressPath();
  appHeader.classList.toggle("has-daily-goal-progress", todaySeconds > 0);
  appHeader.classList.toggle("daily-goal-complete", progressRatio >= 1);
  appHeader.title = progressRatio >= 1 ? `${progressText} complete` : progressText;
  appHeader.setAttribute("aria-label", progressRatio >= 1
    ? `Sprechly navigation. ${progressText} complete.`
    : `Sprechly navigation. ${progressText}.`);
}

// The header changes meaning when the carry-over window opens or closes,
// even while nothing else is happening, so redraw it at those moments.
function scheduleCarryOverBoundaryRender() {
  if (carryOverBoundaryTimer !== null) {
    window.clearTimeout(carryOverBoundaryTimer);
    carryOverBoundaryTimer = null;
  }
  if (!state.goalCarryOverEnabled) {
    return;
  }

  const nowMs = Date.now();
  const delayMs = Math.max(0, nextStatsCreditBoundaryMs(nowMs, true) - nowMs) + 50;
  carryOverBoundaryTimer = window.setTimeout(() => {
    carryOverBoundaryTimer = null;
    renderDailyGoalHeaderProgress();
    scheduleCarryOverBoundaryRender();
  }, delayMs);
}

function scheduleDailyGoalHeaderProgressFrame() {
  if (dailyGoalHeaderProgressFrame !== null) {
    return;
  }

  const update = () => {
    dailyGoalHeaderProgressFrame = null;
    renderDailyGoalHeaderProgress();
    if (
      (currentSessionIsSpeech() && state.speech.playing && state.speechStatsStartedAt)
      || (state.repeatWindowResolve && !state.listeningModeEnabled)
    ) {
      scheduleDailyGoalHeaderProgressFrame();
    }
  };
  dailyGoalHeaderProgressFrame = state.dailyGoalProgressEnabled
    ? window.requestAnimationFrame(update)
    : window.setTimeout(update, 250);
}

function initializeDailyGoalHeaderProgress() {
  renderDailyGoalHeaderProgress();
  scheduleCarryOverBoundaryRender();
  if (!(appHeader instanceof HTMLElement)) {
    return;
  }

  if (typeof ResizeObserver !== "undefined") {
    dailyGoalHeaderResizeObserver = new ResizeObserver(() => {
      renderDailyGoalHeaderProgress();
    });
    dailyGoalHeaderResizeObserver.observe(appHeader);
    return;
  }

  window.addEventListener("resize", renderDailyGoalHeaderProgress);
}

function applyDayBucketToLoadedStats(bucket, addedSeconds) {
  applyDayBucketToStatsSummary(state.statsSummary, bucket, {
    addedSeconds,
    todayKey: statsDashboardController.statsDateKey(),
    yesterdayKey: statsYesterdayDateKey(),
  });
}

let youtubeVideoController = null;
let speechEnglishPaneController = null;
let speechSpeakerNamesController = null;
let speechRoleController = null;

const speechPlaybackController = createSpeechPlaybackController({
  state,
  refs: {
    sentenceCard,
    endSpeechButton,
    speechAutoscrollButton,
    speechAudioToggleButton,
    speechPlayPauseButton,
    speechSpeedDecreaseButton,
    speechSpeedIncreaseButton,
    speechSpeedValue,
    speechPunctuationToggleButton,
    speechMeaningPauseToggleButton,
  },
  callbacks: {
    clearActiveVocabHelp,
    clearSpeechRecordingDraft,
    clearAudioListeners,
    currentLine,
    currentPracticeRecordingLabel,
    currentPracticeTitle,
    currentSessionIsSpeech,
    endSpeechPractice,
    finalizeSpeechTake,
    flushSpeechStatsTime,
    handleSpeechPlayPauseAction: handlePlayPauseAction,
    handleSpeechSourceAudioUnavailable: openGenerateAudioDialog,
    pauseSpeechVideoTurnRecording,
    persistSpeechPlaybackProgress: persistTimedPlaybackProgress,
    renderPracticeSidebar,
    renderSpeechControls,
    reviewSavedMeaningWord: activateSpeechMeaningWordElement,
    sessionRecordingPlaybackComplete,
    setBrandLogoSpeaking,
    setPhase,
    setRecordingStatus,
    setSessionStatus,
    speechDraftUsesVideo,
    speechRecordingActive,
    speechRecordingDraftAvailable,
    speechRecordingEnabled,
    speechRecordingReviewReady,
    speechRecordingStatusText,
    speechSourceAudioUnavailableActionAvailable: speechAudioGenerationAvailable,
    speechTakeFinalizing,
    speechWordNavigationBlocked,
    startSpeechStatsTimer,
    startSpeechTurnRecording,
    stopSpeechTurnRecording,
    stopVoicePreview,
    syncSpeechRecordingPreview,
    syncSpeechVideo: (options) => {
      applyAudioMuteState();
      youtubeVideoController?.syncPlayback(options);
      speechEnglishPaneController?.sync();
    },
    tokenizePracticeGerman,
    updateProgress,
  },
});

youtubeVideoController = createYouTubeVideoController({
  refs: sprechlyDomRefs,
  callbacks: {
    currentItem: currentPracticeSourceItem,
    currentSessionIsSpeech,
    speechMeaningActive,
    practiceVisible: () => state.activeTab === "practice",
    playbackSnapshot: () => speechPlaybackController.speechVideoPlaybackSnapshot(),
  },
});

const speechLayoutController = createSpeechLayoutController({
  refs: sprechlyDomRefs,
  callbacks: {
    currentSessionIsSpeech,
    currentItem: currentPracticeSourceItem,
    textIsLong: speechTextIsLong,
    onLayoutChange: schedulePracticeLayoutUpdate,
  },
});

speechSpeakerNamesController = createSpeechSpeakerNamesController({ refs: sprechlyDomRefs });
speechRoleController = createSpeechRoleController({
  refs: sprechlyDomRefs,
  callbacks: {
    currentItemKey: () => currentPracticeSourceItem()?.slug || "",
    currentTurns: () => (currentSessionIsSpeech() && currentLine()?.speech_conversation_turns) || [],
    audioAvailable: speechSourceAudioAvailable,
    onChange: applyAudioMuteState,
  },
});
speechEnglishPaneController = createSpeechEnglishPaneController({
  refs: sprechlyDomRefs,
  callbacks: {
    currentSessionIsSpeech,
    currentItem: currentPracticeSourceItem,
    speechWordIndex: () => state.speech.wordIndex,
    speechLineEnglish: () => speechPlaybackController.speechSourceLineEnglish(),
    apiKeyPresent: () => Boolean(state.serverStatus?.ai_ready),
    aiProvider: () => state.serverStatus?.ai_provider,
    translateEnglish: (slug, progressId, provider) => getSprechlyApi().translateLibraryItemEnglish(slug, progressId, provider),
    getProgress: (progressId) => getSprechlyApi().getLibraryTextCreateProgress(progressId),
    onItemUpdated: (item) => applyUpdatedSavedItem(item, { rerenderPractice: false }),
    onLayoutChange: schedulePracticeLayoutUpdate,
    slideLayout: (change) => slidePracticeReading(change),
  },
});

function renderSpeechEnglishPane() {
  speechEnglishPaneController?.render();
}

const speechCheckpointController = createSpeechCheckpointController({
  refs: {
    sentenceCard,
    speechCheckpointButton,
  },
  callbacks: {
    currentCheckpointSlug: () => String(currentPracticeSourceItem()?.slug || "").trim(),
    currentSessionIsSpeech,
    jumpToWord: async (wordIndex) => {
      await pausePlaybackForVocabLookup();
      moveSpeechCursorToWord(wordIndex);
      centerSpeechFocusWord({ behavior: "smooth", force: true });
    },
    speechWordCount: () => speechWordCount(),
    speechWordElements: () => speechPlaybackController.speechWordElements(),
    announce: (text) => flashSpeechStatus(text),
  },
});

const speechShortcutHandler = createSpeechShortcutHandler({
  callbacks: {
    speechSessionActive: () => practiceTabIsVisible() && currentSessionIsSpeech(),
    speechTextLoaded: () => currentLines().length > 0,
    currentWordIndex: () => state.speech.wordIndex,
    speechWordCount: () => speechWordCount(),
    toggleSpeechMark: () => speechMeaningsController.toggleSpeechMark(),
    toggleCheckpointAtWord: (wordIndex) => speechCheckpointController.toggleAtLineOfWord(wordIndex),
    toggleEnglish: () => {
      if (speechEnglishPaneController.toggleVisibility({ fromKey: true })) {
        return true;
      }
      // An imported transcript without English yet: say how to make it, since E never starts a translation.
      if (speechEnglishPaneController.englishMissing()) {
        flashSpeechStatus("No English yet. Use Show English in the controls.");
        return true;
      }
      return false;
    },
    expansionAvailable: () => practiceTabIsVisible() && Boolean(practiceExpansionMode()),
    toggleExpansion: () => setPracticeExpansion(!practiceExpansionActive()),
  },
});

const speechRecordingController = createSpeechRecordingController({
  state,
  media: {
    audioBufferToWavBlob,
    mergeAudioBuffers,
    trimAudioBuffer,
  },
  refs: {
    speechRecordingPreviewCard,
    speechRecordingToggleButton,
    speechRecordingPreviewToggleButton,
    speechRecordingPreviewVideo,
  },
  callbacks: {
    clearSavedSessionRecordingArtifacts,
    confirmDiscardRecording,
    currentSessionIsSpeech,
    currentPracticeRecordingLabel,
    ensureCaptureStream,
    finalizeSessionRecording,
    releaseMicStream,
    renderSpeechControls,
    setRecordingIndicator,
    setRecordingStatus,
    speechMeaningActive,
    speechPlaybackComplete,
    speechPlaybackStarting,
    speechTakeFinalizing,
    speechWordCount,
    startTurnRecording,
    stopTurnRecording,
  },
  recordingLineIndex: SPEECH_RECORDING_LINE_INDEX,
});

const wordCheckController = createWordCheckController({
  state,
  refs: {
    panel: wordCheckPanel,
    title: wordCheckTitle,
    sentence: wordCheckSentence,
    heard: wordCheckHeard,
    heardText: wordCheckHeardText,
    timeHint: wordCheckTimeHint,
    againButton: wordCheckAgainButton,
    toggleButton: wordCheckToggleButton,
    toggleNote: wordCheckToggleNote,
  },
  api: sprechlyApi,
  toWav: recordingToWav,
  callbacks: {
    canDownload: () => !onPhone(),
    openDownloads: (opener) => openSettingsTab("downloads", opener),
    repeatLine: (index) => playLineLoopAt(index),
    setRecordingEnabled,
  },
});

const practicePlaybackController = createPracticePlaybackController({
  state,
  refs: {
    rateInput,
    pauseInput,
    sentenceCard,
    sessionRecordingVideo,
  },
  callbacks: {
    abortCompletedSessionRevision,
    checkWords: wordCheckController.check,
    checksWords: wordCheckController.active,
    clearActiveVocabHelp,
    clearAudioListeners,
    clearSessionRecordingState,
    clearSessionPlaybackTimer,
    clearSessionRecordingVideoListeners,
    clearTurnProgress,
    clearWordHighlight,
    completeCompletedSessionRevision,
    currentLines,
    currentPracticeRecordingLabel,
    currentSessionIsSpeech,
    currentSessionRecordingSegmentIndex,
    finalizeSessionRecording,
    focusLine,
    logSpeakingWindow,
    pauseSessionRecordingPlayback,
    pauseSpeechWordPlayback,
    resetStatsSessionTracking,
    resumeSessionRecordingPlayback,
    scrollActiveTranscriptLine,
    seekSessionRecordingSegment,
    setCompletedSessionRevision,
    setPhase,
    setRecordingStatus,
    setSentenceCard,
    setSessionStatus,
    setBrandLogoSpeaking,
    startTurnProgress,
    startTurnRecording,
    startSpeechWordPlayback,
    stopTurnRecording,
    stopVoicePreview,
    transportReadyStatus,
    updateTransportControls,
    updateTransportMetadata,
  },
});

function clearRepeatWindowWait() {
  return practicePlaybackController.clearRepeatWindowWait();
}

function hasActiveRepeatWindow() {
  return practicePlaybackController.hasActiveRepeatWindow();
}

async function interruptCurrentLoop(options = {}) {
  await practicePlaybackController.interruptCurrentLoop(options);
}

function stopAudioPlayback() {
  practicePlaybackController.stopAudioPlayback();
}

async function runRepeatWindowForLine(index, line, loopId, phaseText, options = {}) {
  return practicePlaybackController.runRepeatWindowForLine(index, line, loopId, phaseText, options);
}

async function playLineAudio(line, options = {}) {
  await practicePlaybackController.playLineAudio(line, options);
}

async function completeSession() {
  await practicePlaybackController.completeSession();
}

async function runLineLoop(index) {
  await practicePlaybackController.runLineLoop(index);
}

async function playLineLoopAt(index, options = {}) {
  await practicePlaybackController.playLineLoopAt(index, options);
}

async function restartSessionFromBeginning() {
  if (practiceModeSwitchBlockedByRecording() && !await confirmDiscardRecording("Restart session?", restartButton)) return;
  await practicePlaybackController.restartSessionFromBeginning();
}

async function pauseCurrentSession() {
  await practicePlaybackController.pauseCurrentSession();
}

async function endCurrentSession() {
  await practicePlaybackController.endCurrentSession();
}

async function handlePreviousAction() {
  await practicePlaybackController.handlePreviousAction();
}

async function handlePlayPauseAction() {
  await practicePlaybackController.handlePlayPauseAction();
}

async function handleNextAction() {
  await practicePlaybackController.handleNextAction();
}

const practiceGrammarController = createPracticeGrammarController({
  state,
  refs: sprechlyDomRefs,
  api: getSprechlyApi(),
  callbacks: {
    currentLine,
    currentLines,
    pausePlaybackForGrammarDialog,
    refreshTranscriptIfVisible,
    setSentenceCardFromLine,
  },
  preferences: {
    GRAMMAR_HINTS_MAIN_STORAGE_KEY,
    GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY,
    NOUN_LINE_SHAPES_STORAGE_KEY,
    persistBooleanPreference,
  },
});

function grammarHintsForLine(line) {
  return practiceGrammarController.grammarHintsForLine(line);
}

function resetGrammarDictionaryState(options = {}) {
  practiceGrammarController.resetGrammarDictionaryState(options);
}

function closeGrammarLegendDialog(options = {}) {
  practiceGrammarController.closeGrammarLegendDialog(options);
}

function lookupGrammarHintsForLines(lines, options = {}) {
  return practiceGrammarController.lookupGrammarHintsForLines(lines, options);
}

const practiceNotesController = createPracticeNotesController({
  state,
  refs: {
    clearNoteDialog,
    clearNoteDialogStatus,
    cancelClearNoteButton,
    confirmClearNoteButton,
    copySentenceButton,
    copySentencePromptButton,
    openNotesButton,
    backToControlsButton,
    notesEditModeButton,
    notesPreviewModeButton,
    notesEditorField,
    notesTextarea,
    notesPreviewSection,
    notesPreview,
    notesStatus,
    notesActions,
    saveNoteButton,
    clearNoteButton,
  },
  api: getSprechlyApi(),
  callbacks: {
    applyUpdatedLineNoteItem,
    clearActiveVocabHelp,
    currentLine,
    currentLines,
    normalizeUiText,
    renderMarkdownPreview,
    renderPracticeSidebar,
    setPracticeSidebarMode,
    setSpeechMeaningViewMode,
    vocabMeaningActive,
    speechMeaningActive,
    writeClipboardText,
  },
});

function currentLineNoteMarkdown() {
  return practiceNotesController.currentLineNoteMarkdown();
}

function currentLineDisplayNoteMarkdown() {
  return practiceNotesController.currentLineDisplayNoteMarkdown();
}

function clearPracticeDrafts() {
  practiceNotesController.clearAllNotesDrafts();
  state.vocab.meaningDrafts.clear();
}

function syncNotesDraftForCurrentLine(options = {}) {
  practiceNotesController.syncNotesDraftForCurrentLine(options);
}

function renderPracticeNotes() {
  practiceNotesController.renderPracticeNotes();
}

function renderClearNoteDialog() {
  practiceNotesController.renderClearNoteDialog();
}

function closeClearNoteDialog(options = {}) {
  practiceNotesController.closeClearNoteDialog(options);
}

const navigationController = createNavigationController({
  state,
  refs: {
    setupTabButton,
    practiceTabButton,
    speakingTabButton,
    vocabTabButton,
    statsTabButton,
    tagebuchTabButton,
    setupTabPanel,
    practiceTabPanel,
    speakingTabPanel,
    vocabTabPanel,
    statsTabPanel,
    tagebuchTabPanel,
    practiceEmptyState,
    practiceLayout,
    practicePanel,
  },
  callbacks: {
    onTabChange: () => {
      vocabSourceController.cancel();
      state.statsPulseToday = state.activeTab === "stats";
      if (state.activeTab === "stats" && !state.statsNeedsRefresh) statsDashboardController.watchHeatmap();
      speechLayoutController.render();
      youtubeVideoController.render();
      if (state.activeTab === "vocab" && !state.vocabDeck.needsRefresh) {
        if (vocabCardList.hasChildNodes()) vocabDeckRenderer.renderDueLabels();
        else vocabDeckRenderer.renderCardList();
      }
    },
    cancelCompareSourceAudioPlayback,
    currentLines,
    currentPracticeTitle,
    currentSessionIsSpeech,
    enterSpeaking: speakingController.enter,
    hasActiveRepeatWindow,
    interruptCurrentLoop,
    leaveSpeaking: speakingController.leave,
    pauseSessionRecordingPlayback,
    pauseSpeechWordPlayback,
    speechPlaybackStarting,
    refreshStatsSummary,
    refreshTagebuchEntries,
    refreshVocabDeckData,
    schedulePracticeLayoutUpdate,
    scheduleSavedLibraryLayoutUpdate,
    scheduleSpeakingPanelLayoutUpdate,
    scheduleStatsPanelLayoutUpdate,
    scheduleTagebuchPanelLayoutUpdate,
    scheduleVocabDeckLayoutUpdate,
    setPhase,
    setSessionStatus,
    stopVocabReviewAudio,
    stopVoicePreview,
    updateTransportControls,
    updateTransportMetadata,
  },
});

const {
  activateTab,
  handleTabNavigationKey,
  pauseActivePractice,
  practiceTabIsVisible,
  setActiveTab,
  setupTabIsVisible,
  speakingTabIsVisible,
  statsTabIsVisible,
  syncTabUi,
  tagebuchTabIsVisible,
  vocabTabIsVisible,
} = navigationController;

let librarySpeechCreateController = null;
let libraryYoutubeCreateController = null;
let libraryEasyGermanCreateController = null;
let libraryAiCreateController = null;

function syncSpeechComposer() {
  if (librarySpeechCreateController) {
    librarySpeechCreateController.syncSpeechComposer();
  }
}

function syncYouTubeComposer() {
  if (libraryYoutubeCreateController) {
    libraryYoutubeCreateController.syncYouTubeComposer();
  }
}

function syncEasyGermanComposer() {
  if (libraryEasyGermanCreateController) {
    libraryEasyGermanCreateController.syncEasyGermanComposer();
  }
}

function syncAiComposer() {
  if (libraryAiCreateController) {
    libraryAiCreateController.syncAiComposer();
  }
}

const libraryTagCallbacks = {
  syncSpeechComposer,
  syncYouTubeComposer,
  syncEasyGermanComposer,
};

const libraryTagsController = createLibraryTagsController({
  state,
  refs: {
    tagsList,
    tagSuggestions,
    tagsInput,
    addTagButton,
    speechTagsList,
    speechTagSuggestions,
    speechTagsInput,
    speechAddTagButton,
    youtubeTagsList,
    youtubeTagSuggestions,
    youtubeTagsInput,
    youtubeAddTagButton,
    easyGermanTagsList,
    easyGermanTagSuggestions,
    easyGermanTagsInput,
    easyGermanAddTagButton,
    savedPreviewTagsList,
    savedPreviewTagSuggestions,
    savedPreviewTagsInput,
    savedPreviewAddTagButton,
  },
  callbacks: libraryTagCallbacks,
});

const {
  addTagToEditor,
  buildLibraryTagCatalog,
  canonicalizeLibraryTags,
  legacyLibraryTagFromItem,
  libraryTagKey,
  normalizeLibraryTags,
  removeTagFromEditor,
  renderTagEditor,
  renderTagSuggestions,
  bindTagSuggestions,
  setCreateTags,
  setSpeechTags,
  setYouTubeTags,
  setEasyGermanTags,
  syncTagAddButtonState,
  tagEditorValues,
} = libraryTagsController;

const savedLibraryController = createSavedLibraryController({
  state,
  refs: {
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
  },
  api: getSprechlyApi(),
  callbacks: {
    addTagToEditor,
    buildLibraryTagCatalog,
    canonicalizeLibraryTags,
    legacyLibraryTagFromItem,
    libraryTagKey,
    loadItemIntoPractice: openLibraryPractice,
    normalizeLibraryTags,
    normalizePracticeLines,
    normalizeSourceText,
    normalizeUiText,
    removeTagFromEditor,
    renderTagEditor,
    resetLoadedPracticeItem,
    unsavedPracticeWork,
    scheduleSavedLibraryLayoutUpdate,
    setActiveTab,
    setCreateTags,
    sourceLinkHref,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues,
  },
});

const {
  clearSavedPreview,
  currentSavedLibrarySelection,
  normalizeSavedPreviewItem,
  renderDeleteSavedDialog,
  renderSavedLibraryList,
  renderSavedPreview,
  refreshLibrary,
  setSavedPreviewEditTags: savedLibrarySetSavedPreviewEditTags,
  setSavedPreviewItem,
  updateSavedLibraryItemMeta,
} = savedLibraryController;

libraryTagCallbacks.setSavedPreviewEditTags = savedLibrarySetSavedPreviewEditTags;

const libraryCreateController = createLibraryCreateController({
  state,
  refs: {
    savedLibraryCreateView,
    titleInput,
    createProviderLabel,
    createVoiceField,
    voiceSelect,
    localProviderSetupPanel,
    localProviderSetupTitle,
    localProviderSetupStatus,
    downloadThorstenVoiceButton,
    localProviderSetupProgress,
    localProviderSetupProgressFill,
    localProviderSetupProgressLabel,
    createConversationPanel,
    conversationToggle,
    conversationDetails,
    secondaryVoiceField,
    secondaryVoiceSelect,
    conversationSpeakerList,
    addConversationSpeakerButton,
    conversationHelpText,
    tagsList,
    tagsInput,
    addTagButton,
    sourceInput,
    createPromptField,
    promptInput,
    textInput,
    createTextCharCount,
    createPreviewPanel,
    createPreviewSummary,
    createPreviewUndoButton,
    createPreviewStatus,
    createPreviewList,
    previewLinesButton,
    saveTextButton,
    createAudioProgress,
    createAudioProgressFill,
    createAudioProgressLabel,
  },
  api: getSprechlyApi(),
  callbacks: {
    addTagToEditor,
    enhanceVoiceSelect: (select) => enhanceSelects(document, [select]),
    loadItemIntoPractice: openLibraryPractice,
    normalizeSavedPreviewItem,
    normalizeSourceText,
    onLocalProviderStatus: () => {
      wordCheckController.renderToggle();
      speakingController.refresh();
      cardVoiceSetting.render(state.serverStatus, state.localProvider.status);
    },
    refreshLibrary,
    removeTagFromEditor,
    renderSavedLibraryList,
    renderTagSuggestions,
    scheduleSavedLibraryLayoutUpdate,
    setActiveTab,
    setCreateTags,
    setSavedPreviewItem,
    setSetupView,
    setSourceStatus,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues,
  },
});

const {
  clearCreatePreviewDebounce,
  renderCreatePreview,
  syncConversationCreateState,
  syncCreateButtonState,
} = libraryCreateController;

librarySpeechCreateController = createLibrarySpeechCreateController({
  state,
  refs: {
    speechTitleInput,
    speechSourceInput,
    speechConversationToggle,
    speechConversationDetails,
    speechConversationHelpText,
    speechTagsList,
    speechTagsInput,
    speechAddTagButton,
    speechTextInput,
    startSpeechButton,
    speechStatus,
  },
  api: getSprechlyApi(),
  callbacks: {
    addTagToEditor,
    currentSessionIsSpeech,
    loadItemIntoPractice: openLibraryPractice,
    normalizeSavedPreviewItem,
    normalizeSourceText,
    normalizeUiText,
    refreshLibrary,
    removeTagFromEditor,
    renderPracticeSidebar,
    renderSavedLibraryList,
    renderTagEditor,
    setActiveTab,
    setSavedPreviewItem,
    setSetupView,
    setSpeechTags,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues,
  },
});

libraryYoutubeCreateController = createLibraryYoutubeCreateController({
  state,
  refs: {
    youtubeTitleInput,
    youtubeUrlInput,
    youtubeDownloadVideoSelect,
    youtubeTagsList,
    youtubeTagsInput,
    youtubeAddTagButton,
    startYoutubeImportButton,
    youtubeImportProgress,
    youtubeImportProgressFill,
    youtubeImportProgressLabel,
    youtubeImportStatus,
  },
  api: getSprechlyApi(),
  callbacks: {
    addTagToEditor,
    loadItemIntoPractice: openLibraryPractice,
    normalizeSavedPreviewItem,
    normalizeUiText,
    refreshLibrary,
    removeTagFromEditor,
    renderSavedLibraryList,
    renderTagEditor,
    setActiveTab,
    setSavedPreviewItem,
    setSetupView,
    setYouTubeTags,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues,
  },
});

libraryEasyGermanCreateController = createLibraryEasyGermanCreateController({
  state,
  refs: {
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
  },
  api: getSprechlyApi(),
  callbacks: {
    addTagToEditor,
    loadItemIntoPractice: openLibraryPractice,
    normalizeSavedPreviewItem,
    normalizeUiText,
    refreshLibrary,
    removeTagFromEditor,
    renderSavedLibraryList,
    renderTagEditor,
    setActiveTab,
    setEasyGermanTags,
    setSavedPreviewItem,
    setSetupView,
    syncSetupViewButtons,
    syncTagAddButtonState,
    tagEditorValues,
  },
});

libraryAiCreateController = createLibraryAiCreateController({
  state,
  refs: {
    chooseAiTextButton,
    aiDescriptionInput,
    aiAudioLocal,
    aiAudioOpenAi,
    aiAudioNone,
    aiAudioLocalHint,
    aiAudioLocalRetryButton,
    aiAudioOpenAiHint,
    aiAudioNotice,
    startAiTextButton,
    aiTextProgress,
    aiTextProgressFill,
    aiTextProgressLabel,
    aiTextStatus,
  },
  api: getSprechlyApi(),
  callbacks: {
    loadItemIntoPractice: openLibraryPractice,
    normalizeSavedPreviewItem,
    normalizeUiText,
    refreshLibrary,
    renderSavedLibraryList,
    setActiveTab,
    setSavedPreviewItem,
    setSetupView,
    syncSetupViewButtons,
  },
});

function sessionUsesCompletedLayout() {
  return state.sessionStatus === "ended" || state.completedSessionRevision;
}

// One button: on means dark. Its icon follows the theme in CSS.
function syncThemeUi() {
  if (themeToggleButton instanceof HTMLButtonElement) {
    const dark = state.theme === "dark";
    themeToggleButton.setAttribute("aria-checked", dark ? "true" : "false");
    themeToggleButton.title = dark ? "Switch to light theme" : "Switch to dark theme";
  }
}

function applyTheme(theme, { persist = true } = {}) {
  const nextTheme = normalizeTheme(theme);
  state.theme = nextTheme;
  document.documentElement.dataset.theme = nextTheme;
  syncThemeUi();

  if (persist) {
    persistThemePreference(nextTheme);
  }

  scheduleAppLayoutUpdate();
}

function currentFullscreenElement() {
  return document.fullscreenElement || document.webkitFullscreenElement || null;
}

function fullscreenEnabled() {
  const canRequestFullscreen = Boolean(
    document.documentElement.requestFullscreen
      || document.documentElement.webkitRequestFullscreen,
  );
  const fullscreenAllowed = document.fullscreenEnabled !== false
    && document.webkitFullscreenEnabled !== false;
  return Boolean(
    canRequestFullscreen
      && fullscreenAllowed,
  );
}

function formatFullscreenClockTime(date) {
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${hours}:${minutes}`;
}

function stopAppFullscreenClock() {
  if (appFullscreenClockTimer !== null) {
    window.clearTimeout(appFullscreenClockTimer);
    appFullscreenClockTimer = null;
  }
}

function syncAppFullscreenClock(active) {
  if (!(appFullscreenClock instanceof HTMLElement)) {
    return;
  }

  stopAppFullscreenClock();
  appFullscreenClock.hidden = !active;
  if (!active) {
    return;
  }

  const now = new Date();
  const time = formatFullscreenClockTime(now);
  appFullscreenClock.textContent = time;
  appFullscreenClock.dateTime = time;
  appFullscreenClock.setAttribute("aria-label", `Current time ${time}`);

  const millisecondsUntilNextMinute = 60_000
    - ((now.getSeconds() * 1000) + now.getMilliseconds());
  appFullscreenClockTimer = window.setTimeout(() => {
    syncAppFullscreenClock(Boolean(currentFullscreenElement()));
  }, millisecondsUntilNextMinute + 25);
}

function syncAppFullscreenUi() {
  if (!(appFullscreenButton instanceof HTMLButtonElement)) {
    return;
  }

  const active = Boolean(currentFullscreenElement());
  const enabled = fullscreenEnabled();
  const label = !enabled && !active
    ? "Full screen unavailable"
    : active ? "Remove full screen" : "Enter full screen";
  appFullscreenButton.dataset.fullscreenActive = active ? "true" : "false";
  appFullscreenButton.setAttribute("aria-label", label);
  appFullscreenButton.setAttribute("aria-pressed", active ? "true" : "false");
  appFullscreenButton.title = enabled || active ? `${label} (F)` : label;
  appFullscreenButton.disabled = !enabled && !active;
  syncAppFullscreenClock(active);
}

async function requestAppFullscreen() {
  const fullscreenTarget = document.documentElement;
  if (fullscreenTarget.requestFullscreen) {
    await fullscreenTarget.requestFullscreen();
    return;
  }
  if (fullscreenTarget.webkitRequestFullscreen) {
    fullscreenTarget.webkitRequestFullscreen();
  }
}

async function exitAppFullscreen() {
  if (document.exitFullscreen) {
    await document.exitFullscreen();
    return;
  }
  if (document.webkitExitFullscreen) {
    document.webkitExitFullscreen();
  }
}

async function toggleAppFullscreen() {
  if (!fullscreenEnabled() && !currentFullscreenElement()) {
    syncAppFullscreenUi();
    return;
  }

  try {
    if (currentFullscreenElement()) {
      await exitAppFullscreen();
    } else {
      await requestAppFullscreen();
    }
  } catch (_error) {
    // Some browsers reject requests outside a trusted user gesture or in restricted embeds.
  } finally {
    syncAppFullscreenUi();
    scheduleAppLayoutUpdate();
  }
}

function scheduleAppLayoutUpdate() {
  schedulePracticeLayoutUpdate();
  scheduleSavedLibraryLayoutUpdate();
  scheduleVocabDeckLayoutUpdate();
  scheduleStatsPanelLayoutUpdate();
  scheduleSpeakingPanelLayoutUpdate();
  scheduleTagebuchPanelLayoutUpdate();
  renderDailyGoalHeaderProgress();
}

function appShellZoomFactor() {
  if (!(appShell instanceof HTMLElement)) {
    return 1;
  }

  const zoom = Number.parseFloat(
    window.getComputedStyle(appShell).getPropertyValue("--app-shell-zoom"),
  );
  return Number.isFinite(zoom) && zoom > 0 ? zoom : 1;
}

function availableViewportHeightInAppShellPx(anchorTop, bottomGap = 0, extraHeight = 0) {
  const zoom = appShellZoomFactor();
  return Math.max(
    1,
    Math.floor(((window.innerHeight - anchorTop - (bottomGap * zoom)) / zoom) + extraHeight),
  );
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

  // In a narrow window the card grows with the text.
  if (currentSessionIsSpeech() || !savedLibraryUsesTwoColumnLayout()) {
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
  const emptyPanel = practiceEmptyState instanceof HTMLElement ? practiceEmptyState : null;
  const panel = emptyPanel && !emptyPanel.hidden
    ? emptyPanel
    : (practicePanel instanceof HTMLElement ? practicePanel : null);
  const layout = practiceLayout instanceof HTMLElement ? practiceLayout : null;

  if (!panel || !layout) {
    return;
  }

  if (!practiceTabIsVisible() || panel.hidden) {
    layout.style.height = "";
    panel.style.height = "";
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const anchorTop = panel.getBoundingClientRect().top;
  const availableHeight = availableViewportHeightInAppShellPx(anchorTop, bottomGap);

  // Resize the end spacer with the panel to avoid a second layout during autoscroll.
  // Manual scrolling needs the existing spacer to keep the last line in place.
  const speechCopy = speechAutoscrollEnabled() ? sentenceCard.querySelector(".sentence-card-copy") : null;
  const endSpace = Number.parseFloat(speechCopy?.style.paddingBottom);
  const grown = availableHeight - Number.parseFloat(panel.style.height);
  if (endSpace && grown) {
    speechCopy.style.paddingBottom = `${Math.max(0, endSpace + grown)}px`;
  }

  layout.style.height = "";
  panel.style.height = `${availableHeight}px`;
  if (panel === emptyPanel) {
    return;
  }
  fitSentenceCardText();
  syncSpeechFullscreenUi();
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

function savedPanelBlockEndInsetPx() {
  const savedPanel = savedBrowserLayout instanceof HTMLElement
    ? savedBrowserLayout.closest(".saved-panel")
    : null;
  if (!(savedPanel instanceof HTMLElement)) {
    return 0;
  }

  const styles = window.getComputedStyle(savedPanel);
  return (Number.parseFloat(styles.paddingBottom) || 0)
    + (Number.parseFloat(styles.borderBottomWidth) || 0);
}

function syncSetupViewButtons() {
  const previewEditLocked = state.setupView === "library"
    && (state.savedPreviewEdit.editing || state.savedPreviewEdit.saving);
  const youtubeLoading = Boolean(state.youtubeImport.loading);
  const easyGermanLoading = Boolean(state.easyGermanImport.loading);
  const aiTextLoading = Boolean(state.aiText.loading);
  if (showCreateTextButton instanceof HTMLButtonElement) {
    showCreateTextButton.disabled = state.creatingText || previewEditLocked || state.speech.loading
      || youtubeLoading || easyGermanLoading || aiTextLoading;
  }
  if (showSpeechModeButton instanceof HTMLButtonElement) {
    showSpeechModeButton.disabled = previewEditLocked || state.speech.loading || youtubeLoading || easyGermanLoading
      || aiTextLoading;
  }

  if (showLibraryButton instanceof HTMLButtonElement) {
    showLibraryButton.disabled = state.creatingText;
  }
  if (showLibraryFromSpeechButton instanceof HTMLButtonElement) {
    showLibraryFromSpeechButton.disabled = state.speech.loading;
  }
  if (showLibraryFromYoutubeButton instanceof HTMLButtonElement) {
    showLibraryFromYoutubeButton.disabled = youtubeLoading;
  }
  if (showLibraryFromEasyGermanButton instanceof HTMLButtonElement) {
    showLibraryFromEasyGermanButton.disabled = easyGermanLoading;
  }
  if (showLibraryFromAiButton instanceof HTMLButtonElement) {
    showLibraryFromAiButton.disabled = aiTextLoading;
  }
  // Generating audio opens a create screen, so it waits for a running job too.
  speechPlaybackController.syncSpeechAudioToggle();
}

function renderSetupView() {
  const createViewVisible = state.setupView === "create";
  const speechViewVisible = state.setupView === "speech";
  const youtubeViewVisible = state.setupView === "youtube";
  const easyGermanViewVisible = state.setupView === "easy-german";
  const aiViewVisible = state.setupView === "ai";

  if (savedLibraryBrowserView instanceof HTMLElement) {
    savedLibraryBrowserView.hidden = createViewVisible || speechViewVisible || youtubeViewVisible
      || easyGermanViewVisible || aiViewVisible;
  }

  if (savedLibraryCreateView instanceof HTMLElement) {
    savedLibraryCreateView.hidden = !createViewVisible;
  }
  if (savedLibrarySpeechView instanceof HTMLElement) {
    savedLibrarySpeechView.hidden = !speechViewVisible;
  }
  if (savedLibraryYoutubeView instanceof HTMLElement) {
    savedLibraryYoutubeView.hidden = !youtubeViewVisible;
  }
  if (savedLibraryEasyGermanView instanceof HTMLElement) {
    savedLibraryEasyGermanView.hidden = !easyGermanViewVisible;
  }
  if (savedLibraryAiView instanceof HTMLElement) {
    savedLibraryAiView.hidden = !aiViewVisible;
  }

  syncSpeechComposer();
  syncYouTubeComposer();
  syncEasyGermanComposer();
  syncAiComposer();
  syncSetupViewButtons();
  scheduleSavedLibraryLayoutUpdate();
}

const SETUP_VIEWS = new Set(["library", "create", "speech", "youtube", "easy-german", "ai"]);

function setSetupView(nextView, { focus = false } = {}) {
  const normalizedView = SETUP_VIEWS.has(nextView) ? nextView : "library";
  const viewChanged = state.setupView !== normalizedView;
  state.setupView = normalizedView;

  if (viewChanged) {
    renderSetupView();
    // A create form's body and columns scroll on their own: open it at the
    // top again.
    document.querySelectorAll(
      ".saved-create-view:not([hidden]) > .saved-create-layout, "
        + ".saved-create-view:not([hidden]) > .saved-create-layout > :is(.saved-create-main, .saved-create-sidebar)",
    ).forEach((scroller) => {
      scroller.scrollTop = 0;
    });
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

    if (normalizedView === "youtube") {
      youtubeTitleInput?.focus();
      return;
    }

    if (normalizedView === "easy-german") {
      easyGermanAudioInput?.focus();
      return;
    }

    if (normalizedView === "ai") {
      aiDescriptionInput?.focus();
      return;
    }

    savedSearchInput.focus();
  });
}

function focusCreateChoiceDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (
      chooseThorstenLibreButton instanceof HTMLButtonElement
      && !chooseThorstenLibreButton.disabled
    ) {
      chooseThorstenLibreButton.focus();
    }
  });
}

function appInfoLogoReducedMotion() {
  return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
}

function appInfoLogoClamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function appInfoLogoTargets() {
  if (appInfoLogoTargetCache) {
    return appInfoLogoTargetCache;
  }

  const logo = appInfoDialog?.querySelector(".app-info-dialog-logo");
  if (!(logo instanceof Element)) {
    return [];
  }

  appInfoLogoTargetCache = APP_INFO_LOGO_BARS
    .map(([selector, amp, phase]) => {
      const rect = logo.querySelector(selector);
      if (!(rect instanceof Element)) {
        return null;
      }

      return {
        rect,
        amp,
        phase,
      };
    })
    .filter(Boolean);

  return appInfoLogoTargetCache;
}

function resetAppInfoLogoAnimation() {
  for (const target of appInfoLogoTargets()) {
    target.rect.style.transform = "";
  }
}

function appInfoLogoSpeechLevel(t, amp, phase) {
  const level = 1
    + amp * APP_INFO_LOGO_INTENSITY * Math.sin(4.5 * t + phase)
    + amp * APP_INFO_LOGO_INTENSITY * 0.40 * Math.sin(10.0 * t + phase * 1.7);

  return appInfoLogoClamp(level, 0.78, 1.26);
}

function animateAppInfoLogo(timestamp) {
  if (!state.appInfoDialog.open || appInfoLogoReducedMotion()) {
    appInfoLogoFrame = null;
    resetAppInfoLogoAnimation();
    return;
  }

  if (!appInfoLogoStartTime) {
    appInfoLogoStartTime = timestamp;
  }

  const elapsed = (timestamp - appInfoLogoStartTime) / 1000;
  const t = (elapsed / APP_INFO_LOGO_SPEED_SECONDS) * Math.PI * 2;

  for (const target of appInfoLogoTargets()) {
    const level = appInfoLogoSpeechLevel(t, target.amp, target.phase);
    target.rect.style.transform = `scaleY(${level.toFixed(4)})`;
  }

  appInfoLogoFrame = window.requestAnimationFrame(animateAppInfoLogo);
}

function startAppInfoLogoAnimation() {
  if (appInfoLogoFrame !== null) {
    window.cancelAnimationFrame(appInfoLogoFrame);
  }

  appInfoLogoStartTime = 0;
  resetAppInfoLogoAnimation();

  if (appInfoLogoReducedMotion()) {
    appInfoLogoFrame = null;
    return;
  }

  appInfoLogoFrame = window.requestAnimationFrame(animateAppInfoLogo);
}

function stopAppInfoLogoAnimation() {
  if (appInfoLogoFrame !== null) {
    window.cancelAnimationFrame(appInfoLogoFrame);
    appInfoLogoFrame = null;
  }

  appInfoLogoStartTime = 0;
  resetAppInfoLogoAnimation();
}

function clampStreakGoalMinutes(value) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue)) {
    return DEFAULT_STREAK_GOAL_MINUTES;
  }

  const steppedValue = Math.round(numericValue / STREAK_GOAL_MINUTES_STEP) * STREAK_GOAL_MINUTES_STEP;
  return Math.min(STREAK_GOAL_MINUTES_MAX, Math.max(STREAK_GOAL_MINUTES_MIN, steppedValue));
}

function streakGoalMinutesFromSummary(summary = state.statsSummary) {
  const thresholdSeconds = Number(summary?.streaks?.threshold_seconds) || (DEFAULT_STREAK_GOAL_MINUTES * 60);
  return clampStreakGoalMinutes(Math.round(thresholdSeconds / 60));
}

function setAppInfoStreakGoalStatus(message = "") {
  if (!appInfoStreakGoalStatus) {
    return;
  }

  appInfoStreakGoalStatus.textContent = message;
  appInfoStreakGoalStatus.hidden = !message;
}

function renderAppInfoStreakGoalControls() {
  const goalLoaded = Boolean(state.statsSummaryLoaded);
  const goalMinutes = streakGoalMinutesFromSummary();
  if (appInfoStreakGoalValue) {
    appInfoStreakGoalValue.textContent = goalLoaded ? `${goalMinutes} min` : "Loading";
  }

  if (appInfoStreakGoalDecreaseButton instanceof HTMLButtonElement) {
    appInfoStreakGoalDecreaseButton.disabled = !goalLoaded
      || appInfoStreakGoalPending
      || goalMinutes <= STREAK_GOAL_MINUTES_MIN;
  }
  if (appInfoStreakGoalIncreaseButton instanceof HTMLButtonElement) {
    appInfoStreakGoalIncreaseButton.disabled = !goalLoaded
      || appInfoStreakGoalPending
      || goalMinutes >= STREAK_GOAL_MINUTES_MAX;
  }
}

function renderAppInfoDailyGoalProgressControl() {
  if (!(appInfoDailyGoalProgressToggle instanceof HTMLButtonElement)) {
    return;
  }

  const enabled = state.dailyGoalProgressEnabled !== false;
  appInfoDailyGoalProgressToggle.textContent = enabled ? "On" : "Off";
  appInfoDailyGoalProgressToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
}

function renderListeningModeControl() {
  const enabled = state.listeningModeEnabled;
  for (const toggle of listeningModeToggles) {
    if (toggle.classList.contains("switch")) {
      toggle.textContent = enabled ? "On" : "Off";
    } else {
      toggle.title = enabled
        ? "Listening mode on · Resume speaking-time tracking"
        : "Listening mode · Pause speaking-time tracking";
    }
    toggle.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  if (practiceTabListeningModeIcon instanceof HTMLElement) {
    practiceTabListeningModeIcon.hidden = !enabled;
  }
  if (timePausedNote instanceof HTMLElement) {
    timePausedNote.hidden = !enabled;
  }
  if (practiceTabButton instanceof HTMLButtonElement) {
    if (enabled) {
      practiceTabButton.setAttribute("aria-label", "Practice. Listening mode on; time is not tracked.");
      practiceTabButton.title = "Listening mode on · Time not tracked";
    } else {
      practiceTabButton.removeAttribute("aria-label");
      practiceTabButton.removeAttribute("title");
    }
  }
}

function setListeningModeEnabled(enabled, { persist = true } = {}) {
  const nextEnabled = Boolean(enabled);
  if (nextEnabled === state.listeningModeEnabled) {
    renderListeningModeControl();
    return;
  }

  if (nextEnabled) {
    flushSpeechStatsTime();
  }
  practicePlaybackController.setListeningMode(nextEnabled);
  if (persist) {
    persistBooleanPreference(LISTENING_MODE_STORAGE_KEY, nextEnabled);
  }
  if (!nextEnabled && currentSessionIsSpeech() && state.speech.playing) {
    startSpeechStatsTimer();
  }
  if (!nextEnabled && state.repeatWindowResolve) {
    scheduleDailyGoalHeaderProgressFrame();
  }
  renderListeningModeControl();
  renderDailyGoalHeaderProgress();
}

function renderGoalCarryOverControl() {
  if (!(appInfoGoalCarryOverToggle instanceof HTMLButtonElement)) {
    return;
  }

  const enabled = Boolean(state.goalCarryOverEnabled);
  appInfoGoalCarryOverToggle.textContent = enabled ? "On" : "Off";
  appInfoGoalCarryOverToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
}

function setGoalCarryOverEnabled(enabled, { persist = true } = {}) {
  const nextEnabled = Boolean(enabled);
  if (nextEnabled !== state.goalCarryOverEnabled) {
    // Log running speech time under the old rule before switching.
    flushSpeechStatsTime();
    state.goalCarryOverEnabled = nextEnabled;
    if (persist) {
      persistBooleanPreference(GOAL_CARRY_OVER_STORAGE_KEY, nextEnabled);
    }
    if (currentSessionIsSpeech() && state.speech.playing) {
      startSpeechStatsTimer();
    }
  }
  renderGoalCarryOverControl();
  renderDailyGoalHeaderProgress();
  scheduleCarryOverBoundaryRender();
}

function setDailyGoalProgressEnabled(enabled, { persist = true } = {}) {
  state.dailyGoalProgressEnabled = Boolean(enabled);
  if (persist) {
    persistBooleanPreference(DAILY_GOAL_PROGRESS_STORAGE_KEY, state.dailyGoalProgressEnabled);
  }
  renderAppInfoDailyGoalProgressControl();
  if (state.dailyGoalProgressEnabled) {
    renderDailyGoalHeaderProgress();
    scheduleDailyGoalHeaderProgressFrame();
  } else {
    appHeader.classList.remove("has-daily-goal-progress", "daily-goal-complete");
    appHeader.removeAttribute("title");
    appHeader.removeAttribute("aria-label");
  }
}

// True once a deck read has landed and the day it counted for is still
// the day we are in. Deliberately not state.vocabDeck.needsRefresh: that
// flag is raised by deletes and by every search keystroke, at moments
// when the summary in hand is perfectly fresh, and reading it here used
// to blank the indicators for the rest of the session.
function vocabDeckSummaryIsCurrent() {
  return Boolean(state.vocabDeck.summaryDay)
    && state.vocabDeck.summaryDay === vocabLocalDayKey();
}

function renderVocabTabIndicators() {
  const review = vocabReviewNotificationState(
    state.vocabDeck.summary,
    state.vocabReviewNotificationsEnabled !== false,
  );
  // An error means the last read failed and a blocked backend means it
  // never ran - in both cases a zero count is only zero because nothing
  // has been counted, which is no reason to nag.
  const deckReady = vocabDeckSummaryIsCurrent()
    && !state.vocabDeck.error
    && !vocabBackendBlocked();
  const dailyWord = vocabDailyWordNotificationState(state.vocabDeck.summary, { deckReady });

  renderVocabTabReviewCount(review);
  renderVocabTabDailyWordWarning(dailyWord);
  renderVocabTabDescription(review, dailyWord);
}

function renderVocabTabReviewCount(notification) {
  if (!(vocabTabReviewCount instanceof HTMLElement)) {
    return;
  }

  const previous = vocabTabReviewCount.textContent;
  vocabTabReviewCount.hidden = !notification.show;
  if (previous === notification.badgeText) return;
  vocabTabReviewCount.textContent = notification.badgeText;
  if (notification.show && Number(previous) > notification.due) {
    const digit = document.createElement("span");
    digit.textContent = notification.badgeText;
    digit.dataset.previous = previous;
    vocabTabReviewCount.replaceChildren(digit);
    animateFeedback(digit, [{ translate: "0 -100%" }, { translate: "0 0" }], 200);
  }
}

function renderVocabTabDailyWordWarning(notification) {
  if (!(vocabTabDailyWordWarning instanceof HTMLElement)) {
    return;
  }

  // The sign is decoration only - it is aria-hidden, and its wording
  // reaches assistive tech through the button's own label below.
  vocabTabDailyWordWarning.hidden = !notification.show;
}

// An aria-label on the button replaces whatever its children would have
// contributed to the accessible name, so anything the badge or the
// warning sign is saying has to be spelled out here or it is announced
// nowhere at all.
function renderVocabTabDescription(review, dailyWord) {
  if (!(vocabTabButton instanceof HTMLButtonElement)) {
    return;
  }

  const notes = [];
  if (dailyWord.show) {
    notes.push(dailyWord.ariaLabel);
  }
  if (review.show) {
    notes.push(review.title);
  }

  vocabTabButton.setAttribute("aria-label", ["Vocab", ...notes].join(", "));
  if (notes.length) {
    vocabTabButton.title = notes.join(" \u00b7 ");
  } else {
    vocabTabButton.removeAttribute("title");
  }
}

function renderAppInfoVocabReviewNotificationsControl() {
  if (!(appInfoVocabReviewNotificationsToggle instanceof HTMLButtonElement)) {
    return;
  }

  const enabled = state.vocabReviewNotificationsEnabled !== false;
  appInfoVocabReviewNotificationsToggle.textContent = enabled ? "On" : "Off";
  appInfoVocabReviewNotificationsToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
}

function setVocabReviewNotificationsEnabled(enabled, { persist = true } = {}) {
  state.vocabReviewNotificationsEnabled = Boolean(enabled);
  if (persist) {
    persistBooleanPreference(VOCAB_REVIEW_NOTIFICATIONS_STORAGE_KEY, state.vocabReviewNotificationsEnabled);
  }
  renderAppInfoVocabReviewNotificationsControl();
  renderVocabTabIndicators();
}

function renderVocabReviewAudioAutoplayControl() {
  if (!(appInfoVocabReviewAudioAutoplayToggle instanceof HTMLButtonElement)) {
    return;
  }

  const enabled = state.vocabReviewAudioAutoplayEnabled !== false;
  appInfoVocabReviewAudioAutoplayToggle.setAttribute("aria-pressed", enabled ? "true" : "false");
  appInfoVocabReviewAudioAutoplayToggle.title = enabled ? "Audio autoplay on" : "Audio autoplay off";
}

function setVocabReviewAudioAutoplayEnabled(enabled, { persist = true } = {}) {
  state.vocabReviewAudioAutoplayEnabled = Boolean(enabled);
  if (persist) {
    persistBooleanPreference(VOCAB_REVIEW_AUDIO_AUTOPLAY_STORAGE_KEY, state.vocabReviewAudioAutoplayEnabled);
  }
  renderVocabReviewAudioAutoplayControl();
}

function renderAppInfoScrollSensitivityControl() {
  const sensitivity = normalizeSpeechScrollSensitivity(state.speech.scrollSensitivity);
  state.speech.scrollSensitivity = sensitivity;

  if (appInfoScrollSensitivityInput instanceof HTMLInputElement) {
    appInfoScrollSensitivityInput.min = String(SPEECH_SCROLL_SENSITIVITY_MIN);
    appInfoScrollSensitivityInput.max = String(SPEECH_SCROLL_SENSITIVITY_MAX);
    appInfoScrollSensitivityInput.step = String(SPEECH_SCROLL_SENSITIVITY_STEP);
    appInfoScrollSensitivityInput.value = String(sensitivity);
    appInfoScrollSensitivityInput.setAttribute("aria-valuetext", formatSpeechScrollSensitivity(sensitivity));
    const range = SPEECH_SCROLL_SENSITIVITY_MAX - SPEECH_SCROLL_SENSITIVITY_MIN;
    const progress = range > 0
      ? ((sensitivity - SPEECH_SCROLL_SENSITIVITY_MIN) / range) * 100
      : 0;
    appInfoScrollSensitivityInput.style.setProperty("--app-info-range-progress", `${progress}%`);
  }
  if (appInfoScrollSensitivityValue) {
    appInfoScrollSensitivityValue.textContent = formatSpeechScrollSensitivity(sensitivity);
  }
}

function setSpeechScrollSensitivity(value, { persist = true } = {}) {
  const sensitivity = normalizeSpeechScrollSensitivity(value);
  state.speech.scrollSensitivity = sensitivity;
  if (persist) {
    persistNumberPreference(SPEECH_SCROLL_SENSITIVITY_STORAGE_KEY, sensitivity);
  }
  renderAppInfoScrollSensitivityControl();
}

async function adjustAppInfoStreakGoal(deltaMinutes) {
  if (appInfoStreakGoalPending || !state.statsSummaryLoaded) {
    return;
  }

  const currentGoalMinutes = streakGoalMinutesFromSummary();
  const nextGoalMinutes = clampStreakGoalMinutes(currentGoalMinutes + deltaMinutes);
  if (nextGoalMinutes === currentGoalMinutes) {
    return;
  }

  appInfoStreakGoalPending = true;
  setAppInfoStreakGoalStatus("");
  renderAppInfoStreakGoalControls();

  try {
    const payload = await getSprechlyApi().updateStatsStreakGoal(nextGoalMinutes);
    setStatsSummaryDailyGoalThreshold(payload?.threshold_seconds || (nextGoalMinutes * 60));
    renderDailyGoalHeaderProgress();
    renderAppInfoStreakGoalControls();
    await refreshStatsSummary({
      year: state.statsSelectedYear,
      month: state.statsSelectedMonth,
    });
  } catch (error) {
    setAppInfoStreakGoalStatus(error?.message || "Could not update streak goal.");
  } finally {
    appInfoStreakGoalPending = false;
    renderAppInfoStreakGoalControls();
  }
}

function closeAppInfoDialog({ restoreFocus = true } = {}) {
  const returnFocusTarget = restoreFocus ? state.appInfoDialog.returnFocus : null;
  state.appInfoDialog.open = false;
  state.appInfoDialog.returnFocus = null;
  stopAppInfoLogoAnimation();

  if (supportsAppInfoDialogElement() && appInfoDialog.open) {
    appInfoDialog.close();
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

function openSettingsTab(name, opener) {
  if (onPhone()) return;
  openAppInfoDialog();
  state.appInfoDialog.returnFocus = opener;
  settingsTabs.select(name, { focus: true });
}

function openAppInfoDialog() {
  void pauseActivePractice();
  void chatgptController.refresh();
  // Both key endpoints report both keys. Compare one snapshot before updating either card.
  void openAiKeyController.refresh();
  claudeModelSetting.render(state.serverStatus, { reload: true });
  // Land on the ChatGPT controls, for "… in Sprechly settings" prompts, when AI
  // is not ready on the first open or has stopped working since the last one.
  // Otherwise keep the last tab, so people who never connect are not redirected.
  const aiReady = state.serverStatus ? Boolean(state.serverStatus.ai_ready) : null;
  if (aiReady === false && appInfoDialogLastAiReady !== false) {
    settingsTabs.select("ai");
  }
  if (aiReady !== null) {
    appInfoDialogLastAiReady = aiReady;
  }
  aiOptionTabs.select(aiOptions(state.serverStatus).inUse || "chatgpt");
  state.appInfoDialog.open = true;
  state.appInfoDialog.returnFocus = appBrandButton instanceof HTMLButtonElement
    ? appBrandButton
    : null;
  setAppInfoStreakGoalStatus("");
  renderAppInfoStreakGoalControls();
  renderAppInfoDailyGoalProgressControl();
  renderGoalCarryOverControl();
  renderAppInfoVocabReviewNotificationsControl();
  renderAppInfoScrollSensitivityControl();

  if (!supportsAppInfoDialogElement()) {
    window.alert(
      "Sprechly\n\nSprechly is a shadowing app for better speaking, pronunciation, and fluency.\n\nCreate audio, follow translations, record yourself, track progress, and review vocabulary with spaced repetition.\n\nContact: manavt2000@gmail.com\nGitHub: https://github.com/manavthakkar/sprechly",
    );
    closeAppInfoDialog();
    return;
  }

  if (!appInfoDialog.open) {
    appInfoDialog.showModal();
    phoneAccess.refresh();
    // Otherwise the dialog focuses the first tab even when another is selected.
    appInfoDialog.querySelector('[role="tab"][aria-selected="true"]')?.focus();
    startAppInfoLogoAnimation();
    return;
  }

  startAppInfoLogoAnimation();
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
  if (
    state.creatingText
    || state.speech.loading
    || state.youtubeImport.loading
    || state.easyGermanImport.loading
    || state.aiText.loading
    || state.savedPreviewEdit.editing
    || state.savedPreviewEdit.saving
  ) {
    return;
  }

  state.createChoiceDialog.open = true;
  state.createChoiceDialog.returnFocus = showCreateTextButton instanceof HTMLButtonElement
    ? showCreateTextButton
    : null;

  if (!supportsCreateChoiceDialogElement()) {
    const speechOnly = window.confirm(
      "Create a text without audio? Press Cancel for OpenAI TTS.",
    );
    chooseCreateType(speechOnly ? "speech" : "create");
    return;
  }

  if (!createChoiceDialog.open) {
    createChoiceDialog.showModal();
    focusCreateChoiceDialogPrimaryAction();
    return;
  }

  focusCreateChoiceDialogPrimaryAction();
}

function chooseCreateType(setupView, options = {}) {
  closeCreateChoiceDialog({ restoreFocus: false });
  if (setupView === "create") {
    libraryCreateController.resetCreateTextComposer({
      provider: options.provider || "openai",
    });
  } else if (setupView === "youtube") {
    libraryYoutubeCreateController.resetYouTubeImportComposer();
  } else if (setupView === "easy-german") {
    libraryEasyGermanCreateController.resetEasyGermanImportComposer();
  } else if (setupView === "ai") {
    libraryAiCreateController.openAiComposer();
  }
  setSetupView(setupView, { focus: true });
}

function focusPracticeModeSwitchDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (
      cancelPracticeModeSwitchButton instanceof HTMLButtonElement
      && !cancelPracticeModeSwitchButton.disabled
    ) {
      cancelPracticeModeSwitchButton.focus();
    }
  });
}

function closePracticeModeSwitchDialog({ restoreFocus = true } = {}) {
  const returnFocusTarget = restoreFocus ? state.practiceModeSwitchDialog.returnFocus : null;
  state.practiceModeSwitchDialog.open = false;
  state.practiceModeSwitchDialog.returnFocus = null;

  if (supportsPracticeModeSwitchDialogElement() && practiceModeSwitchDialog.open) {
    practiceModeSwitchDialog.close();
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

function resolvePracticeModeSwitchDialog(confirmed, { restoreFocus = true } = {}) {
  const resolve = practiceModeSwitchDialogResolve;
  practiceModeSwitchDialogResolve = null;
  closePracticeModeSwitchDialog({ restoreFocus });
  if (resolve) {
    resolve(Boolean(confirmed));
  }
}

function confirmDiscardRecording(title, returnFocus) {
  return confirmPracticeLoss({
    title,
    text: "This will discard your current recording.",
    action: "Discard recording",
    returnFocus,
  });
}

function confirmPracticeModeSwitchLoss(lost) {
  return confirmPracticeLoss({
    title: currentSessionIsSpeech() ? "Switch to Repeat mode?" : "Switch to Speech mode?",
    text: `Switching modes will discard your ${lost}.`,
    action: "Switch",
    returnFocus: practiceModeSwitchButtons().find((button) => !button.hidden) || null,
  });
}

function unsavedPracticeWork() {
  const unsavedMeaning = (vocabMeaningActive() && speechMeaningHasSavableChange())
    || Array.from(state.vocab.meaningDrafts.values()).some(draft => draft.dirty);
  return [
    practiceModeSwitchBlockedByRecording() || speechTakeFinalizing() ? "recording" : "",
    unsavedMeaning ? "unsaved meaning" : "",
    state.notes.lineDrafts.size ? "unsaved notes" : "",
  ].filter(Boolean).join(" and ");
}

async function confirmOpeningAnotherText() {
  const lost = unsavedPracticeWork();
  return !lost || confirmPracticeLoss({
    title: "Open another text?",
    text: `Opening this text will discard your ${lost} in Practice.`,
    action: "Open",
    returnFocus: document.activeElement,
  });
}

function confirmPracticeLoss({ title, text, action, returnFocus }) {
  if (!supportsPracticeModeSwitchDialogElement()) {
    return Promise.resolve(
      window.confirm(`${text} Continue?`),
    );
  }

  if (state.practiceModeSwitchDialog.open) {
    focusPracticeModeSwitchDialogPrimaryAction();
    return Promise.resolve(false);
  }

  state.practiceModeSwitchDialog.open = true;
  state.practiceModeSwitchDialog.returnFocus = returnFocus;
  practiceModeSwitchDialogTitle.textContent = title;
  practiceModeSwitchDialogText.textContent = text;
  confirmPracticeModeSwitchButton.textContent = action;

  return new Promise((resolve) => {
    practiceModeSwitchDialogResolve = resolve;

    if (!practiceModeSwitchDialog.open) {
      practiceModeSwitchDialog.showModal();
      focusPracticeModeSwitchDialogPrimaryAction();
      return;
    }

    focusPracticeModeSwitchDialogPrimaryAction();
  });
}

function speechAudioGenerationTarget() {
  if (onPhone()) return null;
  const item = currentPracticeSourceItem();
  return speechAudioGenerationTargetFromItem(item, {
    apiKeyPresent: Boolean(state.serverStatus?.api_key_present),
    localProviderAvailable: Array.isArray(state.serverStatus?.thorsten_voice_options)
      && state.serverStatus.thorsten_voice_options.length > 0,
    creatingText: state.creatingText,
    currentSessionIsSpeech: currentSessionIsSpeech(),
    hasAudio: practiceItemHasAudio(item),
    recordingBlocked: practiceModeSwitchBlockedByRecording(),
    setupViewBusy: setupViewIsBusy(),
    speechTakeFinalizing: speechTakeFinalizing(),
  });
}

function speechAudioGenerationAvailable() {
  return Boolean(speechAudioGenerationTarget());
}

function focusGenerateAudioDialogPrimaryAction() {
  window.requestAnimationFrame(() => {
    if (
      confirmGenerateAudioButton instanceof HTMLButtonElement
      && !confirmGenerateAudioButton.disabled
    ) {
      confirmGenerateAudioButton.focus();
    }
  });
}

function closeGenerateAudioDialog({ restoreFocus = true } = {}) {
  const returnFocusTarget = restoreFocus ? state.generateAudioDialog.returnFocus : null;
  state.generateAudioDialog.open = false;
  state.generateAudioDialog.returnFocus = null;

  if (supportsGenerateAudioDialogElement() && generateAudioDialog.open) {
    generateAudioDialog.close();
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

function generateAudioProviderValue() {
  if (
    generateAudioLocalProvider instanceof HTMLInputElement
    && generateAudioLocalProvider.checked
  ) {
    return GENERATE_AUDIO_PROVIDER_LOCAL;
  }
  return GENERATE_AUDIO_PROVIDER_OPENAI;
}

function resetGenerateAudioProviderChoice() {
  if (generateAudioOpenAiProvider instanceof HTMLInputElement) {
    generateAudioOpenAiProvider.checked = false;
  }
  if (generateAudioLocalProvider instanceof HTMLInputElement) {
    generateAudioLocalProvider.checked = true;
  }
}

async function proceedGenerateAudioForSpeechText(provider = GENERATE_AUDIO_PROVIDER_OPENAI) {
  const item = speechAudioGenerationTarget();
  closeGenerateAudioDialog({ restoreFocus: false });
  if (!item) {
    return;
  }

  await activateTab("setup", { focus: false });
  libraryCreateController.prefillCreateFromSavedSpeechItem(item, { provider });
  setSetupView("create", { focus: true });
}

async function openGenerateAudioDialog() {
  if (!speechAudioGenerationAvailable()) {
    return;
  }
  const showRecordingLossWarning = practiceModeSwitchBlockedByRecording();

  if (!supportsGenerateAudioDialogElement()) {
    const confirmed = window.confirm(
      showRecordingLossWarning
        ? `${GENERATE_AUDIO_DIALOG_TEXT} Generate it now?\n\n${GENERATE_AUDIO_RECORDING_LOSS_TEXT}`
        : `${GENERATE_AUDIO_DIALOG_TEXT} Generate it now?`,
    );
    if (confirmed) {
      const useLocalProvider = window.confirm("Use Local TTS? Press Cancel for OpenAI TTS.");
      await proceedGenerateAudioForSpeechText(
        useLocalProvider ? GENERATE_AUDIO_PROVIDER_LOCAL : GENERATE_AUDIO_PROVIDER_OPENAI,
      );
    }
    return;
  }

  resetGenerateAudioProviderChoice();
  state.generateAudioDialog.open = true;
  state.generateAudioDialog.returnFocus = speechAudioToggleButton instanceof HTMLButtonElement
    ? speechAudioToggleButton
    : null;
  const generateAudioDialogText = document.getElementById("generateAudioDialogText");
  if (generateAudioDialogText instanceof HTMLElement) {
    generateAudioDialogText.textContent = GENERATE_AUDIO_DIALOG_TEXT;
  }
  const generateAudioWarningText = document.getElementById("generateAudioWarningText");
  if (generateAudioWarningText instanceof HTMLElement) {
    generateAudioWarningText.textContent = GENERATE_AUDIO_RECORDING_LOSS_TEXT;
    generateAudioWarningText.hidden = !showRecordingLossWarning;
  }

  if (!generateAudioDialog.open) {
    generateAudioDialog.showModal();
    focusGenerateAudioDialogPrimaryAction();
    return;
  }

  focusGenerateAudioDialogPrimaryAction();
}

function updateSavedLibraryLayoutHeight() {
  if (!(savedBrowserLayout instanceof HTMLElement)) {
    return;
  }

  const createViews = [
    savedLibraryCreateView,
    savedLibrarySpeechView,
    savedLibraryYoutubeView,
    savedLibraryEasyGermanView,
    savedLibraryAiView,
  ].filter((view) => view instanceof HTMLElement);
  const resetCreateViews = (except = null) => {
    createViews.forEach((view) => {
      if (view !== except) {
        view.style.height = "";
      }
    });
  };

  if (!setupTabIsVisible() || !savedLibraryUsesTwoColumnLayout()) {
    savedBrowserLayout.style.height = "";
    resetCreateViews();
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const savedPanelBlockEndInset = savedPanelBlockEndInsetPx();

  if (state.setupView !== "library") {
    // A create form fills the screen and scrolls inside the panel, so the
    // top bar stays in place however long the form grows. On a very short
    // window it keeps a usable height and the page scrolls instead.
    const activeView = createViews.find((view) => !view.hidden) || null;
    if (activeView) {
      const viewTop = activeView.getBoundingClientRect().top + window.scrollY;
      const availableHeight = availableViewportHeightInAppShellPx(
        viewTop,
        bottomGap,
        -savedPanelBlockEndInset,
      );
      activeView.style.height = `${Math.max(availableHeight, SAVED_CREATE_VIEW_MIN_HEIGHT_PX)}px`;
    }
    resetCreateViews(activeView);
    savedBrowserLayout.style.height = "";
    return;
  }

  resetCreateViews();

  const layoutTop = savedBrowserLayout.getBoundingClientRect().top;
  const availableHeight = availableViewportHeightInAppShellPx(
    layoutTop,
    bottomGap,
    -savedPanelBlockEndInset,
  );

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

function updateVocabDeckLayoutHeight() {
  const panel = vocabDeckPanel instanceof HTMLElement ? vocabDeckPanel : null;
  if (!panel) {
    return;
  }

  if (!vocabTabIsVisible()) {
    panel.style.height = "";
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const panelTop = panel.getBoundingClientRect().top;
  const availableHeight = availableViewportHeightInAppShellPx(panelTop, bottomGap);

  panel.style.height = `${availableHeight}px`;
}

function scheduleVocabDeckLayoutUpdate() {
  if (!(vocabDeckPanel instanceof HTMLElement)) {
    return;
  }

  if (vocabDeckLayoutFrame) {
    window.cancelAnimationFrame(vocabDeckLayoutFrame);
  }

  vocabDeckLayoutFrame = window.requestAnimationFrame(() => {
    vocabDeckLayoutFrame = null;
    updateVocabDeckLayoutHeight();
  });
}

function updateStatsPanelHeight() {
  const panel = statsPanel instanceof HTMLElement ? statsPanel : null;
  if (!panel) {
    return;
  }

  if (!statsTabIsVisible()) {
    panel.style.height = "";
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const panelTop = panel.getBoundingClientRect().top;
  const availableHeight = availableViewportHeightInAppShellPx(panelTop, bottomGap);

  panel.style.height = `${availableHeight}px`;
}

function scheduleStatsPanelLayoutUpdate() {
  if (!(statsPanel instanceof HTMLElement)) {
    return;
  }

  if (statsPanelLayoutFrame) {
    window.cancelAnimationFrame(statsPanelLayoutFrame);
  }

  statsPanelLayoutFrame = window.requestAnimationFrame(() => {
    statsPanelLayoutFrame = null;
    updateStatsPanelHeight();
  });
}

function scheduleSpeakingPanelLayoutUpdate() {
  if (speakingPanelLayoutFrame) {
    window.cancelAnimationFrame(speakingPanelLayoutFrame);
  }

  speakingPanelLayoutFrame = window.requestAnimationFrame(() => {
    speakingPanelLayoutFrame = null;
    fillPanelHeight(speakingPanel, speakingTabIsVisible());
  });
}

function updateTagebuchPanelHeight() {
  fillPanelHeight(tagebuchPanel instanceof HTMLElement ? tagebuchPanel : null, tagebuchTabIsVisible());
}

function fillPanelHeight(panel, visible) {
  if (!panel) {
    return;
  }

  if (!visible) {
    panel.style.height = "";
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const panelTop = panel.getBoundingClientRect().top;
  const availableHeight = availableViewportHeightInAppShellPx(panelTop, bottomGap);

  panel.style.height = `${availableHeight}px`;
}

function scheduleTagebuchPanelLayoutUpdate() {
  if (!(tagebuchPanel instanceof HTMLElement)) {
    return;
  }

  if (tagebuchPanelLayoutFrame) {
    window.cancelAnimationFrame(tagebuchPanelLayoutFrame);
  }

  tagebuchPanelLayoutFrame = window.requestAnimationFrame(() => {
    tagebuchPanelLayoutFrame = null;
    updateTagebuchPanelHeight();
  });
}

// Drops a final period. An ellipsis ("…") stays: it marks work in progress.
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

function speechStatsNow() {
  return window.performance?.now ? window.performance.now() : Date.now();
}

function speechStatsWallNow() {
  return Date.now();
}

function speechStatsDateKey(date = new Date()) {
  return statsDashboardController.statsDateKey(date);
}

// Speech time is split at midnight, and at the end of the late-night
// carry-over window while that setting is on.
function nextSpeechStatsBoundaryMs(wallMs) {
  return nextStatsCreditBoundaryMs(wallMs, state.goalCarryOverEnabled);
}

function speechStatsCreditKey(wallMs) {
  return statsCreditKey(speechStatsDateKey(new Date(wallMs)), statsCarryOverActiveAt(wallMs));
}

// Unlogged speech milliseconds for a day, carry-eligible or not.
function unloggedSpeechStatsMs(dateKey) {
  const unlogged = state.speechStatsUnloggedByDate || {};
  return Math.max(0, Number(unlogged[dateKey]) || 0)
    + Math.max(0, Number(unlogged[statsCreditKey(dateKey, true)]) || 0);
}

function clearSpeechStatsRolloverTimer() {
  if (speechStatsRolloverTimer !== null) {
    window.clearTimeout(speechStatsRolloverTimer);
    speechStatsRolloverTimer = null;
  }
}

function scheduleSpeechStatsRolloverTimer() {
  clearSpeechStatsRolloverTimer();
  if (
    state.listeningModeEnabled
    || !currentSessionIsSpeech()
    || !state.speech.playing
    || !state.speechStatsStartedAt
  ) {
    return;
  }

  const nowMs = speechStatsWallNow();
  const boundaryMs = nextSpeechStatsBoundaryMs(nowMs);
  const msUntilBoundary = Math.max(0, boundaryMs - nowMs);
  const delayMs = msUntilBoundary > SPEECH_STATS_ROLLOVER_ARM_WINDOW_MS
    ? msUntilBoundary - SPEECH_STATS_ROLLOVER_ARM_WINDOW_MS
    : msUntilBoundary + 25;

  speechStatsRolloverTimer = window.setTimeout(() => {
    speechStatsRolloverTimer = null;
    if (
      state.listeningModeEnabled
      || !currentSessionIsSpeech()
      || !state.speech.playing
      || !state.speechStatsStartedAt
    ) {
      return;
    }

    const currentWallMs = speechStatsWallNow();
    const activeBoundaryMs = nextSpeechStatsBoundaryMs(state.speechStatsStartedWallMs || currentWallMs);
    if (currentWallMs < activeBoundaryMs) {
      scheduleSpeechStatsRolloverTimer();
      return;
    }

    accrueSpeechStatsTime();
    startSpeechStatsTimer();
    renderDailyGoalHeaderProgress();
  }, delayMs);
}

function incrementSpeechStatsUnloggedDate(creditKey, elapsedMs) {
  const statsKey = String(creditKey || "").trim();
  const milliseconds = Math.max(0, Number(elapsedMs) || 0);
  if (!statsKey || !milliseconds) {
    return;
  }

  state.speechStatsUnloggedByDate[statsKey] = Math.max(0, Number(state.speechStatsUnloggedByDate[statsKey]) || 0)
    + milliseconds;
  state.speechStatsUnloggedMs = unloggedSpeechStatsMs(speechStatsDateKey());
}

function accrueSpeechStatsWallInterval(startWallMs, endWallMs, elapsedMs) {
  const normalizedElapsedMs = Math.max(0, Number(elapsedMs) || 0);
  const normalizedStartMs = Math.max(0, Number(startWallMs) || 0);
  const normalizedEndMs = Math.max(normalizedStartMs, Number(endWallMs) || normalizedStartMs);
  const wallElapsedMs = normalizedEndMs - normalizedStartMs;
  if (!normalizedElapsedMs) {
    return;
  }
  if (!wallElapsedMs) {
    incrementSpeechStatsUnloggedDate(speechStatsCreditKey(normalizedEndMs || Date.now()), normalizedElapsedMs);
    return;
  }

  let cursorMs = normalizedStartMs;
  while (cursorMs < normalizedEndMs) {
    const boundaryMs = Math.min(nextSpeechStatsBoundaryMs(cursorMs), normalizedEndMs);
    const segmentWallMs = Math.max(0, boundaryMs - cursorMs);
    const segmentElapsedMs = normalizedElapsedMs * (segmentWallMs / wallElapsedMs);
    incrementSpeechStatsUnloggedDate(speechStatsCreditKey(cursorMs), segmentElapsedMs);
    cursorMs = boundaryMs;
  }
}

function startSpeechStatsTimer() {
  if (
    state.listeningModeEnabled
    || !currentSessionIsSpeech()
    || !state.speech.playing
    || state.speechStatsStartedAt
  ) {
    return;
  }

  state.speechStatsStartedAt = speechStatsNow();
  state.speechStatsStartedDate = speechStatsDateKey();
  state.speechStatsStartedWallMs = speechStatsWallNow();
  scheduleDailyGoalHeaderProgressFrame();
  scheduleSpeechStatsRolloverTimer();
}

function accrueSpeechStatsTime() {
  if (!state.speechStatsStartedAt) {
    return;
  }

  const dateKey = state.speechStatsStartedDate || speechStatsDateKey();
  const elapsedMs = Math.max(0, speechStatsNow() - state.speechStatsStartedAt);
  if (state.speechStatsStartedWallMs) {
    accrueSpeechStatsWallInterval(state.speechStatsStartedWallMs, speechStatsWallNow(), elapsedMs);
  } else {
    incrementSpeechStatsUnloggedDate(dateKey, elapsedMs);
  }
  state.speechStatsStartedAt = 0;
  state.speechStatsStartedDate = "";
  state.speechStatsStartedWallMs = 0;
  clearSpeechStatsRolloverTimer();
}

function flushSpeechStatsTime({ reset = false } = {}) {
  accrueSpeechStatsTime();

  const todayKey = speechStatsDateKey();
  // Plain days first, so the previous day's own time is queued ahead of
  // carry-over time that measures how much that day still needs.
  const creditKeys = Object.keys(state.speechStatsUnloggedByDate)
    .sort((a, b) => Number(parseStatsCreditKey(a).carryOver) - Number(parseStatsCreditKey(b).carryOver));
  for (const creditKey of creditKeys) {
    const { date: dateKey, carryOver } = parseStatsCreditKey(creditKey);
    const speakingSeconds = Math.floor(Math.max(0, Number(state.speechStatsUnloggedByDate[creditKey]) || 0) / 1000);
    if (speakingSeconds > 0) {
      state.speechStatsUnloggedByDate[creditKey] -= speakingSeconds * 1000;
      void logSpeakingWindow(speakingSeconds, { date: dateKey, carryOver });
    }
    if (state.speechStatsUnloggedByDate[creditKey] <= 0) {
      delete state.speechStatsUnloggedByDate[creditKey];
    }
  }
  state.speechStatsUnloggedMs = unloggedSpeechStatsMs(todayKey);

  if (reset) {
    state.speechStatsStartedAt = 0;
    state.speechStatsStartedDate = "";
    state.speechStatsStartedWallMs = 0;
    state.speechStatsUnloggedMs = 0;
    state.speechStatsUnloggedByDate = {};
  }
  renderDailyGoalHeaderProgress();
}

function resetSpeechPlaybackState({ resetSpeed = false } = {}) {
  speechPlaybackController.resetSpeechPlaybackState({ resetSpeed });
}

function speechWordCount(line = currentLine()) {
  return speechPlaybackController.speechWordCount(line);
}

function speechSourceAudioAvailable() {
  return speechPlaybackController.speechSourceAudioAvailable();
}

// Laying out a text this long takes more than a frame, so it must not happen during a move.
function speechTextIsLong() {
  return currentSessionIsSpeech() && speechWordCount() > 1000;
}

function speechWordProgressValue(totalWords = speechWordCount()) {
  return speechPlaybackController.speechWordProgressValue(totalWords);
}

function speechHighlightIntervalMs() {
  return speechPlaybackController.speechHighlightIntervalMs();
}

function speechWordElements() {
  return speechPlaybackController.speechWordElements();
}

function speechAutoscrollEnabled() {
  return speechPlaybackController.speechAutoscrollEnabled();
}

function normalizeSpeechRecordingMode(mode) {
  return speechRecordingController.normalizeSpeechRecordingMode(mode);
}

function speechRecordingModeValue() {
  return speechRecordingController.speechRecordingModeValue();
}

function speechRecordingEnabled() {
  return speechRecordingController.speechRecordingEnabled();
}

function speechDraftUsesVideo() {
  return speechRecordingController.speechDraftUsesVideo();
}

function speechRecordingModeLabel(mode = speechRecordingModeValue()) {
  return speechRecordingController.speechRecordingModeLabel(mode);
}

function nextSpeechRecordingMode(mode = speechRecordingModeValue()) {
  return speechRecordingController.nextSpeechRecordingMode(mode);
}

function streamHasVideoTrack(stream = state.micStream) {
  return stream instanceof MediaStream && stream.getVideoTracks().some((track) => track.readyState === "live");
}

function speechRecordingDraftAvailable(blobs = state.speech.recordingSegments) {
  return speechRecordingController.speechRecordingDraftAvailable(blobs);
}

function speechRecordingReviewReady() {
  return speechRecordingController.speechRecordingReviewReady();
}

function speechRecordingStatusText(mode = speechRecordingModeValue()) {
  return speechRecordingController.speechRecordingStatusText(mode);
}

function speechRecordingActive() {
  return speechRecordingController.speechRecordingActive();
}

function speechTakeFinalizing() {
  return currentSessionIsSpeech() && state.speech.finalizingTake;
}

function cancelSpeechScrollAnimation() {
  speechPlaybackController.cancelSpeechScrollAnimation();
}

function syncSpeechScrollPadding() {
  speechPlaybackController.syncSpeechScrollPadding();
}

function syncSpeechContinuousScroll() {
  speechPlaybackController.syncSpeechContinuousScroll();
}

function centerSpeechFocusWord({ behavior = "auto", force = false } = {}) {
  speechPlaybackController.centerSpeechFocusWord({ behavior, force });
}

function resetSpeechScrollPosition() {
  speechPlaybackController.resetSpeechScrollPosition();
}

function clearWordHighlightClasses() {
  speechPlaybackController.clearWordHighlightClasses();
}

function applySpeechWordHighlight() {
  speechPlaybackController.applySpeechWordHighlight();
}

function syncSpeechPlaybackTimer() {
  speechPlaybackController.syncSpeechPlaybackTimer();
}

function speechPlaybackComplete(totalWords = speechWordCount()) {
  return speechPlaybackController.speechPlaybackComplete(totalWords);
}

function speechPlaybackStarting() {
  return speechPlaybackController.speechPlaybackStarting();
}

function setSpeechPracticePhase() {
  speechPlaybackController.setSpeechPracticePhase();
}

async function pauseSpeechWordPlayback({ persistRecording = true, resetAudio = true } = {}) {
  await speechPlaybackController.pauseSpeechWordPlayback({ persistRecording, resetAudio });
}

function pauseSpeechPlaybackForBackground() {
  speechPlaybackController.pauseSpeechPlaybackForBackground();
}

async function completeSpeechTakeAfterPlayback() {
  return speechPlaybackController.completeSpeechTakeAfterPlayback();
}

function advanceSpeechWordPlayback() {
  speechPlaybackController.advanceSpeechWordPlayback();
}

async function startSpeechWordPlayback({ restart = false } = {}) {
  if (speechRecordingEnabled() && speechRecordingReviewReady()
      && !await confirmDiscardRecording("Record a new take?", speechPlayPauseButton)) return;
  await speechPlaybackController.startSpeechWordPlayback({ restart });
}

async function resetSpeechWordPlayback() {
  await speechPlaybackController.resetSpeechWordPlayback();
}

function syncSpeechAutoscrollToggle() {
  speechPlaybackController.syncSpeechAutoscrollToggle();
}

function syncSpeechSpeedControl() {
  speechPlaybackController.syncSpeechSpeedControl();
}

function syncSpeechPunctuationToggle() {
  speechPlaybackController.syncSpeechPunctuationToggle();
}

function syncSpeechMeaningPauseToggle() {
  speechPlaybackController.syncSpeechMeaningPauseToggle();
}

function seekSpeechSourceAudioToWord(wordIndex) {
  return speechPlaybackController.seekSpeechSourceAudioToWord(wordIndex);
}

// Moves the speech cursor so the next Play resumes from `wordIndex`.
function moveSpeechCursorToWord(wordIndex) {
  speechPlaybackController.moveSpeechCursorToWord(wordIndex);
}

function syncSpeechRecordingToggle() {
  speechRecordingController.syncSpeechRecordingToggle();
}

function syncEndSpeechButton() {
  speechPlaybackController.syncEndSpeechButton();
}

function flattenedSpeechWordEntriesForSavedItem(item, field, normalizeEntries) {
  if (!Array.isArray(item?.lines)) {
    return [];
  }

  const entries = [];
  const seen = new Set();
  for (const line of item.lines) {
    for (const entry of normalizeEntries(line?.[field])) {
      const key = String(entry.key || "").trim();
      if (!key || seen.has(key)) {
        continue;
      }
      seen.add(key);
      entries.push(entry);
    }
  }
  return entries;
}

function flattenedSpeechMarksForSavedItem(item) {
  return flattenedSpeechWordEntriesForSavedItem(item, "speech_marks", normalizePracticeLineSpeechMarks);
}

function flattenedSpeechMeaningsForSavedItem(item) {
  return flattenedSpeechWordEntriesForSavedItem(item, "speech_meanings", normalizePracticeLineSpeechMeanings);
}

// The German interface shows no English translations. The saved text keeps them.
function shownEnglish(line) {
  return uiIsGerman() ? "" : String(line?.english || "").trim();
}

function normalizeSpeechSourceLine(line) {
  const sourceLine = {
    id: Math.max(0, Number(line?.id) || 0),
    german: normalizeSpeechScriptText(line?.german || "").trim(),
    english: shownEnglish(line),
    audio_url: String(line?.audio_url || "").trim(),
    speech_meanings: normalizePracticeLineSpeechMeanings(line?.speech_meanings),
    speech_marks: normalizePracticeLineSpeechMarks(line?.speech_marks),
  };
  const audioCacheKey = String(line?.audio_cache_key || "").trim();
  if (audioCacheKey) {
    sourceLine.audio_cache_key = audioCacheKey;
  }
  const audioFilename = String(line?.audio_filename || "").trim();
  if (audioFilename) {
    sourceLine.audio_filename = audioFilename;
  }
  if (
    Object.prototype.hasOwnProperty.call(line || {}, "audio_start")
    || Object.prototype.hasOwnProperty.call(line || {}, "audio_end")
    || Object.prototype.hasOwnProperty.call(line || {}, "audio_duration")
  ) {
    const audioStart = Math.max(0, Number(line?.audio_start) || 0);
    const audioEnd = Math.max(audioStart, Number(line?.audio_end) || audioStart);
    sourceLine.audio_start = audioStart;
    sourceLine.audio_end = audioEnd;
    sourceLine.audio_duration = Math.max(0, Number(line?.audio_duration) || (audioEnd - audioStart));
  }
  if (Array.isArray(line?.word_timings)) {
    sourceLine.word_timings = line.word_timings
      .map((timing, fallbackIndex) => {
        const wordIndex = Math.max(0, Number(timing?.word_index ?? fallbackIndex) || 0);
        const start = Math.max(0, Number(timing?.start) || 0);
        const end = Math.max(start, Number(timing?.end) || start);
        return {
          word_index: wordIndex,
          start,
          end,
          ...(String(timing?.word || "").trim() ? { word: String(timing.word).trim() } : {}),
        };
      })
      .sort((left, right) => left.word_index - right.word_index);
  }
  const speakerSlot = Number(line?.speaker_slot);
  if (Number.isInteger(speakerSlot) && speakerSlot >= 0) {
    sourceLine.speaker_slot = speakerSlot;
  }
  const speakerName = String(line?.speaker_name || "").trim();
  if (speakerName) {
    sourceLine.speaker_name = speakerName;
  }
  return sourceLine;
}

function speechSourceLinesForSavedItem(item) {
  if (!Array.isArray(item?.lines)) {
    return [];
  }
  return item.lines
    .map((line) => normalizeSpeechSourceLine(line))
    .filter((line) => line.id && line.german);
}

function speechSourceLinesFromPracticeItem(item) {
  const speechLine = Array.isArray(item?.lines) ? item.lines[0] : null;
  if (!Array.isArray(speechLine?.speech_source_lines)) {
    return [];
  }

  return speechLine.speech_source_lines
    .map((line) => normalizeSpeechSourceLine(line))
    .filter((line) => line.id && line.german);
}

function speechConversationTurnsForSavedItem(item, script) {
  if (!item?.conversation_enabled || !Array.isArray(item?.lines)) {
    return [];
  }

  if (item.lines.length === 1 && Array.isArray(item.lines[0]?.speech_conversation_turns)) {
    const persistedTurns = item.lines[0].speech_conversation_turns
      .map((turn) => {
        const speakerSlot = Number(turn?.speaker_slot);
        const normalizedTurn = {
          start_char_index: Math.max(0, Number(turn?.start_char_index) || 0),
          end_char_index: Math.max(0, Number(turn?.end_char_index) || 0),
          start_word_index: Math.max(0, Number(turn?.start_word_index) || 0),
          end_word_index: Math.max(0, Number(turn?.end_word_index) || 0),
        };
        if (Number.isInteger(speakerSlot) && speakerSlot >= 0) {
          normalizedTurn.speaker_slot = speakerSlot;
        }
        const speakerName = String(turn?.speaker_name || "").trim();
        if (speakerName) {
          normalizedTurn.speaker_name = speakerName;
        }
        return normalizedTurn;
      })
      .filter((turn) => turn.start_char_index < turn.end_char_index)
      .sort((left, right) => left.start_char_index - right.start_char_index);
    const persistedSpeakerSlots = new Set(
      persistedTurns
        .map((turn) => turn.speaker_slot)
        .filter((slot) => Number.isInteger(slot) && slot >= 0),
    );
    if (persistedTurns.length >= 2 && persistedSpeakerSlots.size >= 2) {
      return persistedTurns;
    }
  }

  const sourceLines = item.lines
    .map((line) => ({
      german: normalizeSpeechScriptText(line?.german || "").trim(),
      speaker_slot: Number(line?.speaker_slot),
      speaker_name: String(line?.speaker_name || "").trim(),
    }))
    .filter((line) => line.german);
  const expectedScript = sourceLines.map((line) => line.german).join("\n");
  if (!expectedScript || expectedScript !== script) {
    return [];
  }

  const turns = [];
  const speakerSlots = new Set();
  let startCharIndex = 0;
  let startWordIndex = 0;

  for (const line of sourceLines) {
    const wordCount = tokenizePracticeGerman(line.german).segments
      .filter((segment) => segment.kind === "word").length;
    if (!wordCount) {
      return [];
    }

    const endCharIndex = startCharIndex + line.german.length;
    const endWordIndex = startWordIndex + wordCount;
    const turn = {
      start_char_index: startCharIndex,
      end_char_index: endCharIndex,
      start_word_index: startWordIndex,
      end_word_index: endWordIndex,
    };
    if (Number.isInteger(line.speaker_slot) && line.speaker_slot >= 0) {
      turn.speaker_slot = line.speaker_slot;
      speakerSlots.add(line.speaker_slot);
      if (line.speaker_name) {
        turn.speaker_name = line.speaker_name;
      }
    }
    turns.push(turn);

    startCharIndex = endCharIndex + 1;
    startWordIndex = endWordIndex;
  }

  const scriptWordCount = tokenizePracticeGerman(script).segments
    .filter((segment) => segment.kind === "word").length;
  if (speakerSlots.size >= 2 && startWordIndex === scriptWordCount) {
    return turns;
  }
  return [];
}

function speechPracticeItemFromSavedItem(item) {
  const existingSourceLines = speechSourceLinesFromPracticeItem(item);
  const normalized = normalizeSavedPreviewItem(item);
  const script = speechScriptFromSavedItem(normalized);
  const speechMeanings = flattenedSpeechMeaningsForSavedItem(normalized);
  const speechMarks = flattenedSpeechMarksForSavedItem(normalized);
  const speechLine = {
    id: 1,
    german: script,
    english: "",
    audio_url: "",
    voice: "",
    speech_source_lines: existingSourceLines.length
      ? existingSourceLines
      : speechSourceLinesForSavedItem(normalized),
    speech_word_state: normalized.speech_word_state,
  };
  if (speechMeanings.length) {
    speechLine.speech_meanings = speechMeanings;
  }
  if (speechMarks.length) {
    speechLine.speech_marks = speechMarks;
  }
  const speechConversationTurns = speechConversationTurnsForSavedItem(normalized, script);
  if (speechConversationTurns.length) {
    speechLine.speech_conversation_turns = speechConversationTurns;
  }

  return {
    ...normalized,
    source_type: normalized.source_type || "speech",
    content: script,
    line_count: script ? 1 : 0,
    lines: script ? [speechLine] : [],
  };
}

const sentenceContextWordSegmentsCache = new WeakMap();

function sentenceContextRangeForSegment(text, segment, tokenized = null) {
  const value = String(text || "");
  if (currentSessionIsSpeech() && practiceItemIsYouTubeSource(currentPracticeSourceItem())) {
    let preparedWordSegments = null;
    if (tokenized && typeof tokenized === "object" && Array.isArray(tokenized.segments)) {
      preparedWordSegments = sentenceContextWordSegmentsCache.get(tokenized) || null;
      if (!preparedWordSegments) {
        preparedWordSegments = tokenized.segments
          .filter((item) => item.kind === "word" && Number.isInteger(item.wordIndex));
        sentenceContextWordSegmentsCache.set(tokenized, preparedWordSegments);
      }
    }
    return youtubeTranscriptContextRangeForSegment(value, segment, 30, preparedWordSegments);
  }

  return defaultSentenceContextRangeForSegment(value, segment);
}

function sentenceContextForSegment(text, segment) {
  return sentenceContextRangeForSegment(text, segment).context;
}

function normalizePracticeLineSpeechMarks(items) {
  return speechMeaningHelpers.normalizePracticeLineSpeechMarks(items);
}

function normalizePracticeLineSpeechMeanings(items) {
  return speechMeaningHelpers.normalizePracticeLineSpeechMeanings(items);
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
    english: shownEnglish(line),
    audio_url: String(line.audio_url || "").trim(),
    voice: String(line.voice || defaultVoice || "").trim(),
  };
  const audioCacheKey = String(line.audio_cache_key || "").trim();
  if (audioCacheKey) {
    normalizedLine.audio_cache_key = audioCacheKey;
  }
  const audioVersion = String(line.audio_version || "").trim();
  if (audioVersion) {
    normalizedLine.audio_version = audioVersion;
  }
  const audioFilename = String(line.audio_filename || "").trim();
  if (audioFilename) {
    normalizedLine.audio_filename = audioFilename;
  }
  if (
    Object.prototype.hasOwnProperty.call(line, "audio_start")
    || Object.prototype.hasOwnProperty.call(line, "audio_end")
    || Object.prototype.hasOwnProperty.call(line, "audio_duration")
  ) {
    const audioStart = Math.max(0, Number(line.audio_start) || 0);
    const audioEnd = Math.max(audioStart, Number(line.audio_end) || audioStart);
    normalizedLine.audio_start = audioStart;
    normalizedLine.audio_end = audioEnd;
    normalizedLine.audio_duration = Math.max(0, Number(line.audio_duration) || (audioEnd - audioStart));
  }
  if (Array.isArray(line.word_timings)) {
    normalizedLine.word_timings = line.word_timings
      .map((timing, fallbackIndex) => {
        const wordIndex = Math.max(0, Number(timing?.word_index ?? fallbackIndex) || 0);
        const start = Math.max(0, Number(timing?.start) || 0);
        const end = Math.max(start, Number(timing?.end) || start);
        return {
          word_index: wordIndex,
          start,
          end,
          ...(String(timing?.word || "").trim() ? { word: String(timing.word).trim() } : {}),
        };
      })
      .sort((left, right) => left.word_index - right.word_index);
  }
  if (Array.isArray(line.english_snippets) && !uiIsGerman()) {
    normalizedLine.english_snippets = line.english_snippets
      .map((snippet) => {
        const start = Math.max(0, Number(snippet?.start) || 0);
        return {
          start,
          end: Math.max(start, Number(snippet?.end) || start),
          text: String(snippet?.text || "").trim(),
        };
      })
      .filter((snippet) => snippet.text);
  }
  if (Array.isArray(line.speech_conversation_turns)) {
    normalizedLine.speech_conversation_turns = line.speech_conversation_turns
      .map((turn) => {
        const speakerSlot = Number(turn?.speaker_slot);
        return {
          ...(Number.isInteger(speakerSlot) && speakerSlot >= 0 ? { speaker_slot: speakerSlot } : {}),
          ...(String(turn?.speaker_name || "").trim()
            ? { speaker_name: String(turn.speaker_name).trim() }
            : {}),
          start_char_index: Math.max(0, Number(turn?.start_char_index) || 0),
          end_char_index: Math.max(0, Number(turn?.end_char_index) || 0),
          start_word_index: Math.max(0, Number(turn?.start_word_index) || 0),
          end_word_index: Math.max(0, Number(turn?.end_word_index) || 0),
        };
      })
      .filter((turn) => turn.start_char_index < turn.end_char_index)
      .sort((left, right) => left.start_char_index - right.start_char_index);
  }

  const speakerSlot = Number(line.speaker_slot);
  if (Number.isInteger(speakerSlot) && speakerSlot >= 0) {
    normalizedLine.speaker_slot = speakerSlot;
  }

  const speakerName = String(line.speaker_name || "").trim();
  if (speakerName) {
    normalizedLine.speaker_name = speakerName;
  }

  const noteMarkdown = normalizePracticeLineNote(line.note_markdown);
  if (noteMarkdown) {
    normalizedLine.note_markdown = noteMarkdown;
  }
  const speechMeanings = normalizePracticeLineSpeechMeanings(line.speech_meanings);
  if (speechMeanings.length) {
    normalizedLine.speech_meanings = speechMeanings;
  }
  const speechMarks = normalizePracticeLineSpeechMarks(line.speech_marks);
  if (speechMarks.length) {
    normalizedLine.speech_marks = speechMarks;
  }
  if (line.speech_word_state) {
    normalizedLine.speech_word_state = line.speech_word_state;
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
  return speechMeaningHelpers.distributeSpeechMeaningsToMatchingLines(normalized);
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

function resetLoadedPracticeItem(detail = "") {
  closeClearNoteDialog({ restoreFocus: false });
  stopEverything();
  clearSessionRecordingState();
  resetSpeechPlaybackState();
  resetStatsSessionTracking();
  setRecordingStatus("");
  state.practiceSessionType = "saved";
  state.speech.fullscreen = false;
  state.practiceCardsExpanded = false;
  state.practiceContextHidden = false;
  state.currentItem = null;
  state.practiceSourceItem = null;
  state.currentIndex = 0;
  state.audioPracticeLineState = {
    slug: "",
    lineId: 0,
    index: 0,
  };
  state.practiceSidebarMode = "control";
  clearPracticeDrafts();
  syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  syncTabUi();
  updateSliderLabels();
  setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true);
  setSessionStatus("idle");
  setPhase("Idle", detail);
  updateProgress();
  renderPracticeSidebar();
}

function syncSpeechPlayPauseButtonState() {
  speechPlaybackController.syncSpeechPlayPauseButtonState();
}

function renderSpeechControls() {
  youtubeVideoController.render();
  speechPlaybackController.syncSpeechTransportControls();
  syncSpeechAutoscrollToggle();
  syncSpeechSpeedControl();
  syncSpeechPunctuationToggle();
  syncSpeechMeaningPauseToggle();
  syncSpeechRecordingToggle();
  renderSpeechMeaningTransportControls();
}

function audioPracticeContextExpandable() {
  return !currentSessionIsSpeech()
    && Boolean(currentLines().length);
}

function audioPracticeCardsExpandable() {
  return !currentSessionIsSpeech()
    && Boolean(currentLines().length);
}

function audioPracticeContextHidden() {
  return audioPracticeContextExpandable() && Boolean(state.practiceContextHidden);
}

function practiceExpansionMode() {
  if (currentSessionIsSpeech()) {
    return "speech";
  }
  if (audioPracticeCardsExpandable()) {
    return "audio-cards";
  }
  return "";
}

function practiceExpansionActive() {
  const mode = practiceExpansionMode();
  if (mode === "speech") {
    return Boolean(state.speech.fullscreen);
  }
  if (mode === "audio-cards") {
    return Boolean(state.practiceCardsExpanded);
  }
  return false;
}

function syncSpeechFullscreenUi() {
  const mode = practiceExpansionMode();
  const speechSession = mode === "speech";
  const audioCardsSession = mode === "audio-cards";
  const available = Boolean(mode);

  if (speechFullscreenButton instanceof HTMLButtonElement) {
    if (speechSession && sentenceCard instanceof HTMLElement && sentenceCard.parentElement instanceof HTMLElement) {
      const textPanel = sentenceCard.parentElement;
      if (speechFullscreenButton.parentElement !== textPanel) {
        textPanel.append(speechFullscreenButton);
      }
      speechFullscreenButton.style.top = "";
      speechFullscreenButton.style.right = "";
    } else if (audioCardsSession && sentenceCard instanceof HTMLElement) {
      if (speechFullscreenButton.parentElement !== sentenceCard) {
        sentenceCard.append(speechFullscreenButton);
      }
      speechFullscreenButton.style.top = "";
      speechFullscreenButton.style.right = "";
    } else if (progressPill instanceof HTMLElement && progressPill.parentElement) {
      progressPill.after(speechFullscreenButton);
      speechFullscreenButton.style.top = "";
      speechFullscreenButton.style.right = "";
    }
  }

  const active = practiceExpansionActive();
  if (speechFullscreenButton instanceof HTMLButtonElement) {
    const label = speechSession
      ? (active ? "Collapse speech text (Q)" : "Expand speech text (Q)")
      : (active ? "Collapse practice cards (Q)" : "Expand practice cards (Q)");
    speechFullscreenButton.hidden = !available;
    speechFullscreenButton.disabled = !available;
    speechFullscreenButton.dataset.mode = active ? "collapse" : "expand";
    speechFullscreenButton.setAttribute("aria-label", label);
    speechFullscreenButton.setAttribute("aria-pressed", active ? "true" : "false");
    speechFullscreenButton.setAttribute("aria-keyshortcuts", "Q");
    speechFullscreenButton.title = label;
  }
  if (practiceLayout instanceof HTMLElement) {
    practiceLayout.classList.toggle("speech-fullscreen", speechSession && active);
    practiceLayout.classList.toggle("audio-cards-expanded", audioCardsSession && active);
  }
  if (practiceReadingColumn instanceof HTMLElement) {
    practiceReadingColumn.classList.toggle("speech-fullscreen", speechSession && active);
    practiceReadingColumn.classList.toggle("audio-cards-expanded", audioCardsSession && active);
  }
  if (sentenceCard instanceof HTMLElement) {
    sentenceCard.classList.toggle("speech-fullscreen", speechSession && active);
    sentenceCard.classList.toggle("audio-cards-expanded", audioCardsSession && active);
    sentenceCard.classList.toggle("has-expansion-button", audioCardsSession);
  }
  if (transcriptPanel instanceof HTMLElement) {
    transcriptPanel.classList.toggle("audio-cards-expanded", audioCardsSession && active);
  }
  if (translationCard instanceof HTMLElement) {
    translationCard.classList.toggle("audio-cards-expanded", audioCardsSession && active);
  }
  if (turnProgress instanceof HTMLElement) {
    turnProgress.classList.toggle("audio-cards-expanded", audioCardsSession && active);
  }
}

const slidePracticeReading = createReadingSlide({
  column: practiceReadingColumn,
  onLayoutChange: schedulePracticeLayoutUpdate,
});

function setPracticeExpansion(enabled) {
  const mode = practiceExpansionMode();
  if (mode === "speech") {
    state.speech.fullscreen = Boolean(enabled);
  } else if (mode === "audio-cards") {
    state.practiceCardsExpanded = Boolean(enabled);
  }
  slidePracticeReading(() => {
    syncSpeechFullscreenUi();
    schedulePracticeLayoutUpdate();
  });
}

function setAudioPracticeContextHidden(hidden) {
  if (!audioPracticeContextExpandable() && hidden) {
    return;
  }

  state.practiceContextHidden = Boolean(hidden);
  slidePracticeReading(() => {
    renderPracticeReadingLayout();
    schedulePracticeLayoutUpdate();
  });
}

// Texts spoken only for practice, such as a Tagebuch entry, come without
// English; the translation box is left out rather than shown empty. With
// nothing loaded yet it stays, holding its placeholder.
function currentItemHasTranslations() {
  if (uiIsGerman()) return false;
  const lines = state.currentItem?.lines;
  if (!Array.isArray(lines) || !lines.length) {
    return true;
  }
  return lines.some((line) => String(line?.english || "").trim());
}

function renderPracticeReadingLayout() {
  const speechSession = currentSessionIsSpeech();
  const contextHidden = audioPracticeContextHidden();
  const showTranscriptPanel = !speechSession && !contextHidden;

  speechLayoutController.render();
  renderSpeechEnglishPane();
  if (practiceReadingColumn instanceof HTMLElement) {
    practiceReadingColumn.classList.toggle("speech-mode", speechSession);
    practiceReadingColumn.classList.toggle("audio-context-hidden", contextHidden);
  }
  sentenceCard.classList.toggle("speech-session", speechSession);
  speechCheckpointController.render();
  const hasTranslations = currentItemHasTranslations();
  if (translationCard instanceof HTMLElement) {
    translationCard.hidden = speechSession || !hasTranslations
      || (!state.repeatEnglishVisible && currentLines().length > 0);
  }
  if (repeatEnglishCard instanceof HTMLElement) {
    repeatEnglishCard.hidden = !hasTranslations || !currentLines().length;
  }
  if (repeatEnglishToggleButton instanceof HTMLButtonElement) {
    repeatEnglishToggleButton.textContent = state.repeatEnglishVisible ? "On" : "Off";
    repeatEnglishToggleButton.setAttribute("aria-pressed", state.repeatEnglishVisible ? "true" : "false");
  }
  syncPracticeRecallContextVisibility();
  if (turnProgress instanceof HTMLElement) {
    turnProgress.hidden = speechSession;
  }
  if (transcriptPanel instanceof HTMLElement) {
    transcriptPanel.hidden = !showTranscriptPanel;
  }
  if (hideAudioContextButton instanceof HTMLButtonElement) {
    const showHideButton = audioPracticeContextExpandable() && !contextHidden;
    hideAudioContextButton.hidden = !showHideButton;
    hideAudioContextButton.disabled = !showHideButton;
  }
  if (showAudioContextButton instanceof HTMLButtonElement) {
    showAudioContextButton.hidden = !contextHidden;
    showAudioContextButton.disabled = !contextHidden;
  }
  syncSpeechFullscreenUi();
  syncSpeechScrollPadding();
}

function practiceModeSwitchButtons() {
  return [switchPracticeModeButton, speechSwitchPracticeModeButton]
    .filter((button) => button instanceof HTMLButtonElement);
}

function renderPracticeSidebar() {
  const speechSession = currentSessionIsSpeech();
  const meaningMode = vocabMeaningActive();
  const speechMeaningMode = speechSession && meaningMode;
  const audioMeaningMode = !speechSession && meaningMode;
  const notesMode = !speechSession && !audioMeaningMode && state.practiceSidebarMode === "notes";
  const hasCurrentLineNote = Boolean(currentLineDisplayNoteMarkdown());

  if (practiceSidebarLabel instanceof HTMLElement) {
    practiceSidebarLabel.textContent = speechSession ? "Speech mode" : "Repeat mode";
  }
  if (openNotesButton instanceof HTMLButtonElement) {
    const noteActionLabel = hasCurrentLineNote ? "Show note" : "Add note";
    const noteActionMode = hasCurrentLineNote ? "show" : "add";
    openNotesButton.hidden = notesMode || speechSession || audioMeaningMode;
    openNotesButton.disabled = speechSession || audioMeaningMode || !currentLine() || state.notes.saving;
    if (openNotesButton.dataset.noteActionMode !== noteActionMode || !openNotesButton.querySelector("svg")) {
      openNotesButton.innerHTML = hasCurrentLineNote ? SHOW_NOTE_ICON : ADD_NOTE_ICON;
      openNotesButton.dataset.noteActionMode = noteActionMode;
    }
    openNotesButton.setAttribute("aria-label", noteActionLabel);
    openNotesButton.title = noteActionLabel;
  }
  const switchButtons = practiceModeSwitchButtons();
  if (switchButtons.length) {
    const sourceItem = currentPracticeSourceItem();
    const sourceHasAudio = practiceItemHasAudio(sourceItem);
    const sourceIsTimedImport = practiceItemIsYouTubeSource(sourceItem);
    const recordingBlocked = practiceModeSwitchBlockedByRecording();
    const finalizingBlocked = speechTakeFinalizing();
    const hidden = notesMode || meaningMode || !sourceItem || sourceIsTimedImport;
    const disabled = !sourceItem
      || !currentLine()
      || state.notes.saving
      || finalizingBlocked
      || (speechSession && sourceIsTimedImport)
      || (speechSession && !sourceHasAudio);
    const title = finalizingBlocked
      ? "Finishing speech recording"
      : (speechSession
        ? (sourceIsTimedImport
          ? "Timed transcript imports are available in Speech mode only"
          : (sourceHasAudio ? "Open in Repeat mode" : "No audio available for this text"))
        : "Open in Speech mode");
    const actionTitle = recordingBlocked && !disabled
      ? `${title}. Current recording will be lost.`
      : title;
    // Each session's control bar has its own switch at its end; only the
    // shown session's switch is visible.
    for (const button of switchButtons) {
      const speechBarButton = button === speechSwitchPracticeModeButton;
      button.hidden = hidden || speechBarButton !== speechSession;
      button.disabled = disabled;
      button.setAttribute("aria-label", actionTitle);
      button.title = actionTitle;
    }
  }
  if (speechActionsDivider instanceof HTMLElement) {
    speechActionsDivider.hidden = speechSwitchPracticeModeButton?.hidden !== false;
  }
  if (transportActionsDivider instanceof HTMLElement) {
    transportActionsDivider.hidden = Boolean(openNotesButton?.hidden)
      && switchPracticeModeButton?.hidden !== false;
  }
  if (notesModeToggle instanceof HTMLElement) {
    notesModeToggle.hidden = !notesMode && !meaningMode;
    notesModeToggle.setAttribute("aria-label", meaningMode ? "Meaning view" : "Notes view");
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
    backToControlsButton.hidden = !notesMode && !meaningMode;
    backToControlsButton.disabled = false;
    backToControlsButton.setAttribute("aria-label", "Back to controls");
    backToControlsButton.title = "Back to controls (B)";
  }
  if (transportBar instanceof HTMLElement) {
    transportBar.hidden = speechSession;
  }
  if (controlPanelContent instanceof HTMLElement) {
    controlPanelContent.hidden = speechSession || notesMode || audioMeaningMode;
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
  controlPanel.classList.toggle("meaning-mode", meaningMode);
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
  speechMeaningsController.setSpeechMeaningViewMode(mode);
}

function renderSpeechMeaningHeaderControls() {
  speechMeaningsController.renderSpeechMeaningHeaderControls();
}

function applyUpdatedSavedItem(item, { rerenderPractice = false } = {}) {
  const updatedItem = normalizeSavedPreviewItem(item);
  updateSavedLibraryItemMeta(updatedItem.slug, updatedItem);

  if (state.savedPreview.item?.slug === updatedItem.slug) {
    state.savedPreview.item = updatedItem;
  }

  if (state.practiceSourceItem?.slug === updatedItem.slug) {
    state.practiceSourceItem = updatedItem;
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

  speechMeaningsController.renderPendingMeaningsIndicator();
  if (state.currentItem?.slug === updatedItem.slug) {
    speechMeaningsController.syncResolvedSpeechWordClasses();
  }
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

// Speech mode's phase is already the title; Repeat mode puts the title first
// so a status such as "Paused" never stands in for it.
function renderHeaderStatus() {
  const learnerTitle = currentPracticeTitle();
  const title = !currentSessionIsSpeech() && currentLines().length ? learnerTitle : "";
  const phase = state.statusPhase === learnerTitle ? learnerTitle : uiText(state.statusPhase);
  const parts = [title, phase, ...[state.statusDetail, state.statusRecording].map((text) => uiText(uiError(text)))]
    .filter(Boolean)
    .filter((part, index, list) => list.indexOf(part) === index);
  practiceTitle.textContent = parts.join(" • ");
  practiceTitle.dataset.learnerText = "";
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
    || state.completedSessionRevision
    || sessionRecordingPlaybackActive();
  renderSpeechControls();
}

function initializeAppBrandLogo() {
  if (!appBrandLogo?.classList.contains("is-intro")) {
    return;
  }

  const bars = appBrandLogo.querySelectorAll(".app-brand-logo-bar");
  if (!bars.length) {
    appBrandLogo.classList.remove("is-intro");
    return;
  }

  // Settings animates individual bars, so each logo needs its own elements.
  for (const logo of document.querySelectorAll(".app-brand-logo:not(#appBrandLogo)")) {
    logo.replaceChildren(...Array.from(bars, (bar) => bar.cloneNode()));
  }

  let completedBars = 0;
  let fallbackTimer = null;

  function finishIntro() {
    appBrandLogo.classList.remove("is-intro");
    appBrandLogo.removeEventListener("animationend", handleAnimationEnd);
    if (fallbackTimer !== null) {
      window.clearTimeout(fallbackTimer);
      fallbackTimer = null;
    }
  }

  function handleAnimationEnd(event) {
    if (
      event.animationName !== "app-logo-intro"
      || !(event.target instanceof Element)
      || !event.target.classList.contains("app-brand-logo-bar")
    ) {
      return;
    }

    completedBars += 1;
    if (completedBars >= bars.length) {
      finishIntro();
    }
  }

  appBrandLogo.addEventListener("animationend", handleAnimationEnd);
  fallbackTimer = window.setTimeout(finishIntro, 1700);
}

function setBrandLogoSpeaking(active) {
  appBrandLogo?.classList.toggle("is-speaking", active);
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

  const lineCount = state.recordedTurns.length;
  return `Recorded ${lineCount} ${lineCount === 1 ? "line" : "lines"} • Session length: ${formatDuration(durationSeconds)}\nSave it or discard it`;
}

function formatDuration(seconds) {
  const totalSeconds = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(totalSeconds / 60);
  const remainder = totalSeconds % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

function resetStatsSessionTracking() {
  flushSpeechStatsTime({ reset: true });
  state.statsSessionCounted = false;
  state.libraryPracticeTracked = false;
}

async function logSpeakingWindow(
  seconds,
  {
    date = statsDashboardController.statsDateKey(),
    carryOver = undefined,
    // A talk or discussion is a session of its own and belongs to no library text.
    freeSpeaking = false,
  } = {},
) {
  // Both timers exclude listening time before submitting a window.
  const speakingSeconds = Math.max(0, Math.round(Number(seconds) || 0));
  if (!speakingSeconds) {
    return;
  }
  const statsDate = String(date || "").trim() || statsDashboardController.statsDateKey();
  const isToday = statsDate === statsDashboardController.statsDateKey();
  // Audio windows log as they end, so the window decides; speech flushes
  // say which of their time fell inside it.
  const carryOverPreviousDay = carryOver === undefined
    ? isToday && statsCarryOverActiveAt()
    : Boolean(carryOver);

  const librarySlug = freeSpeaking ? "" : String(state.currentItem?.slug || "").trim();
  const countLibrarySession = Boolean(librarySlug && !state.libraryPracticeTracked);
  if (countLibrarySession) {
    state.libraryPracticeTracked = true;
  }

  const sessionIncrement = freeSpeaking || !state.statsSessionCounted ? 1 : 0;
  if (sessionIncrement && !freeSpeaking) {
    state.statsSessionCounted = true;
  }
  const yesterday = statsYesterdayDateKey();
  const savedYesterday = yesterdaySpeakingSecondsFromSummary();
  const carried = isToday && carryOverPreviousDay
    ? splitCarryOverSeconds(projectedSpeakingSeconds(yesterday, savedYesterday),
      dailyGoalThresholdSecondsFromSummary(), speakingSeconds).carried
    : 0;
  const finishYesterday = trackPendingSpeaking(yesterday, savedYesterday,
    statsDate === yesterday && !carryOverPreviousDay ? speakingSeconds : carried);
  const finishToday = isToday
    ? trackPendingSpeaking(statsDate, todaySpeakingSecondsFromSummary(), speakingSeconds - carried)
    : null;
  renderDailyGoalHeaderProgress();

  let failed = false;
  try {
    const result = await statsLogQueue.enqueue({
      log_id: statsLogId(),
      date: statsDate,
      speaking_seconds: speakingSeconds,
      session_increment: sessionIncrement,
      practice: librarySlug ? {
        slug: librarySlug,
        created_at: state.currentItem.created_at,
        practiced_at: new Date().toISOString(),
        count_session: countLibrarySession,
      } : undefined,
      ...(carryOverPreviousDay ? { carry_over_previous_day: true } : {}),
    });
    // A retried window may already be included in the loaded summary.
    if (!result.retried) {
      const carriedSeconds = Math.min(speakingSeconds, Math.max(0, Math.round(Number(result.carried_seconds) || 0)));
      if (carriedSeconds && result.carried_bucket) {
        applyDayBucketToLoadedStats(result.carried_bucket, carriedSeconds);
      }
      if (result.bucket) {
        applyDayBucketToLoadedStats(result.bucket, speakingSeconds - carriedSeconds);
      }
    }
    state.statsNeedsRefresh = true;
    if (result.retried || state.activeTab === "stats") {
      void refreshStatsSummary({ year: state.statsSelectedYear });
    }
  } catch (error) {
    failed = true;
    if (sessionIncrement && !freeSpeaking) {
      state.statsSessionCounted = false;
    }
    if (countLibrarySession && state.currentItem?.slug === librarySlug) {
      state.libraryPracticeTracked = false;
    }
    if (state.activeTab === "stats") {
      setStatsError(error?.message || "Could not log speaking stats.");
    }
  } finally {
    finishYesterday?.(failed);
    finishToday?.(failed);
    renderDailyGoalHeaderProgress();
  }
}

function applyLibraryPractice({ slug, practice_count, practice_seconds, last_practiced_at }, createdAt) {
  const updates = { practice_count, practice_seconds, last_practiced_at };
  const matches = item => item?.slug === slug && (!createdAt || item.created_at === createdAt);
  for (const item of [state.currentItem, state.savedPreview.item]) {
    if (matches(item) && item.practice_seconds <= practice_seconds) Object.assign(item, updates);
  }
  const listed = state.savedLibrary.items.find(item => item.slug === slug);
  if (!listed || (matches(listed) && listed.practice_seconds <= practice_seconds)) {
    updateSavedLibraryItemMeta(slug, updates);
  }
}

const vocabDeckHelpers = createVocabDeckHelpers({
  normalizePracticeLineNote,
  normalizeVocabText,
  root: document,
});

const { normalizeSavedVocabCard } = vocabDeckHelpers;

const vocabDeckRefs = {
  vocabTabPanel,
  vocabDeckPanel,
  vocabDeckStatus,
  vocabStartReviewButton,
  vocabAddButton,
  vocabSummaryGrid,
  vocabTotalValue,
  vocabDueValue,
  vocabNewValue,
  vocabLearningValue,
  vocabReviewValue,
  vocabReviewPanel,
  vocabReviewHeading,
  vocabReviewMeta,
  vocabReviewProgress,
  vocabReviewProgressCount,
  vocabReviewProgressFill,
  vocabReviewNextDue,
  vocabReviewCard,
  vocabReviewCardContent,
  vocabRevealButton,
  vocabUndoButton,
  vocabReviewAudioButton,
  vocabRatingButtons,
  vocabEndReviewButton,
  vocabBrowserPanel,
  vocabBrowseMeta,
  vocabBrowserControls,
  vocabSearchInput,
  vocabSearchClearButton,
  vocabCardList,
  vocabEmptyState,
  vocabEmptyHeading,
  vocabEmptyText,
  vocabEmptyAddButton,
  vocabClearFiltersButton,
  vocabFilterButtons,
  vocabRatingButtonList,
  deleteVocabDialog,
  deleteVocabDialogTitle,
  deleteVocabDialogText,
  deleteVocabDialogStatus,
  cancelDeleteVocabButton,
  confirmDeleteVocabButton,
  addVocabDialog,
  addVocabForm,
  addVocabWordInput,
  addVocabWordLabel,
  addVocabLanguageButton,
  addVocabWordClearButton,
  addVocabSentenceField,
  addVocabSentenceInput,
  addVocabMeaningInput,
  addVocabMeaningPreview,
  addVocabCopyPromptButton,
  addVocabModeAiButton,
  addVocabModeWriteButton,
  addVocabWriteButton,
  addVocabRegenerateButton,
  addVocabGeneratePane,
  addVocabGenerateHint,
  addVocabAskAiButton,
  addVocabAskAiLabel,
  addVocabPreviewButton,
  addVocabDialogStatus,
  addVocabAnnouncer,
  cancelAddVocabButton,
  closeAddVocabButton,
  confirmAddVocabButton,
  vocabCardDialog,
  vocabCardDialogContent,
  vocabCardAudioButton,
  vocabCardAutoplayButton,
};

const vocabSourceController = createVocabSourceController({
  state,
  api: getSprechlyApi(),
  confirmLeavingPractice: confirmOpeningAnotherText,
  openText: async (item, wordIndex, isCurrent) => {
    await stopTurnRecording({ persist: false, suppressStatus: true });
    if (!isCurrent()) return;
    loadItemIntoPractice(item, { sessionType: "speech", initialWordIndex: wordIndex });
    // Looking up a word must not move the place saved in a video.
    state.speech.keepSavedPlaybackProgress = practiceItemIsYouTubeSource(item);
    vocabDeckController.closeVocabCardDialog({ restoreFocus: false });
    await activateTab("practice");
    if (wordIndex >= 0 && !state.speech.autoscrollEnabled) {
      // The tab sets the reading panel's height on the next frame.
      window.requestAnimationFrame(() => centerSpeechFocusWord({ force: true }));
    }
    // Closing the card focuses the Vocab tab again, where Space would go back instead of playing.
    document.activeElement?.blur();
  },
  onError: (error) => {
    vocabDeckController.closeVocabCardDialog();
    setVocabDeckStatus(error?.message || String(error), "error");
  },
});

const vocabDeckRenderer = createVocabDeckRenderer({
  sourceInLibrary: vocabSourceController.inLibrary,
  openSource: vocabSourceController.open,
  state,
  refs: vocabDeckRefs,
  helpers: vocabDeckHelpers,
  vocabBackendBlocked,
  vocabBackendUnavailableMessage,
  normalizePracticeLineNote,
  renderMarkdownPreview,
  onRender: renderVocabTabIndicators,
  root: document,
});

const vocabDeckController = createVocabDeckController({
  state,
  api: getSprechlyApi(),
  refs: vocabDeckRefs,
  helpers: vocabDeckHelpers,
  renderer: vocabDeckRenderer,
  vocabBackendBlocked,
  vocabBackendUnavailableMessage,
  onCardDeleted: clearDeletedVocabCardSaveState,
  onCardSaved: upsertSavedVocabDeckCard,
  playEffect,
  onReviewComplete: () => celebrate("complete"),
  onReviewEnd: () => vocabBasketController.endReview(),
  onBasketItemsCarded: (ids) => vocabBasketController.remove(ids),
  vocabReviewAudioAutoplayEnabled: vocabReviewAudioAutoplayReady,
  vocabCardOpenAiVoice: () => cardVoiceSetting.voice(),
  vocabCardLocalVoice: () => cardVoiceSetting.localVoice(),
  normalizePracticeLineNote,
  renderMarkdownPreview,
  writeClipboardText,
  root: document,
  windowRef: window,
});

const vocabBasketController = createVocabBasketController({
  api: getSprechlyApi(),
  refs: sprechlyDomRefs,
  callbacks: {
    onItemIdsChanged: vocabDeckController.syncBasketWarning,
    setDeckStatus: vocabDeckController.setStatus,
    // Basket words only lack a meaning, so the AI prompt is copied right away.
    // Returns { opened }, with the reason when the dialog stays closed.
    openAddCards: (basketItems) => {
      if (!vocabDeckController.openAddVocabDialog({ basketItems })) {
        return { opened: false, reason: vocabDeckController.addVocabBusyMessage() };
      }
      void vocabDeckController.copyAddVocabPrompt();
      return { opened: true };
    },
  },
});

function setVocabDeckStatus(text, tone = "") {
  vocabDeckController.setStatus(text, tone);
}

function renderVocabDeck() {
  vocabDeckController.render();
}

function stopVocabReviewAudio() {
  const { review, detailDialog } = state.vocabDeck;
  vocabDeckController.stopReviewSentenceAudio({ renderAfter: review.active || detailDialog.open });
}

async function refreshVocabDeckData({ silent = false } = {}) {
  await vocabDeckController.refreshData({ silent });
}

function syncDailyActivity() {
  tagebuchController.syncDay();
  if (state.vocabDeck.summaryDay && !vocabDeckSummaryIsCurrent()) {
    renderVocabTabIndicators();
  }
  void vocabDeckController.refreshIfDue();
}

async function saveCurrentVocabCard() {
  if (state.vocab.mode !== "vocab" || !state.vocab.word || !state.vocab.context) {
    return;
  }

  if (state.vocab.savingCard) {
    return;
  }

  // The flashcard button remains focusable while the meaning save is in
  // flight, but its action stays inert until persistence finishes.
  if (state.vocab.meaning.saving) {
    return;
  }

  if (state.vocab.saveState === "saved") {
    return;
  }

  if (vocabBackendBlocked()) {
    state.vocab.saveState = "error";
    state.vocab.saveMessage = vocabBackendUnavailableMessage();
    renderContextPanel();
    return;
  }

  const meaningMarkdown = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);

  if (!meaningMarkdown) {
    state.vocab.saveState = "error";
    state.vocab.saveMessage = "Add a meaning or ask AI before saving.";
    state.vocab.meaning.status = state.vocab.saveMessage;
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  if (!speechMeaningReadyForFlashcard()) {
    state.vocab.saveState = "error";
    state.vocab.saveMessage = "Save the meaning before creating a card.";
    state.vocab.meaning.status = state.vocab.saveMessage;
    state.vocab.meaning.error = true;
    renderContextPanel();
    return;
  }

  const saveRequestId = state.vocab.requestId;
  const saveCandidate = currentVocabSaveCandidate();
  if (!state.vocab.savingCard) {
    state.vocab.savingCard = true;
    markVocabSaveCandidateSaved(saveCandidate);
    clearVocabSaveState();
    renderContextPanel();
  }

  const saveWord = normalizeVocabLemma(
    state.vocab.meaning.lemma || lemmaFromMeaningMarkdown(meaningMarkdown),
  ) || state.vocab.word;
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

  let meaningSave;
  try {
    const payload = await getSprechlyApi().saveVocabCard({
      word: saveWord,
      surface_word: saveCandidate.surfaceWord,
      context: saveCandidate.context,
      context_hidden: saveCandidate.contextHidden,
      source_title: state.currentItem?.title || "",
      source_slug: state.currentItem?.slug || "",
      source_meaning_key: sharedMeaningPayload?.key || "",
      meaning_markdown: meaningMarkdown,
    });

    state.vocab.savingCard = false;
    markVocabSaveCandidateSaved(saveCandidate);
    state.vocabDeck.needsRefresh = true;
    upsertSavedVocabDeckCard(payload.card, payload.summary);
    playEffect("save");
    if (activeVocabSaveCandidateMatches(saveRequestId, saveCandidate)) {
      state.vocab.saveState = "saved";
      state.vocab.saveMessage = "Saved to Vocab";
      state.vocab.meaning.status = "Saved to Vocab";
      state.vocab.meaning.error = false;
    }
    if (sharedMeaningPayload) {
      applySpeechMeaningPayloadLocally(sharedMeaningPayload);
      if (sharedMeaningPayload.slug) {
        meaningSave = persistSpeechMeaningPayload(sharedMeaningPayload);
      }
    }
    if (state.activeTab === "vocab") {
      void refreshVocabDeckData({ silent: true });
    }
  } catch (error) {
    state.vocab.savingCard = false;
    unmarkVocabSaveCandidateSaved(saveCandidate);
    if (activeVocabSaveCandidateMatches(saveRequestId, saveCandidate)) {
      state.vocab.saveState = "error";
      state.vocab.saveMessage = error?.message || "Could not save word.";
      state.vocab.meaning.status = state.vocab.saveMessage;
      state.vocab.meaning.error = true;
    }
  }

  if (activeVocabSaveCandidateMatches(saveRequestId, saveCandidate)) {
    renderContextPanel();
  }
  // The meaning save rebuilds the sidebar, including the bookmark.
  await meaningSave;
  if (state.vocab.saveState === "saved" && activeVocabSaveCandidateMatches(saveRequestId, saveCandidate)) {
    popIcon(practiceTabPanel.querySelector("[data-action='save-vocab'].is-saved svg"));
  }
}

async function copySpeechMeaningPrompt() {
  await speechMeaningsController.copySpeechMeaningPrompt();
}

async function askSpeechMeaningAi() {
  await speechMeaningsController.askSpeechMeaningAi();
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

async function startPreviewAudio(url, { mode = "", lineIndex = null, objectUrl = "", playbackRate = 1 } = {}) {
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
  state.previewAudio.defaultPlaybackRate = playbackRate;
  state.previewAudio.playbackRate = playbackRate;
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
  wordCheckController.clear();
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

  const durationMs = Math.max(0, Number(seconds) || 0) * 1000;
  const startedAt = window.performance?.now?.() || Date.now();

  turnProgress.classList.add("active");
  if (!state.listeningModeEnabled && !state.audioMuted) playEffect("turn");
  turnProgressFill.style.transition = "none";
  turnProgressFill.style.transform = "scaleX(1)";
  scheduleDailyGoalHeaderProgressFrame();

  const step = (timestamp) => {
    if (loopId !== state.activeLoopId) {
      clearTurnProgress();
      return;
    }

    const elapsedMs = Math.max(0, timestamp - startedAt);
    const progress = durationMs > 0 ? Math.min(1, elapsedMs / durationMs) : 1;
    turnProgressFill.style.transform = `scaleX(${Math.max(0, 1 - progress)})`;

    if (progress < 1) {
      state.turnProgressFrame = window.requestAnimationFrame(step);
      return;
    }

    state.turnProgressFrame = null;
  };

  state.turnProgressFrame = window.requestAnimationFrame(step);
}

function grammarHintMap(hints) {
  const map = new Map();
  if (!hints?.highlights?.length) {
    return map;
  }

  for (const highlight of hints.highlights) {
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

function speechMeaningRenderLookupKey(normalizedContext, surface) {
  return speechMeaningHelpers.speechMeaningRenderLookupKey(normalizedContext, surface);
}

function createSpeechMeaningRenderLookup(line, german, tokenized) {
  return speechMeaningHelpers.createSpeechMeaningRenderLookup(line, german, tokenized);
}

function speechConversationTurnsForRender(line, german, tokenized) {
  if (!currentSessionIsSpeech() || !Array.isArray(line?.speech_conversation_turns)) {
    return [];
  }

  const textLength = String(german || "").length;
  const turns = line.speech_conversation_turns
    .map((turn) => ({
      speaker_slot: Number(turn?.speaker_slot),
      speaker_name: String(turn?.speaker_name || "").trim(),
      start_char_index: Math.max(0, Number(turn?.start_char_index) || 0),
      end_char_index: Math.max(0, Number(turn?.end_char_index) || 0),
      start_word_index: Math.max(0, Number(turn?.start_word_index) || 0),
      end_word_index: Math.max(0, Number(turn?.end_word_index) || 0),
    }))
    .filter((turn) => (
      turn.start_char_index < turn.end_char_index
      && turn.end_char_index <= textLength
    ))
    .sort((left, right) => left.start_char_index - right.start_char_index);

  if (turns.length < 2) {
    return [];
  }

  let previousEnd = 0;
  const speakerSlots = new Set();
  for (const turn of turns) {
    if (turn.start_char_index < previousEnd) {
      return [];
    }
    previousEnd = turn.end_char_index;
    if (Number.isInteger(turn.speaker_slot) && turn.speaker_slot >= 0) {
      speakerSlots.add(turn.speaker_slot);
    }
  }

  const wordSegments = tokenized.segments.filter((segment) => segment.kind === "word");
  const coveredWords = wordSegments.filter((segment) => (
    turns.some((turn) => (
      segment.start >= turn.start_char_index
      && segment.end <= turn.end_char_index
    ))
  ));
  return speakerSlots.size >= 2 && coveredWords.length === wordSegments.length ? turns : [];
}

function createPracticeGermanFragment(
  german,
  line,
  { interactive = false, className = "" } = {},
) {
  const fragment = document.createDocumentFragment();
  const tokenized = tokenizePracticeGerman(german);
  const hints = grammarHintsForLine(line);
  const highlightMap = grammarHintMap(hints);
  const speechMeaningLookup = interactive
    ? createSpeechMeaningRenderLookup(line, german, tokenized)
    : null;

  const appendSegment = (target, segment) => {
    if (segment.kind === "whitespace") {
      target.append(document.createTextNode(segment.text));
      return;
    }

    if (interactive && segment.kind === "word") {
      const span = document.createElement("span");
      span.className = "sentence-word";
      span.dataset.surfaceWord = segment.text;
      span.dataset.tokenIndex = String(segment.wordIndex);
      const contextRange = speechMeaningLookup.contextRangeForSegment(segment);
      const contextSentence = contextRange.context || speechMeaningLookup.contextForSegment(segment);
      span.dataset.contextSentence = contextSentence;
      if (contextRange.hidden_context) {
        span.dataset.contextHidden = "true";
      }
      if (speechMeaningLookup.hasMeaningForSegment(segment)) {
        span.classList.add("has-meaning");
      }
      if (speechMeaningLookup.hasMarkForSegment(segment)) {
        span.classList.add("is-marked");
      }
      span.append(createAnnotatedTokenContent(segment.text, highlightMap.get(segment.tokenIndex)));
      target.append(span);
      return;
    }

    if (!className && !highlightMap.has(segment.tokenIndex)) {
      if (!interactive) {
        target.append(document.createTextNode(segment.text));
        return;
      }
      // One span per run, such as “.”, so it can dim with the words beside it.
      let punctuation = target.lastChild;
      if (punctuation?.className !== "sentence-punctuation") {
        punctuation = document.createElement("span");
        punctuation.className = "sentence-punctuation";
        target.append(punctuation);
      }
      punctuation.append(segment.text);
      return;
    }

    const span = document.createElement("span");
    if (className) {
      span.className = className;
    }
    span.append(createAnnotatedTokenContent(segment.text, highlightMap.get(segment.tokenIndex)));
    target.append(span);
  };

  const conversationTurns = speechConversationTurnsForRender(line, german, tokenized);
  if (interactive && conversationTurns.length) {
    let previousSpeakerName = "";
    for (const turn of conversationTurns) {
      const turnElement = document.createElement("div");
      const speakerSlot = Number(turn.speaker_slot);
      const hasSpeakerSlot = Number.isInteger(speakerSlot) && speakerSlot >= 0;
      turnElement.className = hasSpeakerSlot
        ? [
          "speech-conversation-turn",
          `speech-conversation-speaker-${speakerSlot}`,
        ].join(" ")
        : "speech-conversation-turn speech-conversation-narration";
      turnElement.dataset.startWordIndex = String(turn.start_word_index);
      turnElement.dataset.endWordIndex = String(turn.end_word_index);
      if (hasSpeakerSlot) {
        turnElement.dataset.speakerSlot = String(speakerSlot);
        turnElement.style.setProperty(
          "--speech-conversation-turn-bg",
          SPEECH_CONVERSATION_TURN_BACKGROUNDS[
            speakerSlot % SPEECH_CONVERSATION_TURN_BACKGROUNDS.length
          ],
        );
      }
      const speakerName = hasSpeakerSlot ? String(turn.speaker_name || "").trim() : "";
      if (speakerName && speakerName !== previousSpeakerName) {
        turnElement.append(createSpeechSpeakerLabel(
          speakerName,
          SPEECH_CONVERSATION_SPEAKER_COLORS[speakerSlot % SPEECH_CONVERSATION_SPEAKER_COLORS.length],
        ));
      }
      previousSpeakerName = speakerName;
      for (const segment of tokenized.segments) {
        if (segment.start >= turn.start_char_index && segment.end <= turn.end_char_index) {
          appendSegment(turnElement, segment);
        }
      }
      fragment.append(turnElement);
    }
    return fragment;
  }

  for (const segment of tokenized.segments) {
    appendSegment(fragment, segment);
  }

  return fragment;
}

function renderSentenceWords(german, line = null) {
  sentenceCard.innerHTML = "";
  const copy = document.createElement("div");
  copy.className = "sentence-card-copy";
  // Without a line it is an English message, such as "All sentences completed".
  if (line) copy.lang = "de";
  copy.append(createPracticeGermanFragment(german, line, {
    interactive: true,
  }));
  sentenceCard.append(copy);
  speechSpeakerNamesController?.sync();
  speechRoleController?.sync();
  syncSpeechFullscreenUi();
}

function practiceCardVisibilityAvailable(muted = false, line = currentLine(), text = "") {
  return !currentSessionIsSpeech()
    && !muted
    && Boolean(line)
    && Boolean(String(text || "").trim());
}

function practiceCardVisibilityIconMarkup() {
  return `
    <svg class="practice-card-visibility-icon practice-card-visibility-icon-visible" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M2.8 12c1.8-3.4 5.1-5.5 9.2-5.5s7.4 2.1 9.2 5.5c-1.8 3.4-5.1 5.5-9.2 5.5S4.6 15.4 2.8 12Z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8"></path>
      <circle cx="12" cy="12" r="2.5" fill="none" stroke="currentColor" stroke-width="1.8"></circle>
    </svg>
    <svg class="practice-card-visibility-icon practice-card-visibility-icon-hidden" viewBox="0 0 24 24" aria-hidden="true">
      <path d="m4 4 16 16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.9"></path>
      <path d="M9.4 6.9A9.5 9.5 0 0 1 12 6.5c6 0 9.2 5.5 9.2 5.5a14 14 0 0 1-2.4 3.1" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
      <path d="M14.2 14.2A3 3 0 0 1 9.8 9.8" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      <path d="M6.9 8.1A14.2 14.2 0 0 0 2.8 12s3.2 5.5 9.2 5.5c1.3 0 2.5-.25 3.5-.68" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
    </svg>
  `;
}

function syncPracticeCardVisibility(kind) {
  const card = kind === "german" ? sentenceCard : translationCard;
  const copySelector = kind === "german" ? ".sentence-card-copy" : ".translation-card-copy";
  const label = kind === "german" ? "German text" : "English translation";
  const visible = state.practiceCardVisibility[kind] !== false;
  const hidden = !visible;
  const button = card.querySelector(`[data-practice-card-visibility="${kind}"]`);
  const copy = card.querySelector(copySelector);
  const actionLabel = hidden ? `Show ${label}` : `Hide ${label}`;

  if (copy instanceof HTMLElement) {
    copy.classList.toggle("practice-card-copy-blurred", hidden);
    copy.setAttribute("aria-hidden", hidden ? "true" : "false");
  }
  if (button instanceof HTMLButtonElement) {
    button.dataset.visibility = hidden ? "hidden" : "visible";
    button.setAttribute("aria-label", actionLabel);
    button.setAttribute("aria-pressed", hidden ? "true" : "false");
    button.title = actionLabel;
  }
  syncPracticeRecallContextVisibility();
}

function practiceRecallContextBlurred() {
  if (currentSessionIsSpeech() || vocabMeaningActive()) {
    return false;
  }

  const germanToggle = sentenceCard.querySelector("[data-practice-card-visibility='german']");
  const englishToggle = translationCard.querySelector("[data-practice-card-visibility='english']");
  return (
    germanToggle instanceof HTMLButtonElement
    && state.practiceCardVisibility.german === false
  ) || (
    englishToggle instanceof HTMLButtonElement
    && !translationCard.hidden
    && state.practiceCardVisibility.english === false
  );
}

function syncPracticeRecallContextVisibility() {
  if (!(transcriptList instanceof HTMLElement)) {
    return;
  }

  const blurred = practiceRecallContextBlurred();
  transcriptList.classList.toggle("practice-context-active-blurred", blurred);
  // Only the blurred text is hidden; the line buttons stay available to screen readers.
  transcriptList.querySelector(".transcript-line.active .transcript-copy")
    ?.setAttribute("aria-hidden", blurred ? "true" : "false");
}

function appendPracticeCardVisibilityToggle(card, kind, muted = false, line = currentLine(), text = "") {
  const available = practiceCardVisibilityAvailable(muted, line, text);

  if (!available) {
    return;
  }

  const button = document.createElement("button");
  button.type = "button";
  button.className = "practice-card-visibility-toggle";
  button.dataset.action = "toggle-practice-card-visibility";
  button.dataset.practiceCardVisibility = kind;
  button.innerHTML = practiceCardVisibilityIconMarkup();
  card.append(button);
  syncPracticeCardVisibility(kind);
}

function renderTranslationCard(english, muted = false, line = currentLine()) {
  translationCard.innerHTML = "";
  const copy = document.createElement("div");
  copy.className = "translation-card-copy";
  copy.textContent = english;
  translationCard.append(copy);
  appendPracticeCardVisibilityToggle(translationCard, "english", muted, line, english);
}

function togglePracticeCardVisibility(kind) {
  if (kind !== "german" && kind !== "english") {
    return;
  }
  state.practiceCardVisibility[kind] = state.practiceCardVisibility[kind] === false;
  syncPracticeCardVisibility(kind);
  schedulePracticeLayoutUpdate();
}

function handlePracticeCardVisibilityToggleClick(event, card) {
  const target = event.target;
  if (!(target instanceof Element)) {
    return false;
  }

  const button = target.closest("[data-action='toggle-practice-card-visibility']");
  if (!(button instanceof HTMLButtonElement) || !card.contains(button)) {
    return false;
  }

  event.preventDefault();
  event.stopPropagation();
  togglePracticeCardVisibility(button.dataset.practiceCardVisibility || "");
  return true;
}

function normalizeVocabText(text) {
  return String(text || "").trim();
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

function normalizeVocabWord(token) {
  const normalized = String(token || "")
    .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "")
    .trim();

  if (!normalized || !/[\p{L}]/u.test(normalized)) {
    return "";
  }

  return normalized;
}

function lemmaFromMeaningMarkdown(markdown) {
  return speechMeaningHelpers.lemmaFromMeaningMarkdown(markdown);
}

function clearVocabSaveState() {
  state.vocab.saveStateLookupId += 1;
  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
}

function normalizeVocabSavedWordKey(value) {
  return normalizeVocabLemma(value || "").toLocaleLowerCase();
}

function normalizeVocabSaveSourceTitle(value) {
  return String(value || "").replace(/\s+/gu, " ").trim().toLocaleLowerCase();
}

function currentVocabSaveCandidate() {
  const meaningMarkdown = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
  // A meaning answer may fix auto-transcript errors; the card (and so its
  // audio) then uses the corrected sentence and word form.
  const sentenceCorrection = speechMeaningsController.currentSentenceCorrection();
  const correction = sentenceCorrection?.applied ? sentenceCorrection : null;
  const sourceContext = speechMeaningsController.effectiveVocabContext();
  return {
    word: normalizeVocabLemma(
      state.vocab.meaning.lemma || lemmaFromMeaningMarkdown(meaningMarkdown),
    ) || state.vocab.word,
    surfaceWord: correction?.surfaceWord || state.vocab.surfaceWord || state.vocab.word,
    context: correction?.sentence || sourceContext,
    // Cards saved before the correction keep the transcript sentence and
    // should still read as saved.
    sourceContext: correction ? sourceContext : "",
    sourceSurfaceWord: correction ? state.vocab.surfaceWord || state.vocab.word : "",
    // A user-trimmed sentence was picked on purpose, so the card shows it.
    contextHidden: Boolean(state.vocab.contextHidden) && !state.vocab.contextTrim,
    sourceTitle: state.currentItem?.title || "",
  };
}

function vocabSaveCandidateKey(candidate = currentVocabSaveCandidate()) {
  const word = normalizeVocabSavedWordKey(candidate.word);
  const context = normalizedSpeechMeaningContext(candidate.context).toLocaleLowerCase();
  const sourceTitle = normalizeVocabSaveSourceTitle(candidate.sourceTitle);
  const surfaceWord = normalizeSpeechMeaningSurface(candidate.surfaceWord).toLocaleLowerCase();
  if (!word || !context) {
    return "";
  }
  return [word, context, sourceTitle, surfaceWord].join("::");
}

function markVocabSaveCandidateSaved(candidate = currentVocabSaveCandidate()) {
  const key = vocabSaveCandidateKey(candidate);
  if (!key) {
    return false;
  }
  state.vocab.savedCandidateKeys.add(key);
  return true;
}

function unmarkVocabSaveCandidateSaved(candidate = currentVocabSaveCandidate()) {
  const key = vocabSaveCandidateKey(candidate);
  if (!key) {
    return false;
  }
  return state.vocab.savedCandidateKeys.delete(key);
}

function vocabCardCandidateWords(card) {
  const normalizedCard = normalizeSavedVocabCard(card);
  return [
    normalizedCard.word,
    normalizedCard.surface_word,
    ...(normalizedCard.contexts || []).map((context) => context.surface_word),
  ]
    .map((word) => normalizeVocabSavedWordKey(word))
    .filter((word, index, words) => word && words.indexOf(word) === index);
}

function vocabCardMatchesSaveCandidate(card, candidate = currentVocabSaveCandidate()) {
  const normalizedCard = normalizeSavedVocabCard(card);
  const candidateWord = normalizeVocabSavedWordKey(candidate.word);
  if (!candidateWord) {
    return false;
  }

  if (!vocabCardCandidateWords(normalizedCard).includes(candidateWord)) {
    return false;
  }

  const candidateContext = normalizedSpeechMeaningContext(candidate.context).toLocaleLowerCase();
  const candidateSourceTitle = normalizeVocabSaveSourceTitle(candidate.sourceTitle);
  const candidateSurface = normalizeSpeechMeaningSurface(candidate.surfaceWord);
  if (!candidateContext) {
    return false;
  }

  const candidateSourceContext = normalizedSpeechMeaningContext(candidate.sourceContext).toLocaleLowerCase();

  return normalizedCard.contexts.some((contextItem) => {
    const savedContext = normalizedSpeechMeaningContext(contextItem.context).toLocaleLowerCase();
    const sourceContextMatches = Boolean(candidateSourceContext && savedContext === candidateSourceContext);
    const contextMatches = savedContext === candidateContext || sourceContextMatches;
    const sourceTitleMatches = normalizeVocabSaveSourceTitle(contextItem.source_title) === candidateSourceTitle;
    if (!contextMatches || !sourceTitleMatches) {
      return false;
    }

    const savedSurface = normalizeSpeechMeaningSurface(contextItem.surface_word || normalizedCard.surface_word);
    const expectedSurface = sourceContextMatches
      ? normalizeSpeechMeaningSurface(candidate.sourceSurfaceWord)
      : candidateSurface;
    return !savedSurface || !expectedSurface || savedSurface === expectedSurface;
  });
}

function savedVocabCardMatchesCurrentQuery(card) {
  const matches = germanTextMatcher(state.vocabDeck.query);
  const haystack = [
    card.word,
    card.surface_word,
    ...(card.contexts || []).flatMap((context) => [
      context.context,
      context.source_title,
      context.meaning_markdown,
    ]),
  ];
  return haystack.some((value) => matches(String(value || "")));
}

function savedVocabCardVisibleInCurrentDeck(card) {
  const bucket = state.vocabDeck.bucket || "all";
  if (bucket === "all") {
    return savedVocabCardMatchesCurrentQuery(card);
  }
  if (bucket === "due") {
    return Boolean(card.is_due) && savedVocabCardMatchesCurrentQuery(card);
  }
  return card.bucket === bucket && savedVocabCardMatchesCurrentQuery(card);
}

function upsertSavedVocabDeckCard(card, summary = null) {
  const normalizedCard = normalizeSavedVocabCard(card);
  if (!normalizedCard.word) {
    return;
  }

  if (summary) {
    vocabDeckController.setDeckSummary(summary);
    renderVocabTabIndicators();
  }

  const existingIndex = state.vocabDeck.cards.findIndex((existing) => (
    existing.key === normalizedCard.key || existing.word === normalizedCard.word
  ));
  if (existingIndex >= 0) {
    state.vocabDeck.cards.splice(existingIndex, 1, normalizedCard);
    return;
  }

  if (savedVocabCardVisibleInCurrentDeck(normalizedCard)) {
    state.vocabDeck.cards.unshift(normalizedCard);
  }
}

function unmarkVocabCardSavedCandidates(card) {
  const normalizedCard = normalizeSavedVocabCard(card);
  const cardWords = vocabCardCandidateWords(normalizedCard);
  let removed = false;
  for (const contextItem of normalizedCard.contexts || []) {
    for (const word of cardWords) {
      const key = vocabSaveCandidateKey({
        word,
        surfaceWord: contextItem.surface_word || normalizedCard.surface_word || word,
        context: contextItem.context,
        sourceTitle: contextItem.source_title,
      });
      if (key) {
        removed = state.vocab.savedCandidateKeys.delete(key) || removed;
      }
    }
  }
  return removed;
}

function clearDeletedVocabCardSaveState(card) {
  if (!card) {
    return;
  }

  const candidate = currentVocabSaveCandidate();
  const activeCandidateKey = vocabSaveCandidateKey(candidate);
  const activeCandidateWasMarked = activeCandidateKey
    ? state.vocab.savedCandidateKeys.has(activeCandidateKey)
    : false;
  unmarkVocabCardSavedCandidates(card);
  const activeCandidateWasUnmarked = activeCandidateWasMarked
    && !state.vocab.savedCandidateKeys.has(activeCandidateKey);

  if (!vocabCardMatchesSaveCandidate(card, candidate) && !activeCandidateWasUnmarked) {
    return;
  }

  state.vocab.saveState = "";
  state.vocab.saveMessage = "";
  state.vocab.saveStateLookupId += 1;
  renderContextPanel();
}

function findSavedVocabDeckCardForCandidate(candidate = currentVocabSaveCandidate()) {
  return state.vocabDeck.cards.find((card) => vocabCardMatchesSaveCandidate(card, candidate)) || null;
}

function markActiveVocabCardSaved() {
  state.vocab.saveState = "saved";
  state.vocab.saveMessage = "";
}

function activeVocabSaveCandidateMatches(requestId, candidate) {
  return requestId === state.vocab.requestId
    && state.vocab.mode === "vocab"
    && vocabSaveCandidateKey(candidate) === vocabSaveCandidateKey();
}

async function lookupSavedVocabCardForActiveCandidate(candidate, requestId, lookupId) {
  if (vocabBackendBlocked()) {
    return;
  }

  try {
    const query = candidate.word || candidate.surfaceWord || candidate.context;
    const payload = await getSprechlyApi().getVocabDeck({ query, bucket: "all", reviewDelays: false });
    if (
      requestId !== state.vocab.requestId
      || lookupId !== state.vocab.saveStateLookupId
      || state.vocab.mode !== "vocab"
      || currentVocabSaveCandidate().context !== candidate.context
      || normalizeVocabSaveSourceTitle(state.currentItem?.title) !== normalizeVocabSaveSourceTitle(candidate.sourceTitle)
    ) {
      return;
    }

    const cards = Array.isArray(payload.cards)
      ? payload.cards.map((card) => normalizeSavedVocabCard(card))
      : [];
    const match = cards.find((card) => vocabCardMatchesSaveCandidate(card, candidate));
    if (!match) {
      return;
    }

    upsertSavedVocabDeckCard(match);
    markVocabSaveCandidateSaved(candidate);
    markActiveVocabCardSaved();
    renderContextPanel();
  } catch (_error) {
    // Saved-state lookup is advisory; normal saving should still work if it fails.
  }
}

function syncActiveVocabSaveState({ allowLookup = true } = {}) {
  if (
    !vocabMeaningActive()
    || state.vocab.saveState === "saved"
    || state.vocab.savingCard
  ) {
    return false;
  }

  const candidate = currentVocabSaveCandidate();
  if (state.vocab.savedCandidateKeys.has(vocabSaveCandidateKey(candidate))) {
    markActiveVocabCardSaved();
    return true;
  }

  if (findSavedVocabDeckCardForCandidate(candidate)) {
    markVocabSaveCandidateSaved(candidate);
    markActiveVocabCardSaved();
    return true;
  }

  if (allowLookup && !vocabBackendBlocked()) {
    const requestId = state.vocab.requestId;
    const lookupId = ++state.vocab.saveStateLookupId;
    void lookupSavedVocabCardForActiveCandidate(candidate, requestId, lookupId);
  }

  return false;
}

function saveVocabBookmarkIcon(saved = false) {
  if (saved) {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M7.2 4.5h9.6A1.7 1.7 0 0 1 18.5 6.2v13.1l-6.5-5.1-6.5 5.1V6.2A1.7 1.7 0 0 1 7.2 4.5Z" fill="currentColor"></path>
      </svg>
    `;
  }

  return `
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M7.2 4.5h9.6A1.7 1.7 0 0 1 18.5 6.2v13.1l-6.5-5.1-6.5 5.1V6.2A1.7 1.7 0 0 1 7.2 4.5Z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8"></path>
    </svg>
  `;
}

let selectedSentenceWordElement = null;

function syncSelectedSentenceWord() {
  const words = speechWordElements();
  const selectedIndex = Number.parseInt(state.vocab.tokenIndex, 10);
  const selected = state.vocab.mode === "vocab" && Number.isInteger(selectedIndex)
    ? words[selectedIndex] || null
    : null;
  const previous = selectedSentenceWordElement && sentenceCard.contains(selectedSentenceWordElement)
    ? selectedSentenceWordElement
    : null;
  if (previous instanceof HTMLElement && previous !== selected) {
    previous.classList.remove("selected");
  }
  if (selected instanceof HTMLElement) {
    selected.classList.add("selected");
  }
  selectedSentenceWordElement = selected instanceof HTMLElement ? selected : null;
}

function setContextPanelMode(mode) {
  const vocabMode = mode === "vocab";
  const hideAudioContextHeader = !vocabMode && audioPracticeContextExpandable();
  const hideLabel = hideAudioContextHeader || (vocabMode && !currentSessionIsSpeech());
  transcriptPanel.classList.toggle("vocab-mode", vocabMode);
  transcriptPanel.classList.toggle("audio-context-copy-hidden", hideAudioContextHeader);
  contextPanelLabel.hidden = hideLabel;
  if (!hideLabel) {
    contextPanelLabel.textContent = vocabMode
      ? "Meaning"
      : (currentSessionIsSpeech() ? "Text" : "Context");
  }
}

function clearContextHeaderActions() {
  contextHeaderActions.innerHTML = "";
  contextHeaderActions.hidden = true;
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

function currentSpeechMeaningPrompt() {
  return speechMeaningsController.currentSpeechMeaningPrompt();
}

function normalizeSpeechMeaningTokenIndex(value) {
  return speechMeaningHelpers.normalizeSpeechMeaningTokenIndex(value);
}

function normalizeSpeechMeaningOccurrenceIndex(value) {
  return speechMeaningHelpers.normalizeSpeechMeaningOccurrenceIndex(value);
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
  return speechMeaningHelpers.speechMeaningOccurrenceStatsForLine(line, {
    tokenIndex,
    word,
    surfaceWord,
    context,
  });
}

function currentSpeechMeaningOccurrenceStats() {
  return speechMeaningsController.currentSpeechMeaningOccurrenceStats();
}

function currentSpeechMeaningOccurrenceIndex() {
  return speechMeaningsController.currentSpeechMeaningOccurrenceIndex();
}

function currentSpeechMeaningOccurrenceCount() {
  return speechMeaningsController.currentSpeechMeaningOccurrenceCount();
}

function speechMeaningRequestKey({
  word = "",
  surfaceWord = "",
  context = "",
  prompt = "",
  lineId = speechMeaningSourceLineIdForContext(context),
  tokenIndex = "",
} = {}) {
  return speechMeaningHelpers.speechMeaningRequestKey({
    word,
    surfaceWord,
    context,
    prompt,
    lineId,
    tokenIndex,
  });
}

function currentSpeechMeaningRequestKey(prompt = currentSpeechMeaningPrompt()) {
  return speechMeaningsController.currentSpeechMeaningRequestKey(prompt);
}

function normalizedSpeechMeaningContext(value) {
  return speechMeaningHelpers.normalizedSpeechMeaningContext(value);
}

function normalizeSpeechMeaningSurface(value) {
  return speechMeaningHelpers.normalizeSpeechMeaningSurface(value);
}

function speechMeaningSourceLineIdForLineContext(line, context = "") {
  return speechMeaningHelpers.speechMeaningSourceLineIdForLineContext(line, context);
}

function speechMeaningSourceLineIdForContext(context = state.vocab.context) {
  return speechMeaningsController.speechMeaningSourceLineIdForContext(context);
}

function speechMeaningPersistenceKey({
  lineId = speechMeaningSourceLineIdForContext(),
  tokenIndex = state.vocab.tokenIndex,
  surfaceWord = state.vocab.surfaceWord,
  context = state.vocab.context,
} = {}) {
  return speechMeaningHelpers.speechMeaningPersistenceKey({
    lineId,
    tokenIndex,
    surfaceWord,
    context,
  });
}

function currentSpeechMeaningPersistenceKey() {
  return speechMeaningsController.currentSpeechMeaningPersistenceKey();
}

function upsertLineSpeechMeaning(line, payload) {
  speechMeaningsController.upsertLineSpeechMeaning(line, payload);
}

function applySpeechMeaningPayloadLocally(payload) {
  return speechMeaningsController.applySpeechMeaningPayloadLocally(payload);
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
  return speechMeaningsController.findPersistedSpeechMeaningInLine(line, {
    key,
    normalizedContext,
    surface,
    tokenIndex,
    occurrenceIndex,
    occurrenceCount,
  });
}

function candidateLinesForPersistedSpeechMeaning() {
  return speechMeaningsController.candidateLinesForPersistedSpeechMeaning();
}

function persistedSpeechMeaningForActiveWord() {
  return speechMeaningsController.persistedSpeechMeaningForActiveWord();
}

function restorePersistedSpeechMeaningForActiveWord() {
  return speechMeaningsController.restorePersistedSpeechMeaningForActiveWord();
}

function currentSpeechMeaningSavedMarkdown() {
  return speechMeaningsController.currentSpeechMeaningSavedMarkdown();
}

function speechMeaningDraftDirty() {
  return speechMeaningsController.speechMeaningDraftDirty();
}

function speechMeaningHasSavableChange() {
  return speechMeaningsController.speechMeaningHasSavableChange();
}

function speechMeaningReadyForFlashcard() {
  return speechMeaningsController.speechMeaningReadyForFlashcard();
}

function currentSpeechMeaningPersistPayload() {
  return speechMeaningsController.currentSpeechMeaningPersistPayload();
}

function currentSpeechMeaningStillMatchesPersistPayload(payload) {
  return speechMeaningsController.currentSpeechMeaningStillMatchesPersistPayload(payload);
}

async function persistSpeechMeaningPayload(payload) {
  return speechMeaningsController.persistSpeechMeaningPayload(payload);
}

async function saveSpeechMeaningForActiveWord() {
  return speechMeaningsController.saveSpeechMeaningForActiveWord();
}

function schedulePersistSpeechMeaningForActiveWord({ delay = 600 } = {}) {
  speechMeaningsController.schedulePersistSpeechMeaningForActiveWord({ delay });
}

function saveSpeechMeaningDraftForActiveWord() {
  return speechMeaningsController.saveSpeechMeaningDraftForActiveWord();
}

function restoreSpeechMeaningDraftForActiveWord() {
  return speechMeaningsController.restoreSpeechMeaningDraftForActiveWord();
}

function restoreSpeechMeaningForSpeechActivation() {
  return speechMeaningsController.restoreSpeechMeaningForSpeechActivation();
}

function createSpeechMeaningRequest({ key, word, surfaceWord, context, prompt }) {
  return speechMeaningsController.createSpeechMeaningRequest({
    key,
    word,
    surfaceWord,
    context,
    prompt,
  });
}

function currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId) {
  return speechMeaningsController.currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId);
}

function applySpeechMeaningPayload(payload) {
  return speechMeaningsController.applySpeechMeaningPayload(payload);
}

function syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId) {
  return speechMeaningsController.syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId);
}

function watchSpeechMeaningRequest(entry, key) {
  return speechMeaningsController.watchSpeechMeaningRequest(entry, key);
}

function resumeSpeechMeaningRequestForActiveWord() {
  return speechMeaningsController.resumeSpeechMeaningRequestForActiveWord();
}

function syncSpeechMeaningInputDependentUi() {
  speechMeaningsController.syncSpeechMeaningInputDependentUi();
}

function createSpeechMeaningTransportDivider() {
  return speechMeaningsController.createSpeechMeaningTransportDivider();
}

function createSpeechMeaningTransportButton({ action, label, title, disabled, icon, loading = false }) {
  return speechMeaningsController.createSpeechMeaningTransportButton({
    action,
    label,
    title,
    disabled,
    icon,
    loading,
  });
}

function renderSpeechMeaningTransportControls() {
  speechMeaningsController.renderSpeechMeaningTransportControls();
}

function renderSpeechMeaningPanel() {
  speechMeaningsController.renderSpeechMeaningPanel();
}

function renderVocabMeaningContent(container) {
  speechMeaningsController.renderVocabMeaningContent(container);
}

function renderVocabHeaderActions() {
  speechMeaningsController.renderVocabHeaderActions();
}

function renderVocabPanel() {
  speechMeaningsController.renderVocabPanel();
}

function renderContextPanel() {
  const showVocab = state.vocab.mode === "vocab"
    && Boolean(state.vocab.word)
    && Boolean(state.vocab.context);
  const sidebarNeedsRefresh = showVocab
    || currentSessionIsSpeech()
    || controlPanel.classList.contains("meaning-mode");

  setContextPanelMode(showVocab && currentSessionIsSpeech() ? "vocab" : "transcript");
  renderPracticeReadingLayout();
  syncPracticeRecallContextVisibility();
  if (sidebarNeedsRefresh) {
    renderPracticeSidebar();
  }
  renderVocabPanel();

  if (showVocab && currentSessionIsSpeech()) {
    return;
  }

  clearContextHeaderActions();
  renderTranscript();
}

function resetVocabState() {
  speechMeaningsController.resetVocabState();
}

function clearActiveVocabHelp() {
  speechMeaningsController.clearActiveVocabHelp();
}

async function activateVocabWord(surfaceWord, tokenIndex, word, context, options) {
  return speechMeaningsController.activateVocabWord(surfaceWord, tokenIndex, word, context, options);
}

function activateSpeechMeaningWord(surfaceWord, tokenIndex, word, context, options) {
  return speechMeaningsController.activateSpeechMeaningWord(surfaceWord, tokenIndex, word, context, options);
}

function activateSpeechMeaningWordElement(wordElement) {
  if (!(wordElement instanceof HTMLElement) || !wordElement.classList.contains("has-meaning")) {
    return;
  }

  const context = wordElement.dataset.contextSentence || currentContextSentence();
  const contextHidden = wordElement.dataset.contextHidden === "true";
  const surfaceWord = wordElement.dataset.surfaceWord || wordElement.textContent || "";
  const tokenIndex = wordElement.dataset.tokenIndex || "";
  const normalizedWord = normalizeVocabWord(surfaceWord);
  if (!normalizedWord || !context) {
    return;
  }

  activateSpeechMeaningWord(surfaceWord, tokenIndex, normalizedWord, context, { contextHidden });
}

async function pausePlaybackForVocabLookup() {
  stopVoicePreview();
  if (currentSessionIsSpeech() && state.speech.playing) {
    await pauseSpeechWordPlayback({ resetAudio: false });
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

// Only pauses: the learner stays on Practice, unlike pauseActivePractice on leaving the tab.
async function pausePlaybackForGrammarDialog() {
  if (currentSessionIsSpeech() && state.speech.playing) {
    await pauseSpeechWordPlayback();
    return;
  }

  await pausePlaybackForRecordedTurnPreview();
}

async function pausePlaybackForRecordedTurnPreview() {
  stopVoicePreview();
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
  renderTranslationCard(english, muted, line);
  sentenceCard.classList.toggle("muted", muted);
  translationCard.classList.toggle("muted", muted);
  appendPracticeCardVisibilityToggle(sentenceCard, "german", muted, line, german);
  syncPracticeRecallContextVisibility();
  sentenceCard.classList.toggle("vocab-ready", Boolean(currentContextSentence()) && !muted);
  renderSentenceCompareControl();
  syncSelectedSentenceWord();
  speechCheckpointController.render();
  renderSpeechEnglishPane();
  speechMeaningsController.renderPendingMeaningsIndicator();
  schedulePracticeLayoutUpdate();
}

function setSentenceCardFromLine(line, muted = false, options = {}) {
  if (!line) {
    setSentenceCard(EMPTY_PRACTICE_SENTENCE, EMPTY_PRACTICE_TRANSLATION, true, null, options);
    return;
  }
  setSentenceCard(line.german, line.english, muted, line, options);
}

let speechStatusFlashTimer = null;

function flashSpeechStatus(text) {
  if (speechStatusFlashTimer) {
    window.clearTimeout(speechStatusFlashTimer);
  }
  setPhase(state.statusPhase, text);
  speechStatusFlashTimer = window.setTimeout(() => {
    speechStatusFlashTimer = null;
    if (state.statusDetail === normalizeUiText(text) && currentSessionIsSpeech()) {
      setSpeechPracticePhase();
    }
  }, 2500);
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

function applyAudioMuteState() {
  const muted = Boolean(state.audioMuted);
  state.audio.muted = muted
    || Boolean(state.speech.playing && speechRoleController?.isMyTurn(state.speech.wordIndex));
  if (sessionRecordingVideo instanceof HTMLVideoElement) {
    sessionRecordingVideo.muted = muted;
  }
}

function syncAudioMuteButtonState() {
  if (!(audioMuteButton instanceof HTMLButtonElement)) {
    return;
  }

  const available = !currentSessionIsSpeech() && Boolean(currentLines().length);
  const muted = Boolean(state.audioMuted);
  const label = muted ? "Unmute audio" : "Mute audio";
  if (audioMuteDivider instanceof HTMLElement) {
    audioMuteDivider.hidden = !available;
  }
  audioMuteButton.hidden = !available;
  audioMuteButton.disabled = !available;
  audioMuteButton.dataset.muted = muted ? "true" : "false";
  audioMuteButton.setAttribute("aria-label", label);
  audioMuteButton.setAttribute("aria-pressed", muted ? "true" : "false");
  audioMuteButton.title = label;
}

function setAudioMuted(muted) {
  state.audioMuted = Boolean(muted);
  applyAudioMuteState();
  syncAudioMuteButtonState();
}

function updateTransportMetadata() {
  const recordingMode = state.sessionRecordingMode;
  transcriptList.classList.toggle("recording-review", recordingMode);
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
  syncAudioMuteButtonState();
  renderSentenceCompareControl();
  updateSessionRecordingButtonState();
}

function setSessionStatus(status) {
  state.sessionStatus = status;
  screenWakeLock.setRunning(status === "running");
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

function releaseMicStream() {
  captureStreamRequestId += 1;
  captureStreamRequest = null;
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

function stopEverything() {
  state.activeLoopId += 1;
  state.paused = true;
  setBrandLogoSpeaking(false);
  clearTurnProgress();
  clearRepeatWindowWait();
  stopVoicePreview();
  stopAudioPlayback();
  if (currentSessionIsSpeech()) {
    resetSpeechPlaybackState();
  }
  stopTurnRecording({ persist: false });
}

function decimalPlaces(value) {
  const text = String(value);
  const decimalIndex = text.indexOf(".");
  return decimalIndex >= 0 ? text.length - decimalIndex - 1 : 0;
}

function clampInputValue(input, value) {
  const min = Number(input.min);
  const max = Number(input.max);
  const lowerBound = Number.isFinite(min) ? min : value;
  const upperBound = Number.isFinite(max) ? max : value;
  return Math.min(upperBound, Math.max(lowerBound, value));
}

function inputValueAtBoundary(input, boundary) {
  const value = Number(input.value);
  const limit = Number(input[boundary]);
  if (!Number.isFinite(value) || !Number.isFinite(limit)) {
    return false;
  }
  return boundary === "min" ? value <= limit : value >= limit;
}

function setPracticeStepperButtonDisabled(button, disabled) {
  if (button instanceof HTMLButtonElement) {
    button.disabled = disabled;
  }
}

function sessionRecordingPlaybackActive() {
  return state.compareSourceAudioPlaying
    || (state.sessionRecordingMode && state.isPlayingSessionRecording);
}

function syncPracticeStepperButtons() {
  const controlsDisabled = sessionRecordingPlaybackActive();
  rateInput.disabled = controlsDisabled;
  pauseInput.disabled = controlsDisabled;
  setPracticeStepperButtonDisabled(
    rateDecreaseButton,
    controlsDisabled || inputValueAtBoundary(rateInput, "min"),
  );
  setPracticeStepperButtonDisabled(
    rateIncreaseButton,
    controlsDisabled || inputValueAtBoundary(rateInput, "max"),
  );
  setPracticeStepperButtonDisabled(
    pauseDecreaseButton,
    controlsDisabled || inputValueAtBoundary(pauseInput, "min"),
  );
  setPracticeStepperButtonDisabled(
    pauseIncreaseButton,
    controlsDisabled || inputValueAtBoundary(pauseInput, "max"),
  );
}

function adjustPracticeStepperInput(input, direction) {
  const currentValue = Number(input.value);
  const step = Number(input.step);
  if (!Number.isFinite(currentValue) || !Number.isFinite(step) || step <= 0) {
    return;
  }

  const precision = decimalPlaces(input.step);
  const nextValue = clampInputValue(input, currentValue + (direction * step));
  input.value = nextValue.toFixed(precision);
  updateSliderLabels();
}

function setPracticePlaybackSpeed(value) {
  const nextValue = clampInputValue(rateInput, Number(value) || STANDARD_DEFAULT_PLAYBACK_SPEED);
  const precision = decimalPlaces(rateInput.step || "0.1");
  rateInput.value = nextValue.toFixed(precision);
}

function updateSliderLabels() {
  rateValue.textContent = `${Number(rateInput.value).toFixed(1)}x`;
  pauseValue.textContent = `+${Math.max(0, Number(pauseInput.value) || 0).toFixed(0)}s`;
  repeatToggleButton.textContent = state.repeatPlayback ? "On" : "Off";
  highlightToggleButton.textContent = state.highlightPlayback ? "On" : "Off";
  recordingToggleButton.textContent = state.recordingEnabled ? "On" : "Off";
  autoplayToggleButton.textContent = state.autoplayEnabled ? "On" : "Off";

  repeatToggleButton.title = "Play each sentence twice.";
  repeatToggleButton.setAttribute("aria-label", "Play twice");
  repeatToggleButton.setAttribute("aria-pressed", state.repeatPlayback ? "true" : "false");

  highlightToggleButton.title = "Highlight words during playback.";
  highlightToggleButton.setAttribute("aria-label", "Word highlight");
  highlightToggleButton.setAttribute("aria-pressed", state.highlightPlayback ? "true" : "false");

  recordingToggleButton.title = "Record your first repeat pass.";
  recordingToggleButton.setAttribute("aria-label", "Recording");
  recordingToggleButton.setAttribute("aria-pressed", state.recordingEnabled ? "true" : "false");

  autoplayToggleButton.title = "Advance to the next sentence automatically.";
  autoplayToggleButton.setAttribute("aria-label", "Autoplay");
  autoplayToggleButton.setAttribute("aria-pressed", state.autoplayEnabled ? "true" : "false");
  wordCheckController.renderToggle();
  syncPracticeStepperButtons();
  syncSpeechRecordingToggle();
  syncEndSpeechButton();
  syncSpeechSpeedControl();
  practiceGrammarController.renderGrammarControls();
}

function updateSliderInteractivity() {
  syncPracticeStepperButtons();
}

function updateTransportControls() {
  const lines = currentLines();
  const hasLines = Boolean(lines.length);
  const recordingMode = state.sessionRecordingMode;
  const atStart = state.currentIndex <= 0;
  const atEnd = !hasLines || state.currentIndex >= lines.length - 1;
  const ended = sessionUsesCompletedLayout();

  updateSliderInteractivity();
  syncAudioMuteButtonState();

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

const TRANSCRIPT_SPEAKER_ICON = `
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4.8 14.5h3.4l4.1 3.7a.8.8 0 0 0 1.34-.59V6.42a.8.8 0 0 0-1.34-.6L8.2 9.5H4.8A1.8 1.8 0 0 0 3 11.3v1.4a1.8 1.8 0 0 0 1.8 1.8z" fill="currentColor"></path>
    <path d="M16.5 9a4.7 4.7 0 0 1 0 6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.7"></path>
    <path d="M18.95 6.65a8 8 0 0 1 0 10.7" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.7"></path>
  </svg>
`;

function createTranscriptLineAudioButton(lineIndex) {
  const button = document.createElement("button");
  const playing = lineAudioPreviewPlaying(lineIndex);
  const label = `${playing ? "Stop" : "Play"} audio for line ${lineIndex + 1}`;

  button.type = "button";
  button.className = "transcript-index";
  button.classList.toggle("is-playing", playing);
  button.dataset.action = "toggle-line-audio";
  button.dataset.lineIndex = String(lineIndex);
  button.setAttribute("aria-label", label);
  button.title = label;
  button.innerHTML = playing
    ? '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2.4" fill="currentColor"></rect></svg>'
    : `<span class="transcript-index-number">${lineIndex + 1}</span>${TRANSCRIPT_SPEAKER_ICON}`;

  return button;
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
  button.innerHTML = TRANSCRIPT_SPEAKER_ICON;

  return button;
}

function renderTranscript({ suppressActiveLineScroll = false } = {}) {
  const lines = currentLines();
  const previousScrollTop = transcriptList.scrollTop;
  // Keyboard focus survives the redraw when a line's audio starts or stops.
  const focusedAudioLine = transcriptList.querySelector("button.transcript-index:focus-visible")?.dataset.lineIndex;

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
    if (currentSessionIsSpeech() || index !== state.currentIndex) {
      item.classList.add("clickable");
    }

    if (index === state.currentIndex) {
      item.classList.add("active");
    } else if (index < state.currentIndex) {
      item.classList.add("past");
    }

    const meta = document.createElement("div");
    meta.className = "transcript-meta";

    if (!currentSessionIsSpeech() && line.audio_url) {
      meta.append(createTranscriptLineAudioButton(index));
    } else {
      const lineNumber = document.createElement("span");
      lineNumber.className = "transcript-index";
      lineNumber.textContent = `${index + 1}`;
      meta.append(lineNumber);
    }

    if (recordedTurnForLineIndex(index)) {
      meta.append(createTranscriptRecordingButton(index));
    }

    const content = document.createElement("div");
    content.className = "transcript-copy";

    const german = document.createElement("p");
    german.className = "transcript-text";
    german.lang = "de";
    german.append(createPracticeGermanFragment(line.german, line, {
      className: "transcript-token",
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
  syncPracticeRecallContextVisibility();
  transcriptList.scrollTop = previousScrollTop;
  if (focusedAudioLine) {
    transcriptList.querySelector(`button.transcript-index[data-line-index="${focusedAudioLine}"]`)
      ?.focus({ preventScroll: true });
  }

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
  wordCheckController.clear();
  if (currentSessionIsSpeech()) {
    setSpeechPracticePhase();
  } else {
    rememberAudioPracticeLineState();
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
    scheduleTimedPlaybackProgressSave();
    return;
  }

  progressPill.textContent = `${Math.min(state.currentIndex + 1, lines.length)} / ${lines.length}`;
  renderContextPanel();
  updateTransportControls();
}

function getSprechlyApi() {
  return sprechlyApi;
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
    setRecordingStatus(
      currentSessionIsSpeech()
        ? ""
        : `${currentPracticeRecordingLabel({ capitalize: true })} is ready.`,
    );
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
    setRecordingStatus("");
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

  state.voicePreviewPromise = getSprechlyApi().getVoicePreviews()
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

async function playVoicePreview(voice, onError = setSourceStatus) {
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
    onError(error?.message || String(error));
  }
}

// OpenAI samples ship with the app; an installed local voice speaks one for free.
async function playVoiceSample(voice) {
  if (!/^(thorsten|supertonic)-/.test(voice)) {
    // The voice window shows the error itself.
    await playVoicePreview(voice, (message) => { throw new Error(message); });
    return;
  }
  stopVoicePreview();
  const requestId = state.voicePreviewRequestId;
  const blob = await getSprechlyApi().getVocabReviewAudio({ text: "Hallo! So klingt meine Stimme.", voice });
  if (requestId !== state.voicePreviewRequestId) return;
  const url = URL.createObjectURL(blob);
  try {
    await startPreviewAudio(url, { mode: "voice", objectUrl: url });
  } catch (error) {
    if (!previewPlaybackInterrupted(error)) throw error;
  }
}

// Choosing a voice in the create form plays it: an OpenAI voice always, a Supertonic one once it is installed.
async function playChosenVoice(voice) {
  if (!isSupertonicVoice(voice)) {
    await playVoicePreview(voice);
    return;
  }
  if (!state.localProvider.status?.voices?.some(entry => entry.voice === voice && entry.ready)) return;
  try {
    await playVoiceSample(voice);
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  }
}

async function playRecordedTurnForLine(lineIndex) {
  await pausePlaybackForRecordedTurnPreview();
  const turn = recordedTurnForLineIndex(lineIndex);
  if (!turn?.blob) {
    return;
  }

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

async function toggleLineAudio(lineIndex) {
  if (lineAudioPreviewPlaying(lineIndex)) {
    stopVoicePreview();
    return;
  }

  await pausePlaybackForRecordedTurnPreview();
  const line = currentLines()[lineIndex];
  if (!line?.audio_url) {
    return;
  }

  try {
    await startPreviewAudio(versionedMediaUrl(line.audio_url, line.audio_cache_key), {
      mode: "line-audio",
      lineIndex,
      playbackRate: Number(rateInput.value) || 1,
    });
  } catch (error) {
    if (!previewPlaybackInterrupted(error)) {
      setPhase("Playback failed", error?.message || `Could not play line ${lineIndex + 1}.`);
    }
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

  // Concurrent callers share one pending request; releaseMicStream() or a
  // request for another mode invalidates it, and its late stream is stopped.
  if (captureStreamRequest?.video === video) {
    return captureStreamRequest.promise;
  }
  const requestId = ++captureStreamRequestId;
  const promise = navigator.mediaDevices.getUserMedia(
    video
      ? {
        audio: true,
        video: {
          facingMode: "user",
        },
      }
      : { audio: true },
  ).then((stream) => {
    if (requestId !== captureStreamRequestId) {
      stream.getTracks().forEach((track) => track.stop());
      throw new Error("Recording setup was cancelled.");
    }
    state.micStream = stream;
    state.captureStreamMode = video ? "video" : "audio";
    syncSpeechRecordingPreview();
    return stream;
  }).finally(() => {
    if (captureStreamRequest?.promise === promise) {
      captureStreamRequest = null;
    }
  });
  captureStreamRequest = { video, promise };
  return promise;
}

async function ensureMicStream() {
  return ensureCaptureStream({ video: false });
}

function syncSpeechRecordingPreview() {
  speechRecordingController.syncSpeechRecordingPreview();
}

function toggleSpeechRecordingPreviewMinimized() {
  speechRecordingController.toggleSpeechRecordingPreviewMinimized();
}

function clearSavedSessionRecordingArtifacts() {
  clearSessionPlaybackTimer();
  // The same player may already be playing the source text during a retake.
  if (state.sessionRecordingUrl && state.audio.src === state.sessionRecordingUrl) {
    clearAudioListeners();
    state.audio.pause();
    state.audio.currentTime = 0;
  }
  clearSessionRecordingVideoListeners();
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

function clearSpeechRecordingDraft(options = {}) {
  speechRecordingController.clearSpeechRecordingDraft(options);
}

function pauseSpeechVideoTurnRecording() {
  return speechRecordingController.pauseSpeechVideoTurnRecording();
}

function resumeSpeechVideoTurnRecording() {
  return speechRecordingController.resumeSpeechVideoTurnRecording();
}

async function finalizeSpeechTake() {
  return speechRecordingController.finalizeSpeechTake();
}

async function startSpeechTurnRecording(options = {}) {
  return speechRecordingController.startSpeechTurnRecording(options);
}

async function stopSpeechTurnRecording(options = {}) {
  return speechRecordingController.stopSpeechTurnRecording(options);
}

async function startTurnRecording(lineIndex, {
  enabled = state.recordingEnabled,
  video = false,
  statusText = `Recording your turn for line ${lineIndex + 1}…`,
  shouldStart = () => true,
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
    // The caller may have been cancelled while capture setup was pending.
    if (!shouldStart()) {
      return false;
    }
    state.currentRecordingChunks = [];
    state.recordingLineIndex = lineIndex;
    const recorder = new MediaRecorder(stream, mediaRecorderOptions({ video }));
    state.mediaRecorder = recorder;
    recorder.addEventListener("dataavailable", (event) => {
      if (state.mediaRecorder === recorder && event.data?.size) {
        state.currentRecordingChunks.push(event.data);
      }
    });
    stopEffects();
    recorder.start();
    setRecordingIndicator(true);
    setRecordingStatus(statusText);
    return true;
  } catch (error) {
    if (!shouldStart()) {
      return false;
    }
    setRecordingIndicator(false);
    setRecordingStatus(error?.message || (video ? "Camera and microphone access failed." : "Microphone access failed."));
    return false;
  }
}

async function setRecordingEnabled(enabled, { suppressStatus = false } = {}) {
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
      if (!suppressStatus) {
        setRecordingStatus("Recording enabled.");
      }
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
  if (!suppressStatus) {
    setRecordingStatus("Recording off.");
  } else {
    setRecordingStatus("");
  }
  updateSliderLabels();
  return true;
}

async function setSpeechRecordingMode(mode) {
  return speechRecordingController.setSpeechRecordingMode(mode);
}

async function cycleSpeechRecordingMode() {
  return speechRecordingController.cycleSpeechRecordingMode();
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
      if (state.mediaRecorder !== recorder) {
        resolve({ persisted: false, blob: null, lineIndex });
        return;
      }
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
  const loopId = state.activeLoopId;
  if (!preparedResult && !state.recordedTurns.length) {
    state.sessionRecordingPlaybackComplete = false;
    resetSessionRecordingPrompt();
    setRecordingStatus("");
    return;
  }

  setRecordingStatus(
    currentSessionIsSpeech() ? "Preparing your speech recording…" : "Preparing your full session recording…",
  );

  try {
    revokeSessionRecordingUrl();
    const result = preparedResult || await buildSessionRecording();
    if (loopId !== state.activeLoopId) return;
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
    if (currentSessionIsSpeech()) {
      setPhase("Speech recording ready");
      setRecordingStatus("");
    } else {
      setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} is ready.`);
    }
  } catch (error) {
    if (loopId !== state.activeLoopId) return;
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

async function openLibraryPractice(item, options) {
  // A background import may finish after the learner has resumed practice.
  if (state.activeTab !== "setup" || !await confirmOpeningAnotherText()) return false;
  const readyItem = onPhone() ? await loadSoundsForPhone(item) : item;
  if (!readyItem) return false;
  loadItemIntoPractice(readyItem, options);
  return true;
}

// Resolves to null when the learner has moved on meanwhile.
async function loadSoundsForPhone(item) {
  const preview = state.savedPreview;
  const { requestId } = preview;
  Object.assign(preview, { loading: true, message: "Loading the audio…" });
  renderSavedPreview();
  const readyItem = await withPlayableSounds(item, sprechlyApi.fetchBlob);
  if (requestId !== preview.requestId) return null;
  Object.assign(preview, { loading: false, message: "" });
  renderSavedPreview();
  return state.activeTab === "setup" ? readyItem : null;
}

function loadItemIntoPractice(
  item,
  {
    sessionType = "saved",
    preserveRecordingState = false,
    preserveDrafts = false,
    preserveExpansionState = false,
    initialLineId = 0,
    initialIndex = 0,
    initialWordIndex = -1,
  } = {},
) {
  void persistTimedPlaybackProgress({ force: true });
  state.speech.keepSavedPlaybackProgress = false;
  const previousSessionWasSpeech = currentSessionIsSpeech();
  const speechSession = sessionType === "speech";
  const sourceItem = normalizeSavedPreviewItem(item);
  const practiceItem = speechSession ? speechPracticeItemFromSavedItem(sourceItem) : sourceItem;
  const nextIndex = speechSession
    ? 0
    : resolvePracticeLineIndex(practiceItem.lines, { lineId: initialLineId, index: initialIndex });
  closeClearNoteDialog({ restoreFocus: false });
  closeGrammarLegendDialog({ restoreFocus: false });
  stopEverything();
  clearSessionRecordingState();
  resetSpeechPlaybackState();
  resetStatsSessionTracking();
  setRecordingStatus("");
  resetGrammarDictionaryState({ invalidatePending: true });
  state.practiceSessionType = speechSession ? "speech" : "saved";
  if (!preserveExpansionState) {
    state.speech.fullscreen = false;
    state.practiceCardsExpanded = false;
    state.practiceContextHidden = false;
  }
  if (previousSessionWasSpeech && !preserveRecordingState) {
    state.speech.recordingMode = "off";
    releaseMicStream();
  }
  state.currentItem = practiceItem;
  state.practiceSourceItem = sourceItem;
  state.currentIndex = nextIndex;
  lastPlaybackProgressKey = "";
  if (speechSession && Number.isInteger(initialWordIndex) && initialWordIndex >= 0
    && initialWordIndex < speechWordCount()) {
    state.speech.wordIndex = initialWordIndex;
    state.speech.pendingResumeWordIndex = initialWordIndex;
  }
  if (speechSession && practiceItemIsYouTubeSource(sourceItem) && initialWordIndex < 0) {
    const totalWords = Math.max(0, speechWordCount());
    const savedWordIndex = Math.max(0, Math.trunc(Number(sourceItem.playback_progress?.word_index) || 0));
    if (savedWordIndex > 0 && savedWordIndex < totalWords) {
      state.speech.wordIndex = savedWordIndex;
      state.speech.pendingResumeWordIndex = savedWordIndex;
      lastPlaybackProgressKey = `${sourceItem.slug}:${savedWordIndex}:${totalWords}`;
      // This position is already saved. A failed save of the previous text must not count against it.
      playbackProgressSync = playbackProgressSync.then(() => true);
    }
  }
  const playbackSpeed = rememberedPlaybackSpeed(sourceItem, { speech: speechSession });
  setPracticePlaybackSpeed(playbackSpeed);
  if (speechSession) {
    state.speech.speed = playbackSpeed;
    setAudioMuted(false);
  }
  state.speech.audioEnabled = speechSession && speechSourceAudioAvailable();
  state.paused = false;
  state.practiceSidebarMode = "control";
  if (!preserveDrafts) clearPracticeDrafts();
  syncNotesDraftForCurrentLine({ preserveViewMode: false, resetStatus: true });
  syncTabUi();
  updateSliderLabels();

  if (practiceItem.lines?.length) {
    setSentenceCardFromLine(practiceItem.lines[state.currentIndex]);
    void lookupGrammarHintsForLines(practiceItem.lines);
    if (currentSessionIsSpeech()) {
      setSpeechPracticePhase();
    } else {
      const title = currentPracticeTitle();
      setPhase(title || "Ready", title ? "" : "Press play when you are ready.");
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
  const currentItem = currentPracticeSourceItem();
  const speechSession = currentSessionIsSpeech();
  const statusText = `${currentPracticeRecordingLabel({ capitalize: true })} discarded.`;
  if (!currentItem) {
    clearSessionRecordingState();
    setRecordingStatus(statusText);
    return;
  }

  loadItemIntoPractice(currentItem, {
    sessionType: speechSession ? "speech" : "saved",
    preserveRecordingState: speechSession,
    preserveDrafts: true,
  });
  setRecordingStatus(statusText);
}

function animatePracticeModeSwitchButton() {
  const button = practiceModeSwitchButtons().find((candidate) => !candidate.hidden);
  if (!button) {
    return;
  }

  practiceModeSwitchAnimationToken += 1;
  const animationToken = practiceModeSwitchAnimationToken;
  let cleanupTimer = 0;
  const clearFlipState = () => {
    window.clearTimeout(cleanupTimer);
    button.removeEventListener("animationend", clearFlipState);
    if (animationToken === practiceModeSwitchAnimationToken) {
      button.classList.remove("is-flipping");
    }
  };

  button.classList.remove("is-flipping");
  void button.offsetWidth;
  button.addEventListener("animationend", clearFlipState);
  button.classList.add("is-flipping");
  cleanupTimer = window.setTimeout(clearFlipState, 600);
}

async function switchCurrentPracticeMode() {
  const sourceItem = currentPracticeSourceItem();
  if (!sourceItem || !currentLine() || speechTakeFinalizing()) {
    return false;
  }

  const switchingFromSpeech = currentSessionIsSpeech();
  const sourceIsCurrent = () => currentPracticeSourceItem()?.slug === sourceItem.slug
    && currentSessionIsSpeech() === switchingFromSpeech;
  const audioRecordingWasEnabled = state.recordingEnabled;
  const speechRecordingModeBeforeSwitch = speechRecordingModeValue();

  const lost = unsavedPracticeWork();
  if (lost) {
    const confirmed = await confirmPracticeModeSwitchLoss(lost);
    if (!confirmed) {
      return false;
    }
    if (speechTakeFinalizing() || !sourceIsCurrent()) {
      return false;
    }
    await stopTurnRecording({ persist: false, suppressStatus: true });
    if (!sourceIsCurrent()) return false;
  }

  if (switchingFromSpeech) {
    if (!practiceItemHasAudio(sourceItem) || practiceItemIsYouTubeSource(sourceItem)) {
      return false;
    }
    state.speechPracticeWordState = {
      slug: String(sourceItem.slug || "").trim(),
      wordIndex: state.speech.wordIndex,
    };
    const rememberedLineState = rememberedAudioPracticeLineStateForItem(sourceItem);
    loadItemIntoPractice(sourceItem, {
      sessionType: "saved",
      preserveRecordingState: true,
      preserveExpansionState: true,
      initialLineId: rememberedLineState?.lineId || 0,
      initialIndex: rememberedLineState?.index || 0,
    });
    await setRecordingEnabled(speechRecordingModeBeforeSwitch !== "off", { suppressStatus: true });
  } else {
    rememberAudioPracticeLineState(sourceItem);
    const sourceSlug = String(sourceItem.slug || "").trim();
    const initialWordIndex = sourceSlug && state.speechPracticeWordState.slug === sourceSlug
      ? state.speechPracticeWordState.wordIndex
      : -1;
    loadItemIntoPractice(sourceItem, {
      sessionType: "speech",
      preserveRecordingState: true,
      preserveExpansionState: true,
      initialWordIndex,
    });
    state.recordingEnabled = false;
    if (audioRecordingWasEnabled && speechRecordingModeValue() === "audio") {
      state.speech.recordingMode = "off";
    }
    await setSpeechRecordingMode(audioRecordingWasEnabled ? "audio" : "off");
  }
  return currentPracticeSourceItem()?.slug === sourceItem.slug
    && currentSessionIsSpeech() !== switchingFromSpeech;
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
  if (currentSessionIsSpeech()) {
    setRecordingStatus("");
  }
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
  // Finishing a recording removes its listeners, but Repeat can seek and play it again.
  if (!sessionRecordingUsesVideo() && !state.audioCleanup) {
    attachSessionRecordingAudioListeners();
  }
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
      : "",
  );
  if (currentSessionIsSpeech()) {
    setRecordingStatus("");
  }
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
  if (state.sessionRecordingPlaybackComplete) {
    state.sessionRecordingPlaybackComplete = false;
    setPhase("Recording paused", "Press play to resume your stitched session audio.");
    updateTransportMetadata();
  }
  if (!sessionRecordingUsesVideo()) {
    syncSessionPlaybackHighlight();
  }
  updateTransportControls();
}

function resetSpeechSessionRecordingPlaybackPosition({ render = false } = {}) {
  if (!currentSessionIsSpeech()) {
    return;
  }

  state.speechTickStartedAt = 0;
  state.speechTickDurationMs = 0;
  state.speech.meaningPauseSkipWordIndex = null;

  if (!render) {
    return;
  }

  clearWordHighlightClasses();
  const previousWordIndex = state.speech.wordIndex;
  state.speech.wordIndex = 0;
  try {
    centerSpeechFocusWord({ behavior: "auto", force: true });
  } finally {
    state.speech.wordIndex = previousWordIndex;
  }
  clearWordHighlightClasses();
  updateProgress();
}

async function playSessionRecording() {
  if (!state.sessionRecordingUrl || !state.sessionRecordingSegments.length || state.compareSourceAudioPlaying) {
    return;
  }

  stopVoicePreview();
  if (currentSessionIsSpeech()) {
    await pauseSpeechWordPlayback();
    resetSpeechSessionRecordingPlaybackPosition();
    setRecordingStatus("");
  } else {
    await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  }
  focusLine(state.sessionRecordingSegments[0].lineIndex);
  resetSpeechSessionRecordingPlaybackPosition({ render: true });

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

async function endSpeechPractice() {
  if (!currentSessionIsSpeech()) {
    return;
  }

  if (speechTakeFinalizing()) {
    setRecordingStatus("Finishing your speech recording…");
    return;
  }

  if (!speechRecordingEnabled() || speechRecordingReviewReady()) {
    if (speechRecordingReviewReady() && !await confirmDiscardRecording("Reset speech?", endSpeechButton)) return;
    await resetSpeechWordPlayback();
    return;
  }

  const loopId = state.activeLoopId;
  if (!await completeSpeechTakeAfterPlayback() && loopId === state.activeLoopId) {
    await resetSpeechWordPlayback();
  }
}

// Render the provider tiles and voice controls from the same server status.
function renderOpenAiKeyStatus() {
  chatgptController.render();
  openAiKeyController.render(state.serverStatus);
  anthropicKeyController.render(state.serverStatus);
  if (state.serverStatus && !state.serverStatus.unreachable) {
    const { inUse, states, note } = aiOptions(state.serverStatus);
    for (const [name, element] of [
      ["chatgpt", sprechlyDomRefs.aiOptionStateChatgpt],
      ["openai", sprechlyDomRefs.aiOptionStateOpenAi],
      ["anthropic", sprechlyDomRefs.aiOptionStateAnthropic],
    ]) {
      element.textContent = states[name];
      element.classList.toggle("is-in-use", name === inUse);
      element.classList.toggle("is-error", /rejected|attention/.test(states[name]));
    }
    sprechlyDomRefs.appInfoAiSourceNote.textContent = note;
    const voiceReady = openAiSpeechAvailable(state.serverStatus);
    sprechlyDomRefs.appInfoOpenAiVoiceBadge.textContent = voiceReady ? "Ready" : "Needs OpenAI key";
    sprechlyDomRefs.appInfoOpenAiVoiceBadge.classList.toggle("app-info-badge-included", voiceReady);
    sprechlyDomRefs.appInfoOpenAiVoiceBadge.classList.toggle("app-info-badge-billing", !voiceReady);
    sprechlyDomRefs.appInfoOpenAiVoiceKeyButton.textContent = voiceReady ? "Manage OpenAI key" : "Add OpenAI key";
  }
  claudeModelSetting.render(state.serverStatus);
  cardVoiceSetting.render(state.serverStatus);
}

let serverStatusRequest = 0;
async function loadServerStatus({ connectionChange = false } = {}) {
  const request = ++serverStatusRequest;
  try {
    const payload = await getSprechlyApi().getSystemStatus();
    if (request !== serverStatusRequest) return;
    const previousWarning = uiText(normalizeUiText(state.serverStatus?.warning || ""));
    state.serverStatus = payload;
    appInfoDialog.querySelector("[data-backup]").hidden = !payload.local_app_request;
    appInfoDialog.querySelector("[data-phone-access]").hidden = !payload.local_app_request;
    const previousDefaultPrompt = state.defaultVoicePrompt;
    state.defaultVoicePrompt = uiText(payload.default_voice_prompt || state.defaultVoicePrompt);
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
    if (Array.isArray(payload.thorsten_voice_options) && payload.thorsten_voice_options.length) {
      state.defaultThorstenVoice = payload.thorsten_voice_options.includes(payload.default_thorsten_voice)
        ? payload.default_thorsten_voice
        : payload.thorsten_voice_options[0];
    }
    state.defaultSecondaryVoice = firstAlternativeVoice(
      state.defaultVoice,
      secondaryVoiceSelect?.value || state.defaultSecondaryVoice,
      secondaryVoiceSelect,
    );
    if (!connectionChange && state.createProvider === "thorsten_libretranslate") {
      libraryCreateController.setCreateProvider(state.createProvider);
    }
    syncConversationCreateState();
    // On a connection change, only swap out the previous status warning.
    const sourceStatusText = sourceStatus.textContent || "";
    if (!connectionChange || !sourceStatusText || sourceStatusText === previousWarning) {
      setSourceStatus(payload.warning || "");
    }
    if (!connectionChange) {
      setVocabDeckStatus("");
    }
    renderVocabDeck();
    renderOpenAiKeyStatus();
    tagebuchController?.renderFeedbackButton();
    speakingController.refresh();
    speechMeaningsController.syncSpeechMeaningAiReadiness();
    speechEnglishPaneController?.render();
    syncCreateButtonState();
    syncAiComposer();
  } catch (_error) {
    if (request !== serverStatusRequest) return;
    state.serverStatus = { api_key_present: false, unreachable: true };
    setSourceStatus(sprechlyApi.NETWORK_ERROR_MESSAGE);
    syncCreateButtonState();
    syncAiComposer();
    state.savedLibrary.disabled = true;
    renderSavedLibraryList();
    setVocabDeckStatus(sprechlyApi.NETWORK_ERROR_MESSAGE, "error");
    renderVocabDeck();
  }
}

function isTextEntryShortcutTarget(target) {
  if (!(target instanceof Element)) {
    return false;
  }
  return target.isContentEditable
    || Boolean(target.closest("input, textarea, select, [contenteditable='true']"));
}

function letterShortcutBlocked(target) {
  return isTextEntryShortcutTarget(target) || Boolean(document.querySelector("dialog[open]"));
}

// Paused word navigation works from the page itself, the speech text, or the
// speech transport row (e.g. after pausing with Play); any other focused
// control, including meaning-mode buttons added to that row, keeps its arrows.
function shouldIgnoreSpeechWordNavigationShortcut(target) {
  if (isTextEntryShortcutTarget(target) || document.querySelector("dialog[open]")) {
    return true;
  }
  if (!(target instanceof Element) || target === document.body || target === document.documentElement) {
    return false;
  }
  if (target.closest("[data-speech-meaning-control='true']")) {
    return true;
  }
  return !target.closest(".speech-control-actions, #sentenceCard");
}

// Unsaved or in-flight meaning/card edits stay anchored to their word.
function speechWordNavigationBlocked(
  message = "Save or discard this meaning before moving to another word.",
) {
  if (state.vocab.meaning.saving || state.vocab.savingCard) {
    return true;
  }
  if (!speechMeaningHasSavableChange()) {
    return false;
  }
  state.vocab.meaning.status = message;
  state.vocab.meaning.error = true;
  renderContextPanel();
  return true;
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

setupTabButton.addEventListener("click", async () => {
  await activateTab("setup", { focus: true });
});

practiceTabButton.addEventListener("click", async () => {
  await activateTab("practice", { focus: true });
});

// A create screen whose job is still running cannot be left by its own
// back button, so Open Library and Generate audio must not leave it either:
// the learner could not get back to see how it ended.
function setupViewIsBusy() {
  switch (state.setupView) {
    case "create":
      return Boolean(state.creatingText);
    case "speech":
      return Boolean(state.speech.loading);
    case "youtube":
      return Boolean(state.youtubeImport.loading);
    case "easy-german":
      return Boolean(state.easyGermanImport.loading);
    case "ai":
      return Boolean(state.aiText.loading);
    default:
      return false;
  }
}

practiceOpenLibraryButton.addEventListener("click", async () => {
  await activateTab("setup");
  if (!setupViewIsBusy()) {
    setSetupView("library", { focus: true });
  }
});

pendingMeaningsButton.addEventListener("click", async () => {
  await speechMeaningsController.navigatePendingSpeechMeaning();
});

speakingTabButton.addEventListener("click", async () => {
  await activateTab("speaking", { focus: true });
});

vocabTabButton.addEventListener("click", async () => {
  await activateTab("vocab", { focus: true });
});

statsTabButton.addEventListener("click", async () => {
  await activateTab("stats", { focus: true });
});

tagebuchTabButton.addEventListener("click", async () => {
  await activateTab("tagebuch", { focus: true });
});

setupTabButton.addEventListener("keydown", handleTabNavigationKey);
practiceTabButton.addEventListener("keydown", handleTabNavigationKey);
speakingTabButton.addEventListener("keydown", handleTabNavigationKey);
vocabTabButton.addEventListener("keydown", handleTabNavigationKey);
statsTabButton.addEventListener("keydown", handleTabNavigationKey);
tagebuchTabButton.addEventListener("keydown", handleTabNavigationKey);

if (themeToggleButton instanceof HTMLButtonElement) {
  themeToggleButton.addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
}

if (appBrandButton instanceof HTMLButtonElement) {
  appBrandButton.addEventListener("click", () => {
    openAppInfoDialog();
    if (appInfoDialog.querySelector('[data-settings-tab="downloads"][aria-selected="true"]')) {
      void downloadsController.refresh();
    }
  });
}

if (appFullscreenButton instanceof HTMLButtonElement) {
  appFullscreenButton.addEventListener("click", () => {
    void toggleAppFullscreen();
  });
}

if (appInfoDialogCloseButton instanceof HTMLButtonElement) {
  appInfoDialogCloseButton.addEventListener("click", () => {
    closeAppInfoDialog();
  });
}

if (appInfoStreakGoalDecreaseButton instanceof HTMLButtonElement) {
  appInfoStreakGoalDecreaseButton.addEventListener("click", () => {
    void adjustAppInfoStreakGoal(-STREAK_GOAL_MINUTES_STEP);
  });
}

if (appInfoStreakGoalIncreaseButton instanceof HTMLButtonElement) {
  appInfoStreakGoalIncreaseButton.addEventListener("click", () => {
    void adjustAppInfoStreakGoal(STREAK_GOAL_MINUTES_STEP);
  });
}

if (appInfoDailyGoalProgressToggle instanceof HTMLButtonElement) {
  appInfoDailyGoalProgressToggle.addEventListener("click", () => {
    setDailyGoalProgressEnabled(!state.dailyGoalProgressEnabled);
  });
}

if (appInfoGoalCarryOverToggle instanceof HTMLButtonElement) {
  appInfoGoalCarryOverToggle.addEventListener("click", () => {
    setGoalCarryOverEnabled(!state.goalCarryOverEnabled);
  });
}

for (const toggle of listeningModeToggles) {
  toggle.addEventListener("click", () => {
    setListeningModeEnabled(!state.listeningModeEnabled);
  });
}

if (appInfoVocabReviewNotificationsToggle instanceof HTMLButtonElement) {
  appInfoVocabReviewNotificationsToggle.addEventListener("click", () => {
    setVocabReviewNotificationsEnabled(!state.vocabReviewNotificationsEnabled);
  });
}

if (appInfoVocabReviewAudioAutoplayToggle instanceof HTMLButtonElement) {
  appInfoVocabReviewAudioAutoplayToggle.addEventListener("click", () => {
    setVocabReviewAudioAutoplayEnabled(!state.vocabReviewAudioAutoplayEnabled);
  });
}

if (appInfoScrollSensitivityInput instanceof HTMLInputElement) {
  appInfoScrollSensitivityInput.addEventListener("input", () => {
    setSpeechScrollSensitivity(appInfoScrollSensitivityInput.value);
  });
}

bindScaledWheelScroll(sentenceCard, { active: currentSessionIsSpeech });
bindScaledWheelScroll(speechControlPanel, { active: currentSessionIsSpeech });
bindScaledWheelScroll(savedPreviewText, { active: () => state.setupView === "library" });

if (showCreateTextButton instanceof HTMLButtonElement) {
  // The Library's empty state offers the same create flow as New.
  if (savedPreviewCreateButton instanceof HTMLButtonElement) {
    savedPreviewCreateButton.addEventListener("click", () => showCreateTextButton.click());
  }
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

if (chooseThorstenLibreButton instanceof HTMLButtonElement) {
  chooseThorstenLibreButton.addEventListener("click", () => {
    chooseCreateType("create", { provider: "thorsten_libretranslate" });
  });
}

if (chooseSpeechTextButton instanceof HTMLButtonElement) {
  chooseSpeechTextButton.addEventListener("click", () => {
    chooseCreateType("speech");
  });
}

if (chooseYoutubeButton instanceof HTMLButtonElement) {
  chooseYoutubeButton.addEventListener("click", () => {
    chooseCreateType("youtube");
  });
}

bindTagSuggestions();

if (closeCreateChoiceButton instanceof HTMLButtonElement) {
  closeCreateChoiceButton.addEventListener("click", () => {
    closeCreateChoiceDialog();
  });
}

if (chooseEasyGermanButton instanceof HTMLButtonElement) {
  chooseEasyGermanButton.addEventListener("click", () => {
    chooseCreateType("easy-german");
  });
}

if (chooseAiTextButton instanceof HTMLButtonElement) {
  chooseAiTextButton.addEventListener("click", () => {
    chooseCreateType("ai");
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
if (showLibraryFromYoutubeButton instanceof HTMLButtonElement) {
  showLibraryFromYoutubeButton.addEventListener("click", () => {
    setSetupView("library", { focus: true });
  });
}
if (showLibraryFromEasyGermanButton instanceof HTMLButtonElement) {
  showLibraryFromEasyGermanButton.addEventListener("click", () => {
    setSetupView("library", { focus: true });
  });
}
if (showLibraryFromAiButton instanceof HTMLButtonElement) {
  showLibraryFromAiButton.addEventListener("click", () => {
    setSetupView("library", { focus: true });
  });
}

for (const button of practiceModeSwitchButtons()) {
  button.addEventListener("click", async () => {
    const previousSpeechMode = currentSessionIsSpeech();
    await switchCurrentPracticeMode();
    // Focus is not moved to the other bar's switch, so Space plays the new
    // session instead of switching straight back.
    if (currentSessionIsSpeech() !== previousSpeechMode) {
      animatePracticeModeSwitchButton();
    }
  });
}

if (cancelPracticeModeSwitchButton instanceof HTMLButtonElement) {
  cancelPracticeModeSwitchButton.addEventListener("click", () => {
    resolvePracticeModeSwitchDialog(false);
  });
}

if (confirmPracticeModeSwitchButton instanceof HTMLButtonElement) {
  confirmPracticeModeSwitchButton.addEventListener("click", () => {
    resolvePracticeModeSwitchDialog(true, { restoreFocus: false });
  });
}
if (cancelGenerateAudioButton instanceof HTMLButtonElement) {
  cancelGenerateAudioButton.addEventListener("click", () => {
    closeGenerateAudioDialog();
  });
}
if (confirmGenerateAudioButton instanceof HTMLButtonElement) {
  confirmGenerateAudioButton.addEventListener("click", async () => {
    await proceedGenerateAudioForSpeechText(generateAudioProviderValue());
  });
}

chatgptController.bindEvents();
settingsTabs.bindEvents();
aiOptionTabs.bindEvents();
openAiKeyController.bindEvents();
anthropicKeyController.bindEvents();
bindBackgroundSettings(appInfoDialog);
const phoneAccess = bindPhoneAccess(appInfoDialog, { api: sprechlyApi });
bindBackupSettings(appInfoDialog, {
  api: sprechlyApi,
  speech: state.speech,
  onRestored: () => window.removeEventListener("beforeunload", warnBeforeLeavingPractice),
  async prepare({ restoring = false } = {}) {
    if (state.sessionStatus === "running" || speechTakeFinalizing() || speakingController.unsaved()) {
      throw new Error("Pause practice and finish recording first.");
    }
    if (!await tagebuchController.flushAutosave()) {
      throw new Error("Couldn’t save your writing. Check Writing before continuing.");
    }
    const logsSaved = await statsLogQueue.flush();
    if (!await flushPlaybackProgress()) {
      throw new Error("Couldn’t save your playback position. Try again before continuing.");
    }
    let resumeLogs;
    if (!logsSaved) {
      if (restoring) {
        resumeLogs = statsLogQueue.setAsideForRestore(() => window.confirm(
          "Sprechly couldn’t save practice time. Keep a separate copy in this browser and restore anyway? "
          + "Pending time won’t be added to the restored data. Cancel to keep retrying.",
        ));
      }
      if (!resumeLogs) throw new Error("Practice time is still waiting to save. Close other Sprechly tabs and try again.");
    }
    if (restoring) {
      try {
        const resumeDraft = tagebuchController.setAsideForRestore();
        return () => {
          resumeLogs?.();
          resumeDraft?.();
        };
      } catch (error) {
        resumeLogs?.();
        throw error;
      }
    }
  },
});
libraryCreateController.bindEvents();
librarySpeechCreateController.bindEvents();
libraryYoutubeCreateController.bindEvents();
libraryEasyGermanCreateController.bindEvents();
libraryAiCreateController.bindEvents();
savedLibraryController.bindEvents();
statsDashboardController.bindEvents();
practiceGrammarController.bindEvents();
practiceNotesController.bindEvents();
speechPlaybackController.bindEvents();
youtubeVideoController.bindEvents();
speechLayoutController.bindEvents();
speechEnglishPaneController.bindEvents();
speechCheckpointController.bindEvents();
speechRecordingController.bindEvents();
tagebuchController.bindEvents();
speakingController.bindEvents();
if (supportsAppInfoDialogElement()) {
  appInfoDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeAppInfoDialog();
  });

  appInfoDialog.addEventListener("click", (event) => {
    if (event.target !== appInfoDialog) {
      return;
    }
    closeAppInfoDialog();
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
if (supportsPracticeModeSwitchDialogElement()) {
  practiceModeSwitchDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    resolvePracticeModeSwitchDialog(false);
  });

  practiceModeSwitchDialog.addEventListener("click", (event) => {
    if (event.target !== practiceModeSwitchDialog) {
      return;
    }
    resolvePracticeModeSwitchDialog(false);
  });
}
if (supportsGenerateAudioDialogElement()) {
  generateAudioDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeGenerateAudioDialog();
  });

  generateAudioDialog.addEventListener("click", (event) => {
    if (event.target !== generateAudioDialog) {
      return;
    }
    closeGenerateAudioDialog();
  });
}
voiceSelect.addEventListener("change", async () => {
  syncConversationCreateState();
  await playChosenVoice(voiceSelect.value);
});
conversationSpeakerList?.addEventListener("change", async ({ target }) => {
  if (!(target instanceof HTMLSelectElement)) return;
  syncConversationCreateState();
  await playChosenVoice(target.value);
});

previousButton.addEventListener("click", handlePreviousAction);

restartButton.addEventListener("click", async () => {
  await restartSessionFromBeginning();
});

playPauseButton.addEventListener("click", handlePlayPauseAction);

bindMediaKeys({
  isPlaying: () => (state.sessionRecordingMode ? state.isPlayingSessionRecording : state.sessionStatus === "running"),
  // Speech mode pauses when its window loses focus, so a key must not start it there.
  canPlay: () => !state.appInfoDialog.open && practiceTabIsVisible() && currentLines().length > 0
    && (!currentSessionIsSpeech() || document.hasFocus()),
  toggle: handlePlayPauseAction,
  stopOtherAudio: () => {
    stopVoicePreview();
    stopVocabReviewAudio();
  },
});

nextButton.addEventListener("click", handleNextAction);

if (audioMuteButton instanceof HTMLButtonElement) {
  audioMuteButton.addEventListener("click", () => {
    setAudioMuted(!state.audioMuted);
  });
}

endSessionButton.addEventListener("click", async () => {
  await endCurrentSession();
});

playSessionRecordingButton.addEventListener("click", async () => {
  await playSessionRecording();
});

saveSessionRecordingButton.addEventListener("click", () => {
  if (!state.sessionRecordingBlob || !state.sessionRecordingUrl) {
    return;
  }

  const link = document.createElement("a");
  link.href = state.sessionRecordingUrl;
  link.download = `${sessionRecordingFileName(state.currentItem?.title)}.${sessionRecordingDownloadExtension()}`;
  document.body.append(link);
  link.click();
  link.remove();
  setRecordingStatus(`${currentPracticeRecordingLabel({ capitalize: true })} downloaded.`);
});

discardSessionRecordingButton.addEventListener("click", () => {
  discardSessionRecordingAndResetPractice();
});

vocabDeckController.bindEvents();
vocabBasketController.bindEvents();
if (!onPhone()) void vocabBasketController.load();

for (const [button, direction] of [[rateDecreaseButton, -1], [rateIncreaseButton, 1]]) {
  button.addEventListener("click", () => {
    adjustPracticeStepperInput(rateInput, direction);
    persistPlaybackSpeed(state.practiceSourceItem, rateInput.value);
  });
}
pauseDecreaseButton.addEventListener("click", () => {
  adjustPracticeStepperInput(pauseInput, -1);
});
pauseIncreaseButton.addEventListener("click", () => {
  adjustPracticeStepperInput(pauseInput, 1);
});
rateInput.addEventListener("input", updateSliderLabels);
pauseInput.addEventListener("input", updateSliderLabels);
repeatToggleButton.addEventListener("click", () => {
  state.repeatPlayback = !state.repeatPlayback;
  persistBooleanPreference(REPEAT_PLAY_TWICE_STORAGE_KEY, state.repeatPlayback);
  updateSliderLabels();
});
repeatEnglishToggleButton.addEventListener("click", () => {
  state.repeatEnglishVisible = !state.repeatEnglishVisible;
  persistBooleanPreference(REPEAT_ENGLISH_VISIBLE_STORAGE_KEY, state.repeatEnglishVisible);
  renderPracticeReadingLayout();
  schedulePracticeLayoutUpdate();
});
highlightToggleButton.addEventListener("click", () => {
  state.highlightPlayback = !state.highlightPlayback;
  const currentLine = currentLines()[state.currentIndex];
  if (currentLine) {
    setSentenceCardFromLine(currentLine);
  }
  updateSliderLabels();
});
recordingToggleButton.addEventListener("click", async () => {
  await setRecordingEnabled(!state.recordingEnabled);
});
autoplayToggleButton.addEventListener("click", () => {
  state.autoplayEnabled = !state.autoplayEnabled;
  persistBooleanPreference(REPEAT_AUTOPLAY_STORAGE_KEY, state.autoplayEnabled);
  updateSliderLabels();
});
if (speechFullscreenButton instanceof HTMLButtonElement) {
  speechFullscreenButton.addEventListener("click", () => {
    setPracticeExpansion(!practiceExpansionActive());
  });
}
if (showAudioContextButton instanceof HTMLButtonElement) {
  showAudioContextButton.addEventListener("click", () => {
    setAudioPracticeContextHidden(false);
  });
}

sentenceCard.addEventListener("click", async (event) => {
  if (handlePracticeCardVisibilityToggleClick(event, sentenceCard)) {
    return;
  }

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
    const conversationTurn = target.closest(".speech-conversation-turn");
    const turnStartWordIndex = Number.parseInt(conversationTurn?.dataset.startWordIndex || "", 10);
    if (
      currentSessionIsSpeech()
      && conversationTurn instanceof HTMLElement
      && sentenceCard.contains(conversationTurn)
      && Number.isInteger(turnStartWordIndex)
      && turnStartWordIndex >= 0
    ) {
      event.preventDefault();
      await pausePlaybackForVocabLookup();
      moveSpeechCursorToWord(turnStartWordIndex);
    }
    return;
  }

  const context = wordElement.dataset.contextSentence || currentContextSentence();
  const contextHidden = wordElement.dataset.contextHidden === "true";
  const surfaceWord = wordElement.dataset.surfaceWord || wordElement.textContent || "";
  const tokenIndex = wordElement.dataset.tokenIndex || "";
  const normalizedWord = normalizeVocabWord(surfaceWord);
  if (!normalizedWord || !context) {
    return;
  }

  // Looking up a word ends in saving it, which a phone may not do. There a tap only moves the cursor.
  if (onPhone() && !currentSessionIsSpeech()) return;
  await pausePlaybackForVocabLookup();
  if (currentSessionIsSpeech()) {
    const clickedWordIndex = Number.parseInt(tokenIndex, 10);
    if (Number.isInteger(clickedWordIndex) && clickedWordIndex >= 0) {
      moveSpeechCursorToWord(clickedWordIndex);
    }
    if (onPhone()) return;
    await activateSpeechMeaningWord(surfaceWord, tokenIndex, normalizedWord, context, {
      contextHidden,
      autoCopyPrompt: true,
    });
    return;
  }

  await activateVocabWord(surfaceWord, tokenIndex, normalizedWord, context, {
    contextHidden,
    autoCopyPrompt: true,
  });
});

translationCard.addEventListener("click", (event) => {
  handlePracticeCardVisibilityToggleClick(event, translationCard);
});

transcriptPanel.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }

  const hideAudioContext = target.closest("[data-action='hide-audio-context']");
  if (hideAudioContext instanceof HTMLButtonElement) {
    event.preventDefault();
    setAudioPracticeContextHidden(true);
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

  const lineAudioButton = target.closest("[data-action='toggle-line-audio']");
  if (lineAudioButton instanceof HTMLButtonElement) {
    event.preventDefault();
    void toggleLineAudio(Number(lineAudioButton.dataset.lineIndex));
    return;
  }

  const transcriptLine = target.closest(".transcript-line");
  if (transcriptLine instanceof HTMLElement) {
    const lineIndex = Number.parseInt(transcriptLine.dataset.lineIndex || "", 10);
    if (!Number.isInteger(lineIndex)) {
      return;
    }
    if (currentSessionIsSpeech()) {
      focusLine(lineIndex);
    } else if (!String(window.getSelection() || "")) {
      // Dragging over text to copy it is not a jump.
      void practicePlaybackController.jumpToLine(lineIndex);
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
});

transcriptPanel.addEventListener("input", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLTextAreaElement)) {
    return;
  }

  if (speechMeaningsController.handleMeaningInput(target)) {
    return;
  }
});

window.addEventListener("resize", () => {
  scheduleAppLayoutUpdate();
});

// Only fetch when the next review or midnight has arrived.
window.setInterval(syncDailyActivity, VOCAB_DECK_CLOCK_POLL_MS);

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    void persistTimedPlaybackProgress({ force: true, keepalive: true });
    pauseSpeechPlaybackForBackground();
    return;
  }

  syncSpeechPlayPauseButtonState();
  syncDailyActivity();
});

window.addEventListener("blur", () => {
  pauseSpeechPlaybackForBackground();
});

window.addEventListener("focus", () => {
  syncSpeechPlayPauseButtonState();
  syncDailyActivity();
});

window.addEventListener("pagehide", () => {
  statsLogQueue.close();
  void persistTimedPlaybackProgress({ force: true, keepalive: true });
  pauseSpeechPlaybackForBackground();
});

window.addEventListener("pageshow", () => {
  statsLogQueue.reopen();
});
window.addEventListener("online", statsLogQueue.reopen);

window.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || state.practiceModeSwitchDialog.open
      || state.vocab.mode !== "vocab" || !practiceTabIsVisible()) {
    return;
  }

  event.preventDefault();
  clearActiveVocabHelp();
});

// A [data-settings-open] outside Settings, such as the "Sprechly settings" link
// in an Ask AI message, opens Settings on its tab. settings-tabs.js handles
// the ones inside.
document.addEventListener("click", (event) => {
  const opener = event.target instanceof Element ? event.target.closest("[data-settings-open]") : null;
  if (!opener || appInfoDialog.contains(opener)) {
    return;
  }
  event.preventDefault();
  openSettingsTab(opener.dataset.settingsOpen, opener);
});

// Let go of a button clicked with the pointer, so Space plays instead of pressing
// it again. Keyboard clicks (detail 0) keep their place.
document.addEventListener("click", (event) => {
  const button = event.target instanceof Element
    ? event.target.closest(".app-header button, #practiceTabPanel button")
    : null;
  if (event.detail > 0 && button && button === document.activeElement) {
    button.blur();
  }
});

// "?" opens the list of shortcuts in Settings.
window.addEventListener("keydown", (event) => {
  if (
    event.key !== "?"
    || event.repeat
    || onPhone()
    || event.altKey || event.ctrlKey || event.metaKey
    || letterShortcutBlocked(event.target)
  ) {
    return;
  }
  event.preventDefault();
  const returnFocus = document.activeElement;
  openAppInfoDialog();
  // Return to where the learner was, not to the logo, where Space would
  // reopen Settings instead of playing or revealing.
  state.appInfoDialog.returnFocus = returnFocus instanceof HTMLElement && returnFocus !== document.body
    ? returnFocus
    : null;
  // No focus ring until the learner moves with the keyboard. The blur is for a
  // tab that opening Settings has already focused, ring included.
  document.activeElement?.blur();
  settingsTabs.select("shortcuts", { focus: true, focusVisible: false });
});

// "/" goes to the visible tab's search box. Its own listener, as a German
// keyboard types "/" with Shift.
const searchInputs = [savedSearchInput, vocabSearchInput, tagebuchSearchInput, topicSearchInput];
window.addEventListener("keydown", (event) => {
  if (event.key !== "/" || event.altKey || event.ctrlKey || event.metaKey || letterShortcutBlocked(event.target)) {
    return;
  }
  const input = searchInputs.find((candidate) => !candidate.disabled && candidate.checkVisibility());
  if (input) {
    event.preventDefault();
    input.focus();
    input.select();
  }
});

for (const input of searchInputs) {
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && input.value && !event.isComposing) {
      event.preventDefault();
      input.value = "";
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
}

window.addEventListener("keydown", async (event) => {
  if (event.defaultPrevented) {
    return;
  }

  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
    return;
  }

  if (
    ["ArrowLeft", "ArrowRight"].includes(event.key)
    && practiceTabIsVisible()
    && !shouldIgnoreSpeechWordNavigationShortcut(event.target)
    && speechPlaybackController.moveSpeechCursorByWord(
      event.key === "ArrowRight" ? 1 : -1,
      { repeat: event.repeat },
    )
  ) {
    event.preventDefault();
    return;
  }

  if (event.repeat) {
    return;
  }

  // Letter shortcuts also work while a transport button has focus (e.g. after
  // pausing with the play button), so they only skip text fields and dialogs.
  const letterShortcutAllowed = !letterShortcutBlocked(event.target);

  if (letterShortcutAllowed && await speechShortcutHandler.handleKey(event)) {
    return;
  }

  if (
    letterShortcutAllowed
    && event.key.toLowerCase() === "e"
    && practiceTabIsVisible()
    && !currentSessionIsSpeech()
    && currentLines().length > 0
    && !repeatEnglishCard.hidden
  ) {
    event.preventDefault();
    repeatEnglishToggleButton.click();
    return;
  }

  if (letterShortcutAllowed && state.activeTab === "vocab" && vocabDeckController.handleReviewKey(event)) {
    return;
  }

  if (
    letterShortcutAllowed
    && event.key.toLowerCase() === "b"
    && practiceTabIsVisible()
    && backToControlsButton instanceof HTMLButtonElement
    && !backToControlsButton.hidden
    && !backToControlsButton.disabled
  ) {
    event.preventDefault();
    // A stray B must not drop an unsaved meaning the way a deliberate click can.
    if (
      (vocabMeaningActive() || speechMeaningActive())
      && speechWordNavigationBlocked("Save or discard this meaning before going back to controls.")
    ) {
      return;
    }
    backToControlsButton.click();
    return;
  }

  if (
    letterShortcutAllowed
    && event.key.toLowerCase() === "f"
    && (fullscreenEnabled() || currentFullscreenElement())
  ) {
    event.preventDefault();
    await toggleAppFullscreen();
    return;
  }

  if (
    letterShortcutAllowed
    && event.key.toLowerCase() === "t"
    && headerAutoHideController.toggleCollapsed()
  ) {
    event.preventDefault();
    return;
  }

  const shortcutTab = letterShortcutAllowed && {
    l: "setup",
    p: "practice",
    k: "speaking",
    v: "vocab",
    s: "stats",
    w: "tagebuch",
  }[event.key.toLowerCase()];
  if (shortcutTab) {
    event.preventDefault();
    // A stray letter must not end a review or a recording, or drop an unsaved meaning.
    if ((state.activeTab === "vocab" && state.vocabDeck.review.active) || speakingController.running()) {
      return;
    }
    if (
      practiceTabIsVisible()
      && (vocabMeaningActive() || speechMeaningActive())
      && speechWordNavigationBlocked("Save or discard this meaning before switching tabs.")
    ) {
      return;
    }
    // No focus on the tab button, so Space and arrows keep controlling playback.
    await activateTab(shortcutTab);
    return;
  }

  // Transport keys (Space, Left/Right) control practice playback, so other
  // tabs (e.g. a Vocab review) must not trigger them.
  if (!practiceTabIsVisible() || shouldIgnoreTransportShortcuts(event.target)) {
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

// Held arrows skip per-step progress saves; save the final word on release.
window.addEventListener("keyup", (event) => {
  if (
    ["ArrowLeft", "ArrowRight"].includes(event.key)
    && practiceTabIsVisible()
    && currentSessionIsSpeech()
    && !state.speech.playing
  ) {
    void persistTimedPlaybackProgress();
  }
});

window.addEventListener("beforeunload", warnBeforeLeavingPractice);

function warnBeforeLeavingPractice(event) {
  if (!unsavedPracticeWork() && !speakingController.unsaved()) return;
  event.preventDefault();
  event.returnValue = true;
}

window.addEventListener("pagehide", (event) => {
  if (event.persisted) return;
  stopAppFullscreenClock();
  if (practiceLayoutFrame) {
    window.cancelAnimationFrame(practiceLayoutFrame);
    practiceLayoutFrame = null;
  }
  if (savedLibraryLayoutFrame) {
    window.cancelAnimationFrame(savedLibraryLayoutFrame);
    savedLibraryLayoutFrame = null;
  }
  if (vocabDeckLayoutFrame) {
    window.cancelAnimationFrame(vocabDeckLayoutFrame);
    vocabDeckLayoutFrame = null;
  }
  if (statsPanelLayoutFrame) {
    window.cancelAnimationFrame(statsPanelLayoutFrame);
    statsPanelLayoutFrame = null;
  }
  if (speakingPanelLayoutFrame) {
    window.cancelAnimationFrame(speakingPanelLayoutFrame);
    speakingPanelLayoutFrame = null;
  }
  if (tagebuchPanelLayoutFrame) {
    window.cancelAnimationFrame(tagebuchPanelLayoutFrame);
    tagebuchPanelLayoutFrame = null;
  }
  clearCreatePreviewDebounce();
  stopEverything();
  stopVoicePreview();
  revokeSessionRecordingUrl();
  releaseMicStream();
});

async function init() {
  if (!onPhone()) void tagebuchController.refreshSummaries();
  void statsLogQueue.restore().then((restored) => {
    if (restored) void refreshStatsSummary();
  });
  applyTheme(storedThemePreference() || DEFAULT_THEME, { persist: false });
  syncAppFullscreenUi();
  initializeAppBrandLogo();
  initializeDailyGoalHeaderProgress();
  setBrandLogoSpeaking(false);
  loadPersistedGrammarHintSettings(state);
  void practiceGrammarController.refreshGrammarStatus({ silent: true });
  updateSliderLabels();
  resetSessionRecordingPrompt();
  clearPracticeDrafts();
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
  renderAppInfoStreakGoalControls();
  renderAppInfoDailyGoalProgressControl();
  renderGoalCarryOverControl();
  renderListeningModeControl();
  renderAppInfoVocabReviewNotificationsControl();
  renderVocabReviewAudioAutoplayControl();
  renderAppInfoScrollSensitivityControl();
  const statsReady = refreshStatsSummary();
  const vocabReady = vocabDeckController.loadDeck({ silent: true, summaryOnly: true });
  await loadServerStatus();
  try {
    await refreshLibrary({ selectFirst: true });
  } catch (error) {
    state.savedLibrary.disabled = true;
    renderSavedLibraryList();
    clearSavedPreview({ preserveMessage: true });
    state.savedPreview.message = error?.message || sprechlyApi.NETWORK_ERROR_MESSAGE;
    state.savedPreview.errorMessage = state.savedPreview.message;
    renderSavedPreview();
    setSourceStatus(error?.message || sprechlyApi.NETWORK_ERROR_MESSAGE);
  }
  await Promise.all([statsReady, vocabReady]);
  renderAppInfoStreakGoalControls();
  renderAppInfoDailyGoalProgressControl();
  renderGoalCarryOverControl();
  renderListeningModeControl();
  renderAppInfoVocabReviewNotificationsControl();
  renderVocabReviewAudioAutoplayControl();
  renderAppInfoScrollSensitivityControl();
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
  syncAppFullscreenUi();
});

document.addEventListener("fullscreenchange", () => {
  syncAppFullscreenUi();
  scheduleAppLayoutUpdate();
});

document.addEventListener("webkitfullscreenchange", () => {
  syncAppFullscreenUi();
  scheduleAppLayoutUpdate();
});

createAppShellResizeController({
  appShell,
  fullWidthToggle: appInfoFullWidthToggle,
  onScaleChange: scheduleAppLayoutUpdate,
});

const headerAutoHideController = createHeaderAutoHideController({
  appShell,
  appHeader,
  toggleButton: appInfoHeaderAutoHideToggle,
  collapseButton: appHeaderCollapseButton,
  expandButton: appHeaderExpandButton,
  onLayoutChange: scheduleAppLayoutUpdate,
  canSlide: () => !(practiceTabIsVisible() && speechTextIsLong()),
});

createServerStatusController({ indicator: serverOfflineIndicator });
setUpPhonePage({
  hiddenTabButtons: [statsTabButton, tagebuchTabButton],
  settingsButton: appBrandButton,
  offlineNotice: phoneOfflineNotice,
  signInNotice: phoneSignInNotice,
});

init();
