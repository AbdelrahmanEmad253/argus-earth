<script setup>
import { onMounted, onBeforeUnmount } from 'vue';
import { bridge } from './bridge.js';

const close = () => {
  bridge.about = false;
};
const esc = (e) => e.key === 'Escape' && close();
onMounted(() => document.addEventListener('keydown', esc));
onBeforeUnmount(() => document.removeEventListener('keydown', esc));
const attribution = () => {
  close();
  document.querySelector('#cesium-credits .cesium-credit-expand-link')?.click();
};
</script>

<template>
  <div class="argus-about-scrim" @pointerdown.self="close">
    <section class="argus-about" role="dialog" aria-modal="true" aria-labelledby="argus-about-title">
      <header>
        <h2 id="argus-about-title"><span class="a">Argus</span> <span class="e">Earth</span></h2>
        <button type="button" aria-label="Close" @click="close">×</button>
      </header>
      <p>Computer-vision layers built from public camera frames, shown on a live 3D globe. A non-commercial open-source side project.</p>

      <h3>Built on</h3>
      <p>
        <a href="https://github.com/bilawalsidhu/gods-eye-view" target="_blank" rel="noopener">God's Eye View</a>
        by Bilawal Sidhu (MIT licence). The original licence and notices are kept in the repository.
      </p>

      <h3>Data and maps</h3>
      <ul>
        <li>Camera frames: Caltrans, City of Austin, and Transport for London (Powered by TfL Open Data).</li>
        <li>Ship positions: aisstream.io. Fire hotspots: NASA FIRMS.</li>
        <li>Basemaps: Esri World Imagery, Cesium ion / Bing imagery, OpenStreetMap contributors (ODbL).</li>
      </ul>
      <p><button type="button" class="link" @click="attribution">Full per-layer attribution</button></p>

      <h3>Software</h3>
      <ul>
        <li>CesiumJS (Apache-2.0), Vue and Pinia (MIT), DuckDB (MIT), OpenCLIP (MIT), Groq API for the voice agent.</li>
        <li>Ultralytics YOLO11 (AGPL-3.0) counts vehicles. The full source of this project is public:
          <a href="https://github.com/AbdelrahmanEmad253/argus-earth" target="_blank" rel="noopener">github.com/AbdelrahmanEmad253/argus-earth</a>.</li>
        <li>Fonts: Fraunces, Inter and JetBrains Mono (SIL OFL); Material Symbols (Apache-2.0).</li>
      </ul>

      <h3>Privacy guardrails</h3>
      <p>Only aggregate counts and scene-level search. No face recognition, no person or plate search, no tracking of individuals. Raw frames are deleted after 7 days.</p>
    </section>
  </div>
</template>
