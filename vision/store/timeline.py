"""Publish hourly traffic counts for the globe's archived camera timeline."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from vision.store.db import ROOT
from vision.store.export import z


def build_timeline(con):
    rows = con.execute("""
        WITH samples AS (
            SELECT f.camera_id, c.name, f.frame_id, f.fetched_at,
                   date_trunc('hour', f.fetched_at) AS hour,
                   nullif(f.image_hash, '') AS digest,
                   json_extract(try_cast(r.value_json AS JSON), '$.total') AS total
            FROM frames f
            JOIN results r USING (frame_id)
            JOIN cameras c USING (camera_id)
            WHERE r.feature = 'density' AND f.ok AND f.is_new
        ), unique_samples AS (
            SELECT camera_id, name, hour, try_cast(total AS BIGINT) AS vehicles
            FROM samples
            WHERE json_type(total) IN ('BIGINT', 'UBIGINT') AND try_cast(total AS BIGINT) >= 0
            QUALIFY row_number() OVER (
                PARTITION BY camera_id, hour, digest,
                             CASE WHEN digest IS NULL THEN frame_id END
                ORDER BY fetched_at, frame_id
            ) = 1
        )
        SELECT camera_id, name, hour, round(avg(vehicles), 1), count(*)
        FROM unique_samples
        GROUP BY camera_id, name, hour
        ORDER BY camera_id, hour
    """).fetchall()
    cameras = {}
    for camera_id, name, hour, average, frames in rows:
        camera = cameras.setdefault(camera_id, {"camera_id": camera_id, "name": name or camera_id, "hours": []})
        camera["hours"].append({"hour": z(hour), "avg_total": average, "frames": frames})
    return {
        "schema_version": 1,
        "generated_at": z(datetime.now(timezone.utc)),
        "cameras": list(cameras.values()),
    }


def export_timeline(con):
    doc = build_timeline(con)
    content = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    web = ROOT / "web"
    destinations = [web / "public" / "vision" / "timeline.json"]
    if (web / "dist").is_dir():  # Vite preview serves the built copy.
        destinations.append(web / "dist" / "vision" / "timeline.json")
    for destination in destinations:
        _write_atomic(destination, content)
    return len(doc["cameras"])


def _write_atomic(destination, content):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        temp_path = Path(staging) / destination.name
        temp_path.write_text(content, encoding="utf-8")
        temp_path.replace(destination)
