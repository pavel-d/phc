"""Quasi-static 2D line solver. Dimensions in micrometres. Ideal copper and infinite straight lines."""

from pathlib import Path
from functools import lru_cache
import json
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.constants import epsilon_0, c


def nodes(edges, step):
    """Nonuniform grid with exact material interfaces and a remote shield."""
    edges = sorted(set(edges))
    return np.concatenate(
        [
            np.linspace(a, b, max(1, int(np.ceil((b - a) / step))), endpoint=False)
            for a, b in zip(edges, edges[1:])
        ]
        + [edges[-1] + np.geomspace(1, 1 + 2000, 26) - 1]
    )


@lru_cache(None)
def capacitance(width, height, thickness, dk, mask, mask_dk, gap, odd, step):
    # Solve half the section with even symmetry (isolated line) or odd symmetry (pair).
    left = gap / 2 if odd else 0
    right = left + (width if odd else width / 2)
    x = nodes([0, max(0, left - mask), left, right, right + mask, right + 90], step)
    y = nodes(
        [
            0,
            height,
            height + mask,
            height + thickness,
            height + thickness + mask,
            height + thickness + mask + 70,
        ],
        step,
    )
    X, Y = np.meshgrid(x, y)

    def metal(a, b):
        return (a >= left) & (a <= right) & (b >= height) & (b <= height + thickness)

    xc, yc = np.meshgrid(x[:-1] + np.diff(x) / 2, y[:-1] + np.diff(y) / 2)
    coat = (yc < height + mask) | (
        (xc > left - mask) & (xc < right + mask) & (yc < height + thickness + mask)
    )
    er = np.where(yc < height, dk, np.where(coat, mask_dk, 1.0))
    er[metal(xc, yc)] = 0
    # Each cell contributes half of its transverse flux to each bounding edge.
    dx, dy = np.meshgrid(np.diff(x), np.diff(y))
    idx = np.arange(X.size).reshape(X.shape)
    a, b, d, e = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    i, j = [np.stack(t).ravel() for t in ((a, d, a, b), (b, e, d, e))]
    u, v = er * dy / (2 * dx), er * dx / (2 * dy)
    g = np.stack((u, u, v, v)).ravel()
    A = coo_matrix(
        (np.r_[g, g, -g, -g], (np.r_[i, j, i, j], np.r_[i, j, j, i])),
        shape=(X.size, X.size),
    ).tocsr()
    trace = metal(X, Y)
    fixed = trace | (Y == 0) | (Y == y[-1]) | (X == x[-1]) | (odd & (X == 0))
    p = trace.ravel().astype(float)
    free = ~fixed.ravel()
    p[free] = spsolve(A[free][:, free], -(A @ p)[free])
    charge = np.sum(g * (p[i] - p[j]) ** 2) * epsilon_0
    return charge if odd else 2 * charge


def line(
    width=130, height=83, thickness=35, dk=4.2, mask=10, mask_dk=3.5, gap=0, step=5
):
    def cap(d, m):
        return capacitance(width, height, thickness, d, mask, m, gap, bool(gap), step)

    vacuum, loaded = cap(1, 1), cap(dk, mask_dk)
    return round((2 if gap else 1) / (c * np.sqrt(vacuum * loaded)), 3)


if __name__ == "__main__":
    out = {
        "rf_width_um": {str(w): line(w) for w in range(115, 166, 5)},
        "pairs_100um_ohm": {
            str(g): line(100, gap=g) for g in [100, 125, 150, 200, 300, 500]
        },
        "isolated_100um_ohm": line(100),
    }
    out["rf_grid_um"] = {str(s): line(step=s) for s in [5, 2.5, 1.25]}
    out["rf_corners_ohm"] = {
        f"w{w}_h{h}_dk{k}": line(w, height=h, dk=k, step=2.5)
        for w in (120, 140)
        for h in (75, 91)
        for k in (4.0, 4.4)
    }
    out["effective_dk"] = capacitance(
        130, 83, 35, 4.2, 10, 3.5, 0, False, 2.5
    ) / capacitance(130, 83, 35, 1, 10, 1, 0, False, 2.5)
    Path("checks/impedance.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out, flush=True)
