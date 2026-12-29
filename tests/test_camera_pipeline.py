import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import duckdb
import httpx
import jsonschema
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from vision.api import app as api
from vision.fetch import fetcher
from vision.jobs import run
from vision.models import evaluate_mobility, weather, yolo
from vision.search import index
from vision.store import export


ROOT = Path(__file__).resolve().parents[1]
AT = datetime(2026, 6, 3, 12)
CAMERA = dict(camera_id="test_1", source="test", name="Test crossing", lat=30, lon=-97,
              image_url="https://camera.example.test/latest.jpg")


class CameraPipelineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.frames = self.root / "data" / "frames"
        self.frames.mkdir(parents=True)
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute((ROOT / "contract" / "schema.sql").read_text(encoding="utf-8"))

    def put_camera(self, cid):
        self.db.execute("INSERT INTO cameras VALUES (?,'test',?,30,-97,?,NULL)",
                        [cid, cid, CAMERA["image_url"]])

    def put_frame(self, fid, cid, time=AT, *, ok=True, new=True, night=False):
        relative = f"data/frames/{fid}.jpg" if ok and new else None
        if relative:
            (self.root / relative).write_bytes(b"camera image placeholder")
        self.db.execute("INSERT INTO frames VALUES (?,?,?,?,?,?,?,?)",
                        [fid, cid, time, ok, new, relative, fid if ok else None, night])

    def put_result(self, fid, kind, payload):
        self.db.execute("INSERT INTO results VALUES (?,?,?,?,?)",
                        [fid, kind, "fixture", json.dumps(payload), AT])

    def test_expiry_preserves_counts_and_recent_images(self):
        self.put_camera("test_1")
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.put_frame("old", "test_1", now - timedelta(days=8))
        self.put_frame("latest", "test_1", now - timedelta(days=1))
        self.put_result("old", "density", {"total": 6})
        with patch.object(run, "ROOT", self.root):
            self.assertEqual(run.expire_frames(self.db), 1)
        self.assertFalse((self.frames / "old.jpg").exists())
        self.assertTrue((self.frames / "latest.jpg").exists())
        self.assertEqual(self.db.execute("SELECT count(*) FROM results").fetchone(), (1,))
        self.assertIsNone(self.db.execute("SELECT image_path FROM frames WHERE frame_id='old'").fetchone()[0])

    def test_mobility_evaluation_reports_missing_and_unscorable_frames(self):
        labels = self.root / "labels.csv"
        labels.write_text("frame_id,person,bicycle\nfixture,3,1\nmissing,1,1\nunclear,,\n", encoding="utf-8")
        (self.frames / "fixture.jpg").touch()
        with (patch.object(evaluate_mobility, "FRAMES", self.frames),
              patch.object(evaluate_mobility, "count", return_value=({}, {"person": 1, "bicycle": 0}))):
            report = evaluate_mobility.evaluate(labels)
        self.assertEqual(report["mae"], {"person": 2, "bicycle": 1})
        self.assertEqual([report[key] for key in ("scored", "frames_missing", "unscorable")], [1, 1, 1])

    def test_fetch_decodes_frames_marks_exact_duplicates_and_records_failure(self):
        jpeg = io.BytesIO()
        Image.new("RGB", (8, 8), (220, 220, 220)).save(jpeg, "JPEG")
        valid = Mock(content=jpeg.getvalue())
        corrupt = Mock(content=b"not an image")
        utc = AT.replace(tzinfo=timezone.utc)
        with (patch.object(fetcher, "ROOT", self.root), patch.object(fetcher, "FRAMES", self.frames),
              patch.object(fetcher, "datetime") as clock,
              patch.object(fetcher.requests, "get", side_effect=[valid, valid, corrupt])):
            clock.now.side_effect = [utc, utc + timedelta(minutes=5), utc + timedelta(minutes=10)]
            stats = [fetcher.fetch_cycle(self.db, [CAMERA], workers=1) for _ in range(3)]

        self.assertEqual(stats, [(1, 1, 1), (1, 1, 0), (1, 0, 0)])
        rows = self.db.execute("SELECT ok, is_new, image_path, image_hash, is_night FROM frames "
                               "ORDER BY fetched_at").fetchall()
        self.assertTrue((self.root / rows[0][2]).is_file())
        self.assertEqual(rows[1], (True, False, None, rows[0][3], False))
        self.assertEqual(rows[2], (False, False, None, None, None))
        self.assertEqual(len(list(self.frames.glob("*.jpg"))), 1)

    def test_yolo_aggregates_counts_and_preserves_existing_density(self):
        self.put_camera("day")
        self.put_camera("night")
        self.put_frame("day-older", "day", AT - timedelta(minutes=5))
        self.put_frame("day-latest", "day")
        self.put_frame("night-latest", "night", night=True)
        self.put_frame("failed", "night", AT + timedelta(minutes=5), ok=False, new=False)
        original = {"car": 9, "motorcycle": 0, "bus": 0, "truck": 0, "total": 9}
        self.put_result("day-latest", "density", original)
        self.put_result("day-older", "density", original)
        model = Mock()
        model.predict.return_value = [SimpleNamespace(boxes=SimpleNamespace(cls=np.array([0, 1, 2, 2, 7])))]
        with patch.object(yolo, "ROOT", self.root), patch.object(yolo, "_model", model):
            self.assertEqual(yolo.run_density(self.db), 2)
            self.assertEqual(yolo.run_density(self.db), 0)
        self.assertEqual(model.predict.call_count, 2)
        results = {(frame, kind): json.loads(payload) for frame, kind, payload in self.db.execute(
            "SELECT frame_id, feature, value_json FROM results").fetchall()}
        self.assertEqual(results[("day-latest", "density")], original)
        self.assertEqual(results[("day-latest", "people_bikes")], {"person": 1, "bicycle": 1})
        self.assertEqual(results[("night-latest", "density")],
                         {"car": 2, "motorcycle": 0, "bus": 0, "truck": 1, "total": 3})
        self.assertNotIn(("night-latest", "people_bikes"), results)
        self.assertNotIn(("day-older", "people_bikes"), results)
        self.assertNotIn(("failed", "density"), results)

    def test_weather_and_export_keep_night_ambiguity_and_missing_vector_distinct(self):
        for cid in ("clear", "uncertain", "night", "missing"):
            self.put_camera(cid)
            self.put_frame(cid, cid, night=cid == "night")
        self.put_frame("missing-old", "missing", AT - timedelta(minutes=5))
        self.put_frame("clear-repeat", "clear", AT + timedelta(minutes=5), new=False)
        self.put_result("clear", "people_bikes", {"person": 0, "bicycle": 0})
        data = {"frame_id": np.array(["clear", "uncertain", "night", "missing-old"]),
                "vecs": np.array([[1, 0, 0, 0, 0, 0], [0.5, 0.5, 0, 0, 0, 0],
                                  [1, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0]])}
        with (patch.object(index, "load", return_value=data),
              patch.object(weather, "_prototypes", return_value=np.eye(len(weather.PROMPTS)))):
            self.assertEqual(weather.run_weather(self.db), 3)
            self.assertEqual(weather.run_weather(self.db), 0)
        doc = export.build(self.db)
        schema = json.loads((ROOT / "contract" / "latest.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(doc, schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
        cameras = {camera["camera_id"]: camera for camera in doc["cameras"]}
        self.assertEqual(cameras["clear"]["frame_time"], "2026-06-03T12:00:00Z")
        self.assertEqual(cameras["clear"]["weather"], {"label": "clear", "score": 1.0})
        self.assertEqual(cameras["clear"]["people_bikes"], {"person": 0, "bicycle": 0})
        self.assertEqual(cameras["uncertain"]["weather"], {"label": "unknown", "score": 0.0})
        self.assertEqual(cameras["night"]["weather"], {"label": "unknown", "score": 0.0})
        self.assertIsNone(cameras["missing"]["weather"])

    def test_search_index_and_voice_with_provider_failure_and_privacy(self):
        for cid in ("first", "second", "expired"):
            self.put_camera(cid)
            self.put_frame(cid, cid)
        self.put_frame("first-older", "first", AT - timedelta(minutes=5))
        self.put_frame("ignored", "first", AT + timedelta(minutes=5), new=False)

        def embeddings(paths):
            vectors = {"first": 0.85, "first-older": 0.65, "second": 0.5, "expired": 1}
            batch = np.zeros((len(paths), 512), dtype=np.float32)
            batch[:, 0] = [vectors[path.stem] for path in paths]
            return batch, list(range(len(paths)))

        query_vector = np.zeros(512, dtype=np.float32)
        query_vector[0] = 1
        with (patch.object(index, "ROOT", self.root), patch.object(index, "INDEX", self.root / "search.npz"),
              patch.object(index, "embed_images", side_effect=embeddings),
              patch.object(index, "embed_text", return_value=query_vector) as encode_query,
              patch.object(api, "ROOT", self.root), patch.object(api, "_cache", {"mtime": None, "d": None}),
              patch.object(api, "env", return_value="test-key"), TestClient(api.app) as client):
            self.assertEqual(index.update_index(self.db), 4)
            self.assertEqual(index.update_index(self.db), 0)
            (self.frames / "expired.jpg").unlink()
            response = client.get("/search", params={"q": "fog", "limit": 2})
            self.assertEqual(response.status_code, 200)
            results = response.json()["results"]
            self.assertEqual([result["camera_id"] for result in results], ["first", "second"])
            self.assertEqual(results[0]["image_url"], "/frames/first.jpg")
            self.assertEqual(client.get("/search", params={"q": "find a license plate"}).status_code, 400)
            self.assertEqual(encode_query.call_count, 1)

            messages = [{"tool_calls": [{"id": "call", "function": {"arguments": '{"query":"fog"}'}}]},
                        {"content": "The closest match is first."}]
            responses = [httpx.Response(200, request=httpx.Request("POST", api.GROQ_URL),
                                        json={"choices": [{"message": item}]}) for item in messages]
            with patch.object(api.httpx, "post", side_effect=responses) as provider:
                voice = client.post("/agent", json={"text": "Find fog"}).json()
            self.assertEqual(voice["reply"], "The closest match is first.")
            self.assertEqual(voice["search"]["results"], results)
            tool_content = json.loads(provider.call_args.kwargs["json"]["messages"][-1]["content"])
            self.assertEqual(set(tool_content[0]), {"name", "score"})

            with patch.object(api.httpx, "post", side_effect=httpx.ConnectError("offline")):
                fallback = client.post("/agent", json={"text": "fog"}).json()
                refused = client.post("/agent", json={"text": "Find that person"}).json()
            self.assertEqual(fallback["search"]["results"], results)
            self.assertIsNone(refused["search"])


if __name__ == "__main__":
    unittest.main()
