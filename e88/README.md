# E88 airframe

A replacement airframe for the **E88 Pro** quadcopter — the aircraft the
[ground station](https://github.com/AmanTugolbekov/Hyperion_drone_controller_app)
and the [protocol work](https://github.com/AmanTugolbekov/Hyperion/blob/main/docs/PROTOCOL.md)
are built against. It reuses the donor's motors, propellers, camera, board and
battery; everything structural is printed.

Unlike the earlier [X101 frame](../frame/), **every dimension here was measured
with calipers on the actual aircraft.** No placeholders.

![Assembled](img/render_assembly_iso.png)

## How it goes together

The body is **two halves**. Everything drops into the lower half from above,
then the cover closes and clamps it all at once. Four M1.4 screws — the ones
that held the donor's folding arms — hold the halves together.

| Part | How it is held |
|---|---|
| Arms (4, identical) | Drop into sockets from above. Shoulders at the root stop them pulling out sideways; the cover presses down on them. No screws of their own. |
| Camera | Stays in its own donor housing, sits in a cradle at the front, clamped by the cover. |
| Board | Foam double-sided tape onto two rails under the cover's ceiling — the usual way flight controllers are mounted, and the foam damps vibration. |
| Battery | Slides in from the rear onto ribs. Its latch tab passes up through a slot in the rear wall. A rubber band retains it. |
| Motor wires | Lie in an open channel along each arm — nothing to thread. |

![Exploded](img/render_exploded.png)

The aircraft stands on the flat bottom of the body; arms and motors clear the
table by 10 mm, so no landing legs are needed.

**The arms do not fold.** The donor's arms do, and the first version of this
frame tried to copy that. It could not be assembled — see
[Design history](#design-history). Rigid removable arms were chosen instead.

## Printing

Four plates in [`print/`](print/), each under 120 × 120 mm, already oriented
for the bed — **do not rotate or scale them in the slicer**.

| File | Contents | Profile |
|---|---|---|
| `1_calib.stl` | calibration plate: motor fit, screw holes, battery bay probe | `E88 calib` |
| `2_arms_x4.stl` | all four arms | `E88 arms` |
| `3_body_lower.stl` | lower half | `E88 body` |
| `4_body_upper.stl` | cover, ceiling-down | `E88 body` |

**Print `1_calib.stl` first.** Forty minutes tells you whether the motor and
screw fits are right before you spend plastic on the rest.

Cura profiles and a step-by-step guide are in [`cura/`](cura/). PLA, 0.4 mm
nozzle, **no supports on any part** — verified, not assumed.

Full build instructions, in Russian, including donor teardown and assembly:
[`BUILD_ru.md`](BUILD_ru.md).

## Regenerating the models

The geometry is a signed-distance field meshed with marching cubes, so it is
parametric the same way the X101 frame is: change a number, re-run.

```bash
pip install numpy scikit-image scipy pillow fast-simplification
python gen_stl.py      # parts + the four print plates
python check_print.py  # printability and assembly checks
python render.py       # the images in img/
```

Every dimension lives in [`params.scad`](params.scad) — nothing else needs
editing. (It is `.scad` syntax for historical reasons; `gen_stl.py` parses it.)

### check_print.py

The first version of this frame passed a watertightness check and still could
not be assembled. So the checker now tests the things that actually went wrong:

- each part is a single connected watertight solid;
- overhangs in the printed orientation, per part, against a budget;
- arms, cover, camera and battery do not intersect each other or the body;
- arms can be lowered into their sockets from above — nothing blocks the path;
- the battery can slide in from the rear with the cover on;
- contact surfaces measured to 0.01 mm: arms rest on their ledges, the cover
  preloads them by 0.14 mm, the camera cradle by 0.19 mm;
- propeller clearance to the body and between propellers.

It exits non-zero on any failure, so it is safe to run before a print.

`gen_stl.py` decimates the published plates by 90 % (mean deviation 0.005 mm).
A voxel mesh is hundreds of thousands of near-identical triangles; without this
the four plates are 127 MB instead of 13 MB. Without `fast-simplification`
installed the full-resolution mesh is written instead.

## Measured dimensions

Taken from the donor with calipers, 2026-12-11.

| | Measured | Used in the model |
|---|---|---|
| Motor spacing, across | 175 mm | motor axes at ±87.5 mm |
| Motor spacing, fore-aft | 136 mm | motor axes at ±68.0 mm |
| Motor barrel | Ø7.0 × 16.7 mm | bore 7.15, socket 17.2 deep |
| Propeller, tip to tip | 106.6 mm | clearance to body +7.9 mm |
| Arm pivot screw thread | 1.32 mm | M1.4 |
| Battery shell | 71.90 × 28.90 × 12.14 mm | bay 73.2 × 30.0 × 13.1 |
| Battery latch tab | 16.54 × 16.22 mm, 20 mm tall | slot 17.3 × 17.0 |
| Camera in its housing | 19.70 × 14.55 × 14.90 mm | cradle 20.4 × 15.2 |
| Central body | 120 × 55.5 × 47 mm | ours 118 × 56 × 31 |

Derived: arm 74.0 mm root to motor axis, 18.9° from the transverse axis;
overall 282 × 243 mm with propellers; body + 4 arms ≈ 40 g printed.

## Design history

**v0.3 was folding, and did not work.** The arms pivoted on vertical axes, as
on the donor. An assembly check found that it could not be built at all:

- the arm's arc slot could not be dropped onto its stop post under a closed
  fork cheek — there was no way to get the parts together;
- the arm intersected the fork at every angle of travel;
- folded, the front and rear arms on one side ran through each other;
- the board platform floated as a separate disconnected solid;
- the cover came out as three separate pieces.

None of this was visible to the old check, which only asked whether the mesh
was watertight. The lesson is in `check_print.py` above.

v0.4 is rigid. It is simpler, lighter, and stronger at the arm root — and it
loses folding, which a drone that carries a gripper does not need.

## Cardboard mock-up

[`cardboard/`](cardboard/) has a non-flying version for demonstrations: two
A4 sheets of 1:1 patterns for 5 mm binder's board, cut with a knife and
assembled with a glue gun. Eight parts, no printer. Motor positions match the
real aircraft, so it reads correctly in photos and on a table.

Instructions, in Russian: [`cardboard/ASSEMBLY_ru.md`](cardboard/ASSEMBLY_ru.md).

## Not verified

Nothing here has been printed or flown yet — the checks above are geometric.

- **Battery contact block not measured.** 8 mm is reserved ahead of the bay,
  full width. If the donor's block is longer the bay has to move.
- **Board not measured.** The rails are 3 mm wide with outer edges 25 mm apart
  and suit boards from 20 mm wide. A button or socket that must reach outside
  needs a window cut in the cover.
- **Battery retention** is a rubber band. How the donor's latch tab actually
  engages was never seen.
- **Arm root strength.** The arm is a U-channel with 1.6 mm walls. If it cracks,
  raise `arm_h` from 7.5 to 9 and print PETG.
- **Mass** is ~40 g by mesh volume, but thin walls print nearly solid, so expect
  closer to 50 g.
- The donor's front propellers sit 26 mm higher than the rear ones — that was
  needed for folding. Here all four are level.
