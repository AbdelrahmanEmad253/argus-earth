import { buildHeatRaster } from '../../data/firmsHeatRaster.js';
import { findGlobe } from '../../render/rendererOf.js';
import { createHeatImagery } from '../firms/heatImagery.js';
import { registerVisionCredits } from './credits.js';
import { visionSnapshot } from './snapshots.js';

const ARCHIVED_AFTER_MS = 20 * 60_000;
const REGIONS = /^(caltrans|austin|tfl)_/;

export function trafficRasters(cameras, now) {
  const groups = new Map();
  for (const camera of cameras) {
    const region = REGIONS.exec(camera.camera_id)?.[1];
    if (!region || !Number.isFinite(camera.lat) || !Number.isFinite(camera.lon)) continue;
    if (!Number.isFinite(camera.density?.total) || camera.density.total <= 0) continue;
    const frameTime = Date.parse(camera.frame_time);
    if (!Number.isFinite(frameTime)) continue;
    const archived = now - frameTime > ARCHIVED_AFTER_MS;
    const key = `${region}:${archived}`;
    if (!groups.has(key)) groups.set(key, { points: [], archived });
    groups.get(key).points.push(camera);
  }
  return Array.from(groups.values(), ({ points, archived }) => {
    const lats = points.map(({ lat }) => lat);
    const lons = points.map(({ lon }) => lon);
    const bounds = {
      west: Math.min(...lons) - 0.035, east: Math.max(...lons) + 0.035,
      south: Math.min(...lats) - 0.025, north: Math.max(...lats) + 0.025,
    };
    const raster = buildHeatRaster(points, {
      width: 512, height: 256, sigmaPx: 4, bounds, weight: (point) => point.density.total,
    });
    return { bounds, raster, archived };
  });
}

export function createVisionHeatmapLayer() {
  let controller;
  let layers = [];
  let imageryHost;
  let timer;
  let pending = false;
  let sampleCount = 0;
  let lastUpdate = 0;
  const clear = () => {
    for (const layer of layers) layer.destroy();
    layers = [];
  };
  const disable = () => {
    controller?.abort();
    clearInterval(timer);
    clear();
  };

  return {
    id: 'vision-density-heatmap',
    name: 'Camera traffic heatmap',
    color: '#f88b29',
    icon: '◉',
    source: 'Argus Earth camera counts',
    init() {},
    attachShellServices(services) { imageryHost = services?.imageryHost; },
    async enable(viewer, { signal: cancellation } = {}) {
      disable();
      const current = new AbortController();
      const signal = cancellation ? AbortSignal.any([current.signal, cancellation]) : current.signal;
      controller = current;
      registerVisionCredits(viewer);
      const refresh = async () => {
        const res = await fetch(visionSnapshot('latest'), { cache: 'no-store', signal });
        if (!res.ok) throw new Error(`Camera counts unavailable (HTTP ${res.status})`);
        const { cameras } = await res.json();
        if (signal.aborted) return;
        const rasters = trafficRasters(cameras, Date.now());
        sampleCount = cameras.filter(({ density }) => density != null).length;
        lastUpdate = Date.now();
        clear();
        layers = rasters.map(({ bounds, raster, archived }) => {
          const imagery = createHeatImagery({
            getHost: () => ({ globe: findGlobe(viewer), kind: imageryHost?.()?.kind ?? 'globe' }),
            rectangle: bounds,
          });
          imagery.setOpacity(archived ? 0.38 : 0.82);
          imagery.setRaster(raster);
          return imagery;
        });
      };
      await refresh();
      if (signal.aborted) return false;
      timer = setInterval(async () => {
        if (pending) return;
        pending = true;
        try { await refresh(); } catch { /* Keep the last successful view. */ }
        finally { pending = false; }
      }, 60_000);
      return true;
    },
    update() { for (const layer of layers) layer.rehome(); },
    getStats() { return { count: sampleCount, lastUpdate }; },
    disable,
    destroy: disable,
  };
}
