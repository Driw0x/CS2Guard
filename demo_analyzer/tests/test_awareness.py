import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cs2guard_demo.awareness import (
    AWARENESS_CHANNELS, awareness_anomaly_score, awareness_features, enrich_awareness_windows,
    raycast_visibility,
)
from cs2guard_demo.temporal import TEMPORAL_CHANNELS, sequence_channels


def _frames():
    tick_rows = []
    window_rows = []
    for offset, tick in enumerate(range(100, 132)):
        spotted = ["actor"] if tick >= 120 else (["mate"] if tick >= 115 else [])
        actor = {
            "player_id": "demo:actor", "source_player_id": "actor", "tick": tick,
            "x": 0.0, "y": 0.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0,
            "team_num": 2, "is_alive": True, "approximate_spotted_by": [],
        }
        target = {
            "player_id": "demo:target", "source_player_id": "target", "tick": tick,
            "x": 100.0, "y": 0.0, "z": 0.0, "yaw": 180.0, "pitch": 0.0,
            "team_num": 3, "is_alive": True, "approximate_spotted_by": spotted,
        }
        mate = {
            "player_id": "demo:mate", "source_player_id": "mate", "tick": tick,
            "x": 0.0, "y": 20.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0,
            "team_num": 2, "is_alive": True, "approximate_spotted_by": [],
        }
        tick_rows.extend((actor, target, mate))
        window_rows.append({
            **actor, "window_id": "w1", "window_offset": offset, "shot_tick": 131,
            "source": "demo", "match_id": "m1", "identity_scope": "global", "label": None,
        })
    events = pd.DataFrame([
        {"player_id": "demo:target", "source_player_id": "target", "tick": 115,
         "event_type": "footstep", "x": 100.0, "y": 0.0, "z": 0.0},
        {"player_id": "demo:actor", "source_player_id": "actor", "tick": 131,
         "event_type": "shot"},
        {"player_id": "demo:actor", "source_player_id": "actor", "tick": 131,
         "event_type": "hit", "victim_id": "demo:target"},
    ])
    return pd.DataFrame(window_rows), pd.DataFrame(tick_rows), events


def test_awareness_sequence_covers_visibility_team_sound_and_preaim():
    windows, ticks, events = _frames()
    enriched = enrich_awareness_windows(windows, ticks, events)
    summary = awareness_features(enriched)
    assert summary["target_id"] == "demo:target"
    assert summary["target_coverage"] == 1.0
    assert summary["visibility_coverage"] == 1.0
    assert summary["hidden_tick_ratio"] == pytest.approx(20 / 32)
    assert summary["hidden_aligned_tick_ratio"] == 1.0
    assert summary["preaim_seconds"] > 0
    assert summary["shot_before_visibility"] == 0.0
    assert summary["teammate_spotted_tick_ratio"] > 0
    assert summary["recent_sound_seconds"] == pytest.approx(16 / 64)
    assert summary["recent_sound_distance"] == 100.0
    channels = TEMPORAL_CHANNELS + AWARENESS_CHANNELS
    sequence = sequence_channels(enriched, channels=channels)
    assert sequence.shape == (32, len(channels))
    assert np.isfinite(sequence).all()


def test_awareness_missing_target_stays_explicit_and_finite():
    windows, ticks, events = _frames()
    events = events[events.event_type.eq("shot")]
    ticks = ticks[ticks.player_id.eq("demo:actor")]
    enriched = enrich_awareness_windows(windows, ticks, events)
    summary = awareness_features(enriched)
    assert summary["target_id"] is None
    assert summary["target_coverage"] == 0.0
    assert summary["mean_enemy_angular_distance"] == 180.0
    assert summary["visibility_coverage"] == 0.0
    assert summary["shot_before_visibility"] is None
    assert awareness_anomaly_score(summary, {"preaim_seconds": [0.0, 1.0]}) is None


@pytest.mark.parametrize("missing_ticks", [1, 32])
def test_missing_spotting_is_unknown_in_reports_but_keeps_v1_inputs(missing_ticks):
    windows, ticks, events = _frames()
    target = ticks.player_id.eq("demo:target")
    ticks.loc[target, "approximate_spotted_by"] = pd.Series(
        [[] for _ in range(32)], index=ticks.index[target],
    )
    unspotted = enrich_awareness_windows(windows, ticks, events)
    ticks.loc[ticks.index[target][:missing_ticks], "approximate_spotted_by"] = None
    unknown = enrich_awareness_windows(windows, ticks, events)

    assert awareness_features(unspotted)["shot_before_visibility"] == 1.0
    summary = awareness_features(unknown)
    assert summary["visibility_coverage"] == (32 - missing_ticks) / 32
    assert summary["hidden_aligned_tick_ratio"] is None
    assert summary["shot_before_visibility"] is None
    assert awareness_anomaly_score(summary, {"hidden_aligned_tick_ratio": [0.0, 1.0]}) is None
    channels = TEMPORAL_CHANNELS + AWARENESS_CHANNELS
    np.testing.assert_array_equal(
        sequence_channels(unknown, channels=channels),
        sequence_channels(unspotted, channels=channels),
    )


def test_awareness_rejects_missing_visibility_telemetry():
    windows, ticks, events = _frames()
    with pytest.raises(ValueError, match="approximate_spotted_by"):
        enrich_awareness_windows(windows, ticks.drop(columns="approximate_spotted_by"), events)


def test_awareness_reference_score_is_optional_and_bounded():
    assert awareness_anomaly_score({"preaim_seconds": 1.0}, None) is None
    score = awareness_anomaly_score({"preaim_seconds": 1.0}, {"preaim_seconds": [0.0, 0.5, 2.0]})
    assert score == pytest.approx(2 / 3)


def test_raycast_uses_cached_mesh_without_downloading(monkeypatch, tmp_path):
    mesh = tmp_path / "123" / "geometry" / "de_test.mesh"
    mesh.parent.mkdir(parents=True)
    mesh.write_bytes(b"mesh")
    used = []

    class Checker:
        def __init__(self, path):
            used.append(path)

        def is_visible(self, source, target):
            return True

    data = SimpleNamespace(AWPY_DATA_DIR=tmp_path, local_versions=lambda: ["123"])
    monkeypatch.setitem(sys.modules, "awpy", SimpleNamespace(VisibilityChecker=Checker, data=data))
    assert raycast_visibility("de_test", (0, 0, 0), (1, 1, 1)) is True
    assert used == [mesh]


def test_awareness_temporal_bundle_round_trip(tmp_path):
    torch = pytest.importorskip("torch")
    from cs2guard_demo.supervised import LABEL_TO_TARGET
    from cs2guard_demo.temporal_models import create_temporal_model, load_temporal_bundle, save_temporal_bundle

    channels = TEMPORAL_CHANNELS + AWARENESS_CHANNELS
    metadata = {
        "model_family": "temporal", "model_name": "awareness_transformer", "version": "test",
        "architecture": "transformer", "hidden_size": 32, "channels": channels,
        "window_size": 32, "tick_rate": 64.0,
        "normalization": {"mean": [0.0] * len(channels), "scale": [1.0] * len(channels)},
        "label_mapping": LABEL_TO_TARGET,
    }
    path, _ = save_temporal_bundle(create_temporal_model("transformer", channels=len(channels)), metadata, tmp_path / "m8.pt")
    model, loaded = load_temporal_bundle(path)
    assert loaded["channels"] == channels
    assert model(torch.zeros(2, 32, len(channels))).shape == (2,)
