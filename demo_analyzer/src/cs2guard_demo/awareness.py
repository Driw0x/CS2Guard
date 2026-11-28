"""Enemy-awareness features for M8.

Demo spotting telemetry is primary. Static map raycasts are optional diagnostics
and never silently replace missing telemetry.
"""

from __future__ import annotations

import math
import ast
from bisect import bisect_left, bisect_right
from pathlib import Path

import numpy as np
import pandas as pd

from cs2guard_demo.features import crosshair_to_target_distance

TICK_RATE = 64.0
MAX_CONTEXT_SECONDS = 5.0
MAX_SOUND_DISTANCE = 4096.0
AWARENESS_CHANNELS = [
    "target_available", "enemy_angular_distance", "enemy_visible", "hidden_alignment",
    "seconds_since_visible", "teammate_spotted", "seconds_since_teammate_spotted",
    "enemy_sound_distance", "seconds_since_enemy_sound",
]
AWARENESS_FEATURES = [
    "target_coverage", "visibility_coverage", "mean_enemy_angular_distance", "min_enemy_angular_distance",
    "hidden_tick_ratio", "hidden_aligned_tick_ratio", "preaim_seconds", "prefire_seconds",
    "shot_before_visibility", "recent_visibility_seconds", "teammate_spotted_tick_ratio", "recent_sound_seconds",
    "recent_sound_distance",
]


def _ids(value) -> set[str] | None:
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return {str(item) for item in value}
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return None
        if isinstance(parsed, (list, tuple, set)):
            return {str(item) for item in parsed}
    return None


def _same_team(first: pd.Series, second: pd.Series) -> bool:
    for column in ("team_num", "team_name"):
        if column in first.index and column in second.index and pd.notna(first[column]) and pd.notna(second[column]):
            return first[column] == second[column]
    return False


def _alive(row: pd.Series) -> bool:
    return bool(row.get("is_alive", True))


def _team_value(row):
    team = getattr(row, "team_num", None)
    if team is None or pd.isna(team):
        team = getattr(row, "team_name", None)
    return team


def _target_for_window(window: pd.DataFrame, tick_rows: dict, players_by_tick: dict, contacts: dict) -> str | None:
    actor = str(window.iloc[0]["player_id"])
    shot_tick = int(window.iloc[0]["shot_tick"])
    contact_ticks, victims = contacts.get(actor, ([], []))
    contact_index = bisect_left(contact_ticks, shot_tick)
    if contact_index < len(contact_ticks) and contact_ticks[contact_index] <= shot_tick + 2:
        return victims[contact_index]
    actor_row = tick_rows.get((shot_tick, actor))
    if actor_row is None:
        return None
    actor_team = _team_value(actor_row)
    best_target = None
    best_distance = float("inf")
    for candidate in players_by_tick.get(shot_tick, []):
        candidate_id = str(candidate.player_id)
        if candidate_id == actor or not bool(getattr(candidate, "is_alive", True)):
            continue
        candidate_team = _team_value(candidate)
        if actor_team is not None and candidate_team is not None and actor_team == candidate_team:
            continue
        distance = crosshair_to_target_distance(
            (actor_row.x, actor_row.y, actor_row.z), actor_row.yaw, actor_row.pitch,
            (candidate.x, candidate.y, candidate.z),
        )
        if distance < best_distance:
            best_distance = distance
            best_target = candidate_id
    return best_target


