"""The made-up venue: its gates and a drawn plan that stands in for an online map.

Positions are metres east and north of the centre. The plan is 900 m wide and 900 m high.
Nothing here is copied from a real place or from a map provider.
"""

from __future__ import annotations

HALF_SIZE = 450

# name, east, north
GATES = [
    ("North Gate", 25, 225),
    ("South Gate", 35, -210),
    ("Expo Hall Entrance", 290, 25),
    ("Garden Gate", -265, 45),
    ("Central Plaza Zone", 0, 0),
]

GROUND = "#F4F3F1"
PARKS = [
    [(-450, 450), (-300, 450), (-330, 330), (-450, 300)],
    [(-420, 20), (-300, 60), (-285, -80), (-400, -110)],
    [(120, -300), (250, -270), (270, -390), (150, -420)],
]
SITE = [(-225, 185), (250, 235), (290, -170), (-190, -215)]
BUILDINGS = [
    [(-170, 150), (-60, 162), (-54, 100), (-164, 88)],
    [(70, 172), (190, 185), (196, 110), (78, 98)],
    [(110, 50), (235, 62), (242, -38), (118, -50)],
    [(-165, 30), (-75, 38), (-68, -50), (-158, -58)],
    [(-130, -110), (-20, -100), (-14, -165), (-124, -175)],
    [(90, -95), (215, -84), (220, -140), (96, -152)],
]
# width in metres, colour, points
AVENUE = (30, "#8FA3C0", [(-450, -330), (-250, -245), (60, -245), (300, -215), (450, -120)])
STREETS = [
    (22, "#D5DAE3", [(-270, -245), (-250, 60), (-215, 210), (-190, 450)]),
    (22, "#D5DAE3", [(-450, 270), (-215, 210), (20, 235), (280, 262), (450, 300)]),
    (20, "#D5DAE3", [(320, -205), (310, 30), (280, 262), (260, 450)]),
    (12, "#DCE1E8", [(-250, 60), (0, 0), (310, 30)]),
    (12, "#DCE1E8", [(20, 235), (0, 0), (60, -245)]),
    (9, "#DCE1E8", [(-450, 130), (-235, 130)]),
    (9, "#DCE1E8", [(-450, 180), (-225, 175)]),
    (9, "#DCE1E8", [(-370, 230), (-370, 60)]),
    (9, "#DCE1E8", [(-450, -190), (-265, -160)]),
    (9, "#DCE1E8", [(-350, -285), (-335, -100)]),
    (9, "#DCE1E8", [(312, 120), (450, 150)]),
    (9, "#DCE1E8", [(315, -60), (450, -30)]),
    (9, "#DCE1E8", [(380, 280), (385, -160)]),
    (9, "#DCE1E8", [(-100, 225), (-90, 450)]),
    (9, "#DCE1E8", [(100, 245), (110, 450)]),
    (9, "#DCE1E8", [(-200, 340), (265, 360)]),
    (9, "#DCE1E8", [(-120, -245), (-110, -450)]),
    (9, "#DCE1E8", [(80, -245), (90, -450)]),
    (9, "#DCE1E8", [(-115, -345), (330, -345), (450, -300)]),
    (9, "#DCE1E8", [(330, -210), (340, -450)]),
]
# text, east, north, angle, colour
LABELS = [
    ("Festival Avenue", -100, -262, 0, "#475569"),
    ("Garden Street", -272, -70, 87, "#64748B"),
    ("North Road", 170, 266, 6, "#64748B"),
    ("East Street", 334, 60, -86, "#64748B"),
    ("Central Plaza", 0, 22, 0, "#334155"),
    ("Expo Hall", 176, 6, 5, "#334155"),
    ("Food Court", -116, -8, 5, "#334155"),
    ("Main Stage", 134, 142, 6, "#334155"),
    ("City Park", -355, -28, 0, "#4D8B5B"),
    ("Lake Park", 197, -340, 0, "#4D8B5B"),
]


def plan() -> dict:
    """Everything the mini map needs, as plain data."""
    return {
        "halfSize": HALF_SIZE,
        "gates": [{"name": name, "east": east, "north": north} for name, east, north in GATES],
        "parks": PARKS,
        "site": SITE,
        "buildings": BUILDINGS,
        "roads": [{"width": w, "points": points} for w, _, points in [*STREETS, AVENUE]],
        "labels": [{"text": t, "east": e, "north": n, "angle": a} for t, e, n, a, _ in LABELS],
    }


def draw_plan(ax, size: float) -> None:
    """Draw the plan on matplotlib axes, stretched to a square from 0 to `size`."""
    from matplotlib.patches import Polygon

    def place(point):
        return tuple((value + HALF_SIZE) / (2 * HALF_SIZE) * size for value in point)

    def area(points, colour, zorder):
        ax.add_patch(Polygon([place(p) for p in points], facecolor=colour, zorder=zorder))

    corner = HALF_SIZE
    area([(-corner, -corner), (corner, -corner), (corner, corner), (-corner, corner)], GROUND, 0)
    area(SITE, "#F2EBDD", 0.1)
    for park in PARKS:
        area(park, "#CDEBD3", 0.2)
    for width, colour, points in [*STREETS, AVENUE]:
        xs, ys = zip(*(place(p) for p in points), strict=True)
        ax.plot(xs, ys, color=colour, linewidth=width / 3, solid_capstyle="round", zorder=0.3)
    for building in BUILDINGS:
        area(building, "#E3E1DD", 0.4)
    for text, east, north, angle, colour in LABELS:
        ax.text(
            *place((east, north)), text, color=colour, fontsize=8, fontweight="bold",
            ha="center", va="center", rotation=angle, zorder=0.5,
        )  # fmt: skip
