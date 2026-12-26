# Argus Earth

Argus Earth adds public-camera analysis and Sentinel-1 vessel detection to a 3D globe. The globe and its basemaps build on [God’s Eye View](https://github.com/bilawalsidhu/gods-eye-view). The Argus layers sit in the **Vision** menu.

## Run locally

Install Python dependencies from `vision/requirements.txt` and run `npm ci` in `web/`. Start the camera job and search API from the repository root in separate terminals.

```text
python -m vision.jobs.run
python -m uvicorn vision.api.app:app --host 127.0.0.1 --port 8000
```

Run `npm run dev` in `web/` and open the URL it prints. A root `.env` can supply the optional Groq key for spoken responses and an AISStream key for recording AIS. For model setup and satellite data, see the [Sentinel-1 instructions](vision/sar/README.md).

## What the layers show

- Camera search, weather tags, relative traffic heat, and hourly camera counts. The data comes from still frames, and an absent hour is left blank.
- CHP dispatch reports via Caltrans QuickMap and separate camera anomaly checks. Two recent camera counts can flag a change that needs review.
- People and bicycles visible in a camera frame, with nearby GBFS dock availability when timestamps overlap. The [counting check](contract/README.md) missed the only bike-positive frame in its small sample.
- NASA FIRMS hotspots and possible smoke evidence when a nearby camera has a usable frame. The local test verified the live feed and the detector separately.
- Sentinel-1 vessel candidates and an AIS cross-check. The default satellite example has no overlapping AIS archive. The [simulated input](contract/examples/sar_detections.json) exercises matcher outcomes against an existing archive.

The [data contract](contract/README.md) describes the local snapshots. Frames, credentials, and model weights stay outside Git. Camera outputs contain aggregate counts and scene-level results.
