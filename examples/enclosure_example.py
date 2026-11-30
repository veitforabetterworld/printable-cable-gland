#!/usr/bin/env python3
"""Example: using printable-cable-gland as a library in an enclosure design.

Two glands on the front wall of a box, collision check against a PCB, STEP
export. Run: python3 examples/enclosure_example.py [OUT_DIR]
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from build123d import Align, Box, Location, Pos, export_step  # noqa: E402

import cable_gland as cg  # noqa: E402

wall = 3                  # enclosure wall thickness (must be <= gland "wall" = 4)
box = (90, 60, 40)
pcb_z = 6                 # PCB position inside the box
MIN = (Align.MIN,) * 3

sizes = ["M16", "M20"]
spacing = cg.spacing("M20")
pos = [(box[0] / 2 - spacing / 2, 20), (box[0] / 2 + spacing / 2, 20)]

print(f"M20 hole {cg.hole_d('M20')} mm, flange AF {cg.flange_af('M20')}, "
      f"nut AF {cg.nut_af('M20')}, sticks in {cg.inside_depth('M20', 4)} mm "
      "(from inner wall)")


def at_front_wall(p):
    """Gland frame (z = outer wall surface, +z outward) -> front wall y = 0."""
    return Location((p[0], 0, p[1]), (90, 0, 0))


enclosure = (Box(*box, align=MIN)
             - Pos(wall, wall, wall) * Box(box[0] - 2 * wall, box[1] - 2 * wall,
                                           box[2], align=MIN))
for s, p in zip(sizes, pos):
    enclosure -= at_front_wall(p) * cg.hole(s, wall)
# alternative to the plain hole + lock nut: a threaded hole in a thicker wall,
#   wall_part - bore(cg.thread_bore_d(s)) + cg.internal_thread(s, wall_t)

pcb = Pos(wall + 2, wall + 12, pcb_z) * Box(box[0] - 2 * wall - 4, 40, 1.6, align=MIN)

# collision check: must be empty
clash = 0.0
for s, p in zip(sizes, pos):
    env = at_front_wall(p) * cg.envelope(s, side="inside", wall_actual=wall, wrench=2)
    hit = pcb & env
    clash += 0.0 if hit is None else hit.volume
print(f"PCB / gland overlap: {clash:.3f} mm3 ->", "OK" if clash == 0 else "COLLISION")

out = sys.argv[1] if len(sys.argv) > 1 else "."
export_step(enclosure, os.path.join(out, "enclosure_example.step"))
glands = [at_front_wall(p) * cg.mounted(s, wall_actual=wall) for s, p in zip(sizes, pos)]
for s, g in zip(sizes, glands):
    export_step(g, os.path.join(out, f"enclosure_example_gland_{s}.step"))
