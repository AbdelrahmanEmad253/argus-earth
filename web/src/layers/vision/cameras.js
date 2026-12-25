// Argus Earth: camera points from public/vision/latest.json (contract/README.md), coloured by vehicle count.
import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { registerVisionCredits } from './credits.js';

const LATEST_URL = '/vision/latest.json';
const RECENT_MS = 20 * 60 * 1000;

// Tunable thresholds: vehicles seen in one still frame (a snapshot, not flow).
const colorFor = ({ total }) =>
  total == null ? '#9aa0a6' : total < 5 ? '#34c759' : total < 15 ? '#ffb020' : '#ff453a';

async function loadFeatures({ signal }) {
  const response = await fetch(LATEST_URL, { cache: 'no-store', signal });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const doc = await response.json();
  const now = Date.now();
  return doc.cameras.map((c) => {
    const d = c.density;
    const weather = c.weather?.label?.replaceAll('_', ' ') ?? 'not available';
    const archived = now - Date.parse(c.frame_time) > RECENT_MS;
    const frameLabel = archived ? 'Archived camera frame' : 'Camera frame';
    const vehicles = d ? `${d.total} vehicles (${d.car} car, ${d.truck} truck, ${d.bus} bus)` : 'Vehicles not analysed';
    return {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [c.lon, c.lat] },
      properties: {
        name: c.camera_id,
        total: d ? d.total : null,
        __gevDetails: [
          `${frameLabel}: ${c.frame_time}${c.is_night ? ' (night)' : ''}`,
          `Camera weather (experimental): ${weather} · ${vehicles}`,
        ],
      },
    };
  });
}

export function createVisionCamerasLayer(services) {
  const layer = createLocalGeoJsonLayer(
    {
      id: 'vision-cameras',
      name: 'Vision Cameras',
      color: '#00d4ff',
      icon: '◉',
      source: 'Argus Earth',
      loadFeatures,
      featureColor: colorFor,
    },
    services,
  );
  const { enable } = layer;
  return {
    ...layer,
    enable: (v) => {
      registerVisionCredits(v);
      return enable(v);
    },
  };
}
