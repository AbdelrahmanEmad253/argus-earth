<script setup>
import { useArgusActions, buildMenus, buildToolbar } from './menus.js';
import TopBar from './TopBar.vue';
import Toolbar from './Toolbar.vue';

const actions = useArgusActions();
const menus = buildMenus(actions);
const tools = buildToolbar(actions);
</script>

<template>
  <TopBar :menus="menus" />
  <Toolbar :tools="tools" />
</template>
