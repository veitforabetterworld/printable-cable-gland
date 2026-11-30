#!/usr/bin/env python3
"""printable-cable-gland -- parametric, 3D-printable, watertight cable gland.

Python / build123d library producing exact B-rep solids (true cylinders,
cones and helical threads) that export to STEP.

    import cable_gland as cg
    body = cg.body("M20", cable=(6.5, 9))
    export_step(body, "body.step")

Copyright (c) veitforabetterworld, MIT License (see LICENSE).

The thread is a single-start right-hand M x 1.5 trapezoid with 45 degree
flanks and flat crest and root (depth = P * 0.55 / 1.5), built with
bd_warehouse.thread.Thread, so it prints without supports when the axis is
vertical. All threads share one global helix phase: the crest centre of the
external thread lies at z = u_crest + theta * P / 360 (theta in degrees, ccw
from +x). Parts moved with ``place(z)`` (screw motion) therefore always mesh.

Coordinate convention for mounting (``hole``, ``mounted``, ``envelope``):
    z = 0      outer surface of the housing wall
    +z         points to the OUTSIDE of the housing (flange / dome nut side)
    -wall..0   the wall itself, the lock nut sits below z = -wall (inside)

Parts (print orientation, each part stands on the build plate at z = 0):
    body         flange + entry thread + cap thread + claws (PETG/ASA)
    cap          dome nut with internal cone that closes the claws (PETG/ASA)
    seal         conical TPU sleeve that seals around the cable (TPU 95A)
    gasket       TPU flat gasket under the flange (TPU 95A)
    locknut      hex lock nut on the inside of the wall (PETG/ASA)
    plug         blind plug for unused holes (uses gasket + locknut)
    thread_test  short threaded stub + 3 rings (clearance -0.1/0/+0.1)
"""

from __future__ import annotations

import math
from typing import Sequence

from build123d import (
    Align,
    Axis,
    Box,
    Color,
    Compound,
    Cone,
    Cylinder,
    Face,
    Part,
    Pos,
    RegularPolygon,
    Rot,
    Wire,
    extrude,
    revolve,
)
from bd_warehouse.thread import Thread

__all__ = [
    "SIZES", "PRESETS", "PARTS", "cfg", "sizes", "hole_d", "flange_af",
    "flange_d", "nut_af", "nut_d", "nut_h", "cable_range", "cable_max",
    "wall_range", "inside_depth", "outside_height", "spacing", "info",
    "body", "cap", "seal", "gasket", "locknut", "plug", "thread_test",
    "test_stub", "test_ring", "build_part", "place", "internal_thread",
    "external_thread", "thread_bore_d", "hole", "envelope", "assembly",
    "mounted",
]

_MIN = (Align.CENTER, Align.CENTER, Align.MIN)

# ---------------------------------------------------------------------------
# Size table (metric fine thread x1.5 as in EN 60423 cable entries)
#  name: D, pitch, flange/cap AF, locknut AF, locknut height,
#        default cable (min, max), claws, claw wall, seal wall,
#        minimum claw length, flange height
SIZES = {
    "M12": (12, 1.5, 16, 16, 4.0, (3.0, 4.5), 4, 1.2, 1.4, 6.0, 3.0),
    "M16": (16, 1.5, 20, 20, 4.5, (5.0, 6.5), 6, 1.6, 1.5, 7.0, 3.2),
    "M20": (20, 1.5, 24, 24, 5.0, (6.5, 9.0), 6, 1.6, 1.5, 8.0, 3.6),
    "M25": (25, 1.5, 30, 30, 5.5, (9.0, 12.0), 8, 1.8, 2.0, 9.0, 4.0),
    "M32": (32, 1.5, 38, 38, 6.0, (12.0, 16.0), 8, 2.0, 2.2, 10.0, 4.5),
}

# ready-made presets: (size, cable min, cable max, wall)
PRESETS = [("M12", 3, 4.5, 4), ("M16", 5, 6.5, 4), ("M20", 6.5, 9, 4),
           ("M25", 9, 12, 4)]

PARTS = ["body", "cap", "seal", "gasket", "locknut", "plug", "thread_test"]


def sizes() -> list[str]:
    """Known size names."""
    return list(SIZES)


def _row(size: str):
    if size not in SIZES:
        raise AssertionError(f"cable_gland: unknown size {size}, known: {sizes()}")
    return SIZES[size]


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _round(x: float) -> float:
    """OpenSCAD round(): half away from zero."""
    return math.floor(abs(x) + 0.5) * (1 if x >= 0 else -1)


def _tan(deg: float) -> float:
    return math.tan(math.radians(deg))


