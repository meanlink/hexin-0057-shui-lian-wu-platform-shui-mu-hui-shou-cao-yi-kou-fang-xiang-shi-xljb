"""Ordinary kriging with unknown constant mean and fixed exponential covariance."""
from math import sqrt

import numpy as np

from core.errors import DomainError

DECAY_GRID_UNITS = 1.4
NUGGET = 0.04


def interpolate(samples, targets):
    if len(samples) < 5 or len({r["x"] for r in samples}) < 2 or len({r["y"] for r in samples}) < 2:
        raise DomainError(409, "Kriging requires at least five samples spanning both grid axes")
    if not targets:
        raise DomainError(409, "At least one cell must remain unsampled for interpolation")
    n = len(samples)
    xy = np.array([[p["x"], p["y"]] for p in samples], dtype=float)
    spacing = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2)
    matrix = np.ones((n + 1, n + 1))
    matrix[:n, :n] = np.exp(-spacing / DECAY_GRID_UNITS) + NUGGET * np.eye(n)
    matrix[-1, -1] = 0
    values = np.array([float(r["ml"]) for r in samples])
    result = []
    for r in targets:
        distance = np.linalg.norm(xy - [r["x"], r["y"]], axis=1)
        covariance = np.exp(-distance / DECAY_GRID_UNITS)
        weights_and_offset = np.linalg.solve(matrix, np.append(covariance, 1))
        weights, offset = weights_and_offset[:-1], weights_and_offset[-1]
        estimate = max(0, float(weights @ values))
        variance = max(0, float(1 - weights @ covariance - offset))
        result.append((r["code"], estimate, variance))
    return result
