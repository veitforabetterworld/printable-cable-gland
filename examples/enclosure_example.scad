// Example: using printable-cable-gland as a library in an enclosure design.
// Put this repository next to your project (or into an OpenSCAD library
// folder) and reference it with use <...>.
use <../cable_gland.scad>   // in your project: use <printable-cable-gland/cable_gland.scad>

show_glands = true;   // show mounted glands (for visual collision checks)
show_collision = false; // render only the overlap of the glands with the PCB

wall  = 3;           // enclosure wall thickness (must be <= gland "wall" = 4)
box   = [90, 60, 40];
pcb_z = 6;           // PCB position inside the box

sizes = ["M16", "M20"];
// place glands on the front wall (y = 0), centres spaced by the library
spacing = cable_gland_spacing("M20");
pos = [[box[0] / 2 - spacing / 2, 20], [box[0] / 2 + spacing / 2, 20]];

echo(str("M20 hole ", cable_gland_hole_d("M20"), " mm, flange AF ",
         cable_gland_flange_af("M20"), ", nut AF ", cable_gland_nut_af("M20"),
         ", sticks in ", cable_gland_inside_depth("M20", 4), " mm (from inner wall)"));

// transform: gland frame (z = outer wall surface, +z outward) -> front wall
module at_front_wall(p) translate([p[0], 0, p[1]]) rotate([90, 0, 0]) children();

module enclosure() difference() {
    cube(box);
    translate([wall, wall, wall]) cube(box - [2 * wall, 2 * wall, 0]);
    for (i = [0 : len(sizes) - 1])
        at_front_wall(pos[i]) cable_gland_hole(sizes[i], wall);
}

module pcb() translate([wall + 2, wall + 12, pcb_z]) cube([box[0] - 2 * wall - 4, 40, 1.6]);

if (show_collision) {
    // must be empty -> "Current top level object is empty."
    intersection() {
        pcb();
        for (i = [0 : len(sizes) - 1])
            at_front_wall(pos[i]) cable_gland_envelope(sizes[i], wall, side = "inside", wrench = 2);
    }
} else {
    color("Wheat") enclosure();
    color("Green") pcb();
    if (show_glands) for (i = [0 : len(sizes) - 1])
        at_front_wall(pos[i]) cable_gland_envelope(sizes[i], wall);
}
