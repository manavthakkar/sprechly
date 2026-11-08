import { YOUTUBE_VIDEO_VISIBLE_STORAGE_KEY } from "../preferences.js";

const VIDEO_ID_RE = /^[A-Za-z0-9_-]{11}$/u;
const apiLoads = new WeakMap();
const SYNC_INTERVAL_MS = 250;
const DRIFT_TOLERANCE_SECONDS = 0.5;

export function youtubeVideoIdForItem(item) {
  const savedId = String(item?.youtube_video_id || "").trim();
  if (VIDEO_ID_RE.test(savedId)) {
    return savedId;
  }
  for (const value of [item?.youtube_url, item?.source]) {
    const candidate = String(value || "").trim();
    if (!candidate) {
      continue;
    }
    try {
      const url = new URL(candidate.startsWith("//") ? `https:${candidate}`
        : (/^https?:\/\//iu.test(candidate) ? candidate : `https://${candidate}`));
      const host = url.hostname.toLowerCase().replace(/^(?:www|m)\./u, "");
      const parts = url.pathname.split("/").filter(Boolean);
      let id = "";
      if (host === "youtu.be") {
        id = parts[0] || "";
      } else if (["youtube.com", "music.youtube.com", "youtube-nocookie.com"].includes(host)) {
        if (url.pathname === "/watch") {
          id = url.searchParams.get("v") || "";
        } else if (["embed", "shorts", "live", "v"].includes(parts[0])) {
          id = parts[1] || "";
        }
      }
      if (VIDEO_ID_RE.test(id)) {
        return id;
      }
    } catch (_error) {
      // Older library entries may contain a free-form source description.
    }
  }
  return "";
}

export function youtubeVideoIdForImportedItem(item) {
  const sourceKind = String(item?.source_kind || "").trim().toLowerCase();
  // Only an import's own fields mark a YouTube import; a pasted source link does not.
  const youtubeImport = sourceKind
    ? sourceKind === "youtube"
    : Boolean(String(item?.youtube_video_id || "").trim());
  return youtubeImport ? youtubeVideoIdForItem(item) : "";
}

export function nearestYouTubePlaybackRate(rates, requestedRate) {
  const available = Array.isArray(rates) ? rates.filter((rate) => Number.isFinite(rate) && rate > 0) : [];
  const target = Number(requestedRate) || 1;
  return available.reduce((best, rate) => {
    const difference = Math.abs(rate - target) - Math.abs(best - target);
    return difference < -1e-9 || (Math.abs(difference) < 1e-9 && Math.abs(rate - 1) < Math.abs(best - 1))
      ? rate : best;
  }, available[0] || 1);
}

export function localVideoUrlForItem(item, origin) {
  const value = String(item?.video_url || "").trim();
  if (!value) {
    return "";
  }
  try {
    const url = new URL(value, origin);
    const parts = url.pathname.split("/").map(decodeURIComponent);
    if (url.origin === origin && parts.length === 5 && parts[1] === "library"
      && parts[2] === String(item?.slug || "") && parts[3] === "video"
      && /^[A-Za-z0-9_-]+\.(?:mp4|webm)$/u.test(parts[4])) {
      return url.href;
    }
  } catch (_error) {
    // Ignore malformed or unrelated video URLs in older library data.
  }
  return "";
}

export function loadYouTubeIframeApi(windowRef = window) {
  if (windowRef.YT?.Player) {
    return Promise.resolve(windowRef.YT);
  }
  if (apiLoads.has(windowRef)) {
    return apiLoads.get(windowRef);
  }
  const promise = new Promise((resolve, reject) => {
    const script = windowRef.document.createElement("script");
    const previousReady = windowRef.onYouTubeIframeAPIReady;
    const cleanup = () => {
      windowRef.clearTimeout(timeout);
      if (windowRef.onYouTubeIframeAPIReady === onReady) {
        windowRef.onYouTubeIframeAPIReady = previousReady;
      }
      script.onerror = null;
    };
    const fail = () => {
      cleanup();
      script.remove();
      reject(new Error("Could not load the YouTube player."));
    };
    const onReady = () => {
      cleanup();
      if (windowRef.YT?.Player) {
        resolve(windowRef.YT);
      } else {
        script.remove();
        reject(new Error("YouTube player unavailable."));
      }
      if (typeof previousReady === "function") {
        previousReady();
      }
    };
    const timeout = windowRef.setTimeout(fail, 10000);
    windowRef.onYouTubeIframeAPIReady = onReady;
    script.src = "https://www.youtube.com/iframe_api";
    script.async = true;
    script.onerror = fail;
    windowRef.document.head.append(script);
  });
  apiLoads.set(windowRef, promise);
  promise.catch(() => apiLoads.delete(windowRef));
  return promise;
}

export function createYouTubeVideoController({
  refs = {},
  callbacks = {},
  windowRef = window,
  loadApi = () => loadYouTubeIframeApi(windowRef),
} = {}) {
  const {
    youtubeVideoToggleButton: toggle,
    youtubeVideoPanel: panel,
    youtubeVideoHost: host,
    youtubeVideoStatus: status,
    youtubeVideoErrorActions: errorActions,
    youtubeVideoRetryButton: retry,
    youtubeVideoSourceLink: sourceLink,
    speechControlPanel,
  } = refs;
  const {
    currentItem = () => null,
    currentSessionIsSpeech = () => false,
    speechMeaningActive = () => false,
    practiceVisible = () => false,
    playbackSnapshot = () => null,
    onToggleVisibilityChange = () => {},
  } = callbacks;
  let visiblePreference = false;
  try {
    visiblePreference = windowRef.localStorage.getItem(YOUTUBE_VIDEO_VISIBLE_STORAGE_KEY) === "true";
  } catch (_error) {
    // Keep the default when browser storage is unavailable.
  }
  let player = null;
  let ready = false;
  let activeKey = "";
  let revision = 0;
  let syncTimer = null;
  let readyTimer = null;
  let failed = false;
  let blocked = false;
  let lastPausedTime = null;
  let localPlayer = false;
  let fallbackMessage = "";

  function showStatus(message = "", error = false) {
    status.textContent = message;
    status.hidden = !message;
    errorActions.hidden = !error;
  }

  function stopSyncTimer() {
    windowRef.clearInterval(syncTimer);
    syncTimer = null;
  }

  function destroyPlayer() {
    revision += 1;
    stopSyncTimer();
    windowRef.clearTimeout(readyTimer);
    readyTimer = null;
    ready = false;
    const previousPlayer = player;
    player = null;
    localPlayer = false;
    try {
      previousPlayer?.pauseVideo();
      previousPlayer?.destroy();
    } catch (_error) {
      // Removing the iframe also stops it if the API has become unavailable.
    }
    host.replaceChildren();
    lastPausedTime = null;
  }

  function fail(message) {
    destroyPlayer();
    failed = true;
    showStatus(message, true);
  }

  function syncPlayback({ forceSeek = false } = {}) {
    if (!ready || !player || failed) {
      return;
    }
    if (!practiceVisible() || speechMeaningActive()) {
      render();
      return;
    }
    const snapshot = playbackSnapshot();
    const time = Number(snapshot?.timeSeconds);
    const hasPosition = snapshot && Number.isFinite(time) && time >= 0;
    const playing = Boolean(hasPosition && snapshot.playing);
    try {
      player.mute();
      const rate = localPlayer ? (Number(snapshot?.playbackRate) || 1)
        : nearestYouTubePlaybackRate(player.getAvailablePlaybackRates(), snapshot?.playbackRate);
      if (player.getPlaybackRate() !== rate) {
        player.setPlaybackRate(rate);
      }
      if (hasPosition) {
        const drift = Math.abs((Number(player.getCurrentTime()) || 0) - time);
        if (forceSeek || (playing ? drift > DRIFT_TOLERANCE_SECONDS : lastPausedTime !== time)) {
          player.seekTo(time, true);
        }
        lastPausedTime = playing ? null : time;
      }
      const playerState = player.getPlayerState();
      if (playing && !blocked) {
        if (playerState !== 1 && playerState !== 3) {
          player.playVideo();
        }
        if (syncTimer === null) {
          syncTimer = windowRef.setInterval(syncPlayback, SYNC_INTERVAL_MS);
        }
      } else {
        if (playerState === 1 || playerState === 3) {
          player.pauseVideo();
        }
        stopSyncTimer();
      }
    } catch (_error) {
      fail("Video unavailable. Speech practice can continue.");
    }
  }

  function mountLocal(videoUrl, videoId, item) {
    const requestRevision = revision;
    const video = windowRef.document.createElement("video");
    video.className = "youtube-local-video";
    video.setAttribute("aria-label", `Video: ${String(item?.title || "Practice text")}`);
    video.muted = true;
    video.defaultMuted = true;
    video.playsInline = true;
    video.controls = false;
    video.preload = "metadata";
    localPlayer = true;
    showStatus("Loading downloaded video…");

    const fallbackToYouTube = () => {
      if (requestRevision !== revision) {
        return;
      }
      destroyPlayer();
      fallbackMessage = "Downloaded video unavailable. Playing from YouTube.";
      void mount(videoId, item);
    };
    player = {
      mute() { video.muted = true; },
      getPlaybackRate() { return video.playbackRate; },
      setPlaybackRate(rate) { video.playbackRate = rate; },
      getCurrentTime() { return video.currentTime; },
      seekTo(time) {
        video.currentTime = Number.isFinite(video.duration)
          ? Math.min(time, Math.max(0, video.duration - 0.01)) : time;
      },
      getPlayerState() { return video.paused ? 2 : (video.readyState >= 3 ? 1 : 3); },
      playVideo() {
        const playback = video.play();
        playback?.catch((error) => {
          // Pausing or seeking can cancel a pending play request on healthy media.
          if (error?.name !== "AbortError") {
            fallbackToYouTube();
          }
        });
      },
      pauseVideo() { video.pause(); },
      destroy() { video.removeAttribute("src"); video.load(); },
    };
    video.addEventListener("loadedmetadata", () => {
      if (requestRevision !== revision) {
        return;
      }
      windowRef.clearTimeout(readyTimer);
      readyTimer = null;
      ready = true;
      showStatus();
      syncPlayback({ forceSeek: true });
    });
    video.addEventListener("error", fallbackToYouTube);
    for (const event of ["playing", "waiting", "pause", "seeked"]) {
      video.addEventListener(event, () => {
        if (requestRevision === revision) {
          syncPlayback();
        }
      });
    }
    readyTimer = windowRef.setTimeout(fallbackToYouTube, 15000);
    host.append(video);
    video.src = videoUrl;
  }

  async function mount(videoId, item) {
    const requestRevision = revision;
    showStatus("Loading YouTube video…");
    try {
      const api = await loadApi();
      if (requestRevision !== revision) {
        return;
      }
      const iframe = windowRef.document.createElement("iframe");
      const parameters = new URLSearchParams({
        enablejsapi: "1", origin: windowRef.location.origin,
        controls: "0", disablekb: "1", playsinline: "1", fs: "0", rel: "0",
      });
      iframe.src = `https://www.youtube-nocookie.com/embed/${videoId}?${parameters}`;
      iframe.title = `YouTube video: ${String(item?.title || "Practice text")}`;
      iframe.allow = "autoplay; encrypted-media";
      iframe.referrerPolicy = "strict-origin-when-cross-origin";
      host.append(iframe);
      readyTimer = windowRef.setTimeout(() => {
        if (requestRevision === revision) {
          fail("Could not load this video. Speech practice can continue.");
        }
      }, 15000);
      player = new api.Player(iframe, {
        events: {
          onReady() {
            if (requestRevision !== revision) {
              return;
            }
            windowRef.clearTimeout(readyTimer);
            readyTimer = null;
            ready = true;
            showStatus(fallbackMessage);
            syncPlayback({ forceSeek: true });
          },
          onStateChange() {
            if (requestRevision === revision) {
              syncPlayback();
            }
          },
          onAutoplayBlocked() {
            if (requestRevision !== revision) {
              return;
            }
            blocked = true;
            stopSyncTimer();
            showStatus("Video playback was blocked. Retry to reconnect it to speech playback.", true);
          },
          onError() {
            if (requestRevision === revision) {
              fail("This video cannot be embedded. Speech practice can continue.");
            }
          },
        },
      });
    } catch (_error) {
      if (requestRevision === revision) {
        fail("Could not load the YouTube video. Speech practice can continue.");
      }
    }
  }

  function render() {
    if (!toggle || !panel || !host || !status || !errorActions) {
      return;
    }
    const item = currentItem();
    const videoId = currentSessionIsSpeech() ? youtubeVideoIdForImportedItem(item) : "";
    const videoUrl = localVideoUrlForItem(item, windowRef.location.origin);
    const meaningActive = speechMeaningActive();
    const showVideo = Boolean(videoId && visiblePreference && !meaningActive);
    if (toggle.hidden !== !videoId) {
      toggle.hidden = !videoId;
      onToggleVisibilityChange();
    }
    toggle.disabled = meaningActive;
    toggle.setAttribute("aria-pressed", showVideo ? "true" : "false");
    const label = showVideo ? "Hide YouTube video" : "Show YouTube video";
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
    panel.hidden = !showVideo || !practiceVisible();
    speechControlPanel?.classList.toggle("has-video", !panel.hidden);
    const key = panel.hidden ? "" : `${item?.slug || ""}:${videoId}:${videoUrl}`;
    if (key !== activeKey) {
      destroyPlayer();
      activeKey = key;
      failed = false;
      blocked = false;
      fallbackMessage = item?.video_download_error ? "Video download failed. Playing from YouTube." : "";
      showStatus();
      if (key) {
        sourceLink.href = `https://www.youtube.com/watch?v=${videoId}`;
        if (videoUrl) {
          mountLocal(videoUrl, videoId, item);
        } else {
          void mount(videoId, item);
        }
      }
    }
    syncPlayback();
  }

  function bindEvents() {
    toggle?.addEventListener("click", () => {
      if (speechMeaningActive()) {
        return;
      }
      visiblePreference = !visiblePreference;
      try {
        windowRef.localStorage.setItem(YOUTUBE_VIDEO_VISIBLE_STORAGE_KEY, String(visiblePreference));
      } catch (_error) {
        // Preserve the choice for this session when browser storage is unavailable.
      }
      render();
    });
    retry?.addEventListener("click", () => {
      destroyPlayer();
      activeKey = "";
      render();
    });
  }

  return { bindEvents, render, syncPlayback };
}
