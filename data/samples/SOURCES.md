# Sample Traffic Videos — Sources, Licensing & Limitations

> **Scientific Limitation:** Neither sample clip below depicts the target Indian roadside bus-stop blind-spot overtaking scenario (stationary bus obstructing a crossing pedestrian and overtaking motorcycle/scooter). These legally reusable public clips are used strictly for **Phase 2 pipeline verification** (detection, tracking, motion vector estimation, annotation, and GPU benchmarking). They do **not** validate blind-spot collision warning performance.

## 1. `traffic_freeway_pexels_2053100.mp4`

- **Title:** *Different Kinds Of Vehicles On The Freeway* (by M. Bird)
- **Source:** Pexels Video ID `2053100` — `https://videos.pexels.com/video-files/2053100/2053100-sd_960_540_30fps.mp4`
- **Page:** `https://www.pexels.com/video/different-kinds-of-vehicles-on-the-freeway-2053100/`
- **License:** Pexels License (free for commercial and non-commercial use; attribution appreciated, redistribution as standalone stock prohibited).
- **Attribution:** Video by M. Bird via Pexels.
- **Purpose:** Elevated roadway viewpoint for multi-class vehicle detection/tracking and GPU FPS benchmarking (cars, buses, trucks, etc.).

## 2. `street_person_bicycle_car_intel.mp4`

- **Title:** `person-bicycle-car-detection.mp4`
- **Source:** Intel IoT DevKit Sample Videos — `https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4`
- **Repository:** `https://github.com/intel-iot-devkit/sample-videos`
- **License:** Apache 2.0 / Intel sample-videos repository permissions (see upstream LICENSE).
- **Purpose:** Verifying multi-class detection and ByteTrack tracking across pedestrians, bicycles, and cars in an elevated camera view.

---

### Adding Custom / Indian Bus-Stop Footage

Place local `.mp4` or `.avi` test footage inside `data/samples/` (video files are gitignored) and run:

```powershell
.venv\Scripts\python.exe -m vision.run --source data/samples/<your_video>.mp4
```
