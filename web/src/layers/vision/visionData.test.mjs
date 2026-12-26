import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cameraFeatures } from './cameras.js';
import { fireFeatures } from './fire.js';
import { trafficRasters } from './heatmap.js';
import { trafficFeatures } from './incidents.js';
import { nearestDock } from './mobility.js';
import { sarFeatures } from './sar.js';
import { shipFeatures } from './ships.js';
import { isVisionDemo, visionSnapshot } from './snapshots.js';

const sample = (name) => JSON.parse(readFileSync(new URL(`../../../public/vision-demo/${name}.json`, import.meta.url)));

test('offline demo snapshots are versioned and live URLs remain the default', () => {
  assert.equal(isVisionDemo('?demo=1'), true);
  assert.equal(isVisionDemo('?demo=0'), false);
  assert.equal(visionSnapshot('latest'), '/vision/latest.json');
  for (const name of ['latest', 'timeline', 'traffic_alerts', 'fire_checks', 'sar_detections', 'ship_detections']) {
    assert.equal(sample(name).schema_version, 1);
  }
  const hours = sample('timeline').cameras[0].hours;
  assert.equal(hours[0].avg_total, 0);
  assert.equal(hours.some(({ hour }) => hour.includes('T13:')), false);
});

test('camera cards and heat preserve zero, missing counts, night and archive age', () => {
  const snapshot = sample('latest');
  const now = Date.parse(snapshot.generated_at);
  const features = cameraFeatures(snapshot, now);
  const night = features.find(({ properties }) => properties.name.includes('caltrans'));
  const london = features.find(({ properties }) => properties.name.includes('tfl'));
  assert.match(night.properties.__gevDetails[0], /night/);
  assert.equal(night.properties.total, null);
  assert.equal(london.properties.total, 0);
  const [heat] = trafficRasters(snapshot.cameras, now);
  assert.equal(heat.archived, false);
  assert.ok(heat.raster.rgba.some(Boolean));
  assert.equal(trafficRasters(snapshot.cameras, now + 60 * 60_000)[0].archived, true);
  assert.deepEqual(trafficRasters(snapshot.cameras.slice(2), now), []);
});

test('traffic dispatch expires independently of camera observations', () => {
  const doc = sample('traffic_alerts');
  doc.dispatch = {
    status: 'available', as_of: doc.generated_at,
    reports: [{ id: 'fixture', lat: 34, lon: -118, title: 'Traffic hazard' }],
  };
  const now = Date.parse(doc.generated_at);
  assert.match(trafficFeatures(doc, now)[0].properties.__gevDetails[0], /CHP report/);
  assert.ok(trafficFeatures(doc, now + 21 * 60_000).every(({ id }) => id !== 'chp-fixture'));
});

test('bike dock inventory distinguishes zero, old reports and an unavailable feed', () => {
  const now = Date.parse('2026-11-29T14:06:00Z');
  const camera = sample('latest').cameras[0];
  const station = { stationId: 'near', lat: camera.lat + .0005, lon: camera.lon, isInstalled: true };
  const data = {
    stations: new Map([['near', station]]),
    status: new Map([['near', { lastReported: now / 1000, bikesAvailable: 0, isRenting: true }]]),
  };
  assert.match(nearestDock(camera, data, now), /0 rentable/);
  assert.match(nearestDock(camera, data, now + 21 * 60_000), /different time/);
  assert.equal(nearestDock(camera, null, now), 'Dock data unavailable');
});

test('fire and maritime examples stay labeled as samples and unknown coverage', () => {
  const [hotspot] = fireFeatures(sample('fire_checks'), true);
  assert.match(hotspot.properties.name, /No time-matched/);
  assert.match(hotspot.properties.__gevDetails[0], /Sample hotspot/);
  const [crop, target] = sarFeatures(sample('sar_detections'));
  assert.match(crop.properties.__gevDetails[1], /1 model candidates/);
  assert.match(target.properties.__gevDetails[0], /Sample scene/);
  const [ship] = shipFeatures(sample('ship_detections'), true);
  assert.match(ship.properties.name, /Insufficient AIS coverage/);
  assert.match(ship.properties.__gevDetails[1], /Simulated detection and AIS reports/);
});
