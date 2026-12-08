from fastapi.encoders import jsonable_encoder

from core.errors import DomainError
from domain.surfaces import evaluate


def run(conn, kind, payload):
    if kind != "trace_water_outlet":
        raise DomainError(400, "Worker action is unavailable")
    return jsonable_encoder(evaluate(conn, payload["ref"]))