def _af2d(af: float) -> float:
    return af / math.cos(math.radians(30))


# ---------------------------------------------------------------------------
# Configuration. Every part builder takes the same keyword arguments and
# builds its configuration with cfg(), so dimensions always agree.
#
#  size            "M12" | "M16" | "M20" | "M25" | "M32"
#  cable           (min, max) cable diameter in mm (None = table default)
#  wall            maximum housing wall thickness the entry thread is made for
#  clearance       diametral thread clearance (0.3..0.5 for FDM)
#  claws           number of claws (None = table default)
#  squeeze         extra radial squeeze of the seal on the smallest cable
#  hole_clearance  wall hole = D + hole_clearance
#  gasket_t        flat gasket thickness
#  alpha           cone half angle (claw tips / cap cone), degrees from axis

def cfg(size="M20", cable=None, wall=4, clearance=0.4, claws=None, squeeze=0.4,
        hole_clearance=0.5, gasket_t=1.5, alpha=30) -> dict:
    """All derived dimensions of a gland as a dict."""
    row = _row(size)
    D, P = row[0], row[1]
    cab = list(row[5] if cable is None else cable)
    n = row[6] if claws is None else claws
    t_claw, seal_wall = row[7], row[8]
    depth = P * 0.55 / 1.5                      # thread depth (0.55 @ P1.5)
    fh = row[10]                                # flange height
    seal_od = cab[1] + 2 * seal_wall            # seal sleeve / pocket diameter
    r_co = seal_od / 2 + t_claw                 # claw outer radius
    r_cb = (D - 2 * depth + clearance) / 2      # cap bore = internal minor
    travel = (cab[1] - cab[0]) / 2 + squeeze    # radial claw tip travel
    ch = 0.5 * t_claw                           # claw tip chamfer (radial)
    ch_h = ch / _tan(alpha)
    s_contact = travel / _tan(alpha)            # cap lift at first claw contact
    L_ct = math.ceil(s_contact + 4 * P)         # cap thread length
    claw_need = ch_h + (r_cb - r_co + travel) / _tan(alpha) + 0.8
    claw_len = max(row[9], math.ceil(claw_need * 2) / 2)
    z_cl0 = fh + L_ct                           # claw base (body frame)
    z_tip = z_cl0 + claw_len                    # claw tip
    pocket = claw_len + 3
    z_ledge = z_tip - pocket
    bore = cab[1] + 0.8
    nut_h_ = row[4]
    L_e = math.ceil(gasket_t + wall + nut_h_ + 1)  # entry thread length
    top_gap = 0.4
    top_t = max(1.6, _round(D * 0.1 * 5) / 5)
    protrude = 1.2
    cap_h = L_ct + claw_len + top_gap + top_t
    _check(cab[0] > 0 and cab[0] < cab[1],
           "cable_gland: need 0 < cable min < cable max")
    _check(r_cb - r_co >= 0.3,
           f"cable_gland: cable max {cab[1]} mm too large for {size} "
           "(claws would not pass the cap thread)")
    _check((D - 2 * depth) / 2 - bore / 2 >= 1.2,
           "cable_gland: entry tube wall too thin")
    _check(z_ledge >= 0.5, "cable_gland: seal pocket reaches below flange")
    return {
        "size": size, "D": D, "P": P, "depth": depth,
        "clearance": clearance, "cable": cab, "claws": n,
        "t_claw": t_claw, "seal_wall": seal_wall, "seal_od": seal_od,
        "r_co": r_co, "r_cb": r_cb, "travel": travel, "ch": ch,
        "ch_h": ch_h, "alpha": alpha, "s_contact": s_contact,
        "L_ct": L_ct, "claw_len": claw_len, "z_cl0": z_cl0,
        "z_tip": z_tip, "pocket": pocket, "z_ledge": z_ledge,
        "bore": bore, "fh": fh, "flange_af": row[2], "cap_af": row[2],
        "nut_af": row[3], "nut_h": nut_h_, "wall": wall,
        "gasket_t": gasket_t, "L_e": L_e, "top_gap": top_gap,
        "top_t": top_t, "protrude": protrude, "cap_h": cap_h,
        "hole_d": D + hole_clearance, "cap_hole": cab[1] + 1.0,
        "slot_w": 2 * math.pi * travel / n + 0.4,
        "seal_len": pocket + protrude, "squeeze": squeeze,
    }


# ---------------------------------------------------------------------------
# Public dimension functions (for housing design / collision checks)

def hole_d(size="M20", hole_clearance=0.5) -> float:
    """Wall hole diameter."""
    return _row(size)[0] + hole_clearance


