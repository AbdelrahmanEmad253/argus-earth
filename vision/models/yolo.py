"""Write frame-level YOLO11n counts without storing boxes or identities."""
import argparse
import json
from datetime import datetime, timezone

from vision.store.db import ROOT, connect

MODEL = "yolo11n-coco"
CONF = 0.25  # guess; tune against hand-checked frames
CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}  # COCO ids
MOBILITY = {0: "person", 1: "bicycle"}
_model = None


def count(path):
    global _model
    if _model is None:
        from ultralytics import YOLO
        (ROOT / "data" / "models").mkdir(parents=True, exist_ok=True)
        _model = YOLO(str(ROOT / "data" / "models" / "yolo11n.pt"))  # downloads here on first use
    labels = CLASSES | MOBILITY
    r = _model.predict(str(path), classes=list(labels), conf=CONF, verbose=False)[0]
    out = dict.fromkeys(labels.values(), 0)
    for c in r.boxes.cls.tolist():
        out[labels[int(c)]] += 1
    density = {label: out[label] for label in CLASSES.values()}
    density["total"] = sum(density.values())
    return density, {label: out[label] for label in MOBILITY.values()}


def run_density(con, limit=None):
    """Keep density history current and backfill mobility for the latest daylight snapshots."""
    sql = """
        WITH changed AS (
            SELECT *, row_number() OVER (PARTITION BY camera_id ORDER BY fetched_at DESC) AS recency
            FROM frames WHERE ok AND is_new
        )
        SELECT f.frame_id, f.image_path, f.is_night FROM changed f
        WHERE f.image_path IS NOT NULL AND (
            NOT EXISTS (SELECT 1 FROM results r WHERE r.frame_id=f.frame_id AND r.feature='density')
            OR (recency=1 AND NOT is_night AND NOT EXISTS (
                SELECT 1 FROM results r WHERE r.frame_id=f.frame_id AND r.feature='people_bikes'
            ))
        ) ORDER BY f.fetched_at DESC
    """
    rows = con.execute(sql + (" LIMIT ?" if limit is not None else ""), [limit] if limit is not None else []).fetchall()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for fid, path, is_night in rows:
        density, mobility = count(ROOT / path)
        results = [(fid, "density", MODEL, json.dumps(density), now)]
        if not is_night:
            results.append((fid, "people_bikes", MODEL, json.dumps(mobility), now))
        con.executemany("INSERT INTO results VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING", results)
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    con = connect()
    try:
        print(f"frames analysed: {run_density(con, ap.parse_args().limit)}")
    finally:
        con.close()
