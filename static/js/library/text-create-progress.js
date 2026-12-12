// Polls GET /api/library/from-text/progress for a create request that is
// still running. Shared by the text and AI creation screens, which send the
// operation id with their create request as `progress_id`.

export const TEXT_CREATE_PROGRESS_POLL_MS = 500;

// How often, and for how many failed lookups in a row, to check on a create
// request whose response never arrived.
const LOST_RESPONSE_CHECK_MS = 1000;
const LOST_RESPONSE_MAX_FAILED_CHECKS = 3;

const UNVERIFIED_SAVE_MESSAGE = "Lost contact with Sprechly, so it is not clear whether the text was saved. "
  + "Check the Library before trying again.";

export function textCreateOperationId(viewport = globalThis, prefix = "create") {
  const cryptoSource = viewport?.crypto || globalThis.crypto;
  if (typeof cryptoSource?.randomUUID === "function") {
    return cryptoSource.randomUUID();
  }
  const timestamp = Date.now().toString(36);
  const random = Math.random().toString(36).slice(2, 10);
  return `${prefix}-${timestamp}-${random}`;
}

// isCurrent(operationId) says whether that operation is still the one being
// shown; polling stops as soon as it is not. onProgress receives each payload.
// A failed poll is ignored (onError is told), since the create request
// reports its own failure.
export function createTextCreateProgressPoller({
  api,
  viewport = globalThis,
  intervalMs = TEXT_CREATE_PROGRESS_POLL_MS,
  isCurrent = () => true,
  onProgress = () => {},
  onError = () => {},
} = {}) {
  let timer = 0;
  // Bumped by every stop() and start(), so a poll whose request is already
  // in flight can tell it was cancelled and neither reports nor reschedules.
  let generation = 0;

  function stop() {
    generation += 1;
    if (!timer) {
      return;
    }
    viewport.clearTimeout?.(timer);
    timer = 0;
  }

  function schedule(operationId, pollGeneration) {
    const live = () => pollGeneration === generation && isCurrent(operationId);
    timer = viewport.setTimeout(async () => {
      timer = 0;
      if (!live()) {
        return;
      }
      try {
        const payload = await api.getLibraryTextCreateProgress(operationId);
        if (!live()) {
          return;
        }
        onProgress(payload);
      } catch (_error) {
        if (live()) {
          onError();
        }
      }
      if (live()) {
        schedule(operationId, pollGeneration);
      }
    }, intervalMs);
  }

  function start(operationId) {
    stop();
    if (!operationId || !api?.getLibraryTextCreateProgress || !viewport?.setTimeout) {
      return;
    }
    schedule(operationId, generation);
  }

  // Check the original job before offering a retry that could bill the learner twice.
  async function recover(operationId, refreshLibrary) {
    stop();
    const recovery = generation;
    let failedChecks = 0;
    while (api?.getLibraryTextCreateProgress && failedChecks < LOST_RESPONSE_MAX_FAILED_CHECKS) {
      await new Promise((resolve) => viewport.setTimeout(resolve, LOST_RESPONSE_CHECK_MS));
      if (generation !== recovery) {
        return;
      }
      let progress;
      try {
        progress = await api.getLibraryTextCreateProgress(operationId);
      } catch (_error) {
        failedChecks += 1;
        continue;
      }
      if (generation !== recovery) {
        return;
      }
      failedChecks = 0;
      if (progress?.active) {
        onProgress(progress);
        continue;
      }
      if (progress?.phase === "complete") {
        try {
          await refreshLibrary();
        } catch (_error) {
          // A failed refresh does not undo a confirmed save.
        }
        if (generation === recovery) {
          return { saved: true, message: "Your text was saved to the library." };
        }
        return;
      }
      if (progress?.phase === "error") {
        return { saved: false, message: progress.error || "Could not generate the text." };
      }
      break;
    }
    if (generation === recovery) {
      return { saved: false, message: UNVERIFIED_SAVE_MESSAGE };
    }
  }

  return { start, stop, recover };
}
