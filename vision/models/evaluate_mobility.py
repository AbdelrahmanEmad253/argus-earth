"""Compare aggregate YOLO counts with the manually reviewed camera frames."""

import argparse
import csv
import json
from pathlib import Path

from vision.models.yolo import MOBILITY, count
from vision.store.db import FRAMES, ROOT


def evaluate(labels):
    errors = {label: [] for label in MOBILITY.values()}
    report = {"scored": 0, "unscorable": 0, "frames_missing": 0, "frames": []}
    with labels.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if any(row[label] == "" for label in errors):
                report["unscorable"] += 1
                continue
            frame_id = row["frame_id"]
            if Path(frame_id).name != frame_id or not frame_id:
                raise ValueError("Invalid frame ID")
            image = FRAMES / f"{frame_id}.jpg"
            if not image.is_file():
                report["frames_missing"] += 1
                continue
            _, predicted = count(image)
            expected = {label: int(row[label]) for label in errors}
            for label, values in errors.items():
                values.append(abs(predicted[label] - expected[label]))
            report["scored"] += 1
            report["frames"].append(dict(frame_id=frame_id, expected=expected, predicted=predicted))
    report["mae"] = {label: round(sum(values) / len(values), 3) if values else None for label, values in errors.items()}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path, nargs="?", default=ROOT / "contract/examples/mobility_labels.csv")
    print(json.dumps(evaluate(parser.parse_args().labels), indent=2))
