"""Definitions of the 10 controlled deterministic top-down BlindGuard scenarios."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class SimulatedActor:
    """Deterministic constant-velocity ground-plane actor."""

    track_id: int
    class_name: str
    start_xy_m: tuple[float, float]
    velocity_xy_m_s: tuple[float, float]
    width_m: float = 0.8
    length_m: float = 1.8
    person_role: Literal["pedestrian_candidate", "rider_candidate", "unknown"] | None = None
    associated_vehicle_track_id: int | None = None
    lost_after_s: float | None = None


@dataclass(frozen=True)
class ScenarioDefinition:
    """Deterministic simulation scenario definition (NO hardcoded expected warnings)."""

    scenario_id: str
    title: str
    description: str
    expected_outcome: str
    duration_s: float = 5.0
    fps: float = 10.0
    world_width_m: float = 50.0
    world_height_m: float = 24.0
    pixels_per_metre: float = 25.0
    calibrated: bool = True
    actors: tuple[SimulatedActor, ...] = field(default_factory=tuple)


def _stationary_bus(track_id: int = 3, center_xy: tuple[float, float] = (25.0, 14.0)) -> SimulatedActor:
    return SimulatedActor(
        track_id=track_id,
        class_name="bus",
        start_xy_m=center_xy,
        velocity_xy_m_s=(0.0, 0.0),
        width_m=2.5,
        length_m=10.5,
    )


def get_scenarios() -> list[ScenarioDefinition]:
    """Return all 10 required deterministic validation scenarios."""
    return [
        ScenarioDefinition(
            scenario_id="scenario_01_blind_spot_conflict",
            title="Scenario 1 — Blind-Spot Conflict Behind Stationary Bus",
            description="Stationary bus obstructs line of sight; motorcycle and pedestrian arrive at overlapping space/time.",
            expected_outcome="WARNING/CRITICAL with is_blind_spot_warning=True",
            duration_s=5.0,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.2), (8.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (32.0, 16.5), (0.0, -1.75), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_02_occluded_no_conflict",
            title="Scenario 2 — Occluded Sightline, Safe Temporal Separation",
            description="Stationary bus blocks sightline, but pedestrian clears the lane before the motorcycle arrives.",
            expected_outcome="No WARNING/CRITICAL collision conflict warning",
            duration_s=5.0,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (3.0, 11.2), (5.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (32.0, 14.5), (0.0, -2.5), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_03_unobstructed_conflict",
            title="Scenario 3 — Unobstructed General Conflict",
            description="Same converging paths as Scenario 1, with NO stationary bus obstructing visibility.",
            expected_outcome="WARNING/CRITICAL with is_blind_spot_warning=False",
            duration_s=5.0,
            actors=(
                SimulatedActor(1, "motorcycle", (6.0, 11.2), (8.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (32.0, 16.5), (0.0, -1.75), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_04_moving_away",
            title="Scenario 4 — Motorcycle Moving Away",
            description="Motorcycle travels east past the crossing away from the pedestrian.",
            expected_outcome="No collision conflict warning",
            duration_s=4.5,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (35.0, 11.2), (7.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (31.5, 16.0), (0.0, -1.2), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_05_outside_path",
            title="Scenario 5 — Pedestrian Outside Vehicle Path",
            description="Pedestrian walks parallel along the sidewalk well outside the motorcycle lane.",
            expected_outcome="No conflict warning",
            duration_s=4.5,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.0), (8.0, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (18.0, 19.5), (1.3, 0.0), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_06_track_lost_during_conflict",
            title="Scenario 6 — Camera Tracking Lost Mid-Conflict",
            description="Developing blind-spot conflict where pedestrian tracking is lost at t=1.6s.",
            expected_outcome="Transitions to INSUFFICIENT_DATA (TRACK_LOST_DURING_ACTIVE_WARNING)",
            duration_s=4.5,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.2), (8.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(
                    2,
                    "person",
                    (32.0, 16.5),
                    (0.0, -1.75),
                    width_m=0.6,
                    length_m=0.6,
                    person_role="pedestrian_candidate",
                    lost_after_s=1.6,
                ),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_07_multiple_users_one_conflict",
            title="Scenario 7 — Multiple Road Users, Single Conflicting Pair",
            description="Two motorcycles, two pedestrians, stationary bus; only pair (#1, #2) conflicts.",
            expected_outcome="Only pair (motorcycle #1, pedestrian #2) generates conflict warning",
            duration_s=5.0,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.2), (8.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (32.0, 16.5), (0.0, -1.75), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
                SimulatedActor(4, "person", (12.0, 19.5), (1.1, 0.0), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
                SimulatedActor(5, "motorcycle", (8.0, 7.2), (9.0, 0.0), width_m=0.8, length_m=2.0),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_08_uncalibrated",
            title="Scenario 8 — Absent / Invalid Camera Calibration",
            description="Same physical setup as Scenario 1, run without camera calibration.",
            expected_outcome="INSUFFICIENT_DATA; zero physical warnings or physical speeds",
            duration_s=4.0,
            calibrated=False,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.2), (8.5, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(2, "person", (32.0, 16.5), (0.0, -1.75), width_m=0.6, length_m=0.6, person_role="pedestrian_candidate"),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_09_moving_bus",
            title="Scenario 9 — Moving Bus Passing Through Scene",
            description="Bus travels continuously east at 6.5 m/s; must NOT be marked stationary.",
            expected_outcome="Zero stationary obstructions detected",
            duration_s=4.5,
            actors=(
                SimulatedActor(3, "bus", (10.0, 14.0), (6.5, 0.0), width_m=2.5, length_m=10.5),
                SimulatedActor(1, "motorcycle", (4.0, 11.0), (8.0, 0.0), width_m=0.8, length_m=2.0),
            ),
        ),
        ScenarioDefinition(
            scenario_id="scenario_10_rider_self_conflict",
            title="Scenario 10 — Rider Associated With Own Motorcycle",
            description="Person #2 rides motorcycle #1 with matching trajectory and rider_candidate association.",
            expected_outcome="Zero self-conflict warnings generated",
            duration_s=4.5,
            actors=(
                _stationary_bus(3, (25.0, 14.0)),
                SimulatedActor(1, "motorcycle", (6.0, 11.0), (9.0, 0.0), width_m=0.8, length_m=2.0),
                SimulatedActor(
                    2,
                    "person",
                    (6.0, 11.0),
                    (9.0, 0.0),
                    width_m=0.6,
                    length_m=0.6,
                    person_role="rider_candidate",
                    associated_vehicle_track_id=1,
                ),
            ),
        ),
    ]
