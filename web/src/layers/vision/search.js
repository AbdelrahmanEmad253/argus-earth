// Argus Earth: search camera frames by description (typed or spoken). Talks to the local Python API through
// the /argus proxy; the Groq key never reaches the browser. Scene-level search only: no person search.
import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { makeWindowDraggable } from '../../argus/layout.js';
import { attachDataManager } from '../../argus/bridge.js';
import { registerVisionCredits } from './credits.js';
import { Fragment, h, render } from 'vue';
import UiButton from '../../ui/kit/UiButton.vue';
import UiSearchField from '../../ui/kit/UiSearchField.vue';

const API = '/argus';
let features = [];
let viewer = null;
let layer = null;
let panel = null;

export function startCameraVoiceFromDock(dm) {
  panel ??= buildPanel();
  document.body.append(panel.element);
  panel.expand();
  const ready = dm.isEnabled('vision-search') ? Promise.resolve(true)
    : Promise.resolve(dm.setEnabled('vision-search', true, { origin: 'user' })).catch(() => false);
  panel.speak(ready);
}

const toFeatures = (results) =>
  results.map((r) => ({
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [r.lon, r.lat] },
    properties: {
      name: r.name || r.camera_id,
      __gevDetails: [`score ${r.score}`, r.frame_time],
    },
  }));

const when = (t) => (t || '').replace('T', ' ').replace(/:\d\dZ$/, 'Z');

async function show(results, status, ui) {
  features = toFeatures(results);
  await layer.replaceFeatures(viewer, features);
  ui.status.textContent = status;
  ui.list.replaceChildren(
    ...results.map((r) => {
      const row = document.createElement('div');
      row.className = 'argus-vs-card';
      if (r.image_url) {
        const img = document.createElement('img');
        img.src = API + r.image_url;
        img.alt = '';
        row.append(img);
      }
      const txt = document.createElement('div');
      const name = document.createElement('b');
      name.textContent = (r.name || r.camera_id).trim();
      const meta = document.createElement('span');
      // i18n-ignore
      meta.textContent = `score ${r.score} · ${when(r.frame_time)}`;
      txt.append(name, meta);
      row.append(txt);
      return row;
    }),
  );
}

async function typedSearch(q, ui) {
  // i18n-ignore
  ui.status.textContent = 'Searching…';
  const res = await fetch(`${API}/search?q=${encodeURIComponent(q)}&limit=10`);
  const body = await res.json();
  // i18n-ignore
  if (!res.ok) return void (ui.status.textContent = body.detail || 'Search failed');
  await show(body.results, `${body.results.length} closest matches`, ui);
}

async function voiceSearch(text, ui) {
  // i18n-ignore
  ui.status.textContent = `Heard: ${text}`;
  const res = await fetch(`${API}/agent`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ text }),
  });
  const body = await res.json();
  // i18n-ignore
  if (!res.ok) return void (ui.status.textContent = 'Voice search failed');
  await show(body.search ? body.search.results : [], body.reply, ui);
  if (body.reply) speechSynthesis.speak(new SpeechSynthesisUtterance(body.reply));
}

// Inline <style> (prefixed argus-vs-) so nothing leaks into the fork's selectors and :focus-visible works.
const CSS = `
.argus-vs{position:fixed;right:16px;bottom:210px;width:320px;z-index:120;box-sizing:border-box;
  transform:translate(var(--argus-x,0px),var(--argus-y,0px));
  max-height:min(70vh,calc(100vh - 140px));display:flex;flex-direction:column;
  background:var(--glass-bg,rgba(14,14,24,.9));backdrop-filter:blur(12px);
  border:1px solid var(--accent,#00d4ff);border-radius:8px;
  font:12px var(--font-mono,monospace);color:#c5faff}
:where(.argus-vs) :is(button,input){all:unset;box-sizing:border-box;font:inherit;color:inherit}
.argus-vs-head{touch-action:none;display:flex;justify-content:space-between;align-items:center;padding:8px 10px;
  letter-spacing:.18em;text-transform:uppercase;color:var(--accent,#00d4ff);cursor:pointer}
.argus-vs-body{display:flex;flex-direction:column;min-height:0;padding:0 10px 10px}
.argus-vs.argus-vs-closed .argus-vs-body{display:none}
@media(min-width:721px){body.argus-shell:not(.cockpit-mode):not(.mobile-shell) .argus-vs{left:64px;top:56px;right:auto;bottom:auto}}
.argus-vs-row{display:flex;gap:6px}
.argus-vs-row .ui-search-field{flex:1;min-width:0}
.argus-vs input{flex:1;min-width:0;padding:6px 8px;background:rgba(0,212,255,.1);border:1px solid rgba(0,212,255,.5);border-radius:4px;cursor:text}
.argus-vs-btn{display:inline-block;padding:6px 10px;border:1px solid rgba(0,212,255,.5);border-radius:4px;cursor:pointer;text-align:center}
.argus-vs-btn:hover{background:rgba(0,212,255,.15)}
.argus-vs :focus-visible{outline:2px solid var(--accent,#00d4ff);outline-offset:1px}
.argus-vs-status{margin:8px 0 4px;opacity:.8;min-height:1em}
.argus-vs-list{overflow:auto;min-height:0}
.argus-vs-card{display:flex;gap:8px;align-items:center;padding:6px 0;border-top:1px solid rgba(255,255,255,.08)}
.argus-vs-card img{width:88px;height:66px;object-fit:cover;border-radius:4px;flex:none}
.argus-vs-card div{display:flex;flex-direction:column;gap:2px;min-width:0}
.argus-vs-card span{opacity:.65;font-size:11px}
`;

