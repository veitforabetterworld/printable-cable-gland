"""Geometric self-checks for printable-cable-gland.

Run with `python3 -m pytest tests` or `python3 tests/test_cable_gland.py`.
Parts are built in parallel worker processes (takes about a minute).
"""

import functools
import os
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import cable_gland as cg  # noqa: E402

# Volumes in mm^3 of the former OpenSCAD STL exports (stl/<preset>/, measured
# with trimesh before the STL files were removed). New parts must be within 5 %.
OLD_STL_VOLUMES = {
    "M12_3-4.5": {"body": 2165.5, "cap": 2143.6, "seal": 223.8, "gasket": 111.3,
                  "locknut": 416.8, "plug": 2006.3, "thread_test": 2580.7},
    "M16_5-6.5": {"body": 3866.8, "cap": 3244.9, "seal": 360.9, "gasket": 143.3,
                  "locknut": 623.4, "plug": 3493.3, "thread_test": 3521.3},
    "M20_6.5-9": {"body": 6399.4, "cap": 5361.7, "seal": 560.5, "gasket": 175.3,
                  "locknut": 873.7, "plug": 5820.9, "thread_test": 4479.6},
    "M25_9-12": {"body": 10433.3, "cap": 9389.6, "seal": 1112.0, "gasket": 283.9,
                 "locknut": 1492.4, "plug": 9461.4, "thread_test": 6587.7},
}

FIT_MAX = 1.0      # mm^3, allowed overlap of mating parts
CLASH_MIN = 1.0    # mm^3, required overlap of the negative controls


def _preset_name(size, lo, hi):
    return f"{size}_{lo:g}-{hi:g}"


def _part_job(job):
    size, lo, hi, wall, name = job
    part = cg.build_part(name, size=size, cable=(lo, hi), wall=wall)
    solids = part.solids()
    bb = part.bounding_box()
    return (_preset_name(size, lo, hi), name,
            dict(valid=len(solids) > 0 and all(s.is_valid for s in solids),
                 solids=len(solids), volume=part.volume, zmin=bb.min.Z))


def _overlap(a, b):
    r = a & b
    return 0.0 if r is None else r.volume


def _mate_job(job):
    """Overlap volumes of mating parts in assembly position (body frame)."""
    from build123d import Align, Box, Pos, Rot
    size, lo, hi, wall = job
    kw = dict(size=size, cable=(lo, hi), wall=wall, print_pose=False)
    c = cg.cfg(size, (lo, hi), wall)
    P, fh, gt = c["P"], c["fh"], c["gasket_t"]
    b = cg.body(**kw)
    nut = cg.locknut(**kw)
    cap = cg.cap(**kw)
    half = Rot(0, 0, 180)    # half a turn = half a pitch out of phase
    z_nut = -gt - wall - c["nut_h"]
    z_cap = fh + c["s_contact"] + 0.1
    below_claws = Pos(0, 0, -50) * Box(100, 100, 50 + c["z_cl0"],
                                       align=(Align.CENTER, Align.CENTER, Align.MIN))
    L = 4    # housing wall with internal_thread(), z = -L .. 0
    block = (Pos(0, 0, -L) * Box(60, 60, L, align=(Align.CENTER, Align.CENTER, Align.MIN))
             - Pos(0, 0, -L) * cg._cyl(cg.thread_bore_d(size) / 2, 0, L)
             + cg.place(cg.internal_thread(size, L), -L, P))
    return _preset_name(size, lo, hi), dict(
        nut=_overlap(b, cg.place(nut, z_nut, P)),
        nut_wall1=_overlap(b, cg.place(nut, -gt - 1 - c["nut_h"], P)),
        nut_half_turn=_overlap(b, half * cg.place(nut, z_nut, P)),
        cap_open=_overlap(b, cg.place(cap, z_cap, P)),
        cap_closed_below_claws=_overlap(b & below_claws, cg.place(cap, fh, P)),
        cap_half_turn=_overlap(b, half * cg.place(cap, z_cap, P)),
        seal=_overlap(b, Pos(0, 0, c["z_ledge"]) * cg.seal(ribs=False, **kw)),
        housing_thread=_overlap(b, block),
        housing_thread_half_turn=_overlap(half * b, block),
        housing_valid=block.is_valid and len(block.solids()) == 1,
    )


