"""Estimate ground conditions from the CLIP vectors already used for scene search."""

import json
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np

from vision.search import index

PROMPTS = {
    "clear": "a clear dry road with good visibility",
    "rain": "rain falling on a road with visible rain or tire spray",
    "snow": "snow falling or snow covering the road",
    "fog": "a foggy road with distant objects obscured by mist",
    "wet_road": "a wet road with puddles and reflections after rain",
    "unknown": "an obscured or low quality image with no visible road conditions",
}
MODEL = "clip-vit-b-32-weather-v1"


@lru_cache(maxsize=1)
def _prototypes():
    return np.stack([index.embed_text(text) for text in PROMPTS.values()])


def _classify(vector):
    scores = _prototypes() @ vector
    best, second = np.argsort(scores)[-2:][::-1]
    # CLIP cosine is a similarity score. Abstain when the best prompt barely wins.
    if not np.all(np.isfinite(scores)) or scores[best] < 0.20 or scores[best] - scores[second] < 0.015:
        return {"label": "unknown", "score": 0.0}
    return {"label": tuple(PROMPTS)[best], "score": round(float(np.clip(scores[best], 0, 1)), 4)}


def run_weather(con):
    """Write weather for the latest changed frame per camera, the frames the globe exports."""
    rows = con.execute("""
        WITH latest AS (
            SELECT frame_id, is_night, image_path FROM frames
            WHERE ok AND is_new
            QUALIFY row_number() OVER (PARTITION BY camera_id ORDER BY fetched_at DESC) = 1
        )
        SELECT frame_id, is_night FROM latest
        WHERE image_path IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM results r WHERE r.frame_id = latest.frame_id AND r.feature = 'weather'
        )
    """).fetchall()
    if not rows:
        return 0

    data = index.load()
    vectors = dict(zip(data["frame_id"], data["vecs"]))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    results = []
    for frame_id, is_night in rows:
        if is_night:
            result = {"label": "unknown", "score": 0.0}
        elif frame_id in vectors:
            result = _classify(vectors[frame_id])
        else:
            continue
        results.append((frame_id, "weather", MODEL, json.dumps(result), now))

    if results:
        con.executemany("INSERT INTO results VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING", results)
    return len(results)