def enrich_awareness_windows(windows: pd.DataFrame, ticks: pd.DataFrame, events: pd.DataFrame, *, tick_rate: float = TICK_RATE) -> pd.DataFrame:
    """Attach reproducible M8 channels to canonical shot windows."""
    if windows.empty:
        return windows.copy()
    if tick_rate <= 0:
        raise ValueError("tick_rate must be greater than zero")
    required = {"window_id", "player_id", "source_player_id", "shot_tick", "tick", "x", "y", "z", "yaw", "pitch"}
    missing = required - set(windows.columns)
    if missing:
        raise ValueError(f"Missing awareness window columns: {sorted(missing)}")
    tick_required = {
        "player_id", "source_player_id", "tick", "x", "y", "z", "approximate_spotted_by",
    }
    missing = tick_required - set(ticks.columns)
    if missing:
        raise ValueError(f"Missing awareness tick columns: {sorted(missing)}")

    result = windows.copy()
    for column in AWARENESS_CHANNELS:
        result[column] = 0.0
    result["enemy_angular_distance"] = 180.0
    result["hidden_alignment"] = 180.0
    result["seconds_since_visible"] = MAX_CONTEXT_SECONDS
    result["seconds_since_teammate_spotted"] = MAX_CONTEXT_SECONDS
    result["enemy_sound_distance"] = MAX_SOUND_DISTANCE
    result["seconds_since_enemy_sound"] = MAX_CONTEXT_SECONDS
    result["target_id"] = None
    result["visibility_available"] = False
    tick_rows = {}
    players_by_tick = {}
    team_sources = {}
    for row in ticks.itertuples(index=False):
        tick = int(row.tick)
        tick_rows[(tick, str(row.player_id))] = row
        players_by_tick.setdefault(tick, []).append(row)
        team_sources.setdefault((tick, _team_value(row)), set()).add(str(row.source_player_id))
    contacts = {}
    if "victim_id" in events:
        contact_events = events[
            events["event_type"].isin(["hit", "kill"])
            & events["victim_id"].notna()
        ].sort_values(["player_id", "tick", "event_type"])
        for player_id, frame in contact_events.groupby("player_id", sort=False):
            contacts[str(player_id)] = (
                frame["tick"].astype(int).tolist(),
                frame["victim_id"].astype(str).tolist(),
            )
    sound_events = events[events["event_type"].isin(["footstep", "shot"])].copy()
    sounds_by_player = {}
    for player_id, frame in sound_events.groupby("player_id", sort=False):
        ordered = frame.sort_values("tick")
        sounds_by_player[str(player_id)] = (ordered["tick"].astype(int).tolist(), ordered.to_dict("records"))
    values = {column: result[column].to_dict() for column in AWARENESS_CHANNELS}
    targets = result["target_id"].to_dict()
    visibility_available = result["visibility_available"].to_dict()

    for _, window in result.groupby("window_id", sort=False):
        shot_tick = int(window.iloc[0]["shot_tick"])
        target_id = _target_for_window(window, tick_rows, players_by_tick, contacts)
        if target_id is None:
            continue
        actor_id = str(window.iloc[0]["player_id"])
        actor_source = str(window.iloc[0]["source_player_id"])
        sound_ticks, target_sounds = sounds_by_player.get(target_id, ([], []))
        last_visible = last_teammate = None
        for actor in window.sort_values("window_offset").itertuples():
            index = actor.Index
            tick = int(actor.tick)
            target = tick_rows.get((tick, target_id))
            if target is None or not bool(getattr(target, "is_alive", True)):
                continue
            spotted_by = _ids(getattr(target, "approximate_spotted_by", None))
            visibility_available[index] = spotted_by is not None
            # Keep the v1 model inputs compatible. Reports track missing telemetry separately.
            spotted_by = spotted_by or set()
            visible = actor_source in spotted_by
            team = _team_value(actor)
            teammates = team_sources.get((tick, team), set()) - {actor_source}
            teammate_spotted = bool(spotted_by.intersection(teammates))
            distance = crosshair_to_target_distance(
                (actor.x, actor.y, actor.z), actor.yaw, actor.pitch,
                (target.x, target.y, target.z),
            )
            if visible:
                last_visible = tick
            if teammate_spotted:
                last_teammate = tick
            sound_index = bisect_right(sound_ticks, tick) - 1
            last_sound = target_sounds[sound_index] if sound_index >= 0 and tick - sound_ticks[sound_index] <= MAX_CONTEXT_SECONDS * tick_rate else None
            targets[index] = target_id
            values["target_available"][index] = 1.0
            values["enemy_angular_distance"][index] = float(min(distance, 180.0))
            values["enemy_visible"][index] = float(visible)
            values["hidden_alignment"][index] = 0.0 if visible else float(min(distance, 180.0))
            values["seconds_since_visible"][index] = MAX_CONTEXT_SECONDS if last_visible is None else min((tick - last_visible) / tick_rate, MAX_CONTEXT_SECONDS)
            values["teammate_spotted"][index] = float(teammate_spotted)
            values["seconds_since_teammate_spotted"][index] = MAX_CONTEXT_SECONDS if last_teammate is None else min((tick - last_teammate) / tick_rate, MAX_CONTEXT_SECONDS)
            if last_sound is not None:
                values["seconds_since_enemy_sound"][index] = min((tick - int(last_sound["tick"])) / tick_rate, MAX_CONTEXT_SECONDS)
                if all(pd.notna(last_sound.get(axis)) for axis in ("x", "y", "z")):
                    values["enemy_sound_distance"][index] = min(
                        math.dist((actor.x, actor.y, actor.z), (last_sound["x"], last_sound["y"], last_sound["z"])),
                        MAX_SOUND_DISTANCE,
                    )
    for column, column_values in values.items():
        result[column] = pd.Series(column_values)
    result["target_id"] = pd.Series(targets)
    result["visibility_available"] = pd.Series(visibility_available)
    return result


