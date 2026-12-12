"""Nominal JLC06101H-3313, millimetres. Coating is separate from laminate."""

STACK = "JLC06101H-3313"
COPPER = (0.035, 0.0152, 0.0152, 0.0152, 0.0152, 0.035)
# Each entry gives construction, thickness and nominal dielectric constant.
DIELECTRICS = (
    ("3313", 0.0994, 4.1),
    ("core", 0.2500, 4.6),
    ("7628", 0.2028, 4.4),
    ("core", 0.2500, 4.6),
    ("3313", 0.0994, 4.1),
)
THICKNESS = round(sum(COPPER) + sum(t for _, t, _ in DIELECTRICS), 4)
MASK_TRACE = 0.01524
MASK_FIELD = 0.03048
MASK_DK = 3.8
RF_WIDTH = 0.154
PAIR_WIDTH = 0.12
MIDPLANE = 8.95
