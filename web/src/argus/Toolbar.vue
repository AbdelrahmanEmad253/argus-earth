<script setup>
defineProps({ tools: { type: Array, required: true } });
</script>

<template>
  <nav id="argus-toolbar" aria-label="Tools">
    <template v-for="(t, i) in tools" :key="i">
      <hr v-if="t.sep" />
      <button v-else type="button" :title="t.tip" :aria-label="t.tip" @click="t.run">
        <span class="material-symbols-outlined">{{ t.icon }}</span>
      </button>
    </template>
  </nav>
</template>
