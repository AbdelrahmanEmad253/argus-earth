<script setup>
import { computed } from 'vue';
import { useArgusActions, buildMenus, buildToolbar } from './menus.js';
import TopBar from './TopBar.vue';
import Toolbar from './Toolbar.vue';
import AboutWindow from './AboutWindow.vue';
import { bridge } from './bridge.js';

const actions = useArgusActions();
// A computed, so ticks and enabled states follow the fork's stores.
const menus = computed(() => buildMenus(actions));
const tools = buildToolbar(actions);
</script>

<template>
  <TopBar :menus="menus" />
  <Toolbar :tools="tools" />
  <AboutWindow v-if="bridge.about" />
</template>
