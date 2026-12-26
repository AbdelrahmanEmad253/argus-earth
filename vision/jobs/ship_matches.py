"""Match georeferenced detections with contemporaneous local AIS reports."""

import argparse
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

from vision.fetch.ais import BBOX, DB
from vision.geo import distance_km
from vision.store.db import ROOT
from vision.store.export import z

WINDOW = timedelta(minutes=2)
MATCH_KM = 0.8
COVERAGE_KM = 12
OUT = ROOT / "web/public/vision/ship_detections.json"


def match_scene(con, doc):
    scene = datetime.fromisoformat(doc["scene_time"])
    if doc["schema_version"] != 1 or scene.tzinfo is None:
        raise ValueError("Expected detection input v1 with a timezone on scene_time")
    scene = scene.astimezone(timezone.utc).replace(tzinfo=None)
    reports = con.execute("""
        SELECT mmsi, t, lat, lon FROM ais
        WHERE t BETWEEN ? AND ? AND mmsi > 0 AND lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180
    """, [scene - WINDOW, scene + WINDOW]).fetchall()
    (south, west), (north, east) = BBOX[0]
    results, seen = [], set()
    for detection in doc["detections"]:
        ident = detection["detection_id"]
        lat, lon = float(detection["lat"]), float(detection["lon"])
        if not isinstance(ident, str) or not ident.strip() or ident in seen:
            raise ValueError("Detection IDs must be distinct nonempty strings")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"Invalid detection coordinates for {ident}")
        seen.add(ident)
        match = None
        status = "unknown_coverage"
        if south <= lat <= north and west <= lon <= east:
            nearby = [(mmsi, time, distance_km(lat, lon, a, b)) for mmsi, time, a, b in reports]
            possible = {mmsi for mmsi, _, distance in nearby if distance <= MATCH_KM}
            local = [(mmsi, time) for mmsi, time, distance in nearby if distance <= COVERAGE_KM]
            if len(possible) == 1:
                match = possible.pop()
                status = "matched"
            elif possible:
                status = "ambiguous"
            elif (len({mmsi for mmsi, _ in local}) >= 3
                  and min(time for _, time in local) <= scene <= max(time for _, time in local)):
                status = "unmatched"
        results.append(dict(detection_id=ident, lat=lat, lon=lon, scene_time=z(scene),
                            matched_mmsi=match, status=status))

    counts = Counter(row["matched_mmsi"] for row in results if row["matched_mmsi"] is not None)
    for row in results:
        if counts[row["matched_mmsi"]] > 1:
            row.update(matched_mmsi=None, status="ambiguous")
        row["is_dark"] = {"matched": False, "unmatched": True}.get(row["status"])
    return dict(schema_version=1, scene_time=z(scene), sample=doc.get("sample") is True, detections=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Georeferenced scene detections in contract v1 JSON")
    args = parser.parse_args()
    doc = json.loads(args.input.read_text(encoding="utf-8"))
    with duckdb.connect(str(DB), read_only=True) as con:
        result = match_scene(con, doc)
    for path in (OUT, ROOT / "web/dist/vision/ship_detections.json"):
        if path == OUT or path.parent.parent.is_dir():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(result, indent=1), encoding="utf-8")
            tmp.replace(path)
    print(dict(Counter(row["status"] for row in result["detections"])))


if __name__ == "__main__":
    main()