def awareness_features(window: pd.DataFrame, *, tick_rate: float = TICK_RATE) -> dict[str, float | str | None]:
    """Aggregate one enriched shot window without inventing unavailable context."""
    missing = set(AWARENESS_CHANNELS) - set(window.columns)
    if missing:
        raise ValueError(f"Missing awareness channels: {sorted(missing)}")
    ordered = window.sort_values("window_offset")
    available = ordered["target_available"].astype(bool)
    target = ordered.loc[available]
    visibility_coverage = float(target["visibility_available"].mean()) if len(target) else 0.0
    has_visibility = visibility_coverage == 1.0
    hidden = target[~target["enemy_visible"].astype(bool)]
    visible_ticks = target.index[target["enemy_visible"].astype(bool)].tolist()
    aligned_hidden = hidden["hidden_alignment"].le(5.0)
    first_visible_position = ordered.index.get_loc(visible_ticks[0]) if visible_ticks else None
    aligned_positions = [ordered.index.get_loc(index) for index in hidden.index[aligned_hidden]]
    preaim = 0.0
    if first_visible_position is not None:
        before = [position for position in aligned_positions if position < first_visible_position]
        if before:
            preaim = (first_visible_position - min(before)) / tick_rate
    prefire = 0.0 if first_visible_position is None else (len(ordered) - 1 - first_visible_position) / tick_rate
    return {
        "target_id": next((str(value) for value in ordered["target_id"] if value is not None), None),
        "target_coverage": float(available.mean()),
        "visibility_coverage": visibility_coverage,
        "mean_enemy_angular_distance": float(target["enemy_angular_distance"].mean()) if not target.empty else 180.0,
        "min_enemy_angular_distance": float(target["enemy_angular_distance"].min()) if not target.empty else 180.0,
        "hidden_tick_ratio": float(len(hidden) / len(target)) if has_visibility else None,
        "hidden_aligned_tick_ratio": (float(aligned_hidden.mean()) if len(hidden) else 0.0) if has_visibility else None,
        "preaim_seconds": float(preaim) if has_visibility else None,
        "prefire_seconds": float(prefire) if has_visibility else None,
        "shot_before_visibility": float(not visible_ticks) if has_visibility else None,
        "recent_visibility_seconds": float(ordered.iloc[-1]["seconds_since_visible"]) if has_visibility else None,
        "teammate_spotted_tick_ratio": float(target["teammate_spotted"].mean()) if has_visibility else None,
        "recent_sound_seconds": float(ordered.iloc[-1]["seconds_since_enemy_sound"]),
        "recent_sound_distance": float(ordered.iloc[-1]["enemy_sound_distance"]),
    }


def awareness_anomaly_score(features: dict, reference: dict | None) -> float | None:
    """Mean legitimate empirical percentile for selected suspicious-direction features."""
    if not reference:
        return None
    percentiles = []
    for name, quantiles in reference.items():
        value = features.get(name)
        if value is None or not math.isfinite(value) or not quantiles:
            continue
        values = np.asarray(quantiles, dtype=float)
        if not np.isfinite(values).all():
            continue
        percentiles.append(float(np.searchsorted(values, value, side="right") / len(values)))
    return float(np.mean(percentiles)) if percentiles else None


def raycast_visibility(map_name: str, source: tuple[float, float, float], target: tuple[float, float, float], *, version: int | None = None) -> bool:
    """Optional static-map diagnostic backed by Awpy; performs no downloads."""
    try:
        from awpy import VisibilityChecker, data
    except ImportError as error:
        raise RuntimeError("Raycast visibility requires the optional 'maps' dependency and pre-downloaded Awpy data") from error
    versions = data.local_versions()
    selected = str(version) if version is not None else (versions[-1] if versions else None)
    if selected is None:
        raise RuntimeError("No cached Awpy map data; run 'awpy get' before hybrid analysis")
    mesh = Path(data.AWPY_DATA_DIR) / selected / "geometry" / f"{map_name}.mesh"
    if not mesh.is_file():
        raise RuntimeError(f"Cached Awpy mesh unavailable: {mesh}; run 'awpy get {selected}'")
    checker = VisibilityChecker(mesh)
    return bool(checker.is_visible(source, target))
