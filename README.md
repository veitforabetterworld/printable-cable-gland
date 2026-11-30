# printable-cable-gland

A parametric, 3D-printable, watertight-by-design cable gland written in Python
with [build123d](https://github.com/gumyr/build123d) — and a small **library**
that gives enclosure designs the matching wall hole (or threaded hole), the key
dimensions and a placeholder of the mounted gland for collision checks.

All parts are exact B-rep solids (true cylinders, cones and helical thread
surfaces, no faceting) and are exported as **STEP**.

![Section view, M20 for 6.5–9 mm cables in a 3 mm wall](images/section_M20.png)

*Section of the M20 / 6.5–9 mm preset in a 3 mm wall, 9 mm cable, cap screwed on to the point where the cone touches the claws (another ~2.9 mm of travel closes them).*

| Exploded view (M20) | Print set (M20) |
|---|---|
| ![exploded](images/exploded_M20.png) | ![parts](images/print_parts_M20.png) |

## Parts

| Part | Material | What it does |
|---|---|---|
| `body` | PETG / ASA | hex flange, entry thread through the wall, cap thread, slotted claws, seal pocket |
| `cap` | PETG / ASA | dome nut; its internal 30° cone pushes the claws onto the seal |
| `seal` | TPU 95A | sleeve with 3 inner sealing lips and 2 outer press-fit ribs |
| `gasket` | TPU 95A | 1.5 mm flat gasket between flange and housing wall |
| `locknut` | PETG / ASA | hex lock nut on the inside of the wall |
| `plug` | PETG / ASA | blind plug for unused holes (uses gasket + lock nut) |
| `thread_test` | PETG / ASA | threaded stub + 3 rings (clearance −0.1 / nominal / +0.1, marked with 1/2/3 notches) |

Sealing paths: cable ↔ sleeve (lips, radially clamped by the claws),
sleeve ↔ body (press-fit ribs in the unslotted part of the pocket),
flange ↔ wall (flat gasket). The body itself is one solid piece; there is no
load-bearing thread in the housing wall — the wall only needs a plain hole.

The thread is a single-start right-hand metric-pitch thread (M×1.5) with
**45° flanks and flat crest and root** (depth 0.55 mm), built with
`bd_warehouse.thread.Thread`, so it prints without supports when the axis is
vertical. It is *not* meant to fit metal M20×1.5 nuts; printed parts are made
to fit each other.

## Ready-made STEP files

`step/<size>_<cable min>-<cable max>/<part>.step` contains one complete set per
preset, in print orientation, all designed for housing walls up to **4 mm**:

| Preset | Cable Ø | Wall hole | Flange / cap AF | Lock nut AF × h | Sticks out (outside / inside @4 mm wall) |
|---|---|---|---|---|---|
| `M12_3-4.5` | 3–4.5 mm | 12.5 mm | 16 mm | 16 × 4 mm | 20.5 / 5.5 mm |
| `M16_5-6.5` | 5–6.5 mm | 16.5 mm | 20 mm | 20 × 4.5 mm | 21.7 / 5.5 mm |
| `M20_6.5-9` | 6.5–9 mm | 20.5 mm | 24 mm | 24 × 5 mm | 25.5 / 6.5 mm |
| `M25_9-12` | 9–12 mm | 25.5 mm | 30 mm | 30 × 5.5 mm | 28.5 / 6.5 mm |

Across-corners of the hexes = AF / cos 30° (e.g. 27.7 mm for AF 24).
Usable wall thickness: 0.8 mm up to the design value `wall` (thinner walls
just let more thread stick out inside). For other cables export the set again
with your own range — one sleeve covers about 1.5–3 mm of cable diameter.
PrusaSlicer, OrcaSlicer and Bambu Studio import STEP directly.

## Export / parameters

Requires Python ≥ 3.10, `build123d` and `bd_warehouse`
(`pip install build123d bd_warehouse`).

```sh
python3 cable_gland.py                                  # all presets -> step/<preset>/<part>.step (~30 s on 16 cores)
python3 cable_gland.py --size M16 --cable 5 7 --wall 3  # one set -> step/M16_5-7/
python3 cable_gland.py --size M20 --parts body cap --out /tmp/gland
python3 cable_gland.py --size M20 --info                # print all derived dimensions
```

| Option | Default | Meaning |
|---|---|---|
| `--size` | all presets | `M12`, `M16`, `M20`, `M25`, `M32` (all ×1.5) |
| `--cable MIN MAX` | size default | cable range of the seal |
| `--wall` | 4 | maximum housing wall thickness (sets entry thread length) |
| `--clearance` | 0.4 | diametral thread clearance (0.3–0.5 for FDM; check with `thread_test`) |
| `--claws` | size default | number of claws (4/6/8) |
| `--squeeze` | 0.4 | extra radial seal squeeze at the smallest cable |
| `--hole-clearance` | 0.5 | wall hole = thread Ø + this |
| `--gasket-t` | 1.5 | flat gasket thickness |
| `--parts` | all | any of `body cap seal gasket locknut plug thread_test` |
| `--out` | `step/<size>_<min>-<max>` | output directory |

Max. cable per size with default walls (`cable_max()`):
M12 5.5 mm, M16 8.5 mm, M20 12.4 mm, M25 16 mm, M32 22.2 mm.
All other dimensions (claw length, cone, cap height, slot width …) are derived;
`cfg()` / `--info` lists all of them.

## Use as a library in your enclosure

Clone (or add as git submodule) next to your project:

```sh
git submodule add https://github.com/veitforabetterworld/printable-cable-gland.git
```

```python
import sys; sys.path.insert(0, "printable-cable-gland")
from build123d import *
import cable_gland as cg

wall = 3
front = Box(80, 3, 40, align=(Align.MIN,) * 3)            # front wall, outside at y = 0
at = Location((40, 0, 20), (90, 0, 0))                     # gland frame: z = 0 outer surface, +z outward
front -= at * cg.hole("M20", wall)
# collision check against your PCB: must be None (empty)
print(my_pcb & (at * cg.envelope("M20", side="inside", wall_actual=wall, wrench=2)))
```

For a thick wall you can also cut a threaded hole and drop the lock nut:
`wall_part - bore(cg.thread_bore_d("M20")) + cg.internal_thread("M20", length)`
(ridges for z = 0 … length, same profile and phase as the gland's own threads).

Mounting frame for `hole`, `envelope`, `mounted`: **z = 0 is the outer wall
surface, +z points outward**, the wall occupies `-wall … 0`. See
[`examples/enclosure_example.py`](examples/enclosure_example.py).

### Functions

| Function | Returns |
|---|---|
| `hole_d(size, hole_clearance=0.5)` | wall hole Ø |
| `flange_af(size)` / `flange_d(size)` | flange (= cap) hex across flats / corners |
| `nut_af(size)` / `nut_d(size)` / `nut_h(size)` | lock nut across flats / corners / height |
| `inside_depth(size, wall=4, cable)` | protrusion inside, from the inner wall surface |
| `outside_height(size, cable, wall=4, clearance, open=False)` | height outside, from outer wall surface (gasket + flange + cap) |
| `wall_range(size, wall=4)` | usable wall thickness `[min, max]` |
| `spacing(size)` | minimum centre distance of two glands (hex corners + 2 mm) |
| `cable_range(size)` / `cable_max(size)` / `sizes()` | default cable range / largest possible cable / size names |
| `cfg(size, cable, wall, clearance, claws, …)` | all derived dimensions as a dict |
| `thread_bore_d(size, clearance=0.4)` | bore Ø for `internal_thread()` (= D + clearance) |

### Shapes (build123d `Part` / `Compound`)

| Function | Purpose |
|---|---|
| `hole(size, wall=4, hole_clearance=0.5, flat=0)` | cutter for the wall hole (z −wall−1 … +1); `flat > 0` adds an anti-rotation flat |
| `internal_thread(size, length, clearance=0.4)` | internal thread ridges z = 0 … length, to fuse into a bore of `thread_bore_d()` |
| `envelope(size, side="both", wall_actual, wrench=0, cable_stub=0, open=True)` | simple solids for collision / space checks (`"inside"`, `"outside"`, `"both"`) |
| `mounted(size, wall_actual, open=0, cable, wall=4, …)` | the real parts (body, cap, seal, gasket, lock nut) in mounted position |
| `assembly(size, …, open, explode, nut_at)` | the same in gland frame (z = 0 flange underside) |
| `body / cap / seal / gasket / locknut / plug / thread_test(size, cable, wall, clearance, claws, …)` | individual parts in print orientation (`print_pose=False`: gland frame) |
| `place(part, z)` | screw a threaded part along the axis (keeps the thread phase) |

## Printing

* **Body, cap, lock nut, plug, thread test:** PETG (or ASA outdoors), thread
  axis vertical as exported, 0.12–0.16 mm layers, ≥ 4 perimeters, 40 %+ infill,
  no supports. Print `thread_test` first; pick the ring that turns smoothly
  without play and set `clearance` accordingly (ring 1 = −0.1, 2 = nominal, 3 = +0.1).
* **Seal sleeve and gasket:** TPU 95A, 100 % infill, 15–25 mm/s, no retraction
  tricks needed. Print one sleeve per cable group.
* Elephant-foot compensation on for the threaded parts helps the first turn.

## Assembly

1. Drill/print the wall hole (`hole_d`, e.g. 20.5 mm for M20).
2. Slide the TPU gasket over the entry thread, put the body through the wall
   from outside, tighten the lock nut from inside (hand-tight + ¼ turn with a wrench).
3. Push the TPU sleeve into the pocket until it sits on the ledge (ribs are a
   press fit), feed the cable through cap and sleeve.
4. Screw the cap on until it stops; the cone closes the claws and the cap top
   presses the sleeve. Do not over-tighten printed threads.

## Watertightness — please read

There are **no measured IP ratings** for this design (nor for the printed
glands it was inspired by). The geometry is made to seal, but layer adhesion,
porosity of the print, TPU hardness and the actual cable decide the result.
Test every new combination yourself: water spray from all sides for several
minutes, then submerge the closed housing with a tissue inside. Print walls
dense (≥ 4 perimeters), consider a coat of epoxy/varnish on PETG parts for
long-term outdoor use, and keep the gland pointing down where possible.

## Self-checks

`python3 tests/test_cable_gland.py` (or `python3 -m pytest tests`) builds every
preset and checks, with exact B-rep booleans (overlap volume, must be < 1 mm³):

* every part is a valid solid standing on z = 0, volumes within ±5 % of the former OpenSCAD release;
* lock nut on the body thread against a 4 mm and a 1 mm wall;
* cap on the body just before claw contact, and fully closed below the claws;
* sleeve (without press-fit ribs) in the body pocket;
* body in a housing wall threaded with `internal_thread()`;
* negative controls: nut, cap and housing thread turned by half a turn
  (half a pitch out of phase) must overlap (8–36 mm³ measured), proving the checks detect collisions.

All checks pass for the four presets (measured overlap 0.000 mm³; ~80 s on 16 cores).

## Credits and inspiration

* All code in this repository is original and MIT licensed. Threads are made
  with [bd_warehouse](https://github.com/gumyr/bd_warehouse) (Apache-2.0),
  geometry with [build123d](https://github.com/gumyr/build123d) (Apache-2.0).
* Concept inspiration (no code copied):
  [Kylevdm/cableglandscad](https://github.com/Kylevdm/cableglandscad)
  (claws + dome nut with cone, lock nut, thread test piece, EN 60423 size
  range) and [NickLD/split-cable-gland](https://github.com/NickLD/split-cable-gland)
  (CC BY 4.0, a remix of zuberio's design; idea of a support-free 45° thread).
  The two-material sealing principle (PETG body, TPU sleeve and flat gasket)
  is common practice, e.g. DerGary's gland on MakerWorld.

## Deutsch (Kurzfassung)

Parametrische, druckbare Kabelverschraubung in Python/build123d (STEP-Export)
mit TPU-Dichthülse, TPU-Flachdichtung, Gegenmutter, Blindstopfen und
Gewinde-Testprobe. Größen M12–M32 × 1,5, Kabelbereich, Wandstärke,
Gewindespiel und Krallenzahl sind einstellbar
(`python3 cable_gland.py --size M20 --cable 6.5 9`). Fertige STEP-Sätze für
M12 (3–4,5 mm), M16 (5–6,5 mm), M20 (6,5–9 mm) und M25 (9–12 mm) liegen in `step/`.
Für eigene Gehäuse: `import cable_gland as cg`, `cg.hole("M20", wand)` abziehen;
`cg.envelope()` liefert einen Platzhalter für Kollisionsprüfungen,
`cg.internal_thread()` ein Innengewinde für dicke Wände.
Drucken: Körper/Mutter/Kappe aus PETG/ASA stehend, 0,12–0,16 mm Schicht,
≥ 4 Wände; Hülse und Dichtung aus TPU 95A mit 100 % Füllung. Zuerst die
Gewinde-Testprobe drucken und `clearance` anpassen.
**Dichtigkeit ist nicht gemessen** — bitte selbst prüfen (beregnen,
eintauchen, Taschentuch im Gehäuse).

## License

MIT, see [LICENSE](LICENSE). © veitforabetterworld
