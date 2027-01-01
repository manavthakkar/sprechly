const TAB_NAMES = ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"];

function normalizeTabName(name) {
  return TAB_NAMES.includes(name) ? name : "setup";
}

export function createNavigationController({
  state,
  refs,
  callbacks,
  viewport = window,
} = {}) {
  const {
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
  } = refs || {};

  const {
    cancelCompareSourceAudioPlayback,
    currentLines,
    currentPracticeTitle = () => "",
    currentSessionIsSpeech,
    enterSpeaking = () => {},
    hasActiveRepeatWindow,
    interruptCurrentLoop,
    leaveSpeaking = () => {},
    pauseSessionRecordingPlayback,
    pauseSpeechWordPlayback,
    speechPlaybackStarting = () => false,
    refreshStatsSummary,
    refreshTagebuchEntries,
    refreshVocabDeckData,
    schedulePracticeLayoutUpdate,
    scheduleSavedLibraryLayoutUpdate,
    scheduleSpeakingPanelLayoutUpdate = () => {},
    scheduleStatsPanelLayoutUpdate,
    scheduleTagebuchPanelLayoutUpdate,
    scheduleVocabDeckLayoutUpdate,
    setPhase,
    setSessionStatus,
    stopVocabReviewAudio,
    stopVoicePreview,
    updateTransportControls,
    updateTransportMetadata,
    onTabChange = () => {},
  } = callbacks || {};

  const page = viewport.document;
  const defaultPageTitle = page?.title;

  function practiceTabIsEnabled() {
    return true;
  }

  function practiceTabIsVisible() {
    return state.activeTab === "practice" && !practiceTabPanel.hidden;
  }

  function setupTabIsVisible() {
    return state.activeTab === "setup" && !setupTabPanel.hidden;
  }

  function speakingTabIsVisible() {
    return state.activeTab === "speaking" && !speakingTabPanel.hidden;
  }

  function vocabTabIsVisible() {
    return state.activeTab === "vocab" && !vocabTabPanel.hidden;
  }

  function statsTabIsVisible() {
    return state.activeTab === "stats" && !statsTabPanel.hidden;
  }

  function tagebuchTabIsVisible() {
    return state.activeTab === "tagebuch" && !tagebuchTabPanel.hidden;
  }

  function activeTabButton() {
    return tabButtonFor(state.activeTab);
  }

  function tabButtonFor(name) {
    if (name === "practice") {
      return practiceTabButton;
    }
    if (name === "speaking") {
      return speakingTabButton;
    }
    if (name === "vocab") {
      return vocabTabButton;
    }
    if (name === "stats") {
      return statsTabButton;
    }
    if (name === "tagebuch") {
      return tagebuchTabButton;
    }
    return setupTabButton;
  }

  function syncTabUi() {
    if (!practiceTabIsEnabled() && state.activeTab === "practice") {
      state.activeTab = "setup";
    }

    const tabs = [
      { name: "setup", button: setupTabButton, panel: setupTabPanel },
      { name: "practice", button: practiceTabButton, panel: practiceTabPanel },
      { name: "speaking", button: speakingTabButton, panel: speakingTabPanel },
      { name: "vocab", button: vocabTabButton, panel: vocabTabPanel },
      { name: "stats", button: statsTabButton, panel: statsTabPanel },
      { name: "tagebuch", button: tagebuchTabButton, panel: tagebuchTabPanel },
    ];

    practiceTabButton.disabled = !practiceTabIsEnabled();

    for (const tab of tabs) {
      const active = state.activeTab === tab.name;
      tab.button.classList.toggle("active", active);
      tab.button.setAttribute("aria-selected", active ? "true" : "false");
      tab.button.tabIndex = active ? 0 : -1;
      tab.panel.hidden = !active;
    }

    const hasPracticeLines = currentLines().length > 0;
    if (practiceEmptyState instanceof HTMLElement) {
      practiceEmptyState.hidden = hasPracticeLines;
    }
    if (practicePanel instanceof HTMLElement) {
      practicePanel.hidden = !hasPracticeLines;
    }
    if (page) {
      // The text comes first: browsers cut long tab titles off at the end.
      const title = state.activeTab === "practice" && hasPracticeLines ? currentPracticeTitle() : "";
      page.title = title ? `${title} | Sprechly` : defaultPageTitle;
    }
  }

  function setActiveTab(nextTab, { focus = false } = {}) {
    const normalizedTab = normalizeTabName(nextTab);
    if (normalizedTab === "practice" && !practiceTabIsEnabled()) {
      return;
    }

    if (normalizedTab !== "setup") {
      viewport.scrollTo({ top: 0, left: 0, behavior: "auto" });
    }

    state.activeTab = normalizedTab;
    syncTabUi();
    // The browser drops focus from a hidden button only at its next frame, and Space would not play until then.
    if (page?.activeElement?.checkVisibility?.() === false) {
      page.activeElement.blur();
    }
    onTabChange();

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
    if (state.activeTab === "speaking") {
      scheduleSpeakingPanelLayoutUpdate();
    }
    if (state.activeTab === "vocab") {
      scheduleVocabDeckLayoutUpdate();
    }
    if (state.activeTab === "stats") {
      scheduleStatsPanelLayoutUpdate();
    }
    if (state.activeTab === "tagebuch") {
      scheduleTagebuchPanelLayoutUpdate();
    }
  }

  function tabNameForButton(button) {
    if (button === practiceTabButton) {
      return "practice";
    }
    if (button === speakingTabButton) {
      return "speaking";
    }
    if (button === vocabTabButton) {
      return "vocab";
    }
    if (button === statsTabButton) {
      return "stats";
    }
    if (button === tagebuchTabButton) {
      return "tagebuch";
    }
    return "setup";
  }

  function handleTabNavigationKey(event) {
    const navigationKeys = ["ArrowLeft", "ArrowRight", "Home", "End"];
    if (!navigationKeys.includes(event.key)) {
      return;
    }

    event.preventDefault();
    const buttons = [
      setupTabButton, practiceTabButton, speakingTabButton, vocabTabButton, statsTabButton, tagebuchTabButton,
    ].filter((button) => !button.disabled && !button.hidden);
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

    void activateTab(tabNameForButton(buttons[nextIndex]), { focus: true });
  }

  function hasOngoingPracticeActivity() {
    return state.sessionStatus === "running"
      || (currentSessionIsSpeech() && (state.speech.playing || speechPlaybackStarting()))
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

  async function pauseActivePractice() {
    stopVoicePreview();
    if (await preserveSessionRecordingModeForTabSwitch()) {
      return true;
    }
    return terminateActivePracticeSession();
  }

  async function activateTab(nextTab, options = {}) {
    const normalizedTab = normalizeTabName(nextTab);
    // A phone does not have every tab.
    if (tabButtonFor(normalizedTab).hidden) {
      return;
    }
    if (normalizedTab === state.activeTab) {
      if (normalizedTab === "stats" && state.statsNeedsRefresh) {
        await refreshStatsSummary();
      }
      if (normalizedTab === "vocab" && state.vocabDeck.needsRefresh) {
        await refreshVocabDeckData({ silent: false });
      }
      if (normalizedTab === "tagebuch" && state.tagebuch.needsRefresh) {
        await refreshTagebuchEntries({ silent: false });
      }
      return;
    }

    const leavingPractice = state.activeTab === "practice" && normalizedTab !== "practice";
    if (leavingPractice) {
      await pauseActivePractice();
    }

    const leavingVocab = state.activeTab === "vocab" && normalizedTab !== "vocab";
    if (leavingVocab && typeof stopVocabReviewAudio === "function") {
      stopVocabReviewAudio();
    }
    if (state.activeTab === "speaking") {
      void leaveSpeaking();
    }

    setActiveTab(normalizedTab, options);

    if (state.activeTab === "stats" && state.statsNeedsRefresh) {
      await refreshStatsSummary();
    }
    if (state.activeTab === "vocab" && state.vocabDeck.needsRefresh) {
      await refreshVocabDeckData({ silent: false });
    }
    if (state.activeTab === "tagebuch") {
      await refreshTagebuchEntries({ silent: false });
    }
    if (state.activeTab === "speaking") {
      await enterSpeaking();
    }
  }

  return {
    activeTabButton,
    activateTab,
    handleTabNavigationKey,
    hasOngoingPracticeActivity,
    pauseActivePractice,
    practiceTabIsEnabled,
    practiceTabIsVisible,
    preserveSessionRecordingModeForTabSwitch,
    setActiveTab,
    setupTabIsVisible,
    speakingTabIsVisible,
    statsTabIsVisible,
    syncTabUi,
    tagebuchTabIsVisible,
    terminateActivePracticeSession,
    vocabTabIsVisible,
  };
}
