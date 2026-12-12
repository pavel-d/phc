"""Quasi-static 2D line solver. Dimensions in micrometres. Ideal copper and infinite straight lines."""

from pathlib import Path
from functools import lru_cache
import json
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.constants import epsilon_0, c
from stackup import (
    STACK,
    DIELECTRICS,
    COPPER,
    MASK_FIELD,
    MASK_TRACE,
    MASK_DK,
    RF_WIDTH,
    PAIR_WIDTH,
)

HEIGHT = DIELECTRICS[0][1] * 1000
DK = DIELECTRICS[0][2]
OUTER = COPPER[0] * 1000
RF = round(RF_WIDTH * 1000)
PAIR = round(PAIR_WIDTH * 1000)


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
            height + MASK_FIELD * 1000,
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
    coat = (yc < height + MASK_FIELD * 1000) | (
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
    width=RF,
    height=HEIGHT,
    thickness=OUTER,
    dk=DK,
    mask=MASK_TRACE * 1000,
    mask_dk=MASK_DK,
    gap=0,
    step=5,
):
    def cap(d, m):
        return capacitance(width, height, thickness, d, mask, m, gap, bool(gap), step)

    vacuum, loaded = cap(1, 1), cap(dk, mask_dk)
    return round((2 if gap else 1) / (c * np.sqrt(vacuum * loaded)), 3)


if __name__ == "__main__":
    out = {
        "stack": STACK,
        "rf_width_um": {str(w): line(w) for w in sorted({RF, *range(125, 186, 5)})},
        f"pairs_{PAIR}um_ohm": {
            str(g): line(PAIR, gap=g)
            for g in [100, 110, 125, 150, 160, 175, 200, 300, 500]
        },
        f"isolated_{PAIR}um_ohm": line(PAIR),
    }
    out["rf_grid_um"] = {str(s): line(step=s) for s in [5, 2.5, 1.25]}
    out["rf_corners_ohm"] = {
        f"w{w}_h{h}_dk{k}": line(w, height=h, dk=k, step=2.5)
        for w in (RF - 10, RF + 10)
        for h in (89.4, 109.4)
        for k in (3.9, 4.3)
    }
    out["effective_dk"] = capacitance(
        RF, HEIGHT, OUTER, DK, MASK_TRACE * 1000, MASK_DK, 0, False, 2.5
    ) / capacitance(RF, HEIGHT, OUTER, 1, MASK_TRACE * 1000, 1, 0, False, 2.5)
    Path("checks/impedance.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out, flush=True)
