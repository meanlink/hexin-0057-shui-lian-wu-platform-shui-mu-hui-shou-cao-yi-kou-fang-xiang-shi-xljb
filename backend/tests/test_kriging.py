import random

import pytest

from core.errors import DomainError
from domain.kriging import interpolate, interpolate_drift


def _linear_scene():
    rng = random.Random(7)
    grid = [{"code": f"C{x:02d}{y:02d}", "x": x, "y": y}
            for x in range(12) for y in range(12)]
    base, right = 0.4, 2.1
    slope = (right - base) / 11.0
    order = list(range(len(grid)))
    rng.shuffle(order)
    measured_idx = set(order[:80])
    samples = [
        {"code": grid[i]["code"], "x": grid[i]["x"], "y": grid[i]["y"],
         "ml": base + slope * grid[i]["x"]}
        for i in measured_idx
    ]
    targets = [grid[i] for i in range(len(grid)) if i not in measured_idx]
    truth = {g["code"]: base + slope * g["x"] for g in grid}
    return samples, targets, truth


def test_drift_kriging_reconstructs_linear_dose_within_tolerance():
    samples, targets, truth = _linear_scene()
    result = interpolate_drift(samples, targets)
    assert len(result) == 64
    for code, estimate, variance in result:
        assert abs(estimate - truth[code]) <= 0.1
        assert estimate >= 0 and variance >= 0
    right_end = [(c, e) for c, e, _ in result if c.startswith("C11")]
    assert right_end and all(abs(e - 2.1) <= 0.1 for _, e in right_end)


def test_ordinary_kriging_under_reports_right_edge_but_holds_center():
    samples, targets, truth = _linear_scene()
    ordinary = {c: e for c, e, _ in interpolate(samples, targets)}
    drift = {c: e for c, e, _ in interpolate_drift(samples, targets)}
    # 右端未测格真值 2.1：旧模型欠报到 1.9 一线且超出 0.1 mL 公差，新模型回到 2.1 附近
    right_cell = next(c for c in ordinary if c.startswith("C11"))
    assert ordinary[right_cell] < 2.0
    assert abs(ordinary[right_cell] - 2.1) > 0.1
    assert abs(drift[right_cell] - 2.1) <= 0.1
    # 中央未测格两种模型都对得上（从实际未测清单里挑一个中部格）
    center_cell = next(
        c for c in ordinary
        if c in {g["code"] for g in targets if 4 <= g["x"] <= 7 and 4 <= g["y"] <= 7}
    )
    assert abs(ordinary[center_cell] - truth[center_cell]) <= 0.1
    assert abs(drift[center_cell] - truth[center_cell]) <= 0.1


def test_drift_tolerates_measurement_jitter():
    samples, targets, truth = _linear_scene()
    rng = random.Random(11)
    jittered = [{**s, "ml": s["ml"] + rng.uniform(-0.03, 0.03)} for s in samples]
    for code, estimate, _ in interpolate_drift(jittered, targets):
        assert abs(estimate - truth[code]) <= 0.1


def test_input_guards():
    good = [{"code": f"S{i}", "x": i % 3, "y": i // 3, "ml": 1.0} for i in range(5)]
    with pytest.raises(DomainError):
        interpolate_drift(good[:4], [{"code": "T", "x": 1, "y": 1}])
    flat = [{"code": f"S{i}", "x": i, "y": 0, "ml": 1.0} for i in range(5)]
    with pytest.raises(DomainError):
        interpolate_drift(flat, [{"code": "T", "x": 1, "y": 1}])
    with pytest.raises(DomainError):
        interpolate_drift(good, [])
