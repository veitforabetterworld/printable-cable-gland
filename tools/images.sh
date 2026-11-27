#!/usr/bin/env bash
# Renders the README images for the M20 6.5-9 preset (run tools/build.sh first).
set -eu
cd "$(dirname "$0")/.."
OPENSCAD=${OPENSCAD:-"flatpak run org.openscad.OpenSCAD"}
mkdir -p build/sec images
for m in body cap seal gasket nut wall cable; do
  $OPENSCAD -D "mode=\"sec_$m\"" -o "build/sec/$m.stl" tools/images.scad >"build/sec/$m.log" 2>&1 &
done
wait
R="flatpak run --socket=x11 --env=DISPLAY=${DISPLAY:-:0} org.openscad.OpenSCAD --imgsize=1200,1000 --autocenter --viewall --colorscheme=Tomorrow"
$R --camera=0,0,0,75,0,10,0 -D 'mode="scene_section"' -o images/section_M20.png tools/images.scad
$R --camera=0,0,0,70,0,30,0 -D 'mode="scene_exploded"' -o images/exploded_M20.png tools/images.scad
$R --camera=0,0,0,50,0,20,0 -D 'mode="scene_parts"' -o images/print_parts_M20.png tools/images.scad
