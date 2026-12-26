// Lets the menus see and switch the vision layers. The catalog hands every layer the data manager
// (layer.attachDataManager); the vision layers pass it on here.
import { markRaw, reactive } from 'vue';

export const WELCOME_KEY = 'argus.welcome.v1';

export const bridge = reactive({ dm: null, tick: 0, about: false, hudDeco: false, welcome: false, trafficTimeline: false });

export function attachDataManager(dm) {
  if (!dm) return;
  bridge.dm = markRaw(dm);
  // Any layer change bumps tick, so menu ticks follow the layers.
  dm.subscribe?.(() => {
    bridge.tick += 1;
  });
}
