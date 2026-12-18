# BlindGuard — Proposed Hardware Deployment Plan

> **Implementation Status:** **PROPOSED FUTURE WORK — NOT YET BUILT OR FIELD-TESTED.**  
> BlindGuard currently exists as a locally executable software prototype (computer vision engine, backend API, database, simulation lab, and React dashboard). No physical roadside hardware, ESP32 firmware, or outdoor LED indicators have been procured, built, or tested.

---

## 1. Purpose

This document outlines how the BlindGuard software prototype could be transitioned into a pilot roadside deployment at high-risk Indian bus stops, pedestrian crossings, and overtaking corridors.

## 2. Proposed Deployment Architecture

```mermaid
flowchart LR
    subgraph SITE["Roadside Bus Stop (Proposed Physical Hardware)"]
        CAM["1. Elevated Outdoor Camera (IP / RTSP, Fixed Mount)"]
        EDGE["2. Local Edge Computing Device (GPU / NPU Accelerator)"]
        CTRL["5. Warning Controller (ESP32 / Industrial MCU)"]
        RLED["6. Rider-Facing Flashing LED Warning Sign"]
        PLED["7. Pedestrian-Facing Warning Indicator"]
        PWR["Power Supply & Surge Protection"]
        V2X["8. Optional Future V2X / Connected Broadcast"]
    end

    subgraph SW["BlindGuard Software Stack (Prototype Implemented)"]
        DET["3. AI Detection & Tracking (YOLO11s + ByteTrack)"]
        RISK["4. Occlusion & Conflict Prediction Engine"]
    end

    CAM -- "Ethernet / PoE (Local LAN)" --> EDGE
    EDGE --- DET
    DET --> RISK
    RISK -- "Serial / Local MQTT / Ethernet" --> CTRL
    CTRL --> RLED
    CTRL --> PLED
    RISK -. "Future Optional" .-> V2X
    PWR -.-> CAM
    PWR -.-> EDGE
    PWR -.-> CTRL
```

> **Important Architectural Distinction:** **YOLO11 object detection, ByteTrack tracking, occlusion geometry, and trajectory/conflict prediction execute exclusively on the local edge computing device (GPU/NPU host).** The ESP32 (or equivalent industrial microcontroller) does **not** run YOLO inference; it operates solely as a deterministic warning controller that drives roadside LED indicators upon receiving structured alert commands and enforces hardware watchdog fail-safes.

---

## 3. Site Placement & Operation

### 3.1 Camera Installation & Observation Geometry
- Mounted on an existing overhead lighting pole, traffic gantry, or dedicated mast approximately 4–6 m above road level (site survey required to confirm exact sightlines).
- Positioned slightly upstream/across from the bus bay so both the **front crossing edge of a stopped bus** and **approaching overtaking two-wheelers** remain visible simultaneously.
- Fixed focal length, rigid bracket, and locked resolution to preserve ground-plane homography calibration (`CameraCalibration`).

### 3.2 Conflict Evaluation & Alert Delivery
1. The local edge device runs the BlindGuard pipeline continuously over the local camera feed without requiring cloud connectivity.
2. When a stationary bus is confirmed and a tracked approaching two-wheeler and crossing pedestrian exhibit overlapping predicted paths within the experimental horizon while sightline occlusion is detected, the warning engine emits a structured alert state (`CAUTION`, `WARNING`, `CRITICAL`).
3. The warning controller translates alert commands into clear visual patterns:
   - **Rider-facing sign:** Placed upstream of the bus stop along the overtaking lane to alert approaching two-wheelers before they pass the blind front corner of the bus.
   - **Pedestrian-facing indicator:** Positioned at the curb/zebra crossing edge to warn pedestrians of approaching traffic behind the bus.
4. **Local-first design:** Processing and warning actuation stay completely on-site to eliminate cellular latency and remain operational during internet outages. Optional periodic health telemetry can be added separately.

---

## 4. Proposed Bill of Materials (BoM)

> **Pricing Note:** Pricing is marked **Pending procurement research** because verified, current Indian supplier quotations have not yet been collected. No supplier prices are invented in this document.

| # | Component | Purpose / Specification Notes | Status | Estimated Cost (INR) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Outdoor Elevated Camera** | Weatherproof IP/RTSP fixed-lens camera (≥1080p, 30 fps, WDR, low-light capable, PoE preferred) | Proposed | Pending procurement research |
| 2 | **Local Edge Computing Device** | Compact GPU/NPU-accelerated edge computer capable of running YOLO11s/n + ByteTrack locally (do **not** substitute ESP32) | Proposed | Pending procurement research |
| 3 | **Warning Controller (ESP32 or Industrial MCU)** | Lightweight microcontroller receiving alert triggers over serial/local Ethernet/MQTT with hardware watchdog & relay/MOSFET outputs | Proposed | Pending procurement research |
| 4 | **Outdoor LED Warning Indicators** | High-brightness daylight-readable amber/red flashing signs (1× rider-facing upstream, 1× pedestrian-facing at crossing) | Proposed | Pending procurement research |
| 5 | **Power Supply & Protection** | Regulated AC–DC PSU (or solar + battery backup option for unpowered stops), surge protection, fusing, MCB | Proposed | Pending procurement research |
| 6 | **Weather-Resistant Enclosure** | IP65/IP66 lockable roadside cabinet with passive/active ventilation for Indian summer temperatures | Proposed | Pending procurement research |
| 7 | **Mounting Hardware** | Rigid anti-vibration pole brackets, conduit, outdoor-rated straps, lockable fasteners | Proposed | Pending procurement research |
| 8 | **Communication Interfaces** | Outdoor Cat6 PoE cabling, shielded serial/RS-485/Ethernet link to LED controller, optional cellular modem for remote health alerts only | Proposed | Pending procurement research |

---

## 5. Governance, Maintenance & Operational Safety

### 5.1 Potential Deployment Stakeholders
- Municipal corporations and urban local bodies (ULBs)
- City traffic police and road safety directorates
- Public bus transport undertakings (e.g., MTC Chennai, BMTC, BEST)
- State highways / smart-city infrastructure agencies
- Academic road safety research partners (for controlled field trials)

### 5.2 Calibration & Maintenance Requirements
- Perform initial fixed-camera ground-plane calibration using physically surveyed metre markers before enabling warning outputs.
- Re-verify calibration after wind events, pole impacts, camera cleaning, firmware updates, or resolution changes.
- Schedule periodic lens cleaning (dust, rain residue) and enclosure thermal/ventilation inspections.

### 5.3 Privacy & Data Retention
- Process video frames transiently in local memory whenever possible without storing continuous raw street video.
- Avoid facial recognition, license plate recognition (ANPR), or personally identifiable tracking.
- If event clips are logged during an approved research trial, retain only brief anonymized metadata/low-resolution clips under documented retention limits and institutional approval.

### 5.4 Failure Handling & Deployment Limitations
- **Fail-safe indicators:** If the edge pipeline freezes, loses the camera feed, or drops calibration, the hardware watchdog must extinguish active directional warnings or display a neutral fault status — **never** display a reassuring "SAFE / GO" signal.
- **Environmental limits:** Heavy monsoon rain, fog, headlight glare, severe nighttime darkness, camera blockage, or bus bay overflow can degrade detections.
- **Non-certified status:** Physical deployment on public roads requires regulatory approvals, electrical safety compliance, independent field validation, and human-factors testing of sign placement and brightness.
