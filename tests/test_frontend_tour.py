import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendTourTests(unittest.TestCase):
    def test_intro_steps_use_stable_semantic_targets_in_workflow_order(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

        for target in ("main-navigation", "library-area", "library-new", "creation-options"):
            self.assertIn(f'data-tour="{target}"', index)
        self.assertIn('id="chooseSpeechTextButton" type="button">Only Text</button>', index)
        self.assertIn('id="appTourDragHandle" class="app-tour-drag-handle"', index)

        navigation_step = app.index("target: () => tourMainNavigation")
        library_step = app.index("target: () => tourLibraryArea")
        new_step = app.index("target: () => tourLibraryNewButton")
        options_step = app.index("target: () => tourCreationOptions")
        self.assertLess(navigation_step, library_step)
        self.assertLess(library_step, new_step)
        self.assertLess(new_step, options_step)
        self.assertIn("setActiveTab(step.tab, { focus: false });", app)
        self.assertIn("setActiveTab(context.activeTab, { focus: false });", app)
        self.assertNotIn("activateTab(step.tab, { focus: false })", app)

    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend tour controller")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_tour_persists_first_run_and_restores_the_page_after_finishing(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                let documentRoot = null;

                class FakeElement extends HTMLElement {
                  constructor(rect = { left: 100, top: 100, right: 300, bottom: 180, width: 200, height: 80 }) {
                    super();
                    this.rect = rect;
                    this.hidden = false;
                    this.disabled = false;
                    this.inert = false;
                    this.style = {};
                    this.textContent = "";
                    this.attributes = {};
                    this.listeners = {};
                    this.children = [];
                    this.focusCount = 0;
                    this.scrollCount = 0;
                  }
                  append(...children) {
                    this.children.push(...children);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  removeEventListener(name) {
                    delete this.listeners[name];
                  }
                  replaceChildren(...children) {
                    this.children = children;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  getBoundingClientRect() {
                    const left = Number.parseFloat(this.style.left);
                    const top = Number.parseFloat(this.style.top);
                    const resolvedLeft = Number.isFinite(left) ? left : this.rect.left;
                    const resolvedTop = Number.isFinite(top) ? top : this.rect.top;
                    return {
                      ...this.rect,
                      left: resolvedLeft,
                      top: resolvedTop,
                      right: resolvedLeft + this.rect.width,
                      bottom: resolvedTop + this.rect.height,
                    };
                  }
                  contains(node) {
                    return node === this;
                  }
                  scrollIntoView() {
                    this.scrollCount += 1;
                  }
                  focus() {
                    this.focusCount += 1;
                    documentRoot.activeElement = this;
                  }
                }

                const eventListeners = {};
                documentRoot = {
                  activeElement: null,
                  documentElement: { clientWidth: 1200, clientHeight: 800 },
                  addEventListener(name, listener) { eventListeners[name] = listener; },
                  createElement() { return new FakeElement(); },
                  removeEventListener(name) { delete eventListeners[name]; },
                  contains() { return true; },
                };
                const viewport = {
                  innerWidth: 1200,
                  innerHeight: 800,
                  requestAnimationFrame(callback) { callback(); return 1; },
                  addEventListener(name, listener) { eventListeners[`window:${name}`] = listener; },
                  removeEventListener(name) { delete eventListeners[`window:${name}`]; },
                };
                const values = new Map();
                const storage = {
                  getItem(key) { return values.has(key) ? values.get(key) : null; },
                  setItem(key, value) { values.set(key, value); },
                };

                const tourRoot = new FakeElement();
                tourRoot.hidden = true;
                const tourHighlight = new FakeElement();
                tourHighlight.hidden = true;
                const tourCard = new FakeElement({
                  left: 0, top: 0, right: 360, bottom: 220, width: 360, height: 220,
                });
                const tourDragHandle = new FakeElement();
                const tourStepLabel = new FakeElement();
                const tourTitle = new FakeElement();
                const tourDescription = new FakeElement();
                const tourDetails = new FakeElement();
                const tourProgressFill = new FakeElement();
                const tourSkipButton = new FakeElement();
                const tourBackButton = new FakeElement();
                tourBackButton.hidden = true;
                const tourNextButton = new FakeElement();
                const appShell = new FakeElement();
                const returnFocus = new FakeElement();
                documentRoot.activeElement = returnFocus;
                const firstTarget = new FakeElement();
                const secondTarget = new FakeElement({
                  left: 700, top: 300, right: 1000, bottom: 500, width: 300, height: 200,
                });
                const prepared = [];
                const ended = [];

                const {
                  APP_TOUR_STORAGE_KEY,
                  APP_TOUR_VERSION,
                  appTourHasBeenSeen,
                  createAppTourController,
                } = await import("./static/js/tour.js");

                const controller = createAppTourController({
                  refs: {
                    appShell,
                    tourRoot,
                    tourHighlight,
                    tourCard,
                    tourDragHandle,
                    tourStepLabel,
                    tourTitle,
                    tourDescription,
                    tourDetails,
                    tourProgressFill,
                    tourSkipButton,
                    tourBackButton,
                    tourNextButton,
                  },
                  steps: [
                    { title: "Library", description: "Choose a text", target: firstTarget, tab: "setup", scrollOnSmallScreen: true },
                    {
                      title: "Practice",
                      description: "Speak aloud",
                      details: [
                        { label: "Audio", description: "Listen and repeat." },
                        { label: "Text", description: "Read without audio." },
                      ],
                      target: secondTarget,
                      tab: "practice",
                      scrollOnSmallScreen: true,
                    },
                  ],
                  prepareStep(step) { prepared.push(step.tab); },
                  onEnd(detail) { ended.push(detail.reason); },
                  viewport,
                  documentRoot,
                  storage,
                });

                const autoStartsBefore = controller.shouldAutoStart();
                await controller.start({ focusTarget: returnFocus });
                let backgroundScrollPrevented = false;
                let cardScrollPrevented = false;
                tourRoot.listeners.wheel({
                  target: tourRoot,
                  preventDefault() { backgroundScrollPrevented = true; },
                });
                tourRoot.listeners.wheel({
                  target: tourCard,
                  preventDefault() { cardScrollPrevented = true; },
                });
                let dragPrevented = false;
                let dragKeyStopped = false;
                tourDragHandle.listeners.pointerdown({
                  button: 0,
                  pointerId: 7,
                  clientX: 100,
                  clientY: 100,
                  preventDefault() { dragPrevented = true; },
                  stopPropagation() {},
                });
                eventListeners.pointermove({
                  pointerId: 7,
                  clientX: 200,
                  clientY: 160,
                  preventDefault() {},
                });
                eventListeners.pointerup({ pointerId: 7, preventDefault() {} });
                tourDragHandle.listeners.keydown({
                  key: "ArrowRight",
                  shiftKey: false,
                  preventDefault() {},
                  stopPropagation() { dragKeyStopped = true; },
                });
                const afterStart = {
                  active: controller.isActive(),
                  rootHidden: tourRoot.hidden,
                  rootAriaHidden: tourRoot.attributes["aria-hidden"],
                  shellInert: appShell.inert,
                  step: tourStepLabel.textContent,
                  title: tourTitle.textContent,
                  nextLabel: tourNextButton.textContent,
                  backHidden: tourBackButton.hidden,
                  progress: tourProgressFill.style.width,
                  targetScrolled: firstTarget.scrollCount,
                  nextFocused: tourNextButton.focusCount,
                  detailsHidden: tourDetails.hidden,
                  detailCount: tourDetails.children.length,
                  cardLeft: tourCard.style.left,
                  cardTop: tourCard.style.top,
                  dragPrevented,
                  dragKeyStopped,
                  storedVersion: values.get(APP_TOUR_STORAGE_KEY),
                  backgroundScrollPrevented,
                  cardScrollPrevented,
                };

                viewport.innerWidth = 390;
                await controller.next();
                const afterNext = {
                  step: tourStepLabel.textContent,
                  title: tourTitle.textContent,
                  nextLabel: tourNextButton.textContent,
                  backHidden: tourBackButton.hidden,
                  progress: tourProgressFill.style.width,
                  targetScrolled: secondTarget.scrollCount,
                  detailsHidden: tourDetails.hidden,
                  detailLabels: tourDetails.children.map((item) => item.children[0].textContent),
                  cardLeft: tourCard.style.left,
                  cardTop: tourCard.style.top,
                };

                tourBackButton.focus();
                await controller.back();
                const afterBack = {
                  step: tourStepLabel.textContent,
                  backHidden: tourBackButton.hidden,
                  activeControlIsNext: documentRoot.activeElement === tourNextButton,
                  nextFocusCount: tourNextButton.focusCount,
                };

                await controller.next();
                await controller.next();
                const failingStorageSeen = appTourHasBeenSeen({
                  getItem() { throw new Error("blocked"); },
                });

                console.log(JSON.stringify({
                  autoStartsBefore,
                  autoStartsAfter: controller.shouldAutoStart(),
                  afterStart,
                  afterNext,
                  afterBack,
                  finished: {
                    active: controller.isActive(),
                    rootHidden: tourRoot.hidden,
                    shellInert: appShell.inert,
                    returnFocusCount: returnFocus.focusCount,
                    ended,
                    prepared,
                  },
                  expectedVersion: APP_TOUR_VERSION,
                  failingStorageSeen,
                }));
            """
        )

        self.assertTrue(result["autoStartsBefore"])
        self.assertFalse(result["autoStartsAfter"])
        self.assertEqual(
            result["afterStart"],
            {
                "active": True,
                "rootHidden": False,
                "rootAriaHidden": "false",
                "shellInert": True,
                "step": "Step 1 of 2",
                "title": "Library",
                "nextLabel": "Next",
                "backHidden": True,
                "progress": "50%",
                "targetScrolled": 0,
                "nextFocused": 1,
                "detailsHidden": True,
                "detailCount": 0,
                "cardLeft": "132px",
                "cardTop": "264px",
                "dragPrevented": True,
                "dragKeyStopped": True,
                "storedVersion": result["expectedVersion"],
                "backgroundScrollPrevented": True,
                "cardScrollPrevented": False,
            },
        )
        self.assertEqual(
            result["afterNext"],
            {
                "step": "Step 2 of 2",
                "title": "Practice",
                "nextLabel": "Finish",
                "backHidden": False,
                "progress": "100%",
                "targetScrolled": 1,
                "detailsHidden": False,
                "detailLabels": ["Audio", "Text"],
                "cardLeft": "16px",
                "cardTop": "264px",
            },
        )
        self.assertEqual(
            result["afterBack"],
            {
                "step": "Step 1 of 2",
                "backHidden": True,
                "activeControlIsNext": True,
                "nextFocusCount": 2,
            },
        )
        self.assertEqual(
            result["finished"],
            {
                "active": False,
                "rootHidden": True,
                "shellInert": False,
                "returnFocusCount": 1,
                "ended": ["completed"],
                "prepared": ["setup", "practice", "setup", "practice"],
            },
        )
        self.assertTrue(result["failingStorageSeen"])

    def test_tour_scrolls_offscreen_desktop_target_before_positioning(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                let documentRoot = null;
                class FakeElement extends HTMLElement {
                  constructor(rect = { left: 0, top: 0, right: 200, bottom: 80, width: 200, height: 80 }) {
                    super();
                    this.rect = rect;
                    this.hidden = false;
                    this.disabled = false;
                    this.inert = false;
                    this.style = {};
                    this.attributes = {};
                    this.listeners = {};
                    this.children = [];
                    this.scrollCount = 0;
                    this.focusCount = 0;
                  }
                  addEventListener(name, listener) { this.listeners[name] = listener; }
                  removeEventListener(name) { delete this.listeners[name]; }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                  replaceChildren(...children) { this.children = children; }
                  append(...children) { this.children.push(...children); }
                  contains(node) { return node === this; }
                  getBoundingClientRect() {
                    return { ...this.rect };
                  }
                  scrollIntoView() {
                    this.scrollCount += 1;
                    this.rect = {
                      left: 480, top: 180, right: 720, bottom: 300, width: 240, height: 120,
                    };
                  }
                  focus() {
                    this.focusCount += 1;
                    documentRoot.activeElement = this;
                  }
                }

                const listeners = {};
                documentRoot = {
                  activeElement: null,
                  documentElement: { clientWidth: 1200, clientHeight: 800 },
                  addEventListener(name, listener) { listeners[name] = listener; },
                  removeEventListener(name) { delete listeners[name]; },
                  contains() { return true; },
                  createElement() { return new FakeElement(); },
                };
                const viewport = {
                  innerWidth: 1200,
                  innerHeight: 800,
                  requestAnimationFrame(callback) { callback(); return 1; },
                  addEventListener(name, listener) { listeners[`window:${name}`] = listener; },
                  removeEventListener(name) { delete listeners[`window:${name}`]; },
                };
                const target = new FakeElement({
                  left: 480, top: 1200, right: 720, bottom: 1320, width: 240, height: 120,
                });
                const tourRoot = new FakeElement();
                tourRoot.hidden = true;
                const tourHighlight = new FakeElement();
                tourHighlight.hidden = true;
                const tourCard = new FakeElement({
                  left: 0, top: 0, right: 360, bottom: 220, width: 360, height: 220,
                });
                const tourBackButton = new FakeElement();
                const tourNextButton = new FakeElement();
                const appShell = new FakeElement();

                const { createAppTourController } = await import("./static/js/tour.js");
                const controller = createAppTourController({
                  refs: {
                    appShell,
                    tourRoot,
                    tourHighlight,
                    tourCard,
                    tourBackButton,
                    tourNextButton,
                  },
                  steps: [{
                    title: "Offscreen stats",
                    target,
                    scrollOnSmallScreen: false,
                  }],
                  viewport,
                  documentRoot,
                  storage: { getItem() { return null; }, setItem() {} },
                });

                await controller.start({ markSeen: false });

                console.log(JSON.stringify({
                  scrollCount: target.scrollCount,
                  targetTop: target.rect.top,
                  highlightHidden: tourHighlight.hidden,
                  highlightTop: tourHighlight.style.top,
                  highlightWidth: tourHighlight.style.width,
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "scrollCount": 1,
                "targetTop": 180,
                "highlightHidden": False,
                "highlightTop": "172px",
                "highlightWidth": "256px",
            },
        )


if __name__ == "__main__":
    unittest.main()
