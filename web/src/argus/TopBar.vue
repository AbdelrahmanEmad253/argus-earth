<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { useGlobeActionsStore } from '../ui/stores/globeActions.js';
import { isVisionDemo } from '../layers/vision/snapshots.js';

defineProps({ menus: { type: Array, required: true } });
const globe = useGlobeActionsStore();
const open = ref(-1);
const bar = ref(null);

const away = (e) => {
  if (open.value < 0) return;
  if (!bar.value?.contains(e.target)) open.value = -1;
};
const esc = (e) => {
  if (e.key !== 'Escape' || open.value < 0) return;
  const i = open.value;
  open.value = -1;
  document.getElementById(`argus-menu-btn-${i}`)?.focus();
};
// Hover-switching is for a mouse: on touch, pointerenter would open a menu that the tap's click then closes.
const hover = (e, i) => {
  if (e.pointerType === 'mouse' && open.value !== -1) open.value = i;
};
onMounted(() => {
  document.addEventListener('pointerdown', away);
  document.addEventListener('keydown', esc);
});
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', away);
  document.removeEventListener('keydown', esc);
});
const pick = (item) => {
  if (item.disabled || !item.run) return;
  open.value = -1;
  item.run();
};
</script>

<template>
  <header id="argus-topbar" ref="bar">
    <button class="argus-brand" type="button" aria-label="Argus Earth: back to the start view" @click="globe.act('home')">
      <span class="argus-brand-a">Argus</span><span class="argus-brand-e">Earth</span>
    </button>
    <nav class="argus-menus" aria-label="Main menu">
      <div v-for="(m, i) in menus" :key="m.text" class="argus-menu">
        <button
          type="button"
          :id="`argus-menu-btn-${i}`"
          :aria-expanded="open === i"
          :aria-controls="`argus-menu-list-${i}`"
          @click="open = open === i ? -1 : i"
          @pointerenter="hover($event, i)"
        >{{ m.text }}</button>
        <ul v-show="open === i" :id="`argus-menu-list-${i}`">
          <template v-for="(it, j) in m.items" :key="j">
            <li v-if="it.sep" class="argus-sep" aria-hidden="true"></li>
            <li v-else>
              <button type="button" :disabled="it.disabled" :title="it.tip" :aria-pressed="it.checked === undefined ? undefined : Boolean(it.checked)" @click="pick(it)">
                <span class="argus-check" aria-hidden="true">{{ it.checked ? '✓' : '' }}</span>{{ it.text }}
              </button>
            </li>
          </template>
        </ul>
      </div>
    </nav>
    <small v-if="isVisionDemo()">Offline demo · simulated data</small>
  </header>
</template>
