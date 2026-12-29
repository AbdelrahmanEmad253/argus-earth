// Argus Earth workspace shell: a top menu bar and a left toolbar mounted beside the fork's own UI.
// Self-contained on purpose (see CLAUDE.md): the fork's panels are opened through its own stores.
import { createApp } from 'vue';
import { applicationPinia } from '../ui/vueRuntime.js';
import { applicationI18n } from '../ui/i18n.js';
import ArgusShell from './ArgusShell.vue';
import { installStackDragging } from './layout.js';
import { FIRST_RUN_STORAGE_KEY } from '../firstRunExperience.js';
import { bridge, WELCOME_KEY } from './bridge.js';
import { startCameraVoiceFromDock } from '../layers/vision/search.js';
import { isVisionDemo } from '../layers/vision/snapshots.js';
import { useOmnibarStore } from '../ui/stores/omnibar.js';
import './argus.css';

export function mountArgusShell() {
  const offline = isVisionDemo();
  useOmnibarStore(applicationPinia()).connectMicrophone({
    label: 'Speak to search camera frames', // i18n-ignore: Argus workspace controls are in English.
    available: () => !offline && Boolean(bridge.dm),
    start: () => startCameraVoiceFromDock(bridge.dm),
  });
  // Argus has its own welcome (WelcomeWindow.vue): keep the fork's God's Eye View launcher from showing.
  try {
    localStorage.setItem(FIRST_RUN_STORAGE_KEY, 'suppressed');
    bridge.welcome = localStorage.getItem(WELCOME_KEY) !== 'seen';
  } catch {
    bridge.welcome = true;
  }
  document.body.classList.add('argus-shell');
  const host = document.createElement('div');
  host.id = 'argus-shell';
  document.body.append(host);
  createApp(ArgusShell).use(applicationPinia()).use(applicationI18n()).mount(host);
  // The fork's stacks exist once the page markup is parsed; this script runs after it.
  installStackDragging();
}
