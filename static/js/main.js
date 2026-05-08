import { installApiBridge } from "./api.js";
import { installAudioMediaBridge } from "./audio/media.js";
import { installDomBridge } from "./dom.js";
import { installLibraryCreateBridge } from "./library/create.js";
import { installLibrarySpeechCreateBridge } from "./library/speech-create.js";
import { installSavedLibraryBridge } from "./library/saved.js";
import { installLibraryTagsBridge } from "./library/tags.js";
import { installMarkdownBridge } from "./markdown.js";
import { installNavigationBridge } from "./navigation.js";
import { installPracticeGrammarBridge } from "./practice/grammar.js";
import { installPracticeNotesBridge } from "./practice/notes.js";
import { installPracticePlaybackBridge } from "./practice/playback.js";
import { installPreferencesBridge } from "./preferences.js";
import { installSpeechPlaybackBridge } from "./speech/playback.js";
import { installSpeechMeaningsBridge } from "./speech/meanings.js";
import { installSpeechRecordingBridge } from "./speech/recording.js";
import { installStatsDashboardBridge } from "./stats/dashboard.js";
import { installStateBridge } from "./state.js";
import { installVocabDeckBridge } from "./vocab/deck.js";

const legacyAppScriptUrl = new URL("../../app.js", import.meta.url);

function loadLegacyAppScript() {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = legacyAppScriptUrl.href;
    script.async = false;
    script.dataset.sprechlyEntrypoint = "legacy-app";
    script.addEventListener("load", resolve, { once: true });
    script.addEventListener(
      "error",
      () => reject(new Error("Failed to load the Sprechly application script.")),
      { once: true },
    );
    document.body.append(script);
  });
}

installApiBridge(window);
installAudioMediaBridge(window);
installDomBridge(window);
installLibraryCreateBridge(window);
installLibrarySpeechCreateBridge(window);
installLibraryTagsBridge(window);
installMarkdownBridge(window);
installSavedLibraryBridge(window);
installNavigationBridge(window);
installPracticeGrammarBridge(window);
installPracticeNotesBridge(window);
installPracticePlaybackBridge(window);
installPreferencesBridge(window);
installSpeechMeaningsBridge(window);
installSpeechPlaybackBridge(window);
installSpeechRecordingBridge(window);
installStateBridge(window);
installStatsDashboardBridge(window);
installVocabDeckBridge(window);

loadLegacyAppScript().catch((error) => {
  console.error(error);
});
