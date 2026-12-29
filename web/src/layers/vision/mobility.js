import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { greatCircleKm } from '../../geoDistance.js';
import { parseStationInformation, parseStationStatus } from '../../sources/gbfsStations.js';
import { CITY_BY_ID } from '../bikeshare/registry.js';
import { registerVisionCredits } from './credits.js';
import { isVisionDemo, visionSnapshot } from './snapshots.js';

const CITY = { caltrans: 'la-metro-bike', austin: 'austin-capmetro' };
const MAX_DISTANCE = 0.35;
const MAX_AGE = 20 * 60_000;
const utc = (ms) => new Date(ms).toISOString().slice(5, 16).replace('T', ' ') + 'Z';

export function nearestDock(camera, data, now) {
  if (!data) return 'Dock data unavailable';
  let nearest;
  let closest = MAX_DISTANCE;
  for (const station of data.stations.values()) {
    const distance = greatCircleKm(camera, station);
    if (station.isInstalled && distance <= closest) {
      nearest = station;
      closest = distance;
    }
  }
  if (!nearest) return 'No dock within 350 m';
  const status = data.status.get(nearest.stationId);
  const time = status?.lastReported > 0 ? status.lastReported * 1000 : data.updated;
  const frameTime = Date.parse(camera.frame_time);
  const metres = Math.round(closest * 1000);
  if (!status || status.bikesAvailable == null || !Number.isFinite(time) || time > now) {
    return `Dock ${metres} m away · no current count`;
  }
  if (now - time > MAX_AGE || Math.abs(time - frameTime) > MAX_AGE) {
    return `Dock ${utc(time)} · different time`;
  }
  const bikes = status.isRenting ? `${status.bikesAvailable} rentable` : 'rental closed';
  return `Dock ${utc(time)} · ${bikes} · ${metres} m`;
}

export function createVisionMobilityLayer(services, source) {
  const layer = createLocalGeoJsonLayer({
    id: 'vision-mobility', name: 'Camera counts and bike docks', color: '#8bd6c0', icon: '◈',
    source: 'Argus Earth / GBFS',
    async loadFeatures({ signal }) {
      const response = await fetch(visionSnapshot('latest'), { cache: 'no-store', signal });
      if (!response.ok) throw new Error(`Camera mobility unavailable (HTTP ${response.status})`);
      const { cameras } = await response.json();
      const observed = cameras.filter((camera) => camera.people_bikes && Number.isFinite(Date.parse(camera.frame_time)));
      const cityIds = new Set(observed.map(({ camera_id }) => CITY[camera_id.split('_')[0]]));
      const datasets = new Map();
      if (source && !isVisionDemo()) await Promise.allSettled([...cityIds].filter(Boolean).map(async (id) => {
        const city = CITY_BY_ID.get(id);
        const [info, status] = await Promise.all([
          source.getStations(city.stationInformationUrl, { signal }),
          source.getStations(city.stationStatusUrl, { signal }),
        ]);
        datasets.set(id, {
          stations: parseStationInformation(info), status: parseStationStatus(status),
          updated: typeof status.last_updated === 'number' ? status.last_updated * 1000 : Date.parse(status.last_updated),
        });
      }));
      signal.throwIfAborted();
      const now = Date.now();
      return observed.map((camera) => {
        const { camera_id, lat, lon, frame_time, people_bikes: count } = camera;
        const city = CITY[camera_id.split('_')[0]];
        return {
          type: 'Feature', id: camera_id,
          geometry: { type: 'Point', coordinates: [lon, lat] },
          properties: {
            name: camera_id,
            __gevDetails: [
              `Cam ${utc(Date.parse(frame_time))} · ${count.person} people, ${count.bicycle} bikes`,
              city ? nearestDock(camera, datasets.get(city), now) : 'No dock feed for this camera network',
            ],
          },
        };
      });
    },
  }, services);
  const { enable } = layer;
  return {
    ...layer,
    enable(viewer, ...args) {
      layer.dropCachedFeatures();
      registerVisionCredits(viewer);
      return enable(viewer, ...args);
    },
  };
}
