# Hyperion — hardware

Airframe, gripper and electronics for the [Hyperion](https://github.com/AmanTugolbekov/Hyperion)
smart drone.

> **Status: in progress.** The replacement airframe is designed and generates
> printable models. The gripper mechanism is not designed yet.

---

## Airframe

[`frame/x101_frame.py`](frame/x101_frame.py) is a **parametric** frame for the
MJX X101 quadcopter: a Python script that writes the STL files rather than a
model exported once from CAD. Change a dimension at the top, re-run it, and the
geometry regenerates.

```bash
python frame/x101_frame.py
# -> x101_frame_base.stl, x101_frame_cover.stl
```

Pre-generated models are in [`frame/`](frame/) for anyone who just wants to
print.

### Design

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

### Key dimensions

| | |
|---|---|
| Motor diagonal | 320 mm, shaft to opposite shaft |
| Deck | 72 × 92 mm, 1.6 mm plate |
| Web height on the arm | 12 mm — the load-bearing figure |
| Motor sleeve | 16 mm bore, 2 mm wall, 22 mm deep |
| Board mounting | M2, 26 × 34 mm hole spacing |

Parameters marked `[VERIFY]` in the script are taken from measurements of the
donor airframe and should be re-checked against the actual aircraft before a
long print.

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
- Verify the `[VERIFY]` dimensions against the donor aircraft
- Print, assemble and fly the frame