def flange_af(size="M20") -> float:
    """Flange (= cap) hex across flats."""
    return _row(size)[2]


def flange_d(size="M20") -> float:
    """Flange (= cap) hex across corners."""
    return _af2d(_row(size)[2])


def nut_af(size="M20") -> float:
    """Lock nut across flats."""
    return _row(size)[3]


def nut_d(size="M20") -> float:
    """Lock nut across corners."""
    return _af2d(_row(size)[3])


def nut_h(size="M20") -> float:
    """Lock nut height."""
    return _row(size)[4]


def cable_range(size="M20") -> list:
    """Default cable range [min, max] of a size."""
    return list(_row(size)[5])


def cable_max(size="M20", clearance=0.4) -> float:
    """Largest cable a size can take with the default seal/claw walls."""
    r = _row(size)
    depth = r[1] * 0.55 / 1.5
    r_cb = (r[0] - 2 * depth + clearance) / 2
    return math.floor((2 * (r_cb - 0.3 - r[7] - r[8])) * 10) / 10


def wall_range(size="M20", wall=4) -> list:
    """Usable wall thickness range [min, max] for a gland built for `wall`."""
    return [0.8, wall]


def inside_depth(size="M20", wall=4, cable=None, clearance=0.4) -> float:
    """Protrusion INSIDE, measured from the inner wall surface."""
    c = cfg(size=size, cable=cable, wall=wall, clearance=clearance)
    return c["L_e"] - c["gasket_t"] - wall


def outside_height(size="M20", cable=None, wall=4, clearance=0.4, open=False) -> float:
    """Height OUTSIDE from the outer wall surface (cap closed; open adds s_contact)."""
    c = cfg(size=size, cable=cable, wall=wall, clearance=clearance)
    return c["gasket_t"] + c["fh"] + c["cap_h"] + (c["s_contact"] if open else 0)


def spacing(size="M20") -> float:
    """Minimum centre distance of two glands (hex corners + 2 mm wrench room)."""
    return max(flange_d(size), nut_d(size)) + 2


def info(size="M20", cable=None, wall=4, clearance=0.4, claws=None) -> str:
    """All derived dimensions as text (like cable_gland_info)."""
    c = cfg(size=size, cable=cable, wall=wall, clearance=clearance, claws=claws)
    lines = [
        f"cable_gland {size} cable {c['cable']} wall<={wall}"
        f" | hole {hole_d(size)} | flange AF {c['flange_af']} / corners"
        f" {flange_d(size):.2f} | nut AF {c['nut_af']} / corners {nut_d(size):.2f}"
        f" h {c['nut_h']} | inside depth {inside_depth(size, wall, cable, clearance)}"
        f" | outside h {outside_height(size, cable, wall, clearance):.2f}"
        f" | spacing {spacing(size):.2f}"
    ]
    lines += [f"  {k} = {v}" for k, v in c.items()]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Geometry helpers

def _revolve(pts: Sequence[tuple[float, float]]) -> Part:
    """Revolve a closed (r, z) polygon around the Z axis."""
    face = Face(Wire.make_polygon([(r, 0, z) for r, z in pts], close=True))
    return revolve(face, Axis.Z)


def _cyl(r, z0, h) -> Part:
    return Pos(0, 0, z0) * Cylinder(r, h, align=_MIN)


def _cone(r1, r2, z0, h) -> Part:
    return Pos(0, 0, z0) * Cone(r1, r2, h, align=_MIN)


def _hex(af, h, chamfer_bottom=True, chamfer_top=True) -> Part:
    """Hex prism (corner on +x) with 45 degree chamfered corners."""
    R = _af2d(af) / 2
    n_ch = int(chamfer_bottom) + int(chamfer_top)
    c = min(R - af / 2, h / n_ch - 0.15 if n_ch else 1)
    prism = extrude(RegularPolygon(R, 6), h)
    if n_ch == 0:
        return prism
    pts = [(0, 0)]
    pts += [(R - c, 0), (R + 0.1, c + 0.1)] if chamfer_bottom else [(R + 0.1, 0)]
    pts += [(R + 0.1, h - c - 0.1), (R - c, h)] if chamfer_top else [(R + 0.1, h)]
    pts += [(0, h)]
    return prism & _revolve(pts)


def _thread_u(P, depth):
    """Axial profile positions: (root width rw, crest centre of the external
    thread, centre of the internal thread ridge) within one pitch."""
    rw = (P - 2 * depth) / 2
    return rw, rw + depth + rw / 2, rw / 2


def place(shape, z, P=1.5):
    """Move a threaded part along the axis as if it were screwed (keeps phase)."""
    return Pos(0, 0, z) * (Rot(0, 0, 360 * z / P) * shape)