@functools.cache
def results():
    parts, mates = {}, {}
    jobs = [(s, lo, hi, w, p) for s, lo, hi, w in cg.PRESETS for p in cg.PARTS]
    with ProcessPoolExecutor() as ex:
        fm = ex.map(_mate_job, cg.PRESETS)
        for preset, name, r in ex.map(_part_job, jobs):
            parts.setdefault(preset, {})[name] = r
        for preset, r in fm:
            mates[preset] = r
    return parts, mates


def test_cfg_matches_scad():
    c = cg.cfg("M20", (6.5, 9))
    assert c["L_e"] == 12 and c["L_ct"] == 9 and c["claw_len"] == 9
    assert abs(c["depth"] - 0.55) < 1e-12 and c["cap_h"] == 20.4
    assert cg.cfg("M25")["top_t"] == 2.6           # OpenSCAD round(12.5) = 13
    assert [cg.cable_max(s) for s in cg.sizes()] == [5.5, 8.5, 12.4, 16, 22.2]
    assert abs(cg.outside_height("M20") - 25.5) < 1e-9
    assert cg.inside_depth("M20") == 6.5
    try:
        cg.cfg("M12", (3, 9))
    except AssertionError:
        pass
    else:
        raise AssertionError("oversized cable not rejected")


def test_parts_valid():
    parts, _ = results()
    for preset, d in parts.items():
        for name, r in d.items():
            assert r["valid"], f"{preset}/{name} invalid"
            assert r["solids"] == (4 if name == "thread_test" else 1), (preset, name)
            assert abs(r["zmin"]) < 1e-6, f"{preset}/{name} not on the plate"


def test_volumes_vs_old_stl():
    parts, _ = results()
    for preset, d in OLD_STL_VOLUMES.items():
        for name, old in d.items():
            new = parts[preset][name]["volume"]
            assert abs(new / old - 1) < 0.05, f"{preset}/{name}: {new:.1f} vs {old}"


def test_locknut_mates():
    _, mates = results()
    for preset, m in mates.items():
        assert m["nut"] < FIT_MAX and m["nut_wall1"] < FIT_MAX, (preset, m)
        assert m["nut_half_turn"] > CLASH_MIN, (preset, m)


def test_cap_mates():
    _, mates = results()
    for preset, m in mates.items():
        assert m["cap_open"] < FIT_MAX, (preset, m)
        assert m["cap_closed_below_claws"] < FIT_MAX, (preset, m)
        assert m["cap_half_turn"] > CLASH_MIN, (preset, m)


def test_seal_fits_pocket():
    _, mates = results()
    for preset, m in mates.items():
        assert m["seal"] < FIT_MAX, (preset, m)


def test_housing_internal_thread():
    _, mates = results()
    for preset, m in mates.items():
        assert m["housing_valid"], preset
        assert m["housing_thread"] < FIT_MAX, (preset, m)
        assert m["housing_thread_half_turn"] > CLASH_MIN, (preset, m)


if __name__ == "__main__":
    parts, mates = results()
    for preset in parts:
        print(preset)
        for name, r in parts[preset].items():
            old = OLD_STL_VOLUMES[preset][name]
            print(f"  {name:12s} valid={r['valid']} vol {r['volume']:9.1f} "
                  f"old {old:9.1f} ({(r['volume'] / old - 1) * 100:+.2f} %)")
        print("  overlaps [mm3]: " + ", ".join(
            f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}"
            for k, v in mates[preset].items()))
    failed = 0
    for fname, f in list(globals().items()):
        if fname.startswith("test_") and callable(f):
            try:
                f()
                print(f"PASS {fname}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL {fname}: {e}")
    sys.exit(1 if failed else 0)
