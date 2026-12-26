# Licences in this repository

- Our code (`vision/`, `contract/`, `web/src/argus/`, `web/src/layers/vision/`) is MIT, see `LICENSE`.
- `web/` is a fork of [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) by Bilawal Sidhu, MIT, see `web/LICENSE`.
- Vehicle counting uses Ultralytics YOLO11 (`vision/models/yolo.py`), which is **AGPL-3.0**. Anyone who runs the vision service for others over a network must offer them the source of the whole service. This public repository is that source. To avoid the obligation, replace the detector with a permissively licensed one.
- Data and map credits are in the app (Help > About, Data attribution) and in `web/DATA_SOURCES.md`.
