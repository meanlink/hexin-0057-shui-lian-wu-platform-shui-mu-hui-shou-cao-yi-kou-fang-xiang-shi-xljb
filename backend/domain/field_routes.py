from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain.field import GridReading, TrialForm, measure, register_trial, samples, trial
from domain.grid import basin, cells, register_grid
from domain.surfaces import add_supplement, surface, versions

router = APIRouter(tags=["Catchment tray and spatial model"])


class GridForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")
    rig_label: str = Field(min_length=3, max_length=60)
    width: int = Field(ge=3, le=12)
    length: int = Field(ge=3, le=12)
    target_limit: Decimal = Field(gt=0, le=200, decimal_places=2)
    neighbor_limit: Decimal = Field(gt=0, le=200, decimal_places=2)


@router.post("/basins", status_code=201)
def create_basin(form: GridForm, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return register_grid(conn, form.code, form.rig_label, form.width, form.length,
                             form.target_limit, form.neighbor_limit)


@router.get("/basins/{code}")
def basin_detail(code: str, _user=Depends(allow())):
    with transaction() as conn:
        return {**basin(conn, code), "cells": cells(conn, code)}


@router.post("/basins/{code}/trials", status_code=201)
def new_trial(code: str, form: TrialForm, _user=Depends(allow("operator"))):
    with transaction() as conn:
        return register_trial(conn, code, form)


@router.get("/trials/{ref}/samples")
def original_samples(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return {**trial(conn, ref), "samples": samples(conn, ref)}


@router.post("/trials/{ref}/samples", status_code=201)
def append_point(ref: str, form: GridReading, _user=Depends(allow("operator"))):
    with transaction() as conn:
        return measure(conn, ref, form)


@router.post("/trials/{ref}/supplements", status_code=201)
def append_supplement(ref: str, form: GridReading, user=Depends(allow("operator"))):
    with transaction() as conn:
        return add_supplement(conn, ref, form, user["username"])


@router.post("/trials/{ref}/surface", status_code=202)
def queue_surface(ref: str, _user=Depends(allow("operator"))):
    with transaction() as conn:
        trial(conn, ref)
        return enqueue(conn, "trace_water_outlet", {"ref": ref})


@router.get("/trials/{ref}/surface")
def read_surface(ref: str, version: int | None = Query(default=None, ge=1),
                 _user=Depends(allow())):
    with transaction() as conn:
        return surface(conn, ref, version)


@router.get("/trials/{ref}/surface/versions")
def surface_versions(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return {"trial_ref": ref, "versions": versions(conn, ref)}
