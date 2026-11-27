#!/usr/bin/env bash
# Exports the STL presets and README images (CGAL, takes a while; jobs run in parallel).
set -eu
cd "$(dirname "$0")/.."
OPENSCAD=${OPENSCAD:-"flatpak run org.openscad.OpenSCAD"}
PRESETS=${PRESETS:-"M12:3:4.5:4 M16:5:6.5:4 M20:6.5:9:4 M25:9:12:4"}
PARTS="body cap seal gasket locknut plug thread_test"
mkdir -p stl build
for p in $PRESETS; do
  IFS=: read -r size cmin cmax wall <<<"$p"
  dir="stl/${size}_${cmin}-${cmax}"
  mkdir -p "$dir"
  for part in $PARTS; do
    name=$part
    case $part in seal|gasket) name="${part}_tpu";; esac
    [ "$part" = thread_test ] && name="thread_test_${size}"
    $OPENSCAD -D "part=\"$part\"" -D "size=\"$size\"" -D "cable_min=$cmin" -D "cable_max=$cmax" \
      -D "wall=$wall" -o "$dir/$name.stl" cable_gland_print.scad >"build/${size}_${name}.log" 2>&1 &
  done
done
wait
grep -l -E "ERROR|WARNING" build/*.log || true
python3 "$(dirname "$0")/stl2bin.py" $(find stl -name "*.stl")
