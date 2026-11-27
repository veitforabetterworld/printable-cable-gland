// Helper for README images (offscreen OpenSCAD has no OpenCSG, so cut views
// are exported with CGAL first and then imported into a coloured scene).
use <../cable_gland.scad>

mode = "scene_exploded";
size = "M20";
cable = [6.5, 9];
wall = 4;          // wall the gland is designed for
w = 3;             // wall thickness shown in the section
stl = "../stl/M20_6.5-9";
sec = "../build/sec";

c = cable_gland_cfg(size = size, cable = cable, wall = wall);
P = cg(c, "P"); fh = cg(c, "fh"); gt = cg(c, "gasket_t");
s = cg(c, "s_contact");

module half() difference() { children(); translate([-100, -200, -100]) cube([200, 200, 300]); }
module m_body()   translate([0, 0, gt]) cable_gland_body(size, cable, wall);
module m_cap()    translate([0, 0, gt]) cg_place(fh + s, P) cable_gland_cap(size, cable, wall);
module m_seal()   translate([0, 0, gt + cg(c, "z_ledge")]) cable_gland_seal(size, cable, wall);
module m_gasket() cable_gland_gasket(size, cable, wall);
module m_nut()    translate([0, 0, gt]) cg_place(-gt - w - cg(c, "nut_h"), P) cable_gland_locknut(size, cable, wall);
module m_wall()   difference() {
    translate([-22, -22, -w]) cube([44, 44, w]);
    cable_gland_hole(size, w);
}
module m_cable()  translate([0, 0, -25]) cylinder(d = cable[1], h = 75, $fn = 48);

if (mode == "sec_body") half() m_body();
else if (mode == "sec_cap") half() m_cap();
else if (mode == "sec_seal") half() m_seal();
else if (mode == "sec_gasket") half() m_gasket();
else if (mode == "sec_nut") half() m_nut();
else if (mode == "sec_wall") half() m_wall();
else if (mode == "sec_cable") half() m_cable();
else if (mode == "scene_section") {
    color("SteelBlue") import(str(sec, "/body.stl"));
    color("SkyBlue") import(str(sec, "/cap.stl"));
    color("OrangeRed") import(str(sec, "/seal.stl"));
    color("Orange") import(str(sec, "/gasket.stl"));
    color("SlateGray") import(str(sec, "/nut.stl"));
    color("BurlyWood") import(str(sec, "/wall.stl"));
    color("DimGray", 0.9) import(str(sec, "/cable.stl"));
}
else if (mode == "scene_exploded") {
    e = 12;
    color("SteelBlue") translate([0, 0, -cg(c, "L_e")]) import(str(stl, "/body.stl"));
    color("OrangeRed") translate([0, 0, cg(c, "z_tip") + e]) import(str(stl, "/seal_tpu.stl"));
    // cap is printed upside down -> flip back
    color("SkyBlue") translate([0, 0, cg(c, "z_tip") + cg(c, "seal_len") + 2 * e + cg(c, "cap_h")])
        rotate([180, 0, 0]) import(str(stl, "/cap.stl"));
    color("Orange") translate([0, 0, -gt - 0.6 * e]) import(str(stl, "/gasket_tpu.stl"));
    color("SlateGray") translate([0, 0, -gt - wall - cg(c, "nut_h") - e]) import(str(stl, "/locknut.stl"));
}
else if (mode == "scene_parts") {
    // print layout of one set
    color("SteelBlue") import(str(stl, "/body.stl"));
    color("SkyBlue") translate([32, 0, 0]) import(str(stl, "/cap.stl"));
    color("SlateGray") translate([64, 0, 0]) import(str(stl, "/locknut.stl"));
    color("OrangeRed") translate([0, -32, 0]) import(str(stl, "/seal_tpu.stl"));
    color("Orange") translate([32, -32, 0]) import(str(stl, "/gasket_tpu.stl"));
    color("SteelBlue") translate([64, -32, 0]) import(str(stl, "/plug.stl"));
}
