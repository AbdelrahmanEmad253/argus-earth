import { createLocalGeoJsonLayer } from '../../data/localGeojsonCore.js';
import { registerVisionCredits } from './credits.js';
import { visionSnapshot } from './snapshots.js';

const REFRESH_MS = 5 * 60 * 1000;
const FRESH_MS = 20 * 60 * 1000;
const STATUS = {
  candidate: ['Unverified traffic candidate', '#ffb347'],
  no_signal: ['No unusual counts in checked frames', '#55b6db'],
  insufficient_data: ['Insufficient camera evidence', '#9aa0a6'],
  stale: ['No recent camera evidence', '#747d88'],
};

const isFresh = (time, now) => {
  const age = now - Date.parse(time);
  return age >= 0 && age <= FRESH_MS;
};

export function trafficFeatures(doc, now = Date.now()) {
  const current = isFresh(doc.generated_at, now);
  const dispatch = doc.dispatch;
  const reported = dispatch?.status === 'available' && isFresh(dispatch.as_of, now)
    ? dispatch.reports.map(({ id, lat, lon, title }) => ({
        type: 'Feature', id: `chp-${id}`,
        geometry: { type: 'Point', coordinates: [lon, lat] },
        properties: { name: title, color: '#f07578', __gevDetails: [`CHP report · ${dispatch.as_of}`] },
      }))
    : [];
  const cameras = doc.cameras.map((camera) => {
    const fresh = current && isFresh(camera.frame_times[0], now);
    // A once-fresh candidate can outlive its previous frame even when the latest is still fresh.
    const comparable = isFresh(camera.frame_times[1], now);
    const evaluated = camera.status === 'candidate' || camera.status === 'no_signal';
    const status = fresh && (!evaluated || comparable) ? camera.status : 'stale';
    const [label, color] = STATUS[status];
    const details = [label, `Snapshot: ${doc.generated_at}`];
    for (const [index, time] of camera.frame_times.entries()) {
      const count = camera.counts[index];
      details.push(`${time} · ${count == null ? 'no usable count' : `${count} vehicles`}`);
    }
    if (camera.baseline_median != null) {
      details.push(`Baseline: ${camera.baseline_median} vehicles · ${camera.baseline_samples} frames on ${camera.baseline_days} days`);
    } else {
      details.push('No comparable baseline');
    }
    return {
      type: 'Feature',
      id: camera.camera_id,
      geometry: { type: 'Point', coordinates: [camera.lon, camera.lat] },
      properties: { name: camera.name, color, __gevDetails: details },
    };
  });
  return [...reported, ...cameras];
}

async function loadSnapshot(signal) {
  const response = await fetch(visionSnapshot('traffic_alerts'), { cache: 'no-store', signal });
  if (!response.ok) throw new Error(`Traffic camera snapshot unavailable: HTTP ${response.status}`);
  const doc = await response.json();
  if (doc.schema_version !== 1 || !Array.isArray(doc.cameras)) {
    throw new Error('Unexpected traffic camera snapshot');
  }
  return doc;
}

export function createVisionIncidentsLayer(services) {
  let snapshot;
  let loadedAt = 0;
  let pending;
  let refreshError = null;
  const layer = createLocalGeoJsonLayer({
    id: 'vision-incidents', name: 'Traffic reports and camera checks', source: 'CHP / Caltrans QuickMap / Argus Earth',
    color: '#ffb347', icon: '◆', featureColor: ({ color }) => color,
    async loadFeatures({ signal }) {
      snapshot = await loadSnapshot(signal);
      loadedAt = Date.now();
      return trafficFeatures(snapshot, loadedAt);
    },
  }, services);
  const { enable, disable, destroy, getStats } = layer;
  const cancelRefresh = () => {
    pending?.abort();
    pending = null;
  };
  return Object.assign(layer, {
    updateInterval: REFRESH_MS,
    enable(viewer, ...args) {
      registerVisionCredits(viewer);
      refreshError = null;
      layer.dropCachedFeatures();
      return enable(viewer, ...args);
    },
    async update(viewer) {
      if (pending || Date.now() - loadedAt < REFRESH_MS) return;
      const current = new AbortController();
      pending = current;
      try {
        const doc = await loadSnapshot(current.signal);
        if (current.signal.aborted) return;
        await layer.replaceFeatures(viewer, trafficFeatures(doc));
        if (current.signal.aborted) return;
        snapshot = doc;
        loadedAt = Date.now();
        refreshError = null;
      } catch (error) {
        if (current.signal.aborted) return;
        refreshError = error.message;
        if (snapshot) await layer.replaceFeatures(viewer, trafficFeatures(snapshot));
      } finally {
        if (pending === current) pending = null;
      }
    },
    getStats() {
      const stats = getStats();
      return refreshError ? { ...stats, error: refreshError } : stats;
    },
    disable(...args) {
      cancelRefresh();
      return disable(...args);
    },
    destroy(...args) {
      cancelRefresh();
      return destroy(...args);
    },
  });
}
