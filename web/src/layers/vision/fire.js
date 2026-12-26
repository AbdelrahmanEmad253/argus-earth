import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { isVisionDemo, visionSnapshot } from './snapshots.js';

const STATUSES = {
  smoke_seen: ['Possible smoke near FIRMS hotspot', '#ff7547'],
  not_seen: ['No smoke detected in checked frames', '#f5b544'],
  not_evaluated: ['Camera model unavailable', '#9aa0a6'],
  no_frame: ['No time-matched daylight frame', '#9aa0a6'],
  no_camera: ['No camera nearby', '#9aa0a6'],
};

async function loadFeatures({ signal }) {
  const res = await fetch(visionSnapshot('fire_checks'), { cache: 'no-store', signal });
  if (!res.ok) throw new Error(`Camera fire checks unavailable: HTTP ${res.status}`);
  return fireFeatures(await res.json());
}

export function fireFeatures({ checks }, demo = isVisionDemo()) {
  return checks.map(({ lat, lon, status, hotspot_time, camera_ids, evidence }) => {
    const [text, color] = STATUSES[status];
    const scored = evidence.filter(({ smoke_score }) => smoke_score != null);
    const best = scored.reduce((top, item) => (!top || item.smoke_score > top.smoke_score ? item : top), null);
    return {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [lon, lat] },
      properties: {
        name: text,
        color,
        __gevDetails: [
          `${demo ? 'Sample hotspot' : 'NASA FIRMS'}: ${hotspot_time}`,
          best ? `Camera: ${best.frame_time}` : `${camera_ids.length} nearby camera(s)`,
        ],
      },
    };
  });
}

export const createVisionFireLayer = (services) =>
  createLocalGeoJsonLayer({
    id: 'vision-fire', name: 'Fire camera checks', source: 'NASA FIRMS / Argus Earth',
    color: '#f5b544', icon: '▲', loadFeatures, featureColor: ({ color }) => color,
  }, services);