def _ridges(z0, h, D, P, depth, external, offset=0.0, interference=0.2) -> Part:
    """Thread ridges only (no core), square ends at z0 and z0 + h, in global phase.

    external: ridge from r = D/2 - depth (root) to D/2 (crest).
    internal: ridge from r = D/2 + offset (root) to D/2 - depth + offset (crest),
    i.e. the external profile moved radially outwards by offset = clearance/2.
    """
    rw, u_ext, u_int = _thread_u(P, depth)
    if external:
        r_root, r_apex, u = D / 2 - depth, D / 2, u_ext
    else:
        r_root, r_apex, u = D / 2 + offset, D / 2 - depth + offset, u_int
    th = Thread(apex_radius=r_apex, apex_width=rw, root_radius=r_root,
                root_width=P - rw, pitch=P, length=h,
                end_finishes=("square", "square"), interference=interference)
    # bd_warehouse puts the ridge centre at z = P/2 + theta*P/360 (mod P);
    # rotate so that it lies at z = u + theta*P/360 after moving to z0.
    phi = 360 * (z0 + P / 2 - u) / P
    return Pos(0, 0, z0) * (Rot(0, 0, phi) * Part(th.wrapped))


def external_thread(z0, h, D, P=1.5, depth=None, cb=True, ct=True) -> Part:
    """Threaded rod (core + ridges) from z0 to z0 + h, optional 45 degree end
    chamfers that start 0.2 mm inside the root diameter."""
    depth = P * 0.55 / 1.5 if depth is None else depth
    rmin = D / 2 - depth
    part = _cyl(rmin, z0, h) + _ridges(z0, h, D, P, depth, True)
    big = D / 2 + 2
    e = 0.05
    if cb:
        part -= Pos(0, 0, z0) * _revolve([(rmin - 0.2 - e, -e), (big, -e),
                                         (big, big - rmin + 0.2)])
    if ct:
        part -= Pos(0, 0, z0 + h) * _revolve([(rmin - 0.2 - e, e), (big, e),
                                             (big, -(big - rmin + 0.2))])
    return part


def _int_chamfers(z0, h, D, P, depth, clearance, cb=True, ct=True):
    """45 degree countersinks at the ends of an internal thread."""
    rc = D / 2 + clearance / 2 + 0.3
    rmin = D / 2 - depth + clearance / 2
    tools = []
    if cb:
        tools.append(_cone(rc, rmin - 0.01, z0 - 0.01, rc - rmin + 0.01))
    if ct:
        tools.append(_cone(rmin - 0.01, rc, z0 + h - (rc - rmin), rc - rmin + 0.01))
    return tools


def thread_bore_d(size="M20", clearance=0.4) -> float:
    """Bore diameter for internal_thread() = major diameter of the internal thread."""
    return _row(size)[0] + clearance


def internal_thread(size="M20", length=10, clearance=0.4) -> Part:
    """Internal thread ridges only, axis +Z from z = 0 to z = length.

    Fuse into a plain bore of diameter thread_bore_d(size, clearance); the
    ridges reach 0.2 mm into the bore wall so the fuse is robust. Same profile
    and global phase as the gland's own internal threads, so a body screwed
    in with place() meshes.
    """
    D, P = _row(size)[0], _row(size)[1]
    depth = P * 0.55 / 1.5
    return _ridges(0, length, D, P, depth, False, offset=clearance / 2)


def _nut(af, h, D, P, depth, clearance) -> Part:
    """Hex nut with internal thread over its full height, both ends chamfered."""
    rb = D / 2 + clearance / 2
    part = _hex(af, h) - _cyl(rb, -1, h + 2)
    part += _ridges(0, h, D, P, depth, False, offset=clearance / 2)
    for t in _int_chamfers(0, h, D, P, depth, clearance):
        part -= t
    return part


# ---------------------------------------------------------------------------
# Parts. All take the same keyword arguments as cfg(). print_pose=False gives
# the part in its own frame (body: z = 0 flange underside; cap: z = 0 open
# end) as used by assembly(); default is print orientation.

def _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
              gasket_t, alpha):
    return cfg(size, cable, wall, clearance, claws, squeeze, hole_clearance,
               gasket_t, alpha)


