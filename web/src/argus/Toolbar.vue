<script setup>
import { isVisionDemo } from '../layers/vision/snapshots.js';

defineProps({ tools: { type: Array, required: true } });

const offlineIcons = {
  public: '◎', my_location: '⌖', view_in_ar: '◇', navigation: '↑',
  draw: '✎', location_on: '◆', layers: '▤', layers_clear: '×',
};
</script>

<template>
  <nav id="argus-toolbar" aria-label="Tools">
    <template v-for="(t, i) in tools" :key="i">
      <hr v-if="t.sep" />
      <button v-else type="button" :title="t.tip" :aria-label="t.tip" @click="t.run">
        <span v-if="isVisionDemo()" aria-hidden="true">{{ offlineIcons[t.icon] }}</span>
        <span v-else class="material-symbols-outlined" aria-hidden="true">{{ t.icon }}</span>
      </button>
    </template>
  </nav>
</template>
