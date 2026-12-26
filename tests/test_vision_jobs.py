"""Offline regression tests for Argus vision exports and georeferencing."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import duckdb

from vision.fetch import ais
from vision.jobs import fire_checks, traffic_alerts
from vision.jobs.ship_matches import match_scene
from vision.store.timeline import build_timeline

SCHEMA = Path(__file__).resolve().parents[1] / "contract/schema.sql"
NOW = datetime(2026, 11, 25, 12, 10)


class AISLoggerTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_flushes_buffered_positions_to_duckdb(self):
        packet = {"MetaData": {"MMSI": 123, "ShipName": " Test "}, "Message": {
            "PositionReport": {"Latitude": 50.6, "Longitude": -1.1, "Sog": 12, "Cog": 90},
        }}

        async def messages():
            yield json.dumps(packet)
            raise ConnectionError("simulated stream interruption")

        socket = MagicMock()
        socket.send = AsyncMock()
        socket.__aiter__.side_effect = messages
        connection = MagicMock()
        connection.__aenter__.return_value = socket
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "ais.duckdb"
            with patch.object(ais, "DB", db), patch.object(ais.websockets, "connect", return_value=connection):
                with self.assertRaisesRegex(ConnectionError, "simulated"):
                    await ais.stream_once("fixture")
            with duckdb.connect(str(db), read_only=True) as saved:
                self.assertEqual(saved.execute("SELECT mmsi, lat, lon, name FROM ais").fetchall(), [(123, 50.6, -1.1, "Test")])


class CameraJobTests(unittest.TestCase):
    def setUp(self):
        self.con = duckdb.connect(":memory:")
        self.addCleanup(self.con.close)
        self.con.execute(SCHEMA.read_text(encoding="utf-8"))
        self.con.execute("INSERT INTO cameras VALUES ('cam', 'caltrans', 'Test camera', 35, -120, NULL, true)")

    def add_frame(self, frame_id, when, total, *, digest=None, changed=True, night=False, ok=True):
        self.con.execute("INSERT INTO frames VALUES (?, 'cam', ?, ?, ?, ?, ?, ?)",
                         [frame_id, when, ok, changed, f"{frame_id}.jpg", digest or frame_id, night])
        self.con.execute("INSERT INTO results VALUES (?, 'density', 'fixture', ?, ?)",
                         [frame_id, json.dumps({"total": total}), when])

    def test_timeline_deduplicates_valid_counts_per_hour_and_keeps_zero(self):
        start = NOW.replace(minute=0)
        for minute, frame, total, options in (
            (0, "zero", 0, {}), (1, "first", 6, {"digest": "shared"}),
            (2, "repeat", 20, {"digest": "shared"}), (3, "unchanged", 9, {"changed": False}),
            (4, "invalid", "10", {}), (5, "failed", 8, {"ok": False}),
            (60, "next-hour", 8, {"digest": "shared"}),
        ):
            self.add_frame(frame, start + timedelta(minutes=minute), total, **options)
        self.assertEqual(build_timeline(self.con)["cameras"][0]["hours"], [
            dict(hour="2026-11-25T12:00:00Z", avg_total=3.0, frames=2),
            dict(hour="2026-11-25T13:00:00Z", avg_total=8.0, frames=1),
        ])

    def test_traffic_candidate_requires_distinct_recent_daylight_samples(self):
        for days in (1, 2):
            for minutes in (1, 2, 3):
                frame = f"historical-{days}-{minutes}"
                self.add_frame(frame, NOW - timedelta(days=days, minutes=minutes), 3)
        self.add_frame("prior", NOW - timedelta(minutes=8), 10)
        self.add_frame("latest", NOW - timedelta(minutes=3), 12)
        alert = traffic_alerts.build(self.con, NOW)["cameras"][0]
        self.assertEqual((alert["status"], alert["baseline_median"], alert["baseline_samples"]), ("candidate", 3, 6))
        self.add_frame("night", NOW, 20, night=True)
        self.assertEqual(traffic_alerts.build(self.con, NOW)["cameras"][0]["status"], "insufficient_data")
        self.assertEqual(traffic_alerts.build(self.con, NOW + timedelta(hours=1))["cameras"][0]["status"], "stale")

    def test_fire_only_scores_closest_usable_daylight_and_keeps_missing_states(self):
        self.add_frame("daylight", NOW - timedelta(minutes=4), 0)
        self.add_frame("night", NOW, 0, night=True)
        records = [("near", 35, -120, NOW), ("expired", 35, -120, NOW + timedelta(hours=2)),
                   ("far", 37, -120, NOW)]
        with patch("vision.jobs.fire_checks.smoke_score", return_value=0.8) as score:
            checks = fire_checks.build(self.con, records, score)["checks"]
        self.assertEqual([check["status"] for check in checks], ["smoke_seen", "no_frame", "no_camera"])
        self.assertEqual(checks[0]["evidence"][0]["frame_time"], "2026-11-25T12:06:00Z")
        self.assertEqual(score.call_args.args[0].name, "daylight.jpg")
        self.assertEqual(fire_checks.build(self.con, records[:1])["checks"][0]["status"], "not_evaluated")

    def test_firms_parser_deduplicates_and_filters_bad_rows(self):
        records = fire_checks.hotspots("""latitude,longitude,acq_date,acq_time