def body(size="M20", cable=None, wall=4, clearance=0.4, claws=None, squeeze=0.4,
         hole_clearance=0.5, gasket_t=1.5, alpha=30, print_pose=True) -> Part:
    """Flange + entry thread + cap thread + claws + seal pocket."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    D, P, depth = c["D"], c["P"], c["depth"]
    fh, L_e, L_ct = c["fh"], c["L_e"], c["L_ct"]
    r_co, z_cl0, z_tip = c["r_co"], c["z_cl0"], c["z_tip"]
    ch, ch_h, n = c["ch"], c["ch_h"], c["claws"]
    seal_od, z_ledge, bore = c["seal_od"], c["z_ledge"], c["bore"]
    slot_w = c["slot_w"]
    # entry thread and cap thread are one continuous helix through the flange
    part = external_thread(-L_e, L_e + fh + L_ct, D, P, depth, cb=True, ct=True)
    part += _hex(c["flange_af"], fh, chamfer_bottom=False)
    H = z_tip - z_cl0 + 0.5
    part += Pos(0, 0, z_cl0 - 0.5) * _revolve(
        [(0, 0), (r_co, 0), (r_co, H - ch_h), (r_co - ch, H), (0, H)])
    # cable bore with entry chamfer, seal pocket with a 45 degree ledge
    hl = (seal_od - bore) / 2
    cut = _revolve([
        (0, -L_e - 1), (bore / 2 + 0.8, -L_e - 1),
        (bore / 2 + 0.8, -L_e - 0.01), (bore / 2, -L_e + 0.79),
        (bore / 2, z_ledge - hl), (seal_od / 2, z_ledge),
        (seal_od / 2, z_tip + 1), (0, z_tip + 1)])
    part -= cut
    # claw slots
    for i in range(n):
        part -= Rot(0, 0, i * 360 / n + 180 / n) * (
            Pos(0, -slot_w / 2, z_cl0) *
            Box(r_co + 1, slot_w, z_tip - z_cl0 + 1, align=(Align.MIN,) * 3))
    if print_pose:
        part = Pos(0, 0, L_e) * part
    part.label = "body"
    return part


def cap(size="M20", cable=None, wall=4, clearance=0.4, claws=None, squeeze=0.4,
        hole_clearance=0.5, gasket_t=1.5, alpha=30, print_pose=True) -> Part:
    """Dome nut; its internal cone pushes the claws onto the seal.
    Print pose: top down on the plate, thread opening up."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    D, P, depth = c["D"], c["P"], c["depth"]
    L_ct, claw_len, cap_h = c["L_ct"], c["claw_len"], c["cap_h"]
    r_co, r_cb, travel = c["r_co"], c["r_cb"], c["travel"]
    ch_h, top_gap, hole = c["ch_h"], c["top_gap"], c["cap_hole"]
    ta = _tan(alpha)
    zc_tip = L_ct + claw_len
    zc_top = zc_tip + top_gap

    def rcone(z):
        return r_co - travel - (z - (zc_tip - ch_h)) * ta

    zc_start = max(L_ct, (zc_tip - ch_h) - (r_cb - (r_co - travel)) / ta)
    r_top = max(rcone(zc_top), hole / 2)
    rb = D / 2 + clearance / 2
    z_th = L_ct + P   # the SCAD thread cutter reaches one pitch beyond L_ct
    part = _hex(c["cap_af"], cap_h)
    # thread bore up to z_th, then the clearance bore r_cb and the closing cone
    prof = [(0, -1), (rb, -1), (rb, z_th)]
    if zc_start > z_th:
        prof += [(r_cb, z_th), (r_cb, zc_start)]
    else:
        prof += [(r_cb, z_th)]   # cone starts inside the thread zone
    part -= _revolve(prof + [(0, prof[-1][1])])
    part -= _revolve([(0, zc_start), (rcone(zc_start), zc_start),
                      (r_top, zc_top), (0, zc_top)])
    part += _ridges(0, z_th, D, P, depth, False, offset=clearance / 2)
    for t in _int_chamfers(0, L_ct, D, P, depth, clearance, cb=True, ct=False):
        part -= t
    # cable hole with small chamfer outside
    part -= _revolve([(0, -1), (hole / 2, -1), (hole / 2, cap_h - 0.6),
                      (hole / 2 + 0.7 + 0.01, cap_h + 0.01), (0, cap_h + 0.01)])
    if print_pose:
        part = Pos(0, 0, cap_h) * (Rot(180, 0, 0) * part)
    part.label = "cap"
    return part


