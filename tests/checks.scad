// Geometric self-checks. Each check renders an intersection that must be
// EMPTY ("Current top level object is empty." in the log), except the
// negative control "neg_locknut" which must NOT be empty.
// Run: tools/check.sh
use <../cable_gland.scad>

check = "cap_open";
size = "M20";
cable_min = 0;
cable_max = 0;
wall = 4;
clearance = 0.4;
fn = 60;

cab = (cable_min > 0) ? [cable_min, cable_max] : undef;
c = cable_gland_cfg(size = size, cable = cab, wall = wall, clearance = clearance);
P = cg(c, "P"); fh = cg(c, "fh"); gt = cg(c, "gasket_t");

module body() cable_gland_body(size, cab, wall, clearance, fn = fn);
module cap_at(s) cg_place(fh + s, P) cable_gland_cap(size, cab, wall, clearance, fn = fn);
module nut_at(w, cl = clearance)  // nut tight against a wall of thickness w
    cg_place(-gt - w - cg(c, "nut_h"), P)
        cable_gland_locknut(size, cab, wall, cl, fn = fn);
module seal(ribs = false)
    translate([0, 0, cg(c, "z_ledge")])
        cable_gland_seal(size, cab, wall, clearance, ribs = ribs);

if (check == "cap_open")            // threads + cone just before claw contact
    intersection() { body(); cap_at(cg(c, "s_contact") + 0.1); }
else if (check == "cap_closed_thread")  // closed cap: no contact below the claws
    intersection() {
        body(); cap_at(0);
        translate([0, 0, -50]) cylinder(r = 50, h = 50 + cg(c, "z_cl0"));
    }
else if (check == "locknut_wallmax")
    intersection() { body(); nut_at(wall); }
else if (check == "locknut_wall1")
    intersection() { body(); nut_at(1); }
else if (check == "seal_body")      // seal without its press-fit ribs
    intersection() { body(); seal(false); }
else if (check == "seal_cap_open")
    intersection() { seal(true); cap_at(cg(c, "s_contact") + 0.1); }
else if (check == "hole_wall")      // wall plate with library hole vs mounted gland
    intersection() {
        difference() {
            translate([-40, -40, -wall]) cube([80, 80, wall]);
            cable_gland_hole(size, wall);
        }
        translate([0, 0, gt]) body();
    }
else if (check == "thread_test")    // test stub vs nominal ring
    intersection() {
        cable_gland_test_stub(size, fn);
        cg_place(4.5, P) cable_gland_test_ring(size, clearance, 0, fn);
    }
else if (check == "neg_locknut")    // negative control: interference -> NOT empty
    intersection() { body(); nut_at(wall, -0.2); }
