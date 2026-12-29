import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { registerDynamicCredit } from '../../data/dataCredits.js';
import { visionSnapshot } from './snapshots.js';

export function sarFeatures(doc) {
  const scene = `${doc.sample ? 'Sample scene' : 'Sentinel-1'}: ${doc.scene_time.slice(0, 19)}Z`;
  const crop = {
    type: 'Feature', id: 'scene-center',
    geometry: { type: 'Point', coordinates: [doc.crop.longitude, doc.crop.latitude] },
    properties: {
      name: 'Sentinel-1 crop centre', color: '#7e99d2',
      __gevDetails: [scene, `${doc.detections.length} model candidates`],
    },
  };
  return [crop, ...doc.detections.map(({ detection_id, lat, lon, vessel_score }) => ({
    type: 'Feature', id: detection_id,
    geometry: { type: 'Point', coordinates: [lon, lat] },
    properties: {
      name: 'SAR vessel candidate', color: '#c39fea',
      __gevDetails: [scene, `Model score: ${Math.round(vessel_score * 100)}%`],
    },
  }))];
}

export function createVisionSarLayer(services) {
  let year;
  const layer = createLocalGeoJsonLayer({
    id: 'vision-sar-vessels', name: 'Sentinel-1 vessel candidates', color: '#c39fea', icon: '◆',
    source: 'Copernicus Sentinel-1 / xView3', featureColor: ({ color }) => color,
    async loadFeatures({ signal }) {
      const response = await fetch(visionSnapshot('sar_detections'), { cache: 'no-store', signal });
      if (!response.ok) throw new Error(`No Sentinel-1 export (HTTP ${response.status})`);
      const doc = await response.json();
      year = doc.sample ? undefined : /^\d{4}/.exec(doc.scene_time)?.[0];
      return sarFeatures(doc);
    },
  }, services);
  const { enable } = layer;
  return {
    ...layer,
    async enable(viewer, ...args) {
      layer.dropCachedFeatures();
      const enabled = await enable(viewer, ...args);
      if (enabled !== false && year) {
        registerDynamicCredit(viewer, { key: `argus-sentinel-${year}`, html: `Contains modified Copernicus Sentinel data [${year}]` });
      }
      return enabled;
    },
  };
}