def seal(size="M20", cable=None, wall=4, clearance=0.4, claws=None, squeeze=0.4,
         hole_clearance=0.5, gasket_t=1.5, alpha=30, ribs=True,
         print_pose=True) -> Part:
    """TPU seal sleeve with 3 inner lips and 2 outer press-fit ribs.
    ribs=False removes the press-fit ribs (used by the fit check)."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    cab, L = c["cable"], c["seal_len"]
    ro = c["seal_od"] / 2 - 0.15      # 0.15 radial slip clearance
    ri = cab[1] / 2 + 0.05            # bore = cable max + 0.1
    lip, rib = 0.3, 0.25              # inner sealing lips / outer ribs
    z_cl = c["z_cl0"] - c["z_ledge"]  # claw base in seal frame
    top_ch = min(ro - ri - 0.6, 0.8)
    pts = [(ri, 0), (ro - 0.4, 0), (ro, 0.4)]
    if ribs:
        for z in (1.2, z_cl - 1.0):
            if 0.8 < z < z_cl:
                pts += [(ro, z - rib), (ro + rib, z), (ro, z + rib)]
    pts += [(ro, L - top_ch), (ro - top_ch, L), (ri, L)]
    for z in sorted((z_cl + 1.5, (z_cl + L) / 2 + 0.5, L - 1.5), reverse=True):
        pts += [(ri, z + lip), (ri - lip, z), (ri, z - lip)]
    part = _revolve(pts)
    part.label = "seal"
    return part


def seal_inplace(size="M20", cable=None, wall=4, clearance=0.4, claws=None,
                 squeeze=0.4, hole_clearance=0.5, gasket_t=1.5, alpha=30,
                 print_pose=True) -> Part:
    """TPU seal printed into the body (two-material print, bonded): fills the
    whole seal pocket including the 45 degree ledge, same inner lips and the
    same protrusion above the claws as seal(). Same frame as body(): with
    print_pose=True it sits exactly in body(print_pose=True)."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    seal_od, z_ledge, bore, z_tip = c["seal_od"], c["z_ledge"], c["bore"], c["z_tip"]
    hl = (seal_od - bore) / 2
    ri = c["cable"][1] / 2 + 0.05
    pocket = _revolve([(ri, z_ledge - hl), (bore / 2, z_ledge - hl),
                       (seal_od / 2, z_ledge), (seal_od / 2, z_tip), (ri, z_tip)])
    part = pocket + Pos(0, 0, z_ledge) * seal(size, cable, wall, clearance, claws,
                                               squeeze, hole_clearance, gasket_t,
                                               alpha, ribs=False, print_pose=False)
    if print_pose:
        part = Pos(0, 0, c["L_e"]) * part
    part.label = "seal_inplace"
    return part


def gasket(size="M20", cable=None, wall=4, clearance=0.4, claws=None,
           squeeze=0.4, hole_clearance=0.5, gasket_t=1.5, alpha=30,
           print_pose=True) -> Part:
    """TPU flat gasket under the flange."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    part = _revolve([((c["D"] + 0.2) / 2, 0), ((c["flange_af"] - 0.4) / 2, 0),
                     ((c["flange_af"] - 0.4) / 2, gasket_t),
                     ((c["D"] + 0.2) / 2, gasket_t)])
    part.label = "gasket"
    return part


def locknut(size="M20", cable=None, wall=4, clearance=0.4, claws=None,
            squeeze=0.4, hole_clearance=0.5, gasket_t=1.5, alpha=30,
            print_pose=True) -> Part:
    """Hex lock nut, internal thread over the full height, chamfered both ends."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    part = _nut(c["nut_af"], c["nut_h"], c["D"], c["P"], c["depth"], clearance)
    part.label = "locknut"
    return part


def plug(size="M20", cable=None, wall=4, clearance=0.4, claws=None, squeeze=0.4,
         hole_clearance=0.5, gasket_t=1.5, alpha=30, print_pose=True) -> Part:
    """Blind plug (same gasket and lock nut as the gland), printed flange down.
    print_pose=False gives it in body frame (z = 0 flange underside)."""
    c = _cfg_args(size, cable, wall, clearance, claws, squeeze, hole_clearance,
                  gasket_t, alpha)
    L_e, fh = c["L_e"], c["fh"]
    part = external_thread(-L_e, L_e + 0.3, c["D"], c["P"], c["depth"],
                           cb=True, ct=False)
    part += _hex(c["flange_af"], fh + 1, chamfer_bottom=False)
    if print_pose:
        part = Pos(0, 0, fh + 1) * (Rot(180, 0, 0) * part)
    part.label = "plug"
    return part


def test_stub(size="M20") -> Part:
    """Thread test stub: small hex base + 8.3 mm external thread."""
    r = _row(size)
    D, P = r[0], r[1]
    depth = P * 0.55 / 1.5
    part = _hex(r[3], 3, chamfer_top=False)
    part += external_thread(2.7, 8.3, D, P, depth, cb=False, ct=True)
    part -= _cyl((D - 6) / 2, -1, 20)
    return part


