// Polls GET /api/library/from-text/progress for a create request that is
// still running. Shared by the text and AI creation screens, which send the
// operation id with their create request as `progress_id`.

export const TEXT_CREATE_PROGRESS_POLL_MS = 500;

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

  return { start, stop };
}
