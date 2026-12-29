import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clampOffset } from './layout.js';

const base = { left: 100, top: 200, width: 360 };

test('an offset inside the screen is kept', () => {
  assert.deepEqual(clampOffset({ x: 50, y: 20 }, base, 1920, 1080), { x: 50, y: 20 });
});

test('the header cannot leave the screen or go under the top bar', () => {
  const o = clampOffset({ x: 99999, y: -99999 }, base, 1920, 1080);
  assert.equal(base.left + o.x, 1920 - 56);
  assert.equal(base.top + o.y, 44);
  const l = clampOffset({ x: -99999, y: 99999 }, base, 1920, 1080);
  assert.equal(base.left + l.x + base.width, 56);
  assert.equal(base.top + l.y, 1080 - 56);
});

test('a tiny window still yields a finite offset', () => {
  const o = clampOffset({ x: 5, y: 5 }, base, 200, 100);
  assert.ok(Number.isFinite(o.x) && Number.isFinite(o.y));
});
