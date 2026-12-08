from pydantic import BaseModel, ConfigDict, Field

from core.errors import DomainError
from domain.field import GridReading
from domain.grid import basin
from domain.moves import ledger, move, required


class RecheckForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    readings: list[GridReading] = Field(min_length=3, max_length=5)
    note: str = Field(min_length=8, max_length=240)


def verify(conn, ref, form, actor):
    current = move(conn, ref, lock=True)
    if current["phase"] not in ("awaiting_recheck", "neighbor_spill"):
        raise DomainError(409, "Baffle already cleared its adjacent spill inspection")
    observed = {r.cell_code: r.ml for r in form.readings}
    if set(observed) != set(required(conn, current)) or len(observed) != len(form.readings):
        raise DomainError(409, "Measure the aim cell and every side-adjacent cell exactly once")
    limits = basin(conn, current["basin_code"])
    aim = current["aim_cell"]
    failed = any(quantity > limits["target_limit_ml" if cell == aim else "adjacent_limit_ml"]
                 for cell, quantity in observed.items())
    round_no = conn.execute(
        "SELECT coalesce(max(round_no),0)+1 AS n FROM baffle_rounds WHERE move_ref=%s", (ref,),
    ).fetchone()["n"]
    conn.execute(
        "INSERT INTO baffle_rounds (move_ref,round_no,result,note,operator) VALUES (%s,%s,%s,%s,%s)",
        (ref, round_no, "neighbor_spill" if failed else "clear", form.note, actor),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO baffle_readings (move_ref,round_no,cell_code,ml) VALUES (%s,%s,%s,%s)",
            [(ref, round_no, cell, quantity) for cell, quantity in observed.items()],
        )
    conn.execute(
        "UPDATE baffle_moves SET phase=%s WHERE ref=%s",
        ("neighbor_spill" if failed else "ready_for_release", ref),
    )
    return ledger(conn, ref)


def release(conn, ref, actor):
    current = move(conn, ref, lock=True)
    if current["phase"] != "ready_for_release":
        raise DomainError(409, "Adjacent checks must clear before releasing the baffle setting")
    conn.execute(
        "UPDATE baffle_moves SET phase='released',signed_by=%s WHERE ref=%s", (actor, ref),
    )
    return ledger(conn, ref)
