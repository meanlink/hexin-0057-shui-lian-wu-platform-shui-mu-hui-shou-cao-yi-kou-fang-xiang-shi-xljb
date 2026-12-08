"""Kriging estimators with fixed exponential covariance.

Two estimators are kept side by side:

* ``interpolate`` — ordinary kriging with an unknown constant mean. It preserves
  the original model behaviour but flattens systematic trends, so a dosing table
  whose feed grows column by column is under-reported at the right-hand edge.
* ``interpolate_drift`` — universal kriging whose drift basis is [1, x]. A feed
  that increases grid step by grid step along the horizontal axis belongs to that
  basis and is reconstructed exactly, including corner cells.
"""

import numpy as np

from core.errors import DomainError

DECAY_GRID_UNITS = 1.4
NUGGET = 0.04


def _check(samples, targets):
    if len(samples) < 5 or len({r["x"] for r in samples}) < 2 or len({r["y"] for r in samples}) < 2:
        raise DomainError(409, "Kriging requires at least five samples spanning both grid axes")
    if not targets:
        raise DomainError(409, "At least one cell must remain unsampled for interpolation")


def _geometry(samples):
    n = len(samples)
    xy = np.array([[p["x"], p["y"]] for p in samples], dtype=float)
    spacing = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2)
    covariance = np.exp(-spacing / DECAY_GRID_UNITS) + NUGGET * np.eye(n)
    values = np.array([float(r["ml"]) for r in samples])
    return xy, covariance, values


def interpolate(samples, targets):
    """Ordinary kriging with an unknown constant mean (original estimator)."""
    _check(samples, targets)
    n = len(samples)
    xy, covariance, values = _geometry(samples)
    matrix = np.ones((n + 1, n + 1))
    matrix[:n, :n] = covariance
    matrix[-1, -1] = 0
    result = []
    for r in targets:
        distance = np.linalg.norm(xy - [r["x"], r["y"]], axis=1)
        cross = np.exp(-distance / DECAY_GRID_UNITS)
        weights_and_offset = np.linalg.solve(matrix, np.append(cross, 1))
        weights, offset = weights_and_offset[:-1], weights_and_offset[-1]
        estimate = max(0, float(weights @ values))
        variance = max(0, float(1 - weights @ cross - offset))
        result.append((r["code"], estimate, variance))
    return result


def interpolate_drift(samples, targets):
    """Universal kriging with a linear horizontal drift basis [1, x]."""
    _check(samples, targets)
    n = len(samples)
    xy, covariance, values = _geometry(samples)
    drift = np.column_stack([np.ones(n), xy[:, 0]])
    basis_count = drift.shape[1]
    matrix = np.block([
        [covariance, drift],
        [drift.T, np.zeros((basis_count, basis_count))],
    ])
    result = []
    for r in targets:
        distance = np.linalg.norm(xy - [r["x"], r["y"]], axis=1)
        cross = np.exp(-distance / DECAY_GRID_UNITS)
        target_basis = np.array([1.0, float(r["x"])])
        solution = np.linalg.solve(matrix, np.concatenate([cross, target_basis]))
        weights, multipliers = solution[:n], solution[n:]
        estimate = max(0, float(weights @ values))
        variance = max(
            0,
            float(1 - weights @ cross - multipliers @ target_basis),
        )
        result.append((r["code"], estimate, variance))
    return result
