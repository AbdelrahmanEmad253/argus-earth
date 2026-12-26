import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { isVisionDemo, visionSnapshot } from './snapshots.js';

const STATUS = {
  matched: ['AIS match', '#55b6db'],
  unmatched: ['No AIS match', '#ffb347'],
  ambiguous: ['Ambiguous AIS match', '#ab9dee'],
  unknown_coverage: ['Insufficient AIS coverage', '#9aa0a6'],
};

async function loadFeatures({ signal }) {
  const response = await fetch(visionSnapshot('ship_detections'), { cache: 'no-store', signal });
  if (!response.ok) throw new Error(`AIS matching snapshot unavailable: HTTP ${response.status}`);
  return shipFeatures(await response.json());
}

export function shipFeatures({ sample, detections }, demo = isVisionDemo()) {
  return detections.map(({ lat, lon, status, scene_time }) => {
    const [name, color] = STATUS[status];
    return {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [lon, lat] },
      properties: {
        name: sample ? `Sample: ${name}` : name,
        color,
        __gevDetails: [
          `Scene: ${scene_time}`,
          demo ? 'Simulated detection and AIS reports' :
            sample ? 'Simulated detection · archived AIS reports' :
            status === 'unmatched' ? 'No match in available AIS reports' : '',
        ],
      },
    };
  });
}

export const createVisionShipLayer = (services) =>
  createLocalGeoJsonLayer({
    id: 'vision-ais-matches', name: 'AIS vessel matching', source: 'Argus Earth',
    color: '#ffb347', icon: '◆', loadFeatures, featureColor: ({ color }) => color,
  }, services);