function buildPanel() {
  const el = document.createElement('div');
  el.className = 'argus-vs';
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  render(h(Fragment, null, [
    h('style', CSS),
    h(UiButton, { class: 'argus-vs-head', 'aria-expanded': 'true' }, () => [h('span', 'Vision search'), h('span', '–')]),
    h('div', { class: 'argus-vs-body' }, [
      h('div', { class: 'argus-vs-row' }, [
        h(UiSearchField, { label: 'Scene description', placeholder: 'snowy road, fog, heavy traffic' }), // i18n-ignore
        h(UiButton, { class: 'argus-vs-btn argus-vs-search' }, () => 'Search'),
        h(UiButton, {
          class: 'argus-vs-btn argus-vs-mic', disabled: !Rec,
          label: 'Speak to search camera frames', // i18n-ignore
          title: Rec ? 'Camera voice search' : 'Speech recognition is unavailable in this browser', // i18n-ignore
        }, () => 'Speak'),
      ]),
      h('div', { class: 'argus-vs-status', role: 'status' }),
      h('div', { class: 'argus-vs-list ui-scroll' }),
    ]),
  ]), el);
  const head = el.querySelector('.argus-vs-head');
  const input = el.querySelector('input');
  const status = el.querySelector('.argus-vs-status');
  const list = el.querySelector('.argus-vs-list');
  const ui = { status, list };
  const toggle = () => {
    const closed = el.classList.toggle('argus-vs-closed');
    head.setAttribute('aria-expanded', String(!closed));
    head.lastChild.textContent = closed ? '+' : '–';
  };
  head.addEventListener('click', toggle);
  const expand = () => {
    if (el.classList.contains('argus-vs-closed')) toggle();
  };
  // i18n-ignore
  const run = () => input.value.trim() && typedSearch(input.value.trim(), ui).catch(() => (status.textContent = 'API offline'));
  el.querySelector('.argus-vs-search').addEventListener('click', run);
  let recognition;
  const speak = (ready = Promise.resolve(true)) => {
    if (!Rec) {
      status.textContent = 'Speech recognition is unavailable here. Type a description instead.'; // i18n-ignore
      return;
    }
    if (recognition) return;
    // Chrome/Edge send the audio to their cloud speech service; typed search needs none of that.
    const r = new Rec();
    recognition = r;
    r.lang = 'en-US';
    r.interimResults = false;
    r.onstart = () => { status.textContent = 'Listening for a scene description…'; }; // i18n-ignore
    r.onend = () => { if (recognition === r) recognition = null; };
    r.onresult = async (event) => {
      try {
        if (await ready === false) throw new Error('Camera search could not open');
        if (el.isConnected) await voiceSearch(event.results[0][0].transcript, ui);
      } catch {
        status.textContent = 'Camera search unavailable'; // i18n-ignore
      }
    };
    r.onerror = ({ error }) => {
      if (error === 'not-allowed' || error === 'service-not-allowed') {
        status.textContent = 'Allow microphone access for this site, then try again.'; // i18n-ignore
      } else if (error === 'no-speech') {
        status.textContent = 'No speech detected. Try again or type a description.'; // i18n-ignore
      } else {
        status.textContent = 'Browser speech recognition failed. You can type a description.'; // i18n-ignore
      }
    };
    try { r.start(); } catch {
      recognition = null;
      status.textContent = 'Could not start the microphone. Try again or type a description.'; // i18n-ignore
    }
  };
  el.querySelector('.argus-vs-mic').addEventListener('click', () => speak());
  makeWindowDraggable(el, head, 'search');
  // The fork has global keyboard shortcuts; keep typing inside the panel.
  for (const t of ['keydown', 'keyup', 'keypress']) el.addEventListener(t, (e) => e.stopPropagation());
  input.addEventListener('keydown', (e) => e.key === 'Enter' && run());
  return { element: el, speak, expand, stop: () => recognition?.abort() };
}

export function createVisionSearchLayer(services) {
  layer = createLocalGeoJsonLayer(
    {
      id: 'vision-search',
      name: 'Vision Search',
      color: '#ff4fd8',
      icon: '⌕',
      source: 'Argus Earth',
      loadFeatures: async () => features,
    },
    services,
  );
  const { enable, disable } = layer;
  return {
    ...layer,
    attachDataManager,
    enable: async (v) => {
      viewer = v;
      registerVisionCredits(v);
      panel ??= buildPanel();
      if (!panel.element.isConnected) document.body.append(panel.element);
      return enable(v);
    },
    disable: (v) => {
      panel?.stop();
      panel?.element.remove();
      return disable(v);
    },
  };
}
