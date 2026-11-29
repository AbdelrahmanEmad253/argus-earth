// Argus Earth workspace shell: a top menu bar and a left toolbar mounted beside the fork's own UI.
// Self-contained on purpose (see CLAUDE.md): the fork's panels are opened through its own stores.
import { createApp } from 'vue';
import { applicationPinia } from '../ui/vueRuntime.js';
import { applicationI18n } from '../ui/i18n.js';
import ArgusShell from './ArgusShell.vue';
import { installStackDragging } from './layout.js';
import './argus.css';

export function mountArgusShell() {
  document.body.classList.add('argus-shell');
  const host = document.createElement('div');
  host.id = 'argus-shell';
  document.body.append(host);
  createApp(ArgusShell).use(applicationPinia()).use(applicationI18n()).mount(host);
  // The fork's stacks exist once the page markup is parsed; this script runs after it.
  installStackDragging();
}
