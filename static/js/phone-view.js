import { onServerReachabilityChange, onSignInChange } from "./api.js";
import { versionedMediaUrl } from "./audio/media.js";

// The page as the server for phones sends it: only the exercises (sprechly/phone_handler.py).
// features/phone.css hides what that server refuses.
export function onPhone(root = document) {
  return root.documentElement.hasAttribute("data-phone");
}

// Held sideways, a phone is wide enough for the layout of a computer but much too low for it.
// A page 720 px wide gets the layout for small screens, which scrolls as a whole.
function useSmallLayoutSideways() {
  const viewport = document.querySelector('meta[name="viewport"]');
  const upright = viewport.content;
  const { screen } = window;
  const adjust = () => {
    const sideways = screen.orientation.type.startsWith("landscape")
      && Math.min(screen.width, screen.height) < 500 && Math.max(screen.width, screen.height) > 720;
    viewport.content = sideways ? "width=720, viewport-fit=cover" : upright;
  };
  screen.orientation.addEventListener("change", adjust);
  adjust();
}

export function setUpPhonePage({ hiddenTabButtons, settingsButton, offlineNotice, signInNotice }) {
  if (!onPhone()) return;
  if (window.screen.orientation) useSmallLayoutSideways();
  for (const button of hiddenTabButtons) button.hidden = true;
  settingsButton.inert = true;
  onServerReachabilityChange((reachable) => {
    offlineNotice.hidden = reachable;
  });
  onSignInChange((signedIn) => {
    signInNotice.hidden = signedIn;
  });
}

const fetchedSounds = new Map();

// A phone fetches each sound as a whole before it plays. A weak Wi-Fi then can't break a sentence, and it also
// works where a browser won't stream from a server with its own certificate, as older iPhones do.
export async function playableUrl(url, fetchBlob) {
  if (!url || !onPhone()) return url;
  try {
    if (!fetchedSounds.has(url)) {
      fetchedSounds.set(url, fetchBlob(url).then((blob) => URL.createObjectURL(blob)));
    }
    return await fetchedSounds.get(url);
  } catch {
    fetchedSounds.delete(url);
    return url;
  }
}

export async function withPlayableSounds(item, fetchBlob) {
  const lines = await Promise.all((item?.lines || []).map(async (line) => ({
    ...line, audio_url: await playableUrl(versionedMediaUrl(line.audio_url, line.audio_cache_key), fetchBlob),
  })));
  return { ...item, lines };
}
