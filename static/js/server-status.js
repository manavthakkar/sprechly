import { getSystemStatus, onServerReachabilityChange } from "./api.js";

// While the server gives no answer, the header shows Offline and asks again
// every few seconds; any answer, to this or any other request, hides it.
// Coming back to the window also asks once, so a server stopped meanwhile shows
// up before the next save fails.
export const SERVER_RETRY_MS = 5000;

function checkServer() {
  getSystemStatus().catch(() => {});
}

export function createServerStatusController({ indicator, windowRef = window } = {}) {
  if (!(indicator instanceof HTMLElement)) {
    return;
  }
  let retryTimer = null;
  onServerReachabilityChange((reachable) => {
    indicator.hidden = reachable;
    if (reachable) {
      windowRef.clearInterval(retryTimer);
      retryTimer = null;
    } else if (retryTimer === null) {
      retryTimer = windowRef.setInterval(checkServer, SERVER_RETRY_MS);
    }
  });
  windowRef.addEventListener("focus", checkServer);
}
