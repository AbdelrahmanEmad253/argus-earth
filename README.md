# Argus Earth

Argus Earth adds public-camera analysis and Sentinel-1 vessel detection to a 3D globe. The globe and its basemaps build on [God’s Eye View](https://github.com/bilawalsidhu/gods-eye-view). The Argus layers sit in the **Vision** menu.

## Try the offline demo

Use Node.js 24.14+ or 26 and run these commands from the repository root. Install dependencies while connected. The demo itself uses the bundled Natural Earth basemap and simulated snapshots. It needs neither credentials nor Python.

```text
cd web
npm ci
npm run dev
```

Open the local URL Vite prints with `/?demo=1` (usually `http://localhost:5173/?demo=1`). In **Vision**, open **Camera traffic history** for a timeline with a missing hour. Turn on **Vision cameras** to see the Austin, Los Angeles, and London sample points, including a night frame in Los Angeles. **Sentinel-1 vessel candidates** and **AIS vessel matching** show a simulated scene in the English Channel. Live radar and voice search require live mode.

![Argus Earth offline globe with the traffic timeline open](docs/offline-demo.png)

## Run with live inputs

Install Python dependencies from `vision/requirements.txt` and run `npm ci` in `web/`. Start the camera job and search API from the repository root in separate terminals. Open the local URL without `?demo=1`.

```text
python -m vision.jobs.run
python -m uvicorn vision.api.app:app --host 127.0.0.1 --port 8000
```

Run `npm run dev` in `web/` and open the URL it prints. A root `.env` can supply the optional Groq key for spoken responses and an AISStream key for recording AIS. For model setup and satellite data, see the [Sentinel-1 instructions](vision/sar/README.md).

For voice camera search in Chrome or Edge, use the microphone beside the bottom search bar or **Vision → Search camera frames → Speak**. Both controls use browser speech recognition and the Argus camera search API.

## What the layers show

- Camera search, weather tags, relative traffic heat, and hourly camera counts. The data comes from still frames, and an absent hour is left blank.
- CHP dispatch reports via Caltrans QuickMap and separate camera anomaly checks. Two recent camera counts can flag a change that needs review.
- People and bicycles visible in a camera frame, with nearby GBFS dock availability when timestamps overlap. The [counting check](contract/README.md) missed the only bike-positive frame in its small sample.
- NASA FIRMS hotspots and possible smoke evidence when a nearby camera has a usable frame. The local test verified the live feed and the detector separately.
- Sentinel-1 vessel candidates and an AIS cross-check. The default satellite example has no overlapping AIS archive. The [simulated input](contract/examples/sar_detections.json) exercises matcher outcomes against an existing archive.

The [data contract](contract/README.md) describes the local snapshots. Frames, credentials, and model weights stay outside Git. Camera outputs contain aggregate counts and scene-level results.

## Tests

Run `python -m unittest discover -s tests -v` at the repository root and `npm test` in `web/`. The Python tests use local fixtures instead of live services and model weights. Install `vision/sar/requirements.txt` to include the SAR test.

## Prototype limits

The camera model missed both bicycles in the only bike-positive evaluation frame. The live fire check had no time-matched daylight frame, and the archived Sentinel-1 scene had no overlapping AIS reports. Treat these layers as examples of the workflow. Live results depend on camera visibility, feed availability, and matching timestamps.
