from hashlib import sha256
import json

from core.errors import DomainError
from domain.field import samples, trial
from domain.grid import cells
from domain.kriging import interpolate, interpolate_drift

ORDINARY = "ordinary_kriging"
DRIFT = "drift_universal_kriging"


def _load_cells(conn, ref, version_no):
    return conn.execute(
        """SELECT * FROM spill_cells WHERE trial_ref=%s AND version_no=%s
           ORDER BY predicted_ml DESC,cell_code""", (ref, version_no),
    ).fetchall()


def surface(conn, ref, version_no=None):
    if version_no is None:
        head = conn.execute(
            "SELECT max(version_no) AS v FROM spill_surfaces WHERE trial_ref=%s", (ref,),
        ).fetchone()
        if head["v"] is None:
            raise DomainError(404, "Trial has no interpolated spill surface")
        version_no = head["v"]
    row = conn.execute(
        "SELECT * FROM spill_surfaces WHERE trial_ref=%s AND version_no=%s", (ref, version_no),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Spill surface version not found")
    row["unmeasured"] = _load_cells(conn, ref, version_no)
    row["primary_outlet"] = row["unmeasured"][0]["cell_code"]
    return row


def versions(conn, ref):
    trial(conn, ref)
    rows = conn.execute(
        """SELECT s.trial_ref,s.version_no,s.sample_count,s.sample_digest,s.model_kind,
                  (SELECT count(*) FROM supplement_samples a
                   WHERE a.trial_ref=s.trial_ref) AS supplement_count,
                  (SELECT cell_code FROM spill_cells c
                   WHERE c.trial_ref=s.trial_ref AND c.version_no=s.version_no
                   ORDER BY c.predicted_ml DESC,c.cell_code LIMIT 1) AS primary_outlet
           FROM spill_surfaces s
           WHERE s.trial_ref=%s ORDER BY s.version_no""", (ref,),
    ).fetchall()
    if not rows:
        raise DomainError(404, "Trial has no interpolated spill surface")
    return rows


def _all_measurements(conn, ref, basin_code):
    """Frozen original samples plus every later supplementary measurement."""
    return conn.execute(
        """SELECT m.cell_code,m.ml,c.x,c.y FROM (
               SELECT cell_code,ml FROM drop_samples WHERE trial_ref=%s
               UNION
               SELECT cell_code,ml FROM supplement_samples WHERE trial_ref=%s
           ) m
           JOIN absorbent_cells c ON (c.basin_code,c.code)=(%s,m.cell_code)
           ORDER BY m.cell_code""", (ref, ref, basin_code),
    ).fetchall()


def evaluate(conn, ref):
    record = trial(conn, ref, lock=True)
    head = conn.execute(
        "SELECT max(version_no) AS v FROM spill_surfaces WHERE trial_ref=%s", (ref,),
    ).fetchone()["v"]
    version_no = 1 if head is None else head + 1
    code = record["basin_code"]
    # 换挡后（存在补测）使用线性漂移通用克里金；首版保留原普通克里金
    model_kind = ORDINARY if head is None else DRIFT
    baseline = samples(conn, ref) if head is None else _all_measurements(conn, ref, code)
    grid = cells(conn, code)
    measured = {p["cell_code"] for p in baseline}
    targets = [spot for spot in grid if spot["code"] not in measured]
    estimator = interpolate if model_kind == ORDINARY else interpolate_drift
    result = estimator(baseline, targets)
    digest = sha256(
        json.dumps([baseline, grid, model_kind], default=str, sort_keys=True).encode()
    ).hexdigest()
    conn.execute(
        """INSERT INTO spill_surfaces
               (trial_ref,basin_code,version_no,sample_count,sample_digest,model_kind)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (ref, code, version_no, len(baseline), digest, model_kind),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO spill_cells
                   (trial_ref,version_no,basin_code,cell_code,predicted_ml,kriging_variance)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [(ref, version_no, code, *row) for row in result],
        )
    return surface(conn, ref, version_no)


def add_supplement(conn, ref, form, actor):
    record = trial(conn, ref, lock=True)
    if conn.execute("SELECT 1 FROM spill_surfaces WHERE trial_ref=%s", (ref,)).fetchone() is None:
        raise DomainError(409, "Supplements are only allowed after the first spill surface exists")
    if conn.execute(
        "SELECT 1 FROM baffle_moves WHERE trial_ref=%s AND phase='released'", (ref,),
    ).fetchone():
        raise DomainError(409, "Trial is already signed off and cannot be re-measured")
    grid_codes = {
        row["code"] for row in conn.execute(
            "SELECT code FROM absorbent_cells WHERE basin_code=%s", (record["basin_code"],),
        ).fetchall()
    }
    if form.cell_code not in grid_codes:
        raise DomainError(409, "Cell does not belong to the catchment basin")
    if conn.execute(
        "SELECT 1 FROM drop_samples WHERE trial_ref=%s AND cell_code=%s",
        (ref, form.cell_code),
    ).fetchone():
        raise DomainError(409, "Cell already holds a frozen original measurement")
    return conn.execute(
        """INSERT INTO supplement_samples (trial_ref,basin_code,cell_code,ml,added_by)
           VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT (trial_ref,cell_code) DO UPDATE SET ml=EXCLUDED.ml,added_by=EXCLUDED.added_by
           RETURNING *""",
        (ref, record["basin_code"], form.cell_code, form.ml, actor),
    ).fetchone()