35,-120,2026-11-25,5
35,-120,2026-11-25,5
37,-122,2026-11-25,1215
35,-120,2026-11-25,9999
30,-120,2026-11-25,1215
""")
        self.assertEqual([record[1:] for record in records], [
            (37.0, -122.0, datetime(2026, 11, 25, 12, 15)),
            (35.0, -120.0, datetime(2026, 11, 25, 0, 5)),
        ])


class DispatchAndAISTests(unittest.TestCase):
    def test_chp_parser_preserves_namespaced_reports_and_rejects_invalid_locations(self):
        placemark = """<Placemark><description><![CDATA[CHP Incident {id}
            <h2 class="iw-title">Collision &amp; lane blocked</h2>]]></description>
            <Point><coordinates>{point}</coordinates></Point></Placemark>"""
        entries = [placemark.format(id=key, point=point) for key, point in (
            ("valid", "-120,35,0"), ("outside", "-90,34,0"), ("bad", "x,y"), ("valid", "-120,35,0"),
        )]
        kml = '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>' + "".join(entries) + "</Document></kml>"
        self.assertEqual(traffic_alerts.parse_dispatch(kml), [
            dict(id="valid", lat=35.0, lon=-120.0, title="Collision & lane blocked"),
        ])
        with patch("vision.jobs.traffic_alerts.requests.get") as get:
            get.return_value.headers = {"Last-Modified": "Wed, 01 Jan 2020 00:00:00 GMT"}
            self.assertEqual(traffic_alerts.current_dispatch(), {
                "status": "stale", "as_of": "2020-01-01T00:00:00Z", "reports": [],
            })

    def test_ais_classifies_matches_conflicts_and_coverage_without_inventing_a_match(self):
        positions = [(1, -1, 50.5, 0), (2, 1, 50.53, 0.04), (3, 1, 50.56, 0),
                     (4, 0, 51, 1), (5, 0, 51, 1.001), (6, -15, 50.9, 0)]
        with duckdb.connect(":memory:") as con:
            con.execute("CREATE TABLE ais (mmsi BIGINT, t TIMESTAMP, lat DOUBLE, lon DOUBLE)")
            con.executemany("INSERT INTO ais VALUES (?, ?, ?, ?)",
                            [(mmsi, NOW + timedelta(minutes=delta), lat, lon)
                             for mmsi, delta, lat, lon in positions])
            detections = [("match", 50.5, 0), ("gap", 50.55, 0.03), ("conflict", 51, 1), ("old", 50.9, 0)]
            scene = dict(schema_version=1, scene_time="2026-11-25T12:10:00Z", sample=True,
                         detections=[dict(detection_id=key, lat=lat, lon=lon) for key, lat, lon in detections])
            report = match_scene(con, scene)
            self.assertTrue(report["sample"])
            self.assertEqual([(row["status"], row["matched_mmsi"], row["is_dark"]) for row in report["detections"]], [
                ("matched", 1, False), ("unmatched", None, True),
                ("ambiguous", None, None), ("unknown_coverage", None, None),
            ])
            scene["detections"].append(dict(detection_id="shared", lat=50.501, lon=0))
            collisions = {row["detection_id"]: row["status"] for row in match_scene(con, scene)["detections"]}
            self.assertEqual((collisions["match"], collisions["shared"]), ("ambiguous", "ambiguous"))


class SARTests(unittest.TestCase):
    @unittest.skipUnless(all(find_spec(name) for name in ("cv2", "rasterio", "torch", "timm")),
                         "optional SAR dependencies are unavailable")
    def test_model_input_and_candidate_pixel_centers(self):
        import numpy as np
        import torch
        from rasterio.transform import from_origin

        from vision.sar.detect import detect_candidates, to_model_input

        bands = np.ma.ones((2, 32, 32), dtype=np.float32) / 10
        bands[:, 1, 1] = np.ma.masked
        inputs, valid = to_model_input(bands)
        self.assertEqual(tuple(inputs.shape), (1, 2, 32, 32))
        self.assertFalse(valid[1, 1])
        self.assertEqual(inputs[0, 0, 1, 1].item(), 0)
        self.assertAlmostEqual(inputs[0, 0, 0, 0].item(), 2)

        def predict(_inputs):
            center = torch.zeros((32, 32))
            vessel = torch.zeros((32, 32))
            center[1, 1] = center[2, 2] = center[16, 20] = 200
            center[2, 3] = 180
            vessel[1, 1] = vessel[2, 2] = vessel[2, 3] = 0.9
            return center, vessel

        self.assertEqual(detect_candidates(predict, bands, from_origin(-1, 51, .01, .01), "EPSG:4326"), [
            dict(detection_id="sar-2-2", lat=50.975, lon=-0.975, vessel_score=0.9),
        ])


if __name__ == "__main__":
    unittest.main()
