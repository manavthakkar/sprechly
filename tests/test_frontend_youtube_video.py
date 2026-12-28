import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';
import {
  createYouTubeVideoController, youtubeVideoIdForItem,
  nearestYouTubePlaybackRate, loadYouTubeIframeApi, localVideoUrlForItem,
} from './static/js/speech/youtube-video.js';

class Element {
  constructor() {
    this.hidden = false; this.children = []; this.attributes = {}; this.events = {};
    const classes = new Set();
    this.classList = {
      toggle(name, force) { if (force) classes.add(name); else classes.delete(name); },
      contains(name) { return classes.has(name); },
    };
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; if (name === 'src') this.src = ''; }
  addEventListener(name, callback) { this.events[name] = callback; }
  append(child) { this.children.push(child); }
  replaceChildren() { this.children = []; }
  remove() { this.removed = true; }
  click() { this.events.click(); }
  dispatchEvent(event) { this.events[event.type]?.(event); }
}
class Video extends Element {
  constructor() {
    super(); this.currentTime = 0; this.duration = 60; this.playbackRate = 1;
    this.paused = true; this.readyState = 4; this.calls = [];
  }
  play() { this.calls.push('play'); this.paused = false; return Promise.resolve(); }
  pause() { this.calls.push('pause'); this.paused = true; }
  load() { this.calls.push('load'); }
}
function setup({ saved = 'false', loadApi, storageFails = false } = {}) {
  let item = { slug: 'video', title: 'Demo', youtube_video_id: 'nGFZAe2az9Q' };
  let visible = true;
  let speech = true;
  let meaningActive = false;
  let snapshot = { timeSeconds: 8, playbackRate: 1, playing: false };
  let nextTimer = 0;
  const intervals = new Map(), timeouts = new Map(), storage = new Map();
  if (saved !== null) storage.set('sprechly-youtube-video-visible', saved);
  const windowRef = {
    location: { origin: 'http://localhost:8000' },
    document: { createElement: tag => tag === 'video' ? new Video() : new Element(), head: new Element() },
    localStorage: {
      getItem(key) { if (storageFails) throw Error('blocked'); return storage.get(key) ?? null; },
      setItem(key, value) { if (storageFails) throw Error('blocked'); storage.set(key, value); },
    },
    setInterval(callback) { const id = ++nextTimer; intervals.set(id, callback); return id; },
    clearInterval(id) { intervals.delete(id); },
    setTimeout(callback) { const id = ++nextTimer; timeouts.set(id, callback); return id; },
    clearTimeout(id) { timeouts.delete(id); },
  };
  const refs = Object.fromEntries([
    'youtubeVideoToggleButton', 'youtubeVideoPanel', 'youtubeVideoHost', 'youtubeVideoStatus',
    'youtubeVideoErrorActions', 'youtubeVideoRetryButton', 'youtubeVideoSourceLink', 'speechControlPanel',
  ].map(key => [key, new Element()]));
  const players = [];
  let loads = 0;
  class Player {
    constructor(iframe, { events }) {
      this.iframe = iframe; this.events = events; this.calls = [];
      this.time = 0; this.rate = 1; this.state = 5;
      players.push(this);
    }
    mute() { this.calls.push(['mute']); }
    seekTo(time) { this.calls.push(['seek', time]); this.time = time; }
    getCurrentTime() { return this.time; }
    getAvailablePlaybackRates() { return [0.5, 1, 1.5, 2]; }
    getPlaybackRate() { return this.rate; }
    setPlaybackRate(rate) { this.calls.push(['rate', rate]); this.rate = rate; }
    getPlayerState() { return this.state; }
    playVideo() { this.calls.push(['play']); this.state = 1; }
    pauseVideo() { this.calls.push(['pause']); this.state = 2; }
    destroy() { this.destroyed = true; }
  }
  const api = { Player };
  const controller = createYouTubeVideoController({
    refs, windowRef,
    callbacks: {
      currentItem: () => item, currentSessionIsSpeech: () => speech,
      speechMeaningActive: () => meaningActive,
      practiceVisible: () => visible, playbackSnapshot: () => snapshot,
    },
    loadApi: () => { loads++; return loadApi ? loadApi(api) : Promise.resolve(api); },
  });
  controller.bindEvents();
  return {
    controller, refs, players, intervals, timeouts, storage, windowRef, api,
    setItem(value) { item = value; }, setVisible(value) { visible = value; },
    setSpeech(value) { speech = value; }, setSnapshot(value) { snapshot = value; },
    setMeaningActive(value) { meaningActive = value; },
    get loads() { return loads; },
  };
}
const flush = async () => { await Promise.resolve(); await Promise.resolve(); };
"""


class FrontendYouTubeVideoTests(unittest.TestCase):
    def test_local_video_is_preferred_muted_and_synchronized_without_loading_youtube(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.setItem({ slug: 'video', youtube_video_id: 'nGFZAe2az9Q', video_url: '/library/video/video/source.mp4' });
          h.controller.render();
          assert.equal(h.loads, 0);
          const video = h.refs.youtubeVideoHost.children[0];
          assert(video instanceof Video); assert.equal(video.muted, true);
          assert.equal(video.controls, false); assert.equal(video.playsInline, true);
          video.events.loadedmetadata(); assert.equal(video.currentTime, 8);
          h.setSnapshot({ timeSeconds: 12, playbackRate: 1.3, playing: true }); h.controller.syncPlayback();
          assert.equal(video.currentTime, 12); assert.equal(video.playbackRate, 1.3);
          assert.equal(video.paused, false); assert.equal(h.intervals.size, 1);
          h.setSnapshot({ timeSeconds: 18, playbackRate: 1.3, playing: false }); h.controller.syncPlayback();
          assert.equal(video.currentTime, 18); assert.equal(video.paused, true);
          assert.equal(h.intervals.size, 0);
          h.refs.youtubeVideoToggleButton.click();
          assert.equal(video.src, ''); assert(video.calls.includes('load'));
          video.events.loadedmetadata(); video.events.error(); await flush(); assert.equal(h.loads, 0);
        """)

    def test_unplayable_local_video_falls_back_to_youtube_at_current_position(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.setItem({ slug: 'video', youtube_video_id: 'nGFZAe2az9Q', video_url: '/library/video/video/source.webm' });
          h.controller.render(); const video = h.refs.youtubeVideoHost.children[0];
          h.setSnapshot({ timeSeconds: 23, playbackRate: 1.5, playing: true });
          video.events.error(); await flush();
          assert.equal(h.loads, 1); assert.equal(video.src, '');
          const p = h.players[0]; p.events.onReady();
          assert.equal(p.time, 23); assert.equal(p.state, 1);
          assert(h.refs.youtubeVideoStatus.textContent.includes('Playing from YouTube'));
          video.events.error(); await flush(); assert.equal(h.loads, 1);
          h.refs.youtubeVideoRetryButton.click();
          assert.equal(h.players[0].destroyed, true);
          assert(h.refs.youtubeVideoHost.children[0] instanceof Video);
        """)

    def test_interrupted_local_play_keeps_downloaded_video_and_can_resume(self):
        self.run_node_script("""
          for (const interruptedTime of [8, 22]) {
            const h = setup({ saved: 'true' });
            h.setItem({ slug: 'video', youtube_video_id: 'nGFZAe2az9Q', video_url: '/library/video/video/source.mp4' });
            h.controller.render();
            const video = h.refs.youtubeVideoHost.children[0];
            video.events.loadedmetadata();
            const originalSrc = video.src;
            let rejectPlay, resolvePlay;
            video.play = () => {
              video.calls.push('play'); video.paused = false;
              return new Promise((resolve, reject) => { resolvePlay = resolve; rejectPlay = reject; });
            };
            video.pause = () => {
              video.calls.push('pause'); video.paused = true;
              rejectPlay?.(Object.assign(new Error('Interrupted by pause'), { name: 'AbortError' }));
              rejectPlay = null;
            };
            h.setSnapshot({ timeSeconds: 8, playbackRate: 1, playing: true });
            h.controller.syncPlayback();
            h.setSnapshot({ timeSeconds: interruptedTime, playbackRate: 1, playing: false });
            h.controller.syncPlayback(); await flush();
            assert.equal(h.loads, 0);
            assert.equal(h.refs.youtubeVideoHost.children[0], video);
            assert.equal(video.src, originalSrc);
            assert.equal(video.currentTime, interruptedTime);
            assert.equal(video.paused, true);
            assert.equal(h.intervals.size, 0);
            h.setSnapshot({ timeSeconds: interruptedTime, playbackRate: 1, playing: true });
            h.controller.syncPlayback(); resolvePlay(); await flush();
            assert.equal(h.loads, 0); assert.equal(video.paused, false);
            assert.equal(h.intervals.size, 1);
            assert.equal(video.calls.filter(call => call === 'play').length, 2);
          }
        """)

    def test_genuine_local_play_failure_still_falls_back_to_youtube(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.setItem({ slug: 'video', youtube_video_id: 'nGFZAe2az9Q', video_url: '/library/video/video/source.mp4' });
          h.controller.render();
          const video = h.refs.youtubeVideoHost.children[0];
          video.play = () => Promise.reject(Object.assign(new Error('Unsupported media'), { name: 'NotSupportedError' }));
          h.setSnapshot({ timeSeconds: 23, playbackRate: 1.5, playing: true });
          video.events.loadedmetadata(); await flush();
          assert.equal(h.loads, 1); assert.equal(video.src, '');
          const player = h.players[0]; player.events.onReady();
          assert.equal(player.time, 23); assert.equal(player.state, 1);
          assert(h.refs.youtubeVideoStatus.textContent.includes('Playing from YouTube'));
        """)

    def test_local_video_urls_are_same_origin_and_belong_to_current_item(self):
        self.run_node_script("""
          const origin = 'http://localhost:8000';
          assert.equal(localVideoUrlForItem({ slug: 'video', video_url: '/library/video/video/source.mp4' }, origin),
            origin + '/library/video/video/source.mp4');
          for (const video_url of ['https://evil.test/library/video/video/source.mp4',
            '/library/other/video/source.mp4', '/library/video/video/../item.json',
            '/library/video/video/%2Fsource.mp4', '/library/video/audio/001.mp3']) {
            assert.equal(localVideoUrlForItem({ slug: 'video', video_url }, origin), '');
          }
        """)

    def test_creation_form_sends_yes_or_no_choice_and_resets_it_after_import(self):
        self.run_node_script("""
          import { createLibraryYoutubeCreateController } from './static/js/library/youtube-create.js';
          globalThis.HTMLInputElement = globalThis.HTMLSelectElement = globalThis.HTMLButtonElement = globalThis.HTMLElement = Element;
          const payloads = [];
          for (const choice of ['yes', 'no']) {
            const refs = Object.fromEntries(['youtubeTitleInput', 'youtubeUrlInput', 'youtubeDownloadVideoSelect',
              'startYoutubeImportButton', 'youtubeImportStatus', 'youtubeImportProgressLabel'].map(key => [key, new Element()]));
            refs.youtubeTitleInput.value = 'Demo'; refs.youtubeUrlInput.value = 'https://youtu.be/nGFZAe2az9Q';
            refs.youtubeDownloadVideoSelect.value = choice;
            let themedMenuValue = choice;
            refs.youtubeDownloadVideoSelect.addEventListener('change', () => {
              themedMenuValue = refs.youtubeDownloadVideoSelect.value;
            });
            refs.startYoutubeImportButton.textContent = 'Start import';
            refs.startYoutubeImportButton.classList = { toggle() {} };
            refs.youtubeImportStatus.classList = { toggle() {} };
            const state = { youtubeImport: { requestId: 0 }, youtubeTags: [], savedLibrary: {} };
            const c = createLibraryYoutubeCreateController({ state, refs, viewport: setup().windowRef,
              api: {
                async startLibraryYoutubeImport(payload) {
                  payloads.push(payload);
                  assert.equal(refs.youtubeDownloadVideoSelect.disabled, true);
                  return { operation_id: 'yt-1', phase: 'downloading_video', current: 4, total: 7 };
                },
                async getLibraryYoutubeImportStatus() {
                  return { phase: 'complete', item: { slug: 'demo' } };
                },
              },
            });
            c.bindEvents(); refs.startYoutubeImportButton.click();
            for (let step = 0; step < 10; step++) await flush();
            assert.equal(refs.youtubeDownloadVideoSelect.value, 'no');
            assert.equal(themedMenuValue, 'no');
            assert.equal(refs.youtubeDownloadVideoSelect.disabled, false);
          }
          assert.equal(payloads[0].download_video, true);
          assert.equal(payloads[1].download_video, false);
        """)

    def test_video_controls_are_in_the_requested_positions(self):
        class LayoutParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack = [{"children": []}]
                self.nodes = {}

            def handle_starttag(self, tag, attrs):
                node = {"attrs": dict(attrs), "children": [], "parent": self.stack[-1]}
                self.stack[-1]["children"].append(node)
                if node["attrs"].get("id"):
                    self.nodes[node["attrs"]["id"]] = node
                if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
                    self.stack.append(node)

            def handle_endtag(self, _tag):
                self.stack.pop()

            def handle_startendtag(self, tag, attrs):
                previous_depth = len(self.stack)
                self.handle_starttag(tag, attrs)
                if len(self.stack) > previous_depth:
                    self.stack.pop()

        parser = LayoutParser()
        parser.feed((ROOT / "index.html").read_text(encoding="utf-8"))
        toggle = parser.nodes["youtubeVideoToggleButton"]
        self.assertIn("speech-control-actions", toggle["parent"]["attrs"]["class"].split())
        bar = toggle["parent"]["children"]
        listening = parser.nodes["youtubeListeningModeToggle"]
        self.assertIs(bar[bar.index(toggle) - 1], listening)
        self.assertIn("speech-video-divider", bar[bar.index(listening) - 1]["attrs"]["class"].split())
        self.assertIn("data-listening-mode", listening["attrs"])
        self.assertEqual(listening["attrs"]["aria-label"], "Listening mode")
        label = parser.nodes["practiceSidebarLabel"]
        self.assertIn("practice-panel", label["parent"]["attrs"]["class"].split())
        self.assertIs(toggle["parent"]["parent"], parser.nodes["speechControlPanel"])
        self.assertNotIn("speechColumnsSwapButton", parser.nodes)
        grip = parser.nodes["speechColumnsDragHandle"]
        self.assertIn("practice-controls-column", grip["parent"]["attrs"]["class"].split())
        self.assertEqual(toggle["attrs"]["aria-controls"], "youtubeVideoPanel")
        panel = parser.nodes["youtubeVideoPanel"]
        self.assertIs(panel["parent"], parser.nodes["speechControlPanel"])
        siblings = panel["parent"]["children"]
        self.assertIs(siblings[0], panel)
        self.assertIn("speech-control-actions", siblings[1]["attrs"]["class"])
        self.assertIn("speech-control-settings", siblings[2]["attrs"]["class"])

    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the YouTube video controller")
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script + "\nconsole.log(JSON.stringify(true));"],
                cwd=temp_root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(json.loads(completed.stdout))

    def test_video_id_resolution_rejects_unrelated_hosts_and_podcasts(self):
        self.run_node_script("""
          const id = 'nGFZAe2az9Q';
          assert.equal(youtubeVideoIdForItem({ youtube_video_id: id, source: 'unrelated' }), id);
          for (const url of [
            `https://www.youtube.com/watch?v=${id}&t=20`, `youtu.be/${id}`,
            `//m.youtube.com/shorts/${id}`, `https://music.youtube.com/watch?v=${id}`,
            `https://www.youtube-nocookie.com/embed/${id}`, `youtube.com/live/${id}`,
            `youtube.com/v/${id}`,
          ]) {
            assert.equal(youtubeVideoIdForItem({ source: url }), id);
            assert.equal(youtubeVideoIdForItem({ youtube_video_id: 'invalid', youtube_url: url }), id);
          }
          for (const source of ['https://youtube.com.evil.test/watch?v=' + id,
            'https://evil.test/youtube.com/watch?v=' + id, 'https://youtube.com/watch?v=bad',
            'A podcast episode', 'https://youtube.com/watch?v=<script>']) {
            assert.equal(youtubeVideoIdForItem({ source }), '');
          }
          assert.equal(youtubeVideoIdForItem({ source_kind: 'easy_german_podcast' }), '');
        """)

    def test_visibility_is_lazy_persisted_and_survives_storage_failure(self):
        self.run_node_script("""
          const h = setup({ saved: null });
          h.controller.render();
          assert.equal(h.loads, 0);
          assert.equal(h.refs.youtubeVideoPanel.hidden, true);
          assert.equal(h.refs.youtubeVideoToggleButton.hidden, false);
          h.refs.youtubeVideoToggleButton.click(); await flush();
          assert.equal(h.loads, 1);
          assert.equal(h.storage.get('sprechly-youtube-video-visible'), 'true');
          assert.equal(h.refs.youtubeVideoToggleButton.attributes['aria-pressed'], 'true');
          const restored = setup({ saved: h.storage.get('sprechly-youtube-video-visible') });
          restored.controller.render(); await flush();
          assert.equal(restored.players.length, 1);
          const blockedStorage = setup({ saved: null, storageFails: true });
          blockedStorage.controller.render(); blockedStorage.refs.youtubeVideoToggleButton.click();
          await flush();
          assert.equal(blockedStorage.refs.youtubeVideoPanel.hidden, false);
        """)

    def test_non_youtube_imports_hide_video_even_with_a_youtube_source_link(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.controller.render(); await flush();
          const originalPlayer = h.players[0];
          const source = 'https://www.youtube.com/watch?v=nGFZAe2az9Q';
          for (const item of [
            { slug: 'regular', source_type: 'speech', source },
            { slug: 'regular', source_type: 'openai', source },
            { slug: 'podcast', source_kind: 'easy_german_podcast', source },
            { source_kind: 'easy_german_podcast', youtube_video_id: 'nGFZAe2az9Q', youtube_url: source },
            { slug: 'legacy-url', youtube_url: source },
            null,
          ]) {
            h.setItem(item); h.controller.render(); await flush();
            assert.equal(h.refs.youtubeVideoToggleButton.hidden, true);
            assert.equal(h.refs.youtubeVideoToggleButton.attributes['aria-pressed'], 'false');
            assert.equal(h.refs.youtubeVideoPanel.hidden, true);
            assert.equal(h.refs.youtubeVideoHost.children.length, 0);
            assert.equal(h.loads, 1);
          }
          assert.equal(originalPlayer.destroyed, true);
          assert.equal(h.storage.get('sprechly-youtube-video-visible'), 'true');
          for (const item of [
            { slug: 'imported', source_kind: 'youtube', source },
            { slug: 'legacy', youtube_video_id: 'nGFZAe2az9Q' },
          ]) {
            h.setItem(item); h.controller.render(); await flush();
            assert.equal(h.refs.youtubeVideoToggleButton.hidden, false);
            assert.equal(h.refs.youtubeVideoPanel.hidden, false);
          }
        """)

    def test_word_help_hides_local_and_youtube_video_and_restores_visibility(self):
        self.run_node_script("""
          for (const video_url of ['', '/library/video/video/source.mp4']) {
            const h = setup({ saved: 'true' });
            h.setItem({ slug: 'video', source_kind: 'youtube', youtube_video_id: 'nGFZAe2az9Q', video_url });
            h.setSnapshot({ timeSeconds: 8, playbackRate: 1, playing: true });
            h.controller.render(); await flush();
            const oldPlayer = video_url ? h.refs.youtubeVideoHost.children[0] : h.players[0];
            if (video_url) oldPlayer.events.loadedmetadata(); else oldPlayer.events.onReady();
            assert.equal(h.intervals.size, 1);
            assert.equal(h.refs.speechControlPanel.classList.contains('has-video'), true);
            h.setMeaningActive(true); h.controller.syncPlayback();
            assert.equal(h.refs.youtubeVideoPanel.hidden, true);
            assert.equal(h.refs.speechControlPanel.classList.contains('has-video'), false);
            assert.equal(h.refs.youtubeVideoHost.children.length, 0);
            assert.equal(h.intervals.size, 0);
            assert.equal(h.refs.youtubeVideoToggleButton.attributes['aria-pressed'], 'false');
            assert.equal(h.refs.youtubeVideoToggleButton.disabled, true);
            if (video_url) {
              assert.equal(oldPlayer.paused, true); assert.equal(oldPlayer.src, '');
            } else {
              assert.equal(oldPlayer.destroyed, true);
            }
            h.refs.youtubeVideoToggleButton.click();
            assert.equal(h.storage.get('sprechly-youtube-video-visible'), 'true');
            h.setSnapshot({ timeSeconds: 23, playbackRate: 1, playing: false });
            h.setMeaningActive(false); h.controller.render(); await flush();
            assert.equal(h.refs.youtubeVideoPanel.hidden, false);
            assert.equal(h.refs.speechControlPanel.classList.contains('has-video'), true);
            assert.equal(h.refs.youtubeVideoToggleButton.disabled, false);
            assert.equal(h.refs.youtubeVideoToggleButton.attributes['aria-pressed'], 'true');
            if (video_url) {
              const video = h.refs.youtubeVideoHost.children[0]; video.events.loadedmetadata();
              assert.notEqual(video, oldPlayer); assert.equal(video.currentTime, 23);
              assert.equal(video.paused, true);
            } else {
              const player = h.players[1]; player.events.onReady();
              assert.equal(player.time, 23);
              assert(!player.calls.some(call => call[0] === 'play'));
            }
            assert.equal(h.intervals.size, 0);
          }
        """)

    def test_word_help_cancels_pending_video_load_without_enabling_hidden_video(self):
        self.run_node_script("""
          let resolveApi;
          const h = setup({ saved: 'true', loadApi: api => new Promise(resolve => { resolveApi = () => resolve(api); }) });
          h.controller.render();
          h.setMeaningActive(true); h.controller.render();
          resolveApi(); await flush();
          assert.equal(h.players.length, 0);
          assert.equal(h.refs.youtubeVideoHost.children.length, 0);
          assert.equal(h.refs.youtubeVideoPanel.hidden, true);
          const hidden = setup({ saved: 'false' });
          hidden.setMeaningActive(true); hidden.controller.render();
          hidden.setMeaningActive(false); hidden.controller.render(); await flush();
          assert.equal(hidden.refs.youtubeVideoPanel.hidden, true);
          assert.equal(hidden.storage.get('sprechly-youtube-video-visible'), 'false');
          assert.equal(hidden.loads, 0);
        """)

    def test_video_follows_source_clock_and_corrects_drift_and_unsupported_speed(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.controller.render(); await flush();
          const p = h.players[0];
          p.events.onReady();
          assert.equal(p.time, 8);
          assert.equal(h.intervals.size, 0);
          assert(p.calls.some(call => call[0] === 'mute'));
          assert(!p.calls.some(call => call[0] === 'play'));
          h.setSnapshot({ timeSeconds: 8.2, playbackRate: 1.3, playing: true });
          h.controller.syncPlayback();
          assert.equal(p.rate, 1.5);
          assert.equal(p.state, 1);
          assert.equal(h.intervals.size, 1);
          const seekCount = () => p.calls.filter(call => call[0] === 'seek').length;
          const before = seekCount();
          h.controller.syncPlayback(); assert.equal(seekCount(), before);
          h.setSnapshot({ timeSeconds: 10, playbackRate: 1.3, playing: true });
          [...h.intervals.values()][0](); assert.equal(p.time, 10);
          h.setSnapshot({ timeSeconds: 22, playbackRate: 1.3, playing: false });
          h.controller.syncPlayback();
          assert.equal(p.state, 2); assert.equal(p.time, 22); assert.equal(h.intervals.size, 0);
          const pausedCount = seekCount();
          h.controller.syncPlayback(); assert.equal(seekCount(), pausedCount);
          h.setSnapshot({ timeSeconds: 35, playbackRate: 1, playing: false });
          h.controller.syncPlayback(); assert.equal(p.time, 35);
          h.controller.syncPlayback({ forceSeek: true }); assert.equal(seekCount(), pausedCount + 2);
          assert.equal(nearestYouTubePlaybackRate([0.5, 1, 1.5], 1.25), 1);
          assert.equal(nearestYouTubePlaybackRate([0.5, 1, 1.5], 0.75), 1);
          assert.equal(nearestYouTubePlaybackRate([], 1.8), 1);
        """)

    def test_hiding_switching_texts_and_leaving_practice_destroy_player(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' });
          h.setSnapshot({ timeSeconds: 18, playbackRate: 1, playing: true });
          h.controller.render(); await flush(); h.players[0].events.onReady();
          h.refs.youtubeVideoToggleButton.click();
          assert.equal(h.players[0].destroyed, true); assert.equal(h.intervals.size, 0);
          assert.equal(h.refs.youtubeVideoHost.children.length, 0);
          h.refs.youtubeVideoToggleButton.click(); await flush(); h.players[1].events.onReady();
          assert.equal(h.players[1].time, 18);
          h.setItem({ slug: 'another', youtube_video_id: 'M7lc1UVf-VE' });
          h.controller.render(); await flush();
          assert.equal(h.players[1].destroyed, true);
          assert(h.players[2].iframe.src.includes('M7lc1UVf-VE'));
          h.players[2].events.onReady();
          h.setVisible(false); h.controller.render();
          assert.equal(h.players[2].destroyed, true); assert.equal(h.intervals.size, 0);
          h.setVisible(true); h.controller.render(); await flush();
          h.setItem({ source_kind: 'easy_german_podcast' }); h.controller.render();
          assert.equal(h.refs.youtubeVideoToggleButton.hidden, true);
          assert.equal(h.refs.youtubeVideoPanel.hidden, true);
          assert.equal(h.storage.get('sprechly-youtube-video-visible'), 'true');
          h.setItem({ youtube_video_id: 'nGFZAe2az9Q' }); h.setSpeech(false); h.controller.render();
          assert.equal(h.refs.youtubeVideoToggleButton.hidden, true);
        """)

    def test_late_api_and_ready_callbacks_cannot_revive_hidden_or_previous_video(self):
        self.run_node_script("""
          const resolves = [];
          const h = setup({ saved: 'true', loadApi: api => new Promise(resolve => resolves.push(() => resolve(api))) });
          h.controller.render();
          h.setItem({ slug: 'next', youtube_video_id: 'M7lc1UVf-VE' }); h.controller.render();
          resolves[0](); await flush(); assert.equal(h.players.length, 0);
          resolves[1](); await flush(); assert.equal(h.players.length, 1);
          h.refs.youtubeVideoToggleButton.click();
          h.players[0].events.onReady(); h.players[0].events.onError();
          assert.equal(h.refs.youtubeVideoHost.children.length, 0);
          assert.equal(h.intervals.size, 0); assert.equal(h.refs.youtubeVideoStatus.hidden, true);
        """)

    def test_api_embed_and_autoplay_errors_can_be_retried(self):
        self.run_node_script("""
          let rejectLoad = true;
          const h = setup({ saved: 'true', loadApi: api => rejectLoad
            ? Promise.reject(Error('offline')) : Promise.resolve(api) });
          h.controller.render(); await flush();
          assert.equal(h.refs.youtubeVideoErrorActions.hidden, false);
          assert.equal(h.refs.youtubeVideoSourceLink.href, 'https://www.youtube.com/watch?v=nGFZAe2az9Q');
          h.controller.render(); await flush(); assert.equal(h.loads, 1);
          rejectLoad = false; h.refs.youtubeVideoRetryButton.click(); await flush();
          h.players[0].events.onReady(); h.players[0].events.onError();
          assert.equal(h.players[0].destroyed, true);
          assert.equal(h.refs.youtubeVideoErrorActions.hidden, false);
          h.refs.youtubeVideoRetryButton.click(); await flush(); h.players[1].events.onReady();
          h.setSnapshot({ timeSeconds: 8, playbackRate: 1, playing: true }); h.controller.syncPlayback();
          h.players[1].events.onAutoplayBlocked();
          assert.equal(h.intervals.size, 0);
          const playCount = h.players[1].calls.filter(call => call[0] === 'play').length;
          h.controller.syncPlayback();
          assert.equal(h.players[1].calls.filter(call => call[0] === 'play').length, playCount);
          h.refs.youtubeVideoRetryButton.click(); await flush(); h.players[2].events.onReady();
          assert.equal(h.refs.youtubeVideoErrorActions.hidden, true);
          assert.equal(h.players[2].state, 1);
        """)

    def test_unresponsive_embed_times_out_and_cleans_up(self):
        self.run_node_script("""
          const h = setup({ saved: 'true' }); h.controller.render(); await flush();
          [...h.timeouts.values()][0]();
          assert.equal(h.players[0].destroyed, true);
          assert.equal(h.refs.youtubeVideoErrorActions.hidden, false);
          assert.equal(h.timeouts.size, 0);
          h.players[0].events.onReady(); assert.equal(h.intervals.size, 0);
        """)

    def test_api_loader_shares_loads_and_allows_retry_after_failure(self):
        self.run_node_script("""
          const h = setup(); const w = h.windowRef;
          const a = loadYouTubeIframeApi(w), b = loadYouTubeIframeApi(w);
          assert.equal(a, b); assert.equal(w.document.head.children.length, 1);
          w.document.head.children[0].onerror();
          await assert.rejects(a); await flush();
          let priorReadyCalls = 0; w.onYouTubeIframeAPIReady = () => priorReadyCalls++;
          const c = loadYouTubeIframeApi(w); w.YT = h.api; w.onYouTubeIframeAPIReady();
          assert.equal(await c, h.api); assert.equal(priorReadyCalls, 1);
          assert.equal(h.timeouts.size, 0);
          assert.equal(await loadYouTubeIframeApi(w), h.api);
        """)

    def test_paused_word_steps_seek_local_and_youtube_video_even_below_drift_tolerance(self):
        self.run_node_script("""
          import { createSpeechPlaybackController } from './static/js/speech/playback.js';
          for (const local of [false, true]) {
            const h = setup({ saved: 'true' });
            if (local) h.setItem({ slug: 'video', youtube_video_id: 'nGFZAe2az9Q',
              video_url: '/library/video/video/source.mp4' });
            const state = { speech: { wordIndex: 0, playing: false, audioEnabled: false, speed: 1 } };
            const line = { german: 'eins zwei drei', audio_url: '/source.wav', audio_end: 0.9,
              word_timings: [
                { word_index: 0, start: 0, end: 0.3 }, { word_index: 1, start: 0.3, end: 0.6 },
                { word_index: 2, start: 0.6, end: 0.9 },
              ] };
            const c = createSpeechPlaybackController({ state, windowRef: h.windowRef,
              callbacks: { currentLine: () => line, currentSessionIsSpeech: () => true,
                syncSpeechVideo(options) {
                  h.setSnapshot(c.speechVideoPlaybackSnapshot()); h.controller.syncPlayback(options);
                },
              } });
            h.setSnapshot(c.speechVideoPlaybackSnapshot()); h.controller.render(); await flush();
            const video = local ? h.refs.youtubeVideoHost.children[0] : h.players[0];
            if (local) video.events.loadedmetadata(); else video.events.onReady();
            const position = () => local ? video.currentTime : video.time;
            const paused = () => local ? video.paused : video.state !== 1;
            c.moveSpeechCursorByWord(1);
            assert.equal(position(), 0.3); assert.equal(paused(), true);
            c.moveSpeechCursorByWord(1);
            assert.equal(position(), 0.6); assert.equal(paused(), true);
            c.moveSpeechCursorByWord(-1);
            assert.equal(position(), 0.3); assert.equal(paused(), true);
          }
        """)

    def test_playback_snapshot_uses_absolute_audio_time_and_word_time_after_pause(self):
        self.run_node_script("""
          import { createSpeechPlaybackController } from './static/js/speech/playback.js';
          const audio = { src: '/source.webm', currentTime: 13.4, readyState: 4, paused: false,
            seeking: false, getAttribute() { return this.src; } };
          const state = { audio, speech: { wordIndex: 1, playing: true, audioEnabled: true, speed: 1.3 } };
          const line = { german: 'eins zwei drei', audio_url: '/source.webm', audio_start: 10, audio_end: 20,
            word_timings: [
              { word_index: 0, start: 10, end: 12 }, { word_index: 1, start: 12, end: 16 },
              { word_index: 2, start: 16, end: 20 },
            ] };
          let speech = true;
          const c = createSpeechPlaybackController({ state, windowRef: { location: { href: 'http://localhost/' } },
            callbacks: { currentLine: () => line, currentSessionIsSpeech: () => speech } });
          assert.deepEqual(c.speechVideoPlaybackSnapshot(), { timeSeconds: 13.4, playbackRate: 1.3, playing: true });
          state.speech.playing = false; audio.currentTime = 0;
          assert.equal(c.speechVideoPlaybackSnapshot().timeSeconds, 12);
          state.speech.wordIndex = 2; state.speech.playing = true; state.speech.audioEnabled = false;
          assert.deepEqual(c.speechVideoPlaybackSnapshot(), { timeSeconds: 16, playbackRate: 1.3, playing: false });
          state.speech.audioEnabled = true; audio.seeking = true;
          assert.equal(c.speechVideoPlaybackSnapshot().playing, false);
          audio.seeking = false; audio.src = '/recording.webm';
          assert.equal(c.speechVideoPlaybackSnapshot().playing, false);
          state.speech.playing = false; state.speech.wordIndex = 3;
          assert.equal(c.speechVideoPlaybackSnapshot().timeSeconds, 20);
          state.speech.wordIndex = -1; assert.equal(c.speechVideoPlaybackSnapshot().timeSeconds, 10);
          speech = false; assert.equal(c.speechVideoPlaybackSnapshot(), null);
        """)


if __name__ == "__main__":
    unittest.main()
