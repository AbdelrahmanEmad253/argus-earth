import '../../testSupport/registerDom.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { startCameraVoiceFromDock } from './search.js';

test('the dock starts speech on click and respects camera layer readiness', async (t) => {
  let recognition;
  const original = window.SpeechRecognition;
  t.after(() => { window.SpeechRecognition = original; document.body.replaceChildren(); });
  window.SpeechRecognition = class {
    constructor() { recognition = this; }
    start() { this.onstart(); }
  };
  const manager = { isEnabled: () => false, setEnabled: t.mock.fn(async () => false) };
  const fetch = t.mock.method(globalThis, 'fetch', async () => { throw new Error('Unexpected fetch'); });
  startCameraVoiceFromDock(manager);
  assert.deepEqual(manager.setEnabled.mock.calls[0].arguments, ['vision-search', true, { origin: 'user' }]);
  const status = document.querySelector('.argus-vs-status');
  assert.match(status.textContent, /Listening/);
  recognition.onerror({ error: 'not-allowed' });
  assert.match(status.textContent, /Allow microphone/);
  await recognition.onresult({ results: [[{ transcript: 'heavy traffic' }]] });
  assert.equal(status.textContent, 'Camera search unavailable');
  assert.equal(fetch.mock.calls.length, 0);
});
