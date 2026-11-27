#!/usr/bin/env bash
# Runs all geometric checks (CGAL, slow: a few minutes per check, run in parallel).
# Usage: tools/check.sh [size cable_min cable_max wall]...
set -u
cd "$(dirname "$0")/.."
OPENSCAD=${OPENSCAD:-"flatpak run org.openscad.OpenSCAD"}
mkdir -p build/checks
CHECKS="cap_open cap_closed_thread locknut_wallmax locknut_wall1 seal_body seal_cap_open hole_wall thread_test neg_locknut"
CONFIGS=${*:-"M16:5:6.5:4 M20:6.5:9:4"}
for cfg in $CONFIGS; do
  IFS=: read -r size cmin cmax wall <<<"$cfg"
  for ch in $CHECKS; do
    out="build/checks/${size}_${cmin}-${cmax}_${ch}"
    $OPENSCAD -D "check=\"$ch\"" -D "size=\"$size\"" -D "cable_min=$cmin" \
      -D "cable_max=$cmax" -D "wall=$wall" -o "$out.stl" tests/checks.scad >"$out.log" 2>&1 &
  done
done
wait
fail=0
for cfg in $CONFIGS; do
  IFS=: read -r size cmin cmax wall <<<"$cfg"
  for ch in $CHECKS; do
    log="build/checks/${size}_${cmin}-${cmax}_${ch}.log"
    if grep -q "Current top level object is empty" "$log"; then empty=1; else empty=0; fi
    if grep -q -E "ERROR|Assertion" "$log"; then res="ERROR"; fail=1
    elif [ "$ch" = neg_locknut ]; then
      if [ $empty = 0 ]; then res="PASS (not empty, as expected)"; else res="FAIL"; fail=1; fi
    else
      if [ $empty = 1 ]; then res="PASS (empty)"; else res="FAIL (overlap)"; fail=1; fi
    fi
    printf "%-4s %-9s %-18s %s\n" "$size" "$cmin-$cmax" "$ch" "$res"
  done
done
exit $fail
