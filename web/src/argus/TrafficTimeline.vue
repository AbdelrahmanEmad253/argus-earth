<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { visionSnapshot } from '../layers/vision/snapshots.js';
import UiCloseButton from '../ui/kit/UiCloseButton.vue';
import UiDialog from '../ui/kit/UiDialog.vue';
import UiSelect from '../ui/kit/UiSelect.js';

const emit = defineEmits(['close']);
const cameras = ref([]);
const cameraId = ref('');
const loading = ref(true);
const failed = ref(false);
const controller = new AbortController();

const hours = computed(() =>
  cameras.value.find((camera) => camera.camera_id === cameraId.value)?.hours.toReversed() ?? [],
);

onMounted(async () => {
  try {
    const response = await fetch(visionSnapshot('timeline'), { cache: 'no-store', signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const snapshot = await response.json();
    if (snapshot.schema_version !== 1 || !Array.isArray(snapshot.cameras)) throw new Error('Invalid camera history');
    cameras.value = snapshot.cameras;
    cameraId.value = snapshot.cameras[0]?.camera_id ?? '';
  } catch (error) {
    if (error.name !== 'AbortError') failed.value = true;
  } finally {
    loading.value = false;
  }
});

onBeforeUnmount(() => controller.abort());
</script>

<template>
  <UiDialog
    :open="true"
    class="argus-about traffic-timeline"
    aria-labelledby="argus-timeline-title"
    @dismiss="emit('close')"
    @browser-close="emit('close')"
    @keydown.esc.stop
  >
    <div>
      <header>
        <h2 id="argus-timeline-title">Traffic timeline</h2>
        <UiCloseButton bare label="Close traffic timeline" @click="emit('close')" />
      </header>
      <p v-if="loading" role="status">Loading camera history…</p>
      <p v-else-if="failed" role="status">Camera history is unavailable.</p>
      <p v-else-if="!cameras.length" role="status">No camera counts have been collected yet.</p>
      <template v-else>
        <label for="argus-timeline-camera">Camera</label>
        <UiSelect id="argus-timeline-camera" v-model="cameraId">
          <option v-for="camera in cameras" :key="camera.camera_id" :value="camera.camera_id">
            {{ camera.name }}
          </option>
        </UiSelect>
        <p id="argus-timeline-note">Counts come from camera snapshots. Hours without observations are omitted.</p>
        <table aria-describedby="argus-timeline-note">
          <thead>
            <tr>
              <th scope="col">Hour (UTC)</th>
              <th scope="col">Average vehicles</th>
              <th scope="col">Frames</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="observation in hours" :key="observation.hour">
              <th scope="row">
                <time :datetime="observation.hour">{{ observation.hour.slice(0, 16).replace('T', ' ') }}</time>
              </th>
              <td>{{ observation.avg_total }}</td>
              <td>{{ observation.frames }}</td>
            </tr>
          </tbody>
        </table>
      </template>
    </div>
  </UiDialog>
</template>

<style scoped>
.traffic-timeline select {
  display: block;
  max-width: 100%;
  margin-top: 0.3rem;
  padding: 0.35rem;
  color-scheme: dark;
}

.traffic-timeline table {
  width: 100%;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

.traffic-timeline :is(th, td) {
  padding: 0.35rem;
  border-bottom: 1px solid currentColor;
  text-align: start;
}
</style>
