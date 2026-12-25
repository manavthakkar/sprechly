// Keeps the screen on while practice runs, since speaking and listening leave
// the mouse and keyboard still. Browsers drop the lock when the page is hidden,
// so it is asked for again on return.
export function createScreenWakeLock({ root = document, wakeLock = navigator.wakeLock } = {}) {
  let running = false;
  let request = null;

  function sync() {
    const wanted = running && root.visibilityState === "visible";
    if (wanted && !request && wakeLock) {
      const current = wakeLock.request("screen");
      request = current;
      const forget = () => {
        if (request === current) request = null;
      };
      // Refused, for example on low battery: practice goes on without it.
      current.then((lock) => lock.addEventListener("release", forget)).catch(forget);
    } else if (!wanted && request) {
      request.then((lock) => lock.release()).catch(() => {});
      request = null;
    }
  }

  root.addEventListener("visibilitychange", sync);

  return {
    setRunning(value) {
      running = value;
      sync();
    },
  };
}
