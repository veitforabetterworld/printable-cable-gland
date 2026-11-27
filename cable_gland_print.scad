// printable-cable-gland -- Customizer / print file
// Open in OpenSCAD, use Window > Customizer, pick a part, F6, export STL.
// Copyright (c) veitforabetterworld, MIT License.

use <cable_gland.scad>

/* [Part] */
// which part to render
part = "body"; // [body, cap, seal, gasket, locknut, plug, thread_test, assembly, exploded, section, info]

/* [Gland] */
// thread size (metric fine thread x1.5)
size = "M20"; // [M12, M16, M20, M25, M32]
// smallest cable diameter (0 = default of the size)
cable_min = 0; // [0:0.1:20]
// largest cable diameter (0 = default of the size)
cable_max = 0; // [0:0.1:20]
// maximum housing wall thickness
wall = 4; // [0.8:0.1:12]
// diametral thread clearance (FDM: 0.3..0.5)
clearance = 0.4; // [0.1:0.05:0.8]
// number of claws (0 = default of the size)
claws = 0; // [0, 3, 4, 5, 6, 8, 10, 12]

/* [Advanced] */
// extra radial squeeze of the seal at the smallest cable
squeeze = 0.4; // [0:0.05:1]
// wall hole = thread diameter + this
hole_clearance = 0.5; // [0.2:0.1:1.5]
// flat gasket thickness
gasket_t = 1.5; // [0.8:0.1:3]
// thread facets per turn
thread_fn = 60; // [36, 48, 60, 90, 120]

/* [Hidden] */
cab = (cable_min > 0 && cable_max > 0) ? [cable_min, cable_max] : undef;
cl  = claws > 0 ? claws : undef;
cfg = cable_gland_cfg(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t);

// parts are placed in print orientation (standing on the build plate)

module args_part(p) {
    if (p == "body") translate([0, 0, cg(cfg, "L_e")])
        cable_gland_body(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, fn = thread_fn);
    else if (p == "cap") translate([0, 0, cg(cfg, "cap_h")]) rotate([180, 0, 0])
        cable_gland_cap(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, fn = thread_fn);
    else if (p == "seal") cable_gland_seal(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t);
    else if (p == "gasket") cable_gland_gasket(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t);
    else if (p == "locknut") cable_gland_locknut(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, fn = thread_fn);
    else if (p == "plug") cable_gland_plug(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, fn = thread_fn);
    else if (p == "thread_test") cable_gland_thread_test(size, clearance, fn = thread_fn);
}

if (part == "assembly")
    cable_gland_assembly(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, open = 0, fn = thread_fn);
else if (part == "exploded")
    cable_gland_assembly(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, explode = 12, fn = thread_fn);
else if (part == "section")
    difference() {
        cable_gland_assembly(size, cab, wall, clearance, cl, squeeze, hole_clearance, gasket_t, open = 0, fn = thread_fn);
        translate([-100, -200, -100]) cube([200, 200, 300]);
    }
else if (part == "info")
    cable_gland_info(size, cab, wall, clearance, cl);
else
    args_part(part);
