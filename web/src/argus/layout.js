// Drag the fork's two panel stacks around the screen (transform only, so the fork's own layout engine
// keeps owning top/left/bottom). Offsets are remembered per stack in localStorage and clamped so a
// panel header can never end up off-screen.
const KEY = 'argus.layout.v1';
const STACKS = { left: '#left-panel-stack', right: '#right-context-rail' };
const HANDLE = '.panel-header, .pp-header-row';
const SKIP = 'button, input, select, textarea, a, [role="tab"]';
const TOP = 44; // below the Argus top bar
const KEEP = 56; // px of the stack that must stay on screen

/** Pure: keep `off` ({x,y}) so a box (rect at offset 0 = base) stays reachable. */
export function clampOffset(off, base, vw, vh) {
  const minX = KEEP - (base.left + base.width);
  const maxX = vw - KEEP - base.left;
  const minY = TOP - base.top;
  const maxY = vh - KEEP - base.top;
  return {
    x: Math.min(Math.max(off.x, minX), Math.max(minX, maxX)),
    y: Math.min(Math.max(off.y, minY), Math.max(minY, maxY)),
  };
}

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
}
function save(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // storage blocked: the layout just is not remembered
  }
}

const state = load();

function apply(el, key) {
  const o = state[key] ?? { x: 0, y: 0 };
  el.style.setProperty('--argus-x', `${o.x}px`);
  el.style.setProperty('--argus-y', `${o.y}px`);
}

// The stack's untransformed box, from its current (transformed) rect.
function baseRect(el, key) {
  const r = el.getBoundingClientRect();
  const o = state[key] ?? { x: 0, y: 0 };
  return { left: r.left - o.x, top: r.top - o.y, width: r.width };
}

function settle(key) {
  const el = document.querySelector(STACKS[key]);
  // The shell transform is only active on the desktop layout; elsewhere the geometry is not ours.
  if (!el || !state[key] || getComputedStyle(el).transform === 'none') return;
  state[key] = clampOffset(state[key], baseRect(el, key), innerWidth, innerHeight);
  apply(el, key);
  save(state);
}

export function resetLayout() {
  for (const key of Object.keys(state)) delete state[key];
  for (const key of Object.keys(STACKS)) {
    const el = document.querySelector(STACKS[key]);
    if (el) apply(el, key);
  }
  windows.forEach((el, key) => apply(el, key));
  save(state);
}

// Start dragging `el` (stored under `key`) from a pointerdown. Returns nothing; a drag under 4px is a click.
function beginDrag(e, el, key, { suppressClick = false } = {}) {
  if (getComputedStyle(el).transform === 'none') return;
  const start = { x: e.clientX, y: e.clientY, off: { ...(state[key] ?? { x: 0, y: 0 }) } };
  const base = baseRect(el, key);
  let moved = false;
  const move = (ev) => {
    const dx = ev.clientX - start.x;
    const dy = ev.clientY - start.y;
    if (!moved && Math.hypot(dx, dy) < 4) return;
    moved = true;
    document.body.classList.add('argus-dragging');
    state[key] = clampOffset({ x: start.off.x + dx, y: start.off.y + dy }, base, innerWidth, innerHeight);
    apply(el, key);
  };
  const up = () => {
    removeEventListener('pointermove', move);
    removeEventListener('pointerup', up);
    removeEventListener('pointercancel', up);
    document.body.classList.remove('argus-dragging');
    if (moved) {
      save(state);
      // A header that is also a button must not toggle after a drag.
      if (suppressClick) {
        const stop = (c) => c.stopPropagation();
        addEventListener('click', stop, { capture: true, once: true });
        setTimeout(() => removeEventListener('click', stop, true), 0);
      }
    }
  };
  addEventListener('pointermove', move);
  addEventListener('pointerup', up);
  addEventListener('pointercancel', up);
}

const windows = new Map(); // key -> element, for resize clamping

/** Make a floating window draggable by its header; its offset is remembered under `key`. */
export function makeWindowDraggable(el, handle, key) {
  windows.set(key, el);
  apply(el, key);
  handle.addEventListener('pointerdown', (e) => e.button === 0 && beginDrag(e, el, key, { suppressClick: true }));
}

export function installStackDragging() {
  for (const key of Object.keys(STACKS)) {
    const el = document.querySelector(STACKS[key]);
    if (el) apply(el, key);
    settle(key);
  }
  addEventListener('resize', () => {
    Object.keys(STACKS).forEach(settle);
    windows.forEach((el, key) => {
      if (!el.isConnected || !state[key] || getComputedStyle(el).transform === 'none') return;
      state[key] = clampOffset(state[key], baseRect(el, key), innerWidth, innerHeight);
      apply(el, key);
    });
  });

  document.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !e.target.closest) return;
    const handle = e.target.closest(HANDLE);
    if (!handle || e.target.closest(SKIP)) return;
    const key = Object.keys(STACKS).find((k) => handle.closest(STACKS[k]));
    if (key) beginDrag(e, document.querySelector(STACKS[key]), key);
  });
}
