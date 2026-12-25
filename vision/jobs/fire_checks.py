"""Compare NASA VIIRS hotspots with time-matched public camera frames."""

import csv
import json
import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import numpy as np
import requests

from vision.store.db import ROOT
from vision.store.export import z

FIRMS = ("https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/"
         "J1_VIIRS_C2_USA_contiguous_and_Hawaii_24h.csv")
MODEL = ROOT / "data/models/fire-smoke-yolov8n.onnx"
RADIUS_KM = 12
WINDOW = timedelta(minutes=90)
SMOKE_THRESHOLD = 0.5
OUT = ROOT / "web/public/vision/fire_checks.json"


def hotspots(text):
    checks = {}
    for row in csv.DictReader(text.splitlines()):
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            time = datetime.fromisoformat(f'{row["acq_date"]}T{row["acq_time"].zfill(4)}')
        except (KeyError, TypeError, ValueError):
            continue
        # Regional feed is larger than the Caltrans demo area.
        if 32 <= lat <= 42.1 and -124.6 <= lon <= -114:
            hotspot_id = f"noaa20_{time:%Y%m%dT%H%M}_{lat:.5f}_{lon:.5f}"
            checks[hotspot_id] = (hotspot_id, lat, lon, time)
    return sorted(checks.values(), key=lambda row: row[3], reverse=True)


@lru_cache(maxsize=1)
def _network():
    import cv2

    return cv2.dnn.readNetFromONNX(str(MODEL))


def smoke_score(path):
    import cv2

    image = cv2.imread(str(path))
    if image is None:
        return None
    height, width = image.shape[:2]
    scale = 640 / max(height, width)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    padded = np.full((640, 640, 3), 114, dtype=np.uint8)
    padded[:h, :w] = cv2.resize(image, (w, h))
    net = _network()
    net.setInput(cv2.dnn.blobFromImage(padded, 1 / 255, swapRB=True))
    smoke, fire = net.forward()[0, 4:6]
    # Only the highest smoke score is used, so box de-duplication is unnecessary.
    score = np.max(smoke[smoke >= fire], initial=0)
    return round(float(score), 4) if np.isfinite(score) else None


def distance_km(lat1, lon1, lat2, lon2):
    # Equirectangular distance is adequate for the small search radii used here.
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 6371 * math.hypot(x, math.radians(lat2 - lat1))


def build(con, records, score_frame=None):
    cameras = con.execute("SELECT camera_id, lat, lon FROM cameras WHERE source='caltrans' "
                          "AND lat IS NOT NULL AND lon IS NOT NULL").fetchall()
    checked, cached_scores = [], {}
    for hotspot_id, lat, lon, time in records:
        nearby = sorted((distance_km(lat, lon, a, b), cid) for cid, a, b in cameras)
        nearby_ids = [cid for km, cid in nearby if km <= RADIUS_KM]
        evidence = []
        if nearby_ids:
            frames = con.execute("""
                SELECT camera_id, fetched_at, image_path FROM frames
                WHERE list_contains(?, camera_id) AND ok AND is_new AND NOT is_night
                  AND image_path IS NOT NULL AND fetched_at BETWEEN ? AND ?
                QUALIFY row_number() OVER (PARTITION BY camera_id
                    ORDER BY abs(epoch(fetched_at - ?)), fetched_at, frame_id) = 1
            """, [nearby_ids, time - WINDOW, time + WINDOW, time]).fetchall()
            for camera_id, frame_time, path in sorted(frames, key=lambda row: nearby_ids.index(row[0])):
                if score_frame and path not in cached_scores:
                    cached_scores[path] = score_frame(ROOT / path)
                evidence.append(dict(camera_id=camera_id, frame_time=z(frame_time),
                                     smoke_score=cached_scores.get(path)))
        scores = [item["smoke_score"] for item in evidence if item["smoke_score"] is not None]
        if scores:
            status = "smoke_seen" if max(scores) >= SMOKE_THRESHOLD else "not_seen"
        elif evidence:
            status = "not_evaluated"
        else:
            status = "no_frame" if nearby_ids else "no_camera"
        checked.append(dict(hotspot_id=hotspot_id, lat=lat, lon=lon, hotspot_time=z(time),
                            status=status, camera_ids=nearby_ids, evidence=evidence))
    return dict(schema_version=1, generated_at=z(datetime.now(timezone.utc)), checks=checked)


def refresh(con):
    response = requests.get(FIRMS, timeout=20)
    response.raise_for_status()
    if not {"latitude", "longitude", "acq_date", "acq_time"}.issubset(next(csv.reader(response.text.splitlines()), [])):
        raise ValueError("Unexpected FIRMS CSV header")
    doc = build(con, hotspots(response.text), smoke_score if MODEL.is_file() else None)
    for path in (OUT, ROOT / "web/dist/vision/fire_checks.json"):
        if path == OUT or path.parent.parent.is_dir():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
            tmp.replace(path)
    return len(doc["checks"])


if __name__ == "__main__":
    import duckdb

    from vision.store.db import DB_PATH

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        print(f"Fire evidence: {refresh(con)} hotspots")
