from pydantic import BaseModel, ConfigDict, Field
from psycopg.errors import UniqueViolation

from core.errors import DomainError
from domain.field import GridReading
from domain.grid import basin
from domain.moves import ledger, move, required


class RecheckForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    readings: list[GridReading] = Field(min_length=3, max_length=9)
    note: str = Field(min_length=8, max_length=240)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)


def verify(conn, ref, form, actor):
    current = move(conn, ref, lock=True)
    # 同一补测重试（相同幂等键）优先回读原复验单，不新增第二轮，也不受当前阶段限制
    if form.idempotency_key:
        duplicate = conn.execute(
            "SELECT round_no FROM baffle_rounds WHERE move_ref=%s AND idempotency_key=%s",
            (ref, form.idempotency_key),
        ).fetchone()
        if duplicate is not None:
            return ledger(conn, ref)
    if current["phase"] not in ("awaiting_recheck", "neighbor_spill"):
        raise DomainError(409, "Baffle already cleared its adjacent spill inspection")
    observed = {r.cell_code: r.ml for r in form.readings}
    if set(observed) != set(required(conn, current)) or len(observed) != len(form.readings):
        raise DomainError(409, "Measure the aim cell and every side/corner-adjacent cell exactly once")
    limits = basin(conn, current["basin_code"])
    aim = current["aim_cell"]
    failed = any(quantity > limits["target_limit_ml" if cell == aim else "adjacent_limit_ml"]
                 for cell, quantity in observed.items())
    round_no = conn.execute(
        "SELECT coalesce(max(round_no),0)+1 AS n FROM baffle_rounds WHERE move_ref=%s", (ref,),
    ).fetchone()["n"]
    try:
        with conn.transaction():  # savepoint: a failed idempotent insert keeps the old version
            conn.execute(
                """INSERT INTO baffle_rounds
                       (move_ref,round_no,result,note,operator,idempotency_key)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (ref, round_no, "neighbor_spill" if failed else "clear",
                 form.note, actor, form.idempotency_key),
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
    except UniqueViolation:
        # 并发下撞幂等键：保留旧版签发/复验，直接回读既有单据
        return ledger(conn, ref)
    return ledger(conn, ref)


def release(conn, ref, actor):
    current = move(conn, ref, lock=True)
    if current["phase"] != "ready_for_release":
        raise DomainError(409, "Adjacent checks must clear before releasing the baffle setting")
    conn.execute(
        "UPDATE baffle_moves SET phase='released',signed_by=%s WHERE ref=%s", (actor, ref),
    )
    return ledger(conn, ref)
