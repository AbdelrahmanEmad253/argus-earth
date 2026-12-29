<script setup>
import { nextTick } from 'vue';
import { bridge } from './bridge.js';
import UiButton from '../ui/kit/UiButton.vue';
import UiCloseButton from '../ui/kit/UiCloseButton.vue';
import UiDialog from '../ui/kit/UiDialog.vue';

// Native <dialog>: modal, background inert, Escape closes it. Focus goes back to the Help menu.
const closed = async () => {
  bridge.about = false;
  await nextTick();
  document.querySelector('#argus-topbar .argus-menu:last-child > button')?.focus();
};
const attribution = async () => {
  await closed();
  document.querySelector('#cesium-credits .cesium-credit-expand-link')?.click();
};
</script>

<template>
  <UiDialog :open="true" backdrop-dismiss class="argus-about" aria-labelledby="argus-about-title" @dismiss="closed" @browser-close="closed" @keydown.esc.stop>
    <div>
      <header>
        <h2 id="argus-about-title"><span class="a">Argus</span> <span class="e">Earth</span></h2>
        <UiCloseButton bare label="Close" @click="closed" />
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
        <li>Ship positions: aisstream.io. Fire hotspots: data from NASA FIRMS, part of NASA ESDIS.</li>
        <li>London camera data also contains OS data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights 2019.</li>
        <li>Basemaps: Esri World Imagery, Cesium ion (Bing imagery, Cesium World Terrain), OpenStreetMap contributors (ODbL).</li>
      </ul>
      <p><UiButton class="link" @click="attribution">Full per-layer attribution</UiButton></p>

      <h3>Software</h3>
      <ul>
        <li>CesiumJS (Apache-2.0), Vue and Pinia (MIT), DuckDB (MIT), OpenCLIP (MIT), Groq API for the voice agent.</li>
        <li>Ultralytics YOLO11 (AGPL-3.0) counts vehicles, so the full source of this project is public (see NOTICE.md):
          <a href="https://github.com/AbdelrahmanEmad253/argus-earth" target="_blank" rel="noopener">github.com/AbdelrahmanEmad253/argus-earth</a>.</li>
        <li>Fonts: Fraunces, Inter, JetBrains Mono and Noto Sans Arabic/Hebrew (SIL OFL); Material Symbols (Apache-2.0).</li>
      </ul>

      <h3>Privacy guardrails</h3>
      <p>Only aggregate counts and scene-level search. No face recognition, no person or plate search, no tracking of individuals. Raw frames are deleted after 7 days.</p>
    </div>
  </UiDialog>
</template>