def test_ring(size="M20", clearance=0.4, notches=0) -> Part:
    """Thread test ring (4.5 mm), marked with `notches` notches on top."""
    r = _row(size)
    D, P, af, h = r[0], r[1], r[3], 4.5
    part = _nut(af, h, D, P, P * 0.55 / 1.5, clearance)
    for j in range(notches):
        part -= Rot(0, 0, j * 20) * (Pos(af / 2 - 0.4, -0.5, h - 0.6) *
                                     Box(2, 1, 1, align=(Align.MIN,) * 3))
    return part


def thread_test(size="M20", cable=None, wall=4, clearance=0.4, claws=None,
                squeeze=0.4, hole_clearance=0.5, gasket_t=1.5, alpha=30,
                print_pose=True) -> Part:
    """Stub + 3 rings (clearance -0.1 / nominal / +0.1, 1 / 2 / 3 notches),
    laid out side by side along +x."""
    step = nut_d(size) + 3
    solids = [test_stub(size)]
    for k in range(3):
        ring = test_ring(size, clearance + (k - 1) * 0.1, k + 1)
        solids.append(Pos((k + 1) * step, 0, 0) * ring)
    part = Part(Compound(solids).wrapped)
    part.label = f"thread_test_{size}"
    return part


_BUILDERS = {"body": body, "cap": cap, "seal": seal, "gasket": gasket,
             "locknut": locknut, "plug": plug, "thread_test": thread_test}


def build_part(name, **kw) -> Part:
    """Build a part by name (one of PARTS) in print orientation."""
    return _BUILDERS[name](**kw)


# ---------------------------------------------------------------------------
# Assembly / mounting

def hole(size="M20", wall=4, hole_clearance=0.5, flat=0) -> Part:
    """Cutter for the housing wall hole (z from -wall-1 to +1). flat > 0 adds
    an anti-rotation flat at distance `flat` from the axis."""
    d = hole_d(size, hole_clearance)
    part = _cyl(d / 2, -wall - 1, wall + 2)
    if flat > 0:
        part &= Pos(-d, -d, -wall - 1) * Box(d + flat, 2 * d, wall + 2,
                                             align=(Align.MIN,) * 3)
    return part


def assembly(size="M20", cable=None, wall=4, clearance=0.4, claws=None,
             squeeze=0.4, hole_clearance=0.5, gasket_t=1.5, alpha=30,
             open=None, explode=0, nut_at=None) -> Compound:
    """Gland in its own frame (z = 0 flange underside). open = cap lift in mm
    (0 = fully closed, None = just before claw contact). explode spreads parts."""
    kw = dict(size=size, cable=cable, wall=wall, clearance=clearance,
              claws=claws, squeeze=squeeze, hole_clearance=hole_clearance,
              gasket_t=gasket_t, alpha=alpha, print_pose=False)
    c = cfg(size, cable, wall, clearance, claws, squeeze, hole_clearance,
            gasket_t, alpha)
    P, fh = c["P"], c["fh"]
    s = c["s_contact"] + 0.1 if open is None else open
    zn = -gasket_t - wall - c["nut_h"] if nut_at is None else nut_at
    parts = [
        (body(**kw), "SteelBlue"),
        (place(cap(**kw), c["z_tip"] + c["seal_len"] + 2 * explode
               if explode > 0 else fh + s, P), "SkyBlue"),
        (Pos(0, 0, c["z_tip"] + explode if explode > 0 else c["z_ledge"])
         * seal(**kw), "OrangeRed"),
        (Pos(0, 0, -gasket_t - 0.6 * explode) * gasket(**kw), "Orange"),
        (place(locknut(**kw), zn - 1.0 * explode, P), "SlateGray"),
    ]
    children = []
    for p, col in parts:
        lbl = p.label
        p = Part(p.wrapped)
        p.label, p.color = lbl, Color(col)
        children.append(p)
    return Compound(children=children, label=f"cable_gland_{size}")


def mounted(size="M20", wall_actual=None, open=0, cable=None, wall=4,
            clearance=0.4, claws=None) -> Compound:
    """Body + cap + seal + gasket + lock nut mounted in a wall of thickness
    wall_actual (<= wall); z = 0 outer wall surface, +z outside."""
    w = wall if wall_actual is None else wall_actual
    _check(w <= wall, "cable_gland.mounted: wall_actual > wall")
    c = cfg(size=size, cable=cable, wall=wall, clearance=clearance, claws=claws)
    gt = c["gasket_t"]
    a = assembly(size=size, cable=cable, wall=wall, clearance=clearance,
                 claws=claws, open=open, nut_at=-gt - w - c["nut_h"])
    return Pos(0, 0, gt) * a


