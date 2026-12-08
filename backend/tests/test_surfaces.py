import time

import pytest

from core.errors import DomainError
from domain.field import GridReading
from domain.seed import LINEAR_TRIAL
from domain.surfaces import add_supplement, evaluate, surface, versions


def test_splash12_linear_bench_drift_version_fixes_edge_within_tolerance(conn, users, splash12):
    v1 = evaluate(conn, splash12)
    assert v1["version_no"] == 1
    assert v1["model_kind"] == "ordinary_kriging"
    assert v1["sample_count"] == 80
    assert len(v1["unmeasured"]) == 64

    right_rows = conn.execute(
        """SELECT c.cell_code,c.predicted_ml,a.x FROM spill_cells c
           JOIN absorbent_cells a ON (a.basin_code,a.code)=(c.basin_code,c.cell_code)
           WHERE c.trial_ref=%s AND c.version_no=1 AND a.x=11""", (splash12,),
    ).fetchall()
    assert right_rows  # 右端存在未测格
    # 旧模型在右端欠报（实给 2.1，只报 1.9 一线）
    assert min(r["predicted_ml"] for r in right_rows) < 1.95
    target_cell = right_rows[0]["cell_code"]

    # 灌水后追加补测：右端未测格实给 2.1
    added = add_supplement(conn, splash12,
                           GridReading(cell_code=target_cell, ml=2.1), "operator")
    assert added["cell_code"] == target_cell

    started = time.perf_counter()
    v2 = evaluate(conn, splash12)
    elapsed = time.perf_counter() - started
    assert elapsed < 2.0  # 从排任务到溢图可读不超过 2 秒（求解本体）
    assert v2["version_no"] == 2
    assert v2["model_kind"] == "drift_universal_kriging"

    # 真值为 0.4 + (2.1-0.4)/11 * x，全部未测格误差不超过 0.1 mL
    slope = (2.1 - 0.4) / 11.0
    for row in v2["unmeasured"]:
        x = conn.execute(
            "SELECT x FROM absorbent_cells WHERE basin_code=%s AND code=%s",
            ("TRAY-LINEAR", row["cell_code"]),
        ).fetchone()["x"]
        assert abs(float(row["predicted_ml"]) - (0.4 + slope * x)) <= 0.1

    fixed = next(r for r in v2["unmeasured"] if r["cell_code"] == target_cell) \
        if any(r["cell_code"] == target_cell for r in v2["unmeasured"]) else None
    # 该格已补测则不在未测清单；若仍未测，预测必须回到 2.1 附近
    if fixed is not None:
        assert abs(float(fixed["predicted_ml"]) - 2.1) <= 0.1

    # 旧图按原时刻仍可查，版本清单保留两版
    history = versions(conn, splash12)
    assert [r["version_no"] for r in history] == [1, 2]
    assert history[0]["model_kind"] == "ordinary_kriging"
    assert history[1]["model_kind"] == "drift_universal_kriging"
    old = surface(conn, splash12, 1)
    assert old["model_kind"] == "ordinary_kriging"
    assert len(old["unmeasured"]) == 64
    assert surface(conn, splash12)["version_no"] == 2


def test_supplement_requires_existing_surface(conn, users, splash12):
    with pytest.raises(DomainError) as exc:
        add_supplement(conn, splash12, GridReading(cell_code="C0000", ml=1.0), "operator")
    assert exc.value.status == 409


def test_supplement_rejects_frozen_original_and_upserts(conn, users, splash12):
    evaluate(conn, splash12)
    with pytest.raises(DomainError):
        add_supplement(conn, splash12, GridReading(cell_code="C0000", ml=1.0), "operator")
    unmeasured = conn.execute(
        """SELECT a.code FROM absorbent_cells a
           WHERE a.basin_code='TRAY-LINEAR' AND a.code NOT IN
               (SELECT cell_code FROM drop_samples WHERE trial_ref=%s) LIMIT 1""",
        (splash12,),
    ).fetchone()
    first = add_supplement(conn, splash12,
                           GridReading(cell_code=unmeasured["code"], ml=1.2), "operator")
    again = add_supplement(conn, splash12,
                           GridReading(cell_code=unmeasured["code"], ml=1.35), "operator")
    assert float(again["ml"]) == 1.35
    count = conn.execute(
        "SELECT count(*) AS n FROM supplement_samples WHERE trial_ref=%s AND cell_code=%s",
        (splash12, unmeasured["code"]),
    ).fetchone()["n"]
    assert count == 1
    assert first["added_at"] <= again["added_at"]


def test_splash09_supplement_keeps_c22_as_top_outlet(conn, users, splash09):
    v1 = evaluate(conn, splash09)
    assert v1["primary_outlet"] == "C22"
    assert float(v1["unmeasured"][0]["predicted_ml"]) >= 2.0

    add_supplement(conn, splash09, GridReading(cell_code="C11", ml=2.6), "operator")
    v2 = evaluate(conn, splash09)
    assert v2["model_kind"] == "drift_universal_kriging"
    assert v2["primary_outlet"] == "C22"  # C22 仍为最高未测溢口
    assert float(v2["unmeasured"][0]["predicted_ml"]) >= 2.0
    assert [r["cell_code"] for r in v2["unmeasured"]] == ["C22"]
