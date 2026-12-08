from pydantic import BaseModel, ConfigDict, Field

from core.errors import DomainError
from domain.field import trial
from domain.grid import basin, cells, linked_neighbors
from domain.surfaces import surface


class MoveForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    ref: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,29}$")
    aim_cell: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")


def move(conn, ref, lock=False):
    sql = "SELECT * FROM baffle_moves WHERE ref=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "Baffle move not found")
    return row


def place(conn, trial_ref, form, actor):
    original = trial(conn, trial_ref, lock=True)
    report = surface(conn, trial_ref)  # latest spill surface version
    if form.aim_cell != report["primary_outlet"]:
        raise DomainError(409, "Baffle relocation must target the strongest unmeasured outlet cell")
    return conn.execute(
        """INSERT INTO baffle_moves
               (ref,trial_ref,basin_code,aim_cell,moved_by,surface_version)
           VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
        (form.ref, trial_ref, original["basin_code"], form.aim_cell, actor,
         report["version_no"]),
    ).fetchone()


def required(conn, current):
    return sorted(linked_neighbors(cells(conn, current["basin_code"]), current["aim_cell"]))


def ledger(conn, ref):
    item = move(conn, ref)
    item["required_cells"] = required(conn, item)
    limits = basin(conn, item["basin_code"])
    # 交接单按所锚定溢图版本的时刻回读：唯一方向、模型与目标限值
    pinned = surface(conn, item["trial_ref"], item["surface_version"])
    item["surface_version"] = pinned["version_no"]
    item["model_kind"] = pinned["model_kind"]
    item["handover_outlet"] = pinned["primary_outlet"]
    item["target_limit_ml"] = limits["target_limit_ml"]
    item["adjacent_limit_ml"] = limits["adjacent_limit_ml"]
    rounds = conn.execute(
        "SELECT * FROM baffle_rounds WHERE move_ref=%s ORDER BY round_no", (ref,),
    ).fetchall()
    for row in rounds:
        row.pop("idempotency_key", None)
        row["observations"] = conn.execute(
            """SELECT cell_code,ml FROM baffle_readings WHERE move_ref=%s AND round_no=%s
               ORDER BY cell_code""", (ref, row["round_no"]),
        ).fetchall()
    return {**item, "rechecks": rounds}
