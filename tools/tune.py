"""Lossless first-pass models and a one-port trim estimate for the J2 branch."""

import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
from scipy.constants import c


def predict(f, cin, series, cout, z0, er):
    """Look into the two-port from U4, with a matched load at U5."""
    w = 2 * math.pi * f

    def line(z, d):
        t = 1j * np.tan(w * np.sqrt(er) * d * 1e-3 / c)
        return z0 * (z + z0 * t) / (z0 + z * t)

    def parallel(z, pf):
        return z / (1 + 1j * w * pf * 1e-12 * z)

    z = parallel(line(50, 1.09), cout)
    z = line(z, 0.7) + 1j * w * series * 1e-9
    return line(parallel(line(z, 0.7), cin), 1.05)


def wifi():
    s = json.loads(Path("checks/impedance.json").read_text())
    z0 = s["rf_grid_um"]["1.25"]
    er = s["effective_dk"]
    out = {}
    for band, lo, hi, goal, nominal, caps, inductors in [
        (
            "C62 L5 C63",
            2412,
            2484,
            42.5,
            [1.5, 2.4, 1.5],
            [1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.4, 2.7, 3],
            [2, 2.2, 2.4, 2.5, 2.7, 3],
        ),
        (
            "C65 L4 C66",
            5150,
            5850,
            57.5,
            [0.5, 1, 0.5],
            [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2, 1.5],
            [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2, 1.3, 1.5, 1.8, 2, 2.2, 2.4, 2.7, 3],
        ),
    ]:
        f = np.linspace(lo, hi, 25) * 1e6

        def score(values):
            z = predict(f, *values, z0, er)
            return float(np.max(abs((z - goal) / (z + goal))))

        def metrics(values):
            z = predict(f[[0, 12, 24]], *values, z0, er)
            return dict(
                pF_nH_pF=values,
                peak_mismatch_to_target=round(score(values), 5),
                ohm=[[round(float(x.real), 2), round(float(x.imag), 2)] for x in z],
            )

        best = min(
            ([a, b, d] for a in caps for b in inductors for d in caps), key=score
        )
        out[band] = dict(
            MHz=[lo, (lo + hi) / 2, hi],
            target_ohm=goal,
            board=metrics(nominal),
            trial=metrics(best),
        )
    Path("checks/wifi.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def trim(samples):
    """Minimax over shunt C95 values for measured passive antenna reflection."""
    f, r, i = np.asarray(samples, dtype=float).T
    gamma = r + 1j * i
    if (
        not np.all(np.isfinite(samples))
        or np.any(abs(gamma) >= 1)
        or np.any((f < 850e6) | (f > 930e6))
        or np.any(np.diff(f) <= 0)
    ):
        raise ValueError("Expected ascending passive samples within 850–930 MHz")
    y = (1 - gamma) / (1 + gamma) / 50

    def residual(pf):
        yn = 50 * (y + 2j * math.pi * f * pf * 1e-12)
        return float(np.max(abs((1 - yn) / (1 + yn))))

    pf = min(
        [
            0,
            0.2,
            0.3,
            0.4,
            0.5,
            0.6,
            0.7,
            0.8,
            0.9,
            1,
            1.2,
            1.5,
            1.8,
            2.2,
            2.7,
            3.3,
            3.9,
            4.7,
            5.6,
            6.8,
            8.2,
            10,
        ],
        key=residual,
    )
    return dict(
        C95_pF=pf, before_peak_abs_gamma=residual(0), after_peak_abs_gamma=residual(pf)
    )


def self_test():
    for pf in [0, 1.5, 4.7]:
        f = np.linspace(863e6, 870e6, 15)
        y = 1 - 2j * math.pi * f * 50 * pf * 1e-12
        gamma = (1 - y) / (1 + y)
        result = trim(np.column_stack((f, gamma.real, gamma.imag)))
        assert result["C95_pF"] == pf and result["after_peak_abs_gamma"] < 1e-10
    for bad in ([[868e6, 1, 0]], [[0, 0, 0]], [[868e6, 0, np.nan]]):
        try:
            trim(bad)
        except ValueError:
            continue
        raise AssertionError("Invalid data accepted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--j2",
        type=Path,
        help="50-ohm complex S11, de-embedded to the antenna side of C95",
    )
    args = parser.parse_args()
    self_test()
    if args.j2:
        with args.j2.open(newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader, None) != ["Hz", "real", "imag"]:
                raise ValueError("Expected Hz,real,imag")
            print(trim([[float(x) for x in row] for row in reader]))
    else:
        print(wifi())
