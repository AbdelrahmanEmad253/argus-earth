<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { useGlobeActionsStore } from '../ui/stores/globeActions.js';

defineProps({ menus: { type: Array, required: true } });
const globe = useGlobeActionsStore();
const open = ref(-1);
const bar = ref(null);

const away = (e) => {
  if (!bar.value?.contains(e.target)) open.value = -1;
};
const esc = (e) => e.key === 'Escape' && (open.value = -1);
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
    <nav role="menubar" class="argus-menus">
      <div v-for="(m, i) in menus" :key="m.text" class="argus-menu">
        <button
          type="button"
          role="menuitem"
          aria-haspopup="true"
          :aria-expanded="open === i"
          @click="open = open === i ? -1 : i"
          @pointerenter="open !== -1 && (open = i)"
        >{{ m.text }}</button>
        <ul v-show="open === i" role="menu">
          <template v-for="(it, j) in m.items" :key="j">
            <li v-if="it.sep" class="argus-sep" role="separator"></li>
            <li v-else role="none">
              <button type="button" role="menuitem" :disabled="it.disabled" :title="it.tip" @click="pick(it)">
                <span class="argus-check">{{ it.checked ? '✓' : '' }}</span>{{ it.text }}
              </button>
            </li>
          </template>
        </ul>
      </div>
    </nav>
  </header>
</template>
