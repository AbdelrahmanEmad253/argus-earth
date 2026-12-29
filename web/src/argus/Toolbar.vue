<script setup>
import { isVisionDemo } from '../layers/vision/snapshots.js';
import UiButton from '../ui/kit/UiButton.vue';
import UiIcon from '../ui/kit/UiIcon.vue';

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
      <UiButton v-else :label="t.tip" @click="t.run">
        <span v-if="isVisionDemo()" aria-hidden="true">{{ offlineIcons[t.icon] }}</span>
        <UiIcon v-else :name="t.icon" :size="null" />
      </UiButton>
    </template>
  </nav>
</template>
