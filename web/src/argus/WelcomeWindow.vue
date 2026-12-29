<script setup>
import { ref } from 'vue';
import { bridge, WELCOME_KEY } from './bridge.js';
import { isVisionDemo } from '../layers/vision/snapshots.js';
import UiButton from '../ui/kit/UiButton.vue';
import UiCheckbox from '../ui/kit/UiCheckbox.vue';
import UiDialog from '../ui/kit/UiDialog.vue';

const never = ref(true);
const closed = () => {
  bridge.welcome = false;
  try {
    if (never.value) localStorage.setItem(WELCOME_KEY, 'seen');
  } catch {
    // storage blocked: the welcome simply shows again next time
  }
};
</script>

<template>
  <UiDialog :open="true" class="argus-about argus-welcome" aria-labelledby="argus-welcome-title" @dismiss="closed" @browser-close="closed" @keydown.esc.stop>
    <div>
      <h2 id="argus-welcome-title">Welcome to <span class="a">Argus</span> <span class="e">Earth</span></h2>
      <p>Computer-vision layers built from public camera frames, on a live 3D globe.</p>

      <h3>Three things to try</h3>
      <ul>
        <li v-if="isVisionDemo()"><strong>Vision › Camera traffic history</strong> opens the simulated camera timeline.</li>
        <li v-else><strong>Vision › Search camera frames</strong>: describe a scene, like "heavy traffic" or "foggy road", and see the matching cameras on the globe.</li>
        <li><strong>Layers</strong>: turn on cameras, ships, weather and more. <strong>View › Basemap</strong> switches the map.</li>
        <li><strong>Panels move</strong>: drag any panel by its header. <strong>Help › About</strong> lists the credits and licences.</li>
      </ul>

      <UiCheckbox v-model="never" class="argus-welcome-never">Don't show this again</UiCheckbox>
      <p><UiButton class="argus-welcome-go" @click="closed">Start exploring</UiButton></p>
    </div>
  </UiDialog>
</template>
