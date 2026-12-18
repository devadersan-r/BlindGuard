# BlindGuard — Phase 6 Performance Benchmarks

**Hardware:** NVIDIA GeForce RTX 3050 6GB Laptop GPU (`cuda:0`), Driver `591.66`, CUDA `13.0` (`torch 2.14.1+cu130`), Windows 11  
**Input Video:** `data/samples/traffic_freeway_pexels_2053100.mp4` (`960×540`, `30 fps`, identical first **150 frames**)  
**Methodology:** `scripts/benchmark_phase6.py` — 3 warmup passes on real frame 0 before timing; 3 measured runs per configuration (Run 1 with combined annotated video + H.264 transcoding; Runs 2–3 headless tracking/analysis without video encoding).  
**Raw JSON:** `data/processed/phase6_benchmarks/phase6_benchmark_summary.json`

## Summary Comparison

| Configuration | Median Inf (ms) | Avg Inf (ms) | E2E FPS (with Video) | E2E FPS (no Video) | Total Time (w/ Video) | Standalone H.264 Transcode | Peak VRAM Alloc | Detections | Unique Tracks |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `yolo11n.pt @ 640` | `30.56` | `32.74` | `12.72` | **`22.39`** | `15.94 s` | `1.86 s` | **`86.13 MiB`** | `2,134` | `48` |
| **`yolo11s.pt @ 640`** | **`30.30`** | **`32.38`** | **`16.09`** | `22.10` | **`11.85 s`** | `2.14 s` | `204.30 MiB` | `2,049` | `44` |
| `yolo11n.pt @ 512` | `33.16` | `36.62` | `15.57` | `18.71` | `12.91 s` | `2.86 s` | `189.75 MiB` | `2,144` | `43` |
| `yolo11s.pt @ 512` | `33.08` | `36.50` | `13.62` | `20.87` | `14.74 s` | `2.35 s` | `241.82 MiB` | `1,945` | `49` |

## Overhead Breakdown (per 150-frame run)

- **GPU inference only (`yolo11s @ 640`):** `~4.85 s` total (`32.38 ms/frame`, ~30.9 FPS inference ceiling).
- **Tracking, association, motion, & JSONL export (no video):** adds `~2.25–2.37 s` (`~15 ms/frame`), giving **`22.10 FPS`** end-to-end.
- **OpenCV overlay drawing + MP4 encoding + `imageio-ffmpeg` H.264 transcoding:** adds `~4.7–8.5 s` total depending on CPU/GPU laptop boost state (`~1.86–2.86 s` for standalone H.264 transcode).

## Key Engineering Findings

1. **640 px beats 512 px on RTX 3050:** Per-frame latency is launch/NMS-bound rather than FLOP-bound on GPU, and `960×540` letterboxes cleanly at `640` px. Both `yolo11n@640` and `yolo11s@640` measured ~2.8 ms faster median inference than `512` px.
2. **Real bottleneck is video overlay + encoding, not YOLO:** Disabling video writing raises throughput from `~12.7–16.1 FPS` to `~22.1–22.4 FPS`.
3. **Not 30 FPS real-time with video:** Do **not** claim 30 FPS real-time processing for 30 fps streams on laptop hardware when writing annotated H.264 video (`~16.09 FPS` measured for `yolo11s @ 640`).
4. **VRAM headroom:** `yolo11s.pt @ 640` peaks at `204.30 MiB` (`3.3%` of 6,144 MiB VRAM).

## Recommended Default Configuration

- **Model:** `yolo11s.pt` (same latency as `yolo11n.pt` on RTX 3050 with higher capacity)
- **Inference Resolution:** `640` px
- **Device:** `auto` (`cuda:0` with automatic CPU fallback)
- **Output Mode:** `combined` (single browser-compatible H.264 MP4 via `imageio-ffmpeg`)
- **CPU / low-VRAM fallback:** `yolo11n.pt @ 640` (uses only `86.13 MiB` peak VRAM on CUDA or lighter CPU compute)
