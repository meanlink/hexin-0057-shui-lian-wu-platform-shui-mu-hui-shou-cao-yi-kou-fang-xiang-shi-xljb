import pytest
from psycopg.errors import InsufficientPrivilege

from domain.field import GridReading
from domain.moves import ledger, place, MoveForm
from domain.rechecks import RecheckForm, verify
from domain.surfaces import evaluate
from tests.conftest import TEST_ROLE


def test_failed_recheck_write_keeps_previous_round_and_phase(conn, splash09, users):
    report = evaluate(conn, splash09)
    move = place(conn, splash09, MoveForm(ref="MOVE-FAIL", aim_cell=report["primary_outlet"]),
                 "operator")
    required = ledger(conn, move["ref"])["required_cells"]

    # 首轮旁格超标，阶段停在 neighbor_spill，形成「旧版复验」
    bad = {cell: 1.0 for cell in required}
    bad["C11"] = 3.9
    verify(conn, move["ref"],
           RecheckForm(readings=[GridReading(cell_code=c, ml=v) for c, v in bad.items()],
                       note="first round spills", idempotency_key="KEY-BAD-01"),
           "operator")
    before = ledger(conn, move["ref"])
    assert [r["round_no"] for r in before["rechecks"]] == [1]
    assert before["phase"] == "neighbor_spill"

    # 撤掉受限角色的复验单写权限，模拟复验写入失败
    conn.execute(f"REVOKE INSERT ON baffle_rounds FROM {TEST_ROLE}")
    conn.execute(f"SET ROLE {TEST_ROLE}")
    good = {cell: 1.0 for cell in required}
    with pytest.raises(InsufficientPrivilege):
        verify(conn, move["ref"],
               RecheckForm(readings=[GridReading(cell_code=c, ml=v) for c, v in good.items()],
                           note="write must fail here", idempotency_key="KEY-RETRY-01"),
               "operator")
    conn.execute("RESET ROLE")
    conn.execute(f"GRANT INSERT ON baffle_rounds TO {TEST_ROLE}")

    # 旧版复验单与阶段原样保留，没有第二轮残留
    after = ledger(conn, move["ref"])
    assert [r["round_no"] for r in after["rechecks"]] == [1]
    assert after["phase"] == "neighbor_spill"
    assert after["rechecks"][-1]["note"] == "first round spills"
    stray = conn.execute(
        "SELECT count(*) AS n FROM baffle_rounds WHERE move_ref=%s AND idempotency_key=%s",
        (move["ref"], "KEY-RETRY-01"),
    ).fetchone()["n"]
    assert stray == 0
