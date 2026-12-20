# Hyperion — hardware

Airframe, gripper and electronics for the [Hyperion](https://github.com/AmanTugolbekov/Hyperion)
smart drone.

> **Status: in progress.** Two airframes are in this repository. The current
> one is for the **E88 Pro** and is fully measured; the earlier X101 frame is
> kept for reference. The gripper mechanism is not designed yet.

---

## Airframes

The project started against an MJX X101 and moved to an **E88 Pro**, which is
the aircraft the ground station and the protocol work actually run on. Both
frames are kept.

| | [`e88/`](e88/) | [`frame/`](frame/) |
|---|---|---|
| Aircraft | E88 Pro | MJX X101 |
| Dimensions | measured with calipers on the donor | plausible placeholders, `[VERIFY]` |
| Arms | printed, rigid, removable | stock motor pods in sleeves |
| Status | **current** | earlier work, superseded |

### E88 frame — current

[`e88/`](e88/) is a two-part body with four printed arms. Every dimension was
measured on the donor aircraft rather than estimated, and the models come with
[`check_print.py`](e88/check_print.py), which verifies not only that the meshes
are sound but that the thing can actually be assembled — arms drop into their
sockets, the cover clamps them, the battery slides in. An earlier folding
version passed a watertightness check and turned out to be impossible to build;
that is why the assembly check exists.

Four print plates are in [`e88/print/`](e88/print/), Cura profiles in
[`e88/cura/`](e88/cura/). There is also a cardboard mock-up for demonstrations
in [`e88/cardboard/`](e88/cardboard/) — 1:1 patterns, no printer needed.

Details, measured dimensions and what is still unverified:
[`e88/README.md`](e88/README.md).

### X101 frame — earlier work

[`frame/x101_frame.py`](frame/x101_frame.py) is a **parametric** frame for the
MJX X101 quadcopter: a Python script that writes the STL files rather than a
model exported once from CAD. Change a dimension at the top, re-run it, and the
geometry regenerates.

```bash
python frame/x101_frame.py
# -> x101_frame_base.stl, x101_frame_cover.stl
```

Pre-generated models are in [`frame/`](frame/), but see the note on dimensions
below before printing them.

#### Design

The aircraft has to carry a gripper and whatever it picks up, so every gram
spent on the frame is a gram not available as payload. The design follows from
that:

- **Stiffness from geometry, not material.** Tall vertical webs in a T-beam
  arrangement carry the load; nothing is solid that does not need to be. A
  thicker plate would be heavier for the same rigidity.
- **Prints flat with zero supports.** Every surface sits on the bed, stands
  vertical, or forms the top of a feature. Support material costs print time,
  surface finish, and post-processing on a part that has none to spare.
- **Tuned for PETG on a 0.4 mm nozzle.** Wall thicknesses are integer multiples
  of the nozzle width, so the slicer fills them with perimeters alone at 0%
  infill — fully solid walls with no wasted plastic.
- **Reuses stock parts.** Motor modules, propellers and landing legs from the
  donor aircraft are kept, which keeps the rebuild cheap and the flight
  characteristics known.

#### Key dimensions

| | |
|---|---|
| Motor diagonal | 320 mm, shaft to opposite shaft |
| Deck | 72 × 92 mm, 1.6 mm plate |
| Web height on the arm | 12 mm — the load-bearing figure |
| Motor sleeve | 16 mm bore, 2 mm wall, 22 mm deep |
| Board mounting | M2, 26 × 34 mm hole spacing |

Parameters marked `[VERIFY]` in the script were never checked against a real
aircraft — the script says so itself. They are placeholders. This frame is kept
because its approach is sound and its design notes still apply, but the work
moved to the E88 before the X101 was measured, and these models should not be
printed as they stand.

## Gripper

Not designed yet. The requirements are known:

- Light enough that it does not eat the payload budget it exists to serve
- Grips a small object reliably without needing precise positioning
- Driven by a single servo on a command from the flight controller
- Reports whether something is actually held, so the pilot is not flying an
  empty gripper believing otherwise

## Electronics

Not chosen. The flight controller decision is coupled to the
[firmware](https://github.com/AmanTugolbekov/Hyperion_drone_firmware)
repository — an ESP32 for integrated Wi-Fi, or an STM32 with a separate radio
module for more control-loop headroom.

## Still to do

- Gripper mechanism and its mounting
- Bill of materials with sources and prices
- Wiring diagram
- Measure the battery contact block and the board, the two dimensions the E88
  frame still guesses
- Print the E88 frame, assemble it and fly it
