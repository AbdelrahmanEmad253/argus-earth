<script setup>
import { computed, onMounted, ref } from 'vue';
import { useArgusActions, buildMenus, buildToolbar } from './menus.js';
import TopBar from './TopBar.vue';
import Toolbar from './Toolbar.vue';
import AboutWindow from './AboutWindow.vue';
import WelcomeWindow from './WelcomeWindow.vue';
import TrafficTimeline from './TrafficTimeline.vue';
import { bridge } from './bridge.js';

const actions = useArgusActions();
// A computed, so ticks and enabled states follow the fork's stores.
const menus = computed(() => buildMenus(actions));
const tools = buildToolbar(actions);

// The welcome waits for the loading screen to go away.
const ready = ref(false);
onMounted(() => {
  const check = setInterval(() => {
    const loader = document.getElementById('loading-screen');
    if (!loader || loader.classList.contains('hidden') || getComputedStyle(loader).opacity === '0' || getComputedStyle(loader).display === 'none') {
      ready.value = true;
      clearInterval(check);
    }
  }, 500);
});
</script>

<template>
  <TopBar :menus="menus" />
  <Toolbar :tools="tools" />
  <AboutWindow v-if="bridge.about" />
  <TrafficTimeline v-if="bridge.trafficTimeline" @close="bridge.trafficTimeline = false" />
  <WelcomeWindow v-if="bridge.welcome && ready" />
</template>
