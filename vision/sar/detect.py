"""Detect vessel candidates in one archived Sentinel-1 RTC crop with xView3."""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlparse

import cv2
import numpy as np
import rasterio
import requests
import torch
from rasterio.transform import rowcol, xy
from rasterio.warp import transform
from rasterio.windows import Window

from vision.sar.model import CHECKPOINT_SHA256, CHECKPOINT_URL, load_checkpoint
from vision.store.db import ROOT

CATALOG = "https://planetarycomputer.microsoft.com"
SCENE = "S1C_IW_GRDH_1SDV_20261129T174843_20261129T174908_010555_0151AE_rtc"
CHECKPOINT = ROOT / "data/models/xview3-r34.pt"
OUTPUT = ROOT / "data/sar_detections.json"


def read_crop(scene_id, latitude, longitude, size):
    item_url = f"{CATALOG}/api/stac/v1/collections/sentinel-1-rtc/items/{quote(scene_id, safe='')}"
    with requests.Session() as session:
        response = session.get(item_url, timeout=20)
        response.raise_for_status()
        item = response.json()
        response = session.get(f"{CATALOG}/api/sas/v1/token/sentinel-1-rtc", timeout=20)
        response.raise_for_status()
        token = response.json()["token"].lstrip("?")

    vv_url, vh_url = (item["assets"][band]["href"] for band in ("vv", "vh"))
    for url in (vv_url, vh_url):
        parsed = urlparse(url)
        if parsed.scheme != "https" or not (parsed.hostname or "").endswith(".blob.core.windows.net"):
            raise ValueError("Expected a Planetary Computer Azure GeoTIFF asset")

    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="20"):
            with rasterio.open(f"{vv_url}?{token}") as vv, rasterio.open(f"{vh_url}?{token}") as vh:
                if vv.crs is None or (vv.crs, vv.transform, vv.shape) != (vh.crs, vh.transform, vh.shape):
                    raise ValueError("RTC polarization bands must use the same georeferenced grid")
                x, y = transform("EPSG:4326", vv.crs, [longitude], [latitude])
                row, col = rowcol(vv.transform, x[0], y[0])
                window = Window(int(col) - size // 2, int(row) - size // 2, size, size)
                if not (0 <= window.col_off <= vv.width - size and 0 <= window.row_off <= vv.height - size):
                    raise ValueError("Requested crop extends outside the scene raster")
                bands = np.ma.stack([dataset.read(1, window=window, masked=True) for dataset in (vv, vh)])
                return bands, vv.window_transform(window), vv.crs, item["properties"]["datetime"], item_url
    except rasterio.errors.RasterioError:
        raise ValueError("Could not read the public RTC raster window. Retry to get a fresh SAS token.") from None


def to_model_input(bands):
    power = bands.filled(0).astype(np.float32, copy=False)
    valid = np.isfinite(power).all(axis=0) & (power > 0).all(axis=0)
    if not valid.any():
        raise ValueError("Requested crop contains no valid SAR pixels")
    channels = np.zeros_like(power)
    # RTC pixel values are linear power; the checkpoint expects normalized dB.
    channels[:, valid] = (10 * np.log10(power[:, valid]) + 40) / 15
    return torch.from_numpy(channels).unsqueeze(0), valid


def detect_candidates(model, bands, affine, crs):
    inputs, valid = to_model_input(bands)
    with torch.inference_mode():
        center, vessel = (output.numpy() for output in model(inputs))
    _, centers, stats, _ = cv2.connectedComponentsWithStats((valid & (center > 100)).astype(np.uint8))
    candidates = []
    for component, (left, top, width, height, _) in enumerate(stats[1:], start=1):
        bounds = np.s_[top:top + height, left:left + width]
        rows, columns = np.where((centers[bounds] == component) & (vessel[bounds] >= 0.5))
        if not len(rows):
            continue
        rows += top
        columns += left
        best = center[rows, columns].argmax()
        row, col = int(rows[best]), int(columns[best])
        x, y = xy(affine, row, col)
        lon, lat = transform(crs, "EPSG:4326", [x], [y])
        candidates.append({
            "detection_id": f"sar-{row}-{col}",
            "lat": lat[0],
            "lon": lon[0],
            "vessel_score": round(float(vessel[row, col]), 4),
        })
    return candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", default=SCENE, help="Planetary Computer Sentinel-1 RTC item ID")
    parser.add_argument("--latitude", type=float, default=50.68)
    parser.add_argument("--longitude", type=float, default=-1.14)
    parser.add_argument("--size", type=int, default=1024, help="Crop side in pixels, a multiple of 32 up to 1024")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.size < 32 or args.size > 1024 or args.size % 32:
        parser.error("--size must be a multiple of 32 between 32 and 1024")
    if not (-90 <= args.latitude <= 90 and -180 <= args.longitude <= 180):
        parser.error("Crop center must be a valid latitude and longitude")

    try:
        torch.set_num_threads(min(4, torch.get_num_threads()))
        model = load_checkpoint(args.checkpoint)
        bands, affine, crs, scene_time, url = read_crop(args.scene, args.latitude, args.longitude, args.size)
        candidates = detect_candidates(model, bands, affine, crs)
    except (requests.RequestException, ValueError) as error:
        parser.exit(1, f"SAR detection failed: {error}\n")

    result = {
        "schema_version": 1,
        "scene_time": scene_time,
        "sample": False,
        "scene_id": args.scene,
        "scene_url": url,
        "source_credit": f"Contains modified Copernicus Sentinel data [{scene_time[:4]}]",
        "model": {"name": "xView3 TimmUnet ResNet-34", "url": CHECKPOINT_URL, "sha256": CHECKPOINT_SHA256},
        "crop": {"latitude": args.latitude, "longitude": args.longitude, "size": args.size},
        "detections": candidates,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False)
    pending = Path(temp.name)
    try:
        with temp:
            temp.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
        pending.replace(args.output)
    finally:
        pending.unlink(missing_ok=True)
    print(f"{len(candidates)} SAR vessel candidates at {scene_time}; wrote {args.output}")


if __name__ == "__main__":
    main()
