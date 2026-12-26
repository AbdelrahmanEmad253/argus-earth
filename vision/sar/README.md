# Sentinel-1 vessel detection

This prototype reads a dual-polarization Sentinel-1 RTC crop from the Microsoft Planetary Computer. It applies the xView3 ResNet-34 checkpoint on the CPU and writes WGS84 vessel candidates. The default crop covers a small part of the English Channel on 29 November 2026.

1. Install `vision/requirements.txt` and `vision/sar/requirements.txt` in the project Python environment.
2. Download the [published xView3 checkpoint](https://github.com/selimsef/xview3_solution/releases/download/weights/val_only_TimmUnet_resnet34_77_xview) to `data/models/xview3-r34.pt`. The runner verifies the SHA-256 before loading it.
3. Run the following from the repository root.

```text
python -m vision.sar.detect --output web/public/vision/sar_detections.json
python -m vision.jobs.ship_matches web/public/vision/sar_detections.json
```

Open **Vision → Sentinel-1 vessel candidates** for the crop centre and detections. **Vision → AIS vessel matching** shows the independent AIS check. Rebuild `web/dist` if you use Vite preview. The default scene does not overlap the November AIS capture windows on the development machine, so the real detections have insufficient AIS coverage. [The separate AIS sample](../../contract/examples/sar_detections.json) uses simulated detections.

The detector reports model candidates from one crop. A score is a model output. An unmatched or unobserved candidate does not establish a vessel's identity or equipment status.

Contains modified Copernicus Sentinel data [2026]. Checkpoint and architecture by [Selim Seferbekov](https://github.com/selimsef/xview3_solution), Apache-2.0. See [LICENSE](LICENSE). The repository does not contain the imagery or weights.
