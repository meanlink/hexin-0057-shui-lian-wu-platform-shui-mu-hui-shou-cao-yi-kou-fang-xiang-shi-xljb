from hashlib import sha256
import json

from core.errors import DomainError
from domain.field import samples, trial
from domain.grid import cells
from domain.kriging import interpolate


def surface(conn, ref):
    row = conn.execute("SELECT * FROM spill_surfaces WHERE trial_ref=%s", (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "Trial has no interpolated spill surface")
    row["unmeasured"] = conn.execute(
        """SELECT * FROM spill_cells WHERE trial_ref=%s
           ORDER BY predicted_ml DESC,cell_code""", (ref,),
    ).fetchall()
    row["primary_outlet"] = row["unmeasured"][0]["cell_code"]
    return row


def evaluate(conn, ref):
    record = trial(conn, ref, lock=True)
    if conn.execute("SELECT 1 FROM spill_surfaces WHERE trial_ref=%s", (ref,)).fetchone():
        return surface(conn, ref)
    baseline = samples(conn, ref)
    code = record["basin_code"]
    grid = cells(conn, code)
    measured = {p["cell_code"] for p in baseline}
    result = interpolate(baseline, [spot for spot in grid if spot["code"] not in measured])
    digest = sha256(json.dumps([baseline, grid], default=str, sort_keys=True).encode()).hexdigest()
    conn.execute(
        """INSERT INTO spill_surfaces (trial_ref,basin_code,sample_count,sample_digest)
           VALUES (%s,%s,%s,%s)""", (ref, code, len(baseline), digest),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO spill_cells (trial_ref,basin_code,cell_code,predicted_ml,kriging_variance)
               VALUES (%s,%s,%s,%s,%s)""", [(ref, code, *row) for row in result],
        )
    return surface(conn, ref)
