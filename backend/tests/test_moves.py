import pytest

from core.errors import DomainError
from domain.field import GridReading
from domain.moves import ledger, place
from domain.rechecks import RecheckForm, release, verify
from domain.surfaces import add_supplement, evaluate


def _readings(cells, values):
    return [GridReading(cell_code=cell, ml=values.get(cell, 1.0)) for cell in cells]


def _move_splash09(conn, ref="SPLASH-09", move_ref="MOVE-09"):
    v2 = evaluate(conn, ref)
    return v2, place(conn, ref, _form(move_ref, v2["primary_outlet"]), "operator")


def _form(ref, aim):
    from domain.moves import MoveForm
    return MoveForm(ref=ref, aim_cell=aim)


def test_place_must_target_primary_outlet(conn, users, splash09):
    evaluate(conn, splash09)
    with pytest.raises(DomainError):
        place(conn, splash09, _form("MOVE-BAD", "C11"), "operator")


def test_handover_reads_pinned_surface_and_target_limit(conn, users, splash09):
    v1 = evaluate(conn, splash09)
    move = place(conn, splash09, _form("MOVE-09", v1["primary_outlet"]), "operator")
    add_supplement(conn, splash09, GridReading(cell_code="C11", ml=2.6), "operator")
    evaluate(conn, splash09)  # 新版溢图不影响已锚定的交接单

    view = ledger(conn, move["ref"])
    assert view["surface_version"] == 1  # 按补测时刻所锚版本回读
    assert view["handover_outlet"] == "C22"  # 唯一方向
    assert view["model_kind"] == "ordinary_kriging"
    assert float(view["target_limit_ml"]) == 2.0
    assert float(view["adjacent_limit_ml"]) == 3.5
    assert view["required_cells"] == ["C11", "C12", "C21", "C22"]  # 含对角角格 C11


def test_corner_leak_blocks_release(conn, users, splash09):
    _, move = _move_splash09(conn)
    required = ledger(conn, move["ref"])["required_cells"]
    # 目标 C22 合格，但角格 C11 滴量超旁格限
    values = {cell: 1.0 for cell in required}
    values["C11"] = 3.8
    form = RecheckForm(readings=_readings(required, values), note="corner drips after shift")
    result = verify(conn, move["ref"], form, "operator")
    assert result["phase"] == "neighbor_spill"
    assert result["rechecks"][-1]["result"] == "neighbor_spill"
    with pytest.raises(DomainError):
        release(conn, move["ref"], "admin")


def test_idempotent_retry_does_not_create_second_round(conn, users, splash09):
    _, move = _move_splash09(conn)
    required = ledger(conn, move["ref"])["required_cells"]
    values = {cell: 3.0 for cell in required}
    values["C12"] = 3.8  # 旁格超标，首轮失败
    form = RecheckForm(readings=_readings(required, values),
                       note="first failed recheck", idempotency_key="RECHECK-KEY-01")
    first = verify(conn, move["ref"], form, "operator")
    assert [r["round_no"] for r in first["rechecks"]] == [1]

    # 同键原样重试：不新增第二张复验单，旧签发/旧单据保留
    retry = verify(conn, move["ref"], form, "operator")
    assert [r["round_no"] for r in retry["rechecks"]] == [1]
    assert retry["rechecks"][0]["note"] == "first failed recheck"
    assert retry["phase"] == "neighbor_spill"

    # 新键才产生第二轮，合格后进入待签并由管理员签发
    clear_values = {cell: 1.0 for cell in required}
    second = verify(
        conn, move["ref"],
        RecheckForm(readings=_readings(required, clear_values),
                    note="full retest after fine tuning", idempotency_key="RECHECK-KEY-02"),
        "operator",
    )
    assert [r["round_no"] for r in second["rechecks"]] == [1, 2]
    assert second["phase"] == "ready_for_release"

    # 已进入待签阶段后，同键重试仍回读原复验单而不报错、不新增轮次
    retry_after_clear = verify(
        conn, move["ref"],
        RecheckForm(readings=_readings(required, clear_values),
                    note="full retest after fine tuning", idempotency_key="RECHECK-KEY-02"),
        "operator",
    )
    assert [r["round_no"] for r in retry_after_clear["rechecks"]] == [1, 2]
    assert retry_after_clear["phase"] == "ready_for_release"

    signed = release(conn, move["ref"], "admin")
    assert signed["phase"] == "released"
    assert signed["signed_by"] == "admin"


def test_splash12_move_requires_nine_cells_and_clears(conn, users, splash12):
    v1 = evaluate(conn, splash12)
    move = place(conn, splash12, _form("MOVE-12", v1["primary_outlet"]), "operator")
    view = ledger(conn, move["ref"])
    assert len(view["required_cells"]) == 9  # 中央格 8 邻 + 自身
    with pytest.raises(DomainError):  # 少测一格不受理
        verify(conn, move["ref"],
               RecheckForm(readings=[GridReading(cell_code=c, ml=1.0)
                                     for c in view["required_cells"][:-1]],
                           note="missing one neighbor"),
               "operator")
    values = {cell: 1.5 for cell in view["required_cells"]}
    done = verify(
        conn, move["ref"],
        RecheckForm(readings=_readings(view["required_cells"], values),
                    note="all nine cells within limits", idempotency_key="FULL-12-01"),
        "operator",
    )
    assert done["phase"] == "ready_for_release"
