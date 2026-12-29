# Data contract (v1, Rowaina has seen the plan)

Both sides code against this folder. Python writes these formats, the JavaScript globe layers read them.
Nobody changes a format without telling the other person and updating `contract/`.

## Rules for all formats
- Times: UTC, ISO 8601 text, e.g. `2026-11-23T14:05:00Z`.
- Coordinates: `lat`, `lon` in decimal degrees (WGS84).
- Camera id: `<source>_<id from the source>`, e.g. `caltrans_d7_i110196avenue26offramp`, `austin_456`, `tfl_00001.06514`.
- Names are lowercase with underscores.
- Not computed yet = `null`. A count of zero = `0`. They mean different things.
- Every JSON file has `"schema_version": 1` at the top. Increase it when a format changes.

## Database: `data/vision.duckdb`
Tables are defined in [`schema.sql`](schema.sql), the only copy. Timestamps are stored as naive UTC and get the `Z` on export.

`results.value_json` per feature:

| feature | owner | value_json |
|---|---|---|
| `density` | Rowaina | `{"car": 12, "truck": 3, "bus": 1, "motorcycle": 0, "total": 16}` |
| `weather` | Abdelrahman | `{"label": "fog", "score": 0.81}` (labels: clear, rain, snow, fog, wet_road, unknown) |
| `people_bikes` | Rowaina | `{"person": 4, "bicycle": 1}` |
| `smoke` | Abdelrahman | `{"smoke": true, "score": 0.74}` |

## Snapshot: `web/public/vision/latest.json`
Written by `python -m vision.store.export`. Schema: [`latest.schema.json`](latest.schema.json). Example: [`examples/latest.json`](examples/latest.json).
Each globe layer reads only this file; build against the example before the model exists.

The Camera counts and bike docks layer shows aggregate people and bicycles in one daylight frame. It pairs Austin and Los Angeles cameras with the nearest installed station within 350 m using the existing GBFS feeds. A station's rentable inventory appears only when the station report and camera timestamp are within 20 minutes and the station report is current. Camera counts and dock inventory describe different things.

For the small counting check, run `python -m vision.models.evaluate_mobility` against the [reviewed frame labels](examples/mobility_labels.csv) and the original local frames. One reviewer counted clearly visible people and bicycles before running YOLO. Of 12 frames, 9 were scorable and 3 were excluded for poor visibility or invalid imagery. Mean absolute error was 1.667 people and 0.222 bicycles per scorable frame. YOLO missed both bicycles in the only bike-positive frame. These results describe this sample only. The repository contains the aggregate labels. Raw frame files expire locally.

## Fire camera checks: `web/public/vision/fire_checks.json`

Run `python -m vision.jobs.fire_checks` with the frame writer stopped, or let the normal camera job refresh it hourly. It reads the public NOAA-20 VIIRS California-area hotspots from NASA FIRMS. Each item in `checks` has `hotspot_id`, `lat`, `lon`, `hotspot_time`, `status`, nearby `camera_ids`, and `evidence` with `camera_id`, `frame_time`, and `smoke_score` (null when unscored).

The camera search uses 12 km and 90 minutes on either side of the satellite observation. Status is `no_camera`, `no_frame`, `not_evaluated`, `not_seen`, or `smoke_seen`. A positive result means possible smoke in a nearby frame. Location, field of view, and timing can keep a fire out of frame.

Optional local model: [fire-smoke-yolov8n ONNX](https://huggingface.co/tanzfisch/fire-smoke-yolov8n-onnx), an AGPL-3.0 export of [rabahdev's D-Fire model](https://huggingface.co/rabahdev/fire-smoke-yolov8n). Save the separate model file as `data/models/fire-smoke-yolov8n.onnx`. The source repository provides its SHA-256 checksum. The Argus repository does not include the model file.

## Camera traffic

The traffic heatmap reads `latest.json`. It shows the relative intensity of positive vehicle counts from the latest changed frame at each camera. Older samples appear fainter. Use Vision Cameras for the original count and frame time.

`web/public/vision/timeline.json` contains `schema_version`, `generated_at`, and `cameras`. Each camera has `camera_id`, `name`, and `hours` with a UTC `hour`, mean vehicle count `avg_total`, and contributing `frames`. Exact repeated images at the same camera count once per hour. The timeline omits missing hours and retains recorded zero counts.

`web/public/vision/traffic_alerts.json` contains `schema_version`, `generated_at`, and `cameras`. Rows include `camera_id`, `name`, `lat`, `lon`, `status`, two recent `frame_times` and `counts` when available, plus `baseline_median`, `baseline_samples`, and `baseline_days`. Status is `candidate`, `no_signal`, `insufficient_data`, or `stale`. Candidates have two independent, recent daylight frames with elevated counts against the same camera's baseline. They indicate an unusual count and require independent evidence of any incident.

The same snapshot may include `dispatch` with `status` (`available`, `stale`, or `unavailable`), `as_of`, and public CHP reports (`id`, `lat`, `lon`, `title`) from [Caltrans QuickMap](https://quickmap.dot.ca.gov/trafficMapFaq.html). Dispatch pins identify the reporting source and refresh time. They are distinct from camera count anomalies and expire if the feed is more than 20 minutes old.

## Extra files (not in the original plan)
- `data/ais.duckdb`: table `ais(mmsi, t, lat, lon, sog, cog, name)`, English Channel ship positions, written by `vision/fetch/ais.py`. Separate file because DuckDB allows one writer per file on Windows.

## AIS vessel matching: `web/public/vision/ship_detections.json`

Run `python -m vision.jobs.ship_matches path/to/detections.json` with the AIS logger stopped. Input contains `schema_version: 1`, one `scene_time` with a timezone, optional `sample: true` for fixtures, and `detections` with unique `detection_id`, `lat`, and `lon`. Coordinates refer to georeferenced vessel detections from a single scene.

[`examples/sar_detections.json`](examples/sar_detections.json) contains synthetic detections timed to the original November 29 English Channel AIS archive. The globe labels these points as samples.

Output preserves the scene time and sample flag. Each detection has a `matched_mmsi` (or null), `status`, and tri-state `is_dark`. A `matched` position has one plausible AIS identity within 0.8 km and two minutes. Multiple plausible identities or detections competing for the same identity are `ambiguous`. An `unmatched` position has at least three nearby vessels with reports bracketing the scene time within the same time window and 12 km. `unknown_coverage` is used when there is insufficient local activity or a detection lies outside the logger's configured region. `is_dark` is true only for `unmatched`, false for `matched`, and null otherwise. An unmatched report is a candidate for follow-up and does not establish that a vessel switched off its transponder. The logger timestamps receipt in UTC.

## Search API (DRAFT: changes vs the original plan, please review)
`python -m uvicorn vision.api.app:app --host 127.0.0.1 --port 8000`. The browser reaches it at `/argus/*` (Vite proxy).
- `GET /search?q=snowy%20road&limit=10`: see [`examples/search.json`](examples/search.json). Adds a `name` field (readable camera name) to the planned format. One best frame per camera. Person, face and plate queries return 400.
- `POST /agent {"text": "..."}` returns `{"schema_version": 1, "reply": "...", "search": <search response>|null}`. Groq tool-calling, key kept server-side; without a key it falls back to a plain search.
- Index: `data/search.npz` (CLIP ViT-B-32 vectors plus camera metadata in one file) replaces the planned `search.index` + `search_ids.json`. Brute-force cosine; swap to FAISS if the data grows past about 100k frames.
- Privacy: only camera-level scene search. Chrome and Edge send microphone audio to their own cloud speech service; Groq receives the spoken text and camera names, never images.
