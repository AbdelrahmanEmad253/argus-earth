"""Publish unusual camera vehicle counts as unverified traffic candidates."""

import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from statistics import median

import requests

from vision.store.db import ROOT
from vision.store.export import z

OUT = ROOT / "web/public/vision/traffic_alerts.json"
FRESH = timedelta(minutes=20)
MAX_SAMPLE_GAP = timedelta(minutes=12)
BASELINE_DAYS = 28
MIN_BASELINE_DAYS = 2
MIN_BASELINE_SAMPLES = 6
CHP_FEED = "https://quickmap.dot.ca.gov/data/chp-only.kml"


def parse_dispatch(body):
    reports = {}
    for point in ET.fromstring(body).findall(".//{*}Placemark"):
        description = point.findtext("{*}description", "")
        report_id = re.search(r"CHP Incident (\w+)", description)
        title = re.search(r'<h2 class="iw-title">([^<]{1,100})</h2>', description)
        if not report_id or not title:
            continue
        try:
            lon, lat = map(float, point.findtext("{*}Point/{*}coordinates", "").strip().split(",")[:2])
        except ValueError:
            continue
        if 32 <= lat <= 42.1 and -124.6 <= lon <= -114:
            key = report_id[1]
            reports[key] = dict(id=key, lat=lat, lon=lon, title=unescape(title[1]).strip())
    return list(reports.values())


def current_dispatch():
    try:
        response = requests.get(CHP_FEED, timeout=10)
        response.raise_for_status()
        modified = parsedate_to_datetime(response.headers.get("Last-Modified", ""))
        age = datetime.now(timezone.utc) - modified
        if not timedelta(0) <= age <= FRESH:
            return {"status": "stale", "as_of": z(modified), "reports": []}
        return {"status": "available", "as_of": z(modified), "reports": parse_dispatch(response.content)}
    except (requests.RequestException, ET.ParseError, TypeError, ValueError) as error:
        print(f"[CHP dispatch] {type(error).__name__}", flush=True)
        return {"status": "unavailable", "as_of": None, "reports": []}


def camera_status(recent, now, baseline, sample_count, day_count):
    if not recent or not timedelta(0) <= now - recent[0][0] <= FRESH:
        return "stale"
    if len(recent) != 2 or day_count < MIN_BASELINE_DAYS or sample_count < MIN_BASELINE_SAMPLES:
        return "insufficient_data"
    (latest, latest_hash, newest_count), (previous, previous_hash, older_count) = recent
    if (not timedelta(0) < latest - previous <= MAX_SAMPLE_GAP or now - previous > FRESH
            or not latest_hash or not previous_hash or latest_hash == previous_hash
            or newest_count is None or older_count is None):
        return "insufficient_data"
    threshold = max(8, baseline + 5, baseline * 1.75)
    return "candidate" if min(newest_count, older_count) >= threshold else "no_signal"


def counts_query():
    # DuckDB timestamps are naive UTC. Invalid model rows must never turn into zero counts.
    return """
        CASE WHEN f.ok AND f.is_new AND NOT f.is_night
                  AND TRY(json_type(r.value_json, '$.total')) IN ('UBIGINT', 'BIGINT')
             THEN CASE WHEN TRY_CAST(json_extract_string(r.value_json, '$.total') AS INTEGER) >= 0
                       THEN TRY_CAST(json_extract_string(r.value_json, '$.total') AS INTEGER)
                  END
        END
    """


def build(con, now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)

    cameras = con.execute("""
        SELECT camera_id, name, lat, lon FROM cameras
        WHERE lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180 ORDER BY camera_id
    """).fetchall()
    recent = {}
    for camera_id, frame_time, image_hash, count in con.execute(f"""
        SELECT f.camera_id, f.fetched_at, f.image_hash, {counts_query()} AS count
        FROM frames f LEFT JOIN results r ON r.frame_id = f.frame_id AND r.feature = 'density'
        WHERE f.fetched_at <= ?
        QUALIFY row_number() OVER (
            PARTITION BY f.camera_id ORDER BY f.fetched_at DESC, f.frame_id DESC
        ) <= 2
        ORDER BY f.camera_id, f.fetched_at DESC, f.frame_id DESC
    """, [now]).fetchall():
        recent.setdefault(camera_id, []).append((frame_time, image_hash, count))

    baseline_by_camera = {}
    for camera_id, day, daily_median, count in con.execute(f"""
        WITH summaries AS (
            SELECT f.camera_id, f.fetched_at, f.image_hash, {counts_query()} AS count
            FROM frames f JOIN results r ON r.frame_id = f.frame_id AND r.feature = 'density'
            WHERE f.fetched_at >= ? AND f.fetched_at < date_trunc('day', ?::TIMESTAMP)
              AND hour(f.fetched_at) = hour(?::TIMESTAMP)
              AND ((isodow(f.fetched_at) >= 6) = (isodow(?::TIMESTAMP) >= 6))
              AND f.image_hash IS NOT NULL
            QUALIFY row_number() OVER (
                PARTITION BY f.camera_id, f.image_hash ORDER BY f.fetched_at, f.frame_id
            ) = 1
        )
        SELECT camera_id, CAST(fetched_at AS DATE), median(count), count(*)
        FROM summaries WHERE count IS NOT NULL GROUP BY 1, 2
    """, [now - timedelta(days=BASELINE_DAYS), now, now, now]).fetchall():
        baseline_by_camera.setdefault(camera_id, []).append((daily_median, count))

    results = []
    for camera_id, name, lat, lon in cameras:
        latest = recent.get(camera_id, [])
        daily = baseline_by_camera.get(camera_id, [])
        baseline = median([value for value, _ in daily]) if daily else None
        sample_count = sum(count for _, count in daily)
        results.append(dict(
            camera_id=camera_id, name=name or camera_id, lat=lat, lon=lon,
            status=camera_status(latest, now, baseline, sample_count, len(daily)),
            frame_times=[z(t) for t, _, _ in latest], counts=[count for _, _, count in latest],
            baseline_median=baseline, baseline_samples=sample_count, baseline_days=len(daily),
        ))
    return dict(schema_version=1, generated_at=z(now), cameras=results)


def refresh_incidents(con):
    doc = build(con)
    doc["dispatch"] = current_dispatch()
    body = json.dumps(doc, indent=1)
    for path in (OUT, ROOT / "web/dist/vision/traffic_alerts.json"):
        if path == OUT or path.parent.parent.is_dir():
            path.parent.mkdir(parents=True, exist_ok=True)
            pending = path.with_suffix(".tmp")
            pending.write_text(body, encoding="utf-8")
            pending.replace(path)
    return sum(camera["status"] == "candidate" for camera in doc["cameras"])