def envelope(size="M20", side="both", wall_actual=None, wrench=0, cable_stub=0,
             open=True, cable=None, wall=4, clearance=0.4) -> Part:
    """Simplified envelope of the mounted gland for collision / space checks.
    side = "outside" | "inside" | "both"; wrench adds radial room for tools,
    cable_stub adds a straight cable piece of that length on each side."""
    w = wall if wall_actual is None else wall_actual
    c = cfg(size=size, cable=cable, wall=wall, clearance=clearance)
    gt = c["gasket_t"]
    solids = []
    if side != "inside":
        h_out = outside_height(size, cable, wall, clearance, open)
        solids.append(_cyl(flange_d(size) / 2 + wrench, 0, h_out))
        if cable_stub > 0:
            solids.append(_cyl(c["cable"][1] / 2, h_out - 0.01, cable_stub))
    if side != "outside":
        depth_in = c["L_e"] - gt - w
        solids.append(_cyl(c["D"] / 2, -w - depth_in, depth_in + 0.01))
        solids.append(_cyl(nut_d(size) / 2 + wrench, -w - c["nut_h"],
                           c["nut_h"] + 0.01))
        if cable_stub > 0:
            solids.append(_cyl(c["cable"][1] / 2, -w - depth_in - cable_stub + 0.01,
                               cable_stub))
    part = solids[0]
    for s in solids[1:]:
        part += s
    return part


# ---------------------------------------------------------------------------
# CLI: STEP export

def _fmt(x) -> str:
    return f"{x:g}"


def _export_job(job):
    import time
    from build123d import export_step
    name, kw, path = job
    t = time.time()
    part = build_part(name, **kw)
    ok = all(s.is_valid for s in part.solids())
    # fixed header timestamp -> reproducible files
    export_step(part, path, timestamp="2000-01-01T00:00:00")
    return path, ok, part.volume, time.time() - t


def main(argv=None) -> int:
    import argparse
    import os
    import time
    from concurrent.futures import ProcessPoolExecutor

    ap = argparse.ArgumentParser(
        description="Export printable-cable-gland parts as STEP files. Without "
                    "--size all presets go to step/<preset>/<part>.step.")
    ap.add_argument("--size", choices=sizes())
    ap.add_argument("--cable", nargs=2, type=float, metavar=("MIN", "MAX"))
    ap.add_argument("--wall", type=float, default=4)
    ap.add_argument("--clearance", type=float, default=0.4)
    ap.add_argument("--claws", type=int)
    ap.add_argument("--squeeze", type=float, default=0.4)
    ap.add_argument("--hole-clearance", type=float, default=0.5)
    ap.add_argument("--gasket-t", type=float, default=1.5)
    ap.add_argument("--out", help="output directory")
    ap.add_argument("--parts", nargs="+", choices=PARTS, default=PARTS)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--info", action="store_true", help="print dimensions only")
    a = ap.parse_args(argv)

    here = os.path.dirname(os.path.abspath(__file__))
    common = dict(clearance=a.clearance, claws=a.claws, squeeze=a.squeeze,
                  hole_clearance=a.hole_clearance, gasket_t=a.gasket_t)
    if a.size:
        cab = tuple(a.cable) if a.cable else tuple(cable_range(a.size))
        sets = [(a.size, cab, a.wall,
                 a.out or os.path.join(here, "step", f"{a.size}_{_fmt(cab[0])}-{_fmt(cab[1])}"))]
    else:
        root = a.out or os.path.join(here, "step")
        sets = [(s, (lo, hi), w, os.path.join(root, f"{s}_{_fmt(lo)}-{_fmt(hi)}"))
                for s, lo, hi, w in PRESETS]
    try:                                  # validate before spawning workers
        for s, cab, w, _ in sets:
            cfg(s, cab, w, **common)
    except AssertionError as e:
        ap.error(str(e))
    if a.info:
        for s, cab, w, _ in sets:
            print(info(s, cab, w, a.clearance, a.claws))
        return 0
    jobs = []
    for s, cab, w, out in sets:
        os.makedirs(out, exist_ok=True)
        for p in a.parts:
            jobs.append((p, dict(size=s, cable=cab, wall=w, **common),
                         os.path.join(out, f"{p}.step")))
    t0 = time.time()
    ok_all = True
    with ProcessPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for path, ok, vol, dt in ex.map(_export_job, jobs):
            ok_all &= ok
            rel = os.path.relpath(path)
            print(f"{'ok ' if ok else 'BAD'} {path if rel.startswith('..') else rel}  "
                  f"{vol:9.1f} mm3  {dt:5.1f} s", flush=True)
    print(f"{len(jobs)} parts in {time.time() - t0:.1f} s")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
