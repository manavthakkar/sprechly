// The "i" buttons beside each create form's title. Hover and keyboard focus
// show the description through CSS; this adds what CSS cannot: a click or
// tap toggles it (touch screens have no hover), Escape closes it, and a
// click elsewhere closes an open one.

const INFO_SELECTOR = ".saved-create-info";
const BUTTON_SELECTOR = ".saved-create-info-button";

// Shown right now, whether pinned open by a click or by hover or focus.
function isShown(info) {
  if (info.classList.contains("is-open")) {
    return true;
  }
  if (info.classList.contains("is-dismissed")) {
    return false;
  }
  return info.matches(":hover")
    || Boolean(info.querySelector(`${BUTTON_SELECTOR}:focus-visible`));
}

function setOpen(info, open) {
  info.classList.toggle("is-open", open);
  const button = info.querySelector(BUTTON_SELECTOR);
  if (button instanceof HTMLElement) {
    button.setAttribute("aria-expanded", open ? "true" : "false");
  }
}

export function bindCreateInfoTooltips(root = document) {
  const infos = Array.from(root.querySelectorAll(INFO_SELECTOR));
  if (!infos.length) {
    return;
  }

  infos.forEach((info) => {
    const button = info.querySelector(BUTTON_SELECTOR);
    if (!(button instanceof HTMLButtonElement)) {
      return;
    }

    let lastPointerType = "mouse";
    button.addEventListener("pointerdown", (event) => {
      lastPointerType = event.pointerType || "mouse";
    });

    button.addEventListener("click", (event) => {
      // A tooltip already showing through hover closes on a mouse click,
      // rather than the first click pinning it open with no visible change.
      // A keyboard click (detail 0) or a tap goes by the pinned state alone,
      // so Enter on a focused button pins the tooltip it is showing.
      const byMouse = event.detail > 0 && lastPointerType === "mouse";
      const open = byMouse ? !isShown(info) : !info.classList.contains("is-open");
      infos.forEach((other) => {
        if (other !== info) {
          setOpen(other, false);
        }
      });
      info.classList.remove("is-dismissed");
      setOpen(info, open);
      if (!open) {
        // Closed by the user: stay hidden while still hovered or focused.
        info.classList.add("is-dismissed");
      }
    });

    // Leaving the button lets hover and focus show it again next time.
    info.addEventListener("mouseleave", () => info.classList.remove("is-dismissed"));
    info.addEventListener("focusout", () => {
      info.classList.remove("is-dismissed");
      setOpen(info, false);
    });

    info.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") {
        return;
      }
      if (!isShown(info)) {
        return;
      }
      // Only close the tooltip, not a surrounding dialog or view.
      event.stopPropagation();
      setOpen(info, false);
      info.classList.add("is-dismissed");
    });
  });

  root.addEventListener("pointerdown", (event) => {
    const target = event.target;
    infos.forEach((info) => {
      if (!(target instanceof Node) || !info.contains(target)) {
        setOpen(info, false);
      }
    });
  });

  // Escape with the pointer over a tooltip but focus elsewhere.
  root.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") {
      return;
    }
    infos.forEach((info) => {
      if (info.classList.contains("is-open") || info.matches(":hover")) {
        setOpen(info, false);
        info.classList.add("is-dismissed");
      }
    });
  });
}

// Closes every open tooltip, e.g. when the create form changes. Safari does
// not focus a clicked button, so a tapped tooltip gets no focusout to close it.
export function closeCreateInfoTooltips(root = document) {
  root.querySelectorAll(INFO_SELECTOR).forEach((info) => {
    info.classList.remove("is-dismissed");
    setOpen(info, false);
  });
}
