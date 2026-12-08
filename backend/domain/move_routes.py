from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.moves import MoveForm, ledger, place
from domain.rechecks import RecheckForm, release, verify

router = APIRouter(tags=["Baffle placement and neighboring grid checks"])


@router.post("/trials/{ref}/baffles", status_code=201)
def move_baffle(ref: str, form: MoveForm, user=Depends(allow("operator"))):
    with transaction() as conn:
        return place(conn, ref, form, user["username"])


@router.get("/baffles/{ref}")
def move_history(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return ledger(conn, ref)


@router.post("/baffles/{ref}/rechecks", status_code=201)
def neighboring_values(ref: str, form: RecheckForm, user=Depends(allow("operator"))):
    with transaction() as conn:
        return verify(conn, ref, form, user["username"])


@router.post("/baffles/{ref}/release")
def release_setting(ref: str, user=Depends(allow("admin"))):
    with transaction() as conn:
        return release(conn, ref, user["username"])
