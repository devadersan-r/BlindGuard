"""Conservative spatial and motion-based association between persons and two-wheelers.

A YOLO 'person' detection is NOT automatically a pedestrian — it may be a rider or
pillion passenger on a motorcycle/scooter or bicycle. This module assigns one of:
- 'rider_candidate': spatially aligned with a nearby two-wheeler with consistent motion.
- 'pedestrian_candidate': clearly separated from all detected two-wheelers.
- 'unknown': ambiguous proximity, overlap, or insufficient observations/motion evidence.
"""

from __future__ import annotations

import math

from vision.types import TWO_WHEELER_CLASSES, PersonRole, TrackedObject


def _intersection_over_smaller(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(1e-6, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1e-6, (bx2 - bx1) * (by2 - by1))
    return inter / min(area_a, area_b)


def _horizontal_overlap_ratio(
    person_box: tuple[float, float, float, float],
    veh_box: tuple[float, float, float, float],
) -> float:
    px1, _, px2, _ = person_box
    vx1, _, vx2, _ = veh_box
    overlap = max(0.0, min(px2, vx2) - max(px1, vx1))
    p_width = max(1e-6, px2 - px1)
    return overlap / p_width


def _motion_cosine_similarity(a: TrackedObject, b: TrackedObject) -> float | None:
    """Return cosine similarity of smoothed velocity vectors, or None if unavailable."""
    ma, mb = a.motion, b.motion
    if ma.sample_count < 2 or mb.sample_count < 2:
        return None
    if ma.velocity_px_per_s < 5.0 or mb.velocity_px_per_s < 5.0:
        return None
    dot = (
        ma.smoothed_vx_px_per_s * mb.smoothed_vx_px_per_s
        + ma.smoothed_vy_px_per_s * mb.smoothed_vy_px_per_s
    )
    return dot / max(1e-6, ma.velocity_px_per_s * mb.velocity_px_per_s)


def classify_person_roles(
    tracks: list[TrackedObject],
) -> dict[int, tuple[PersonRole, int | None]]:
    """Conservatively associate observed person tracks with two-wheeler tracks.

    Returns:
        Mapping of person track_id -> (person_role, associated_two_wheeler_track_id).
    """
    two_wheelers = [
        t for t in tracks if t.class_name in TWO_WHEELER_CLASSES and t.state == "observed"
    ]
    persons = [t for t in tracks if t.class_name == "person" and t.state == "observed"]
    result: dict[int, tuple[PersonRole, int | None]] = {}

    for person in persons:
        if not two_wheelers:
            # Conservative: with enough observations and no two-wheelers nearby,
            # classify as pedestrian_candidate; otherwise keep unknown.
            if person.observation_count >= 2:
                result[person.track_id] = ("pedestrian_candidate", None)
            else:
                result[person.track_id] = ("unknown", None)
            continue

        px1, py1, px2, py2 = person.bbox_xyxy
        p_height = max(1.0, py2 - py1)
        best_candidate: tuple[float, int, PersonRole] | None = None
        any_ambiguous_proximity = False

        for veh in two_wheelers:
            vx1, vy1, vx2, vy2 = veh.bbox_xyxy
            v_height = max(1.0, vy2 - vy1)
            scale = max(p_height, v_height)

            ios = _intersection_over_smaller(person.bbox_xyxy, veh.bbox_xyxy)
            h_overlap = _horizontal_overlap_ratio(person.bbox_xyxy, veh.bbox_xyxy)
            center_dist = math.hypot(
                person.center_xy[0] - veh.center_xy[0],
                person.center_xy[1] - veh.center_xy[1],
            )
            normalized_dist = center_dist / scale
            # Person center typically sits above or overlapping the two-wheeler bottom
            vertically_plausible = py1 < vy2 and py2 <= vy2 + 0.35 * v_height

            near_spatial = (ios >= 0.20 or (h_overlap >= 0.35 and vertically_plausible)) and normalized_dist <= 1.25
            ambiguous_spatial = normalized_dist <= 1.50 or ios >= 0.05

            if not ambiguous_spatial:
                continue

            any_ambiguous_proximity = True
            if not near_spatial:
                continue

            cos_sim = _motion_cosine_similarity(person, veh)
            both_stationary = person.motion.is_stationary and veh.motion.is_stationary

            if both_stationary and ios >= 0.35 and h_overlap >= 0.45:
                score = ios + 0.5 * h_overlap
                if best_candidate is None or score > best_candidate[0]:
                    best_candidate = (score, veh.track_id, "rider_candidate")
            elif cos_sim is not None:
                speed_ratio = min(person.motion.velocity_px_per_s, veh.motion.velocity_px_per_s) / max(
                    1e-6, max(person.motion.velocity_px_per_s, veh.motion.velocity_px_per_s)
                )
                if cos_sim >= 0.65 and speed_ratio >= 0.45:
                    score = ios + 0.4 * cos_sim + 0.3 * speed_ratio
                    if best_candidate is None or score > best_candidate[0]:
                        best_candidate = (score, veh.track_id, "rider_candidate")
                # Diverging motion -> leave ambiguous unless clearly separated

        if best_candidate is not None:
            result[person.track_id] = (best_candidate[2], best_candidate[1])
        elif any_ambiguous_proximity:
            # Close to a two-wheeler without strong rider confirmation -> unknown
            result[person.track_id] = ("unknown", None)
        elif person.observation_count >= 2:
            result[person.track_id] = ("pedestrian_candidate", None)
        else:
            result[person.track_id] = ("unknown", None)

    return result
