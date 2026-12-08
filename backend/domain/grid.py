from core.errors import DomainError


def basin(conn, code):
    row = conn.execute("SELECT * FROM stage_basins WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Water curtain catchment basin not found")
    return row


def cells(conn, code):
    return conn.execute(
        "SELECT * FROM absorbent_cells WHERE basin_code=%s ORDER BY code", (code,),
    ).fetchall()


def linked_neighbors(grid, center):
    """Aim cell plus every side-adjacent and corner-adjacent cell.

    Chebyshev distance 1 covers the four side neighbours and the four corner
    cells, so a leaking edge corner can no longer be missed during sign-off.
    """
    target = next(item for item in grid if item["code"] == center)
    return {
        p["code"] for p in grid
        if max(abs(p["x"] - target["x"]), abs(p["y"] - target["y"])) <= 1
    }


def register_grid(conn, code, label, width, length, target_limit, neighbor_limit):
    if neighbor_limit < target_limit:
        raise DomainError(409, "Adjacent limit cannot be smaller than the aim limit")
    selected = conn.execute(
        """INSERT INTO stage_basins (code,rig_label,target_limit_ml,adjacent_limit_ml)
           VALUES (%s,%s,%s,%s) RETURNING *""", (code, label, target_limit, neighbor_limit),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO absorbent_cells (basin_code,code,x,y) VALUES (%s,%s,%s,%s)",
            [(code, f"C-{x:02d}-{y:02d}", x, y) for x in range(width) for y in range(length)],
        )
    return {**selected, "cells": cells(conn, code)}
