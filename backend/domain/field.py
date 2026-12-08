from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from core.errors import DomainError
from domain.grid import basin


class TrialForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    ref: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,29}$")
    old_baffle: Literal["north", "east", "south", "west"]


class GridReading(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    cell_code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")
    ml: Decimal = Field(ge=0, le=200, decimal_places=2)


def trial(conn, ref, lock=False):
    sql = "SELECT * FROM catchment_trials WHERE ref=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "Catchment trial not found")
    return row


def register_trial(conn, code, form):
    basin(conn, code)
    return conn.execute(
        """INSERT INTO catchment_trials (ref,basin_code,old_baffle)
           VALUES (%s,%s,%s) RETURNING *""", (form.ref, code, form.old_baffle),
    ).fetchone()


def samples(conn, ref):
    return conn.execute(
        """SELECT s.cell_code,s.ml,c.x,c.y FROM drop_samples s
           JOIN absorbent_cells c ON (s.basin_code,s.cell_code)=(c.basin_code,c.code)
           WHERE s.trial_ref=%s ORDER BY s.cell_code""", (ref,),
    ).fetchall()


def measure(conn, ref, form):
    row = trial(conn, ref, lock=True)
    if conn.execute("SELECT 1 FROM spill_surfaces WHERE trial_ref=%s", (ref,)).fetchone():
        raise DomainError(409, "Original grid measurements are frozen after interpolation")
    return conn.execute(
        """INSERT INTO drop_samples (trial_ref,basin_code,cell_code,ml)
           VALUES (%s,%s,%s,%s) RETURNING *""", (ref, row["basin_code"], form.cell_code, form.ml),
    ).fetchone()
