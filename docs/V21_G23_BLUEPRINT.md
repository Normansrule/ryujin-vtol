# V21 G23: blueprint sheets of the whole mini

**Status: ESTIMATE. Drawings generated from the CAD and the analysis files. Nothing printed, weighed or flown. Not
flight-ready, not waterproof.**

```
/path/to/cad-venv/bin/python tools/v21/g23_blueprint.py   # both sheets, about 45 s (needs trimesh + shapely)
python3 tools/v21/g17.py                                  # the setup sheet, now measured from the nose tip
python3 -m pytest tests/v21 -q                            # 90 tests + 1 expected fail
```

## The sheets

Light line work on blueprint blue, 1600 × 1000, in `docs/blueprint/`. Nothing on them is drawn by hand.

**Sheet 1, general arrangement** (`V21_BLUEPRINT_GA.svg`)

![General arrangement](blueprint/V21_BLUEPRINT_GA.svg)

- Top, side and front views. Every outline is the silhouette of a part's CAD mesh from `site/models/raw/v21_mini.glb`.
  Outer surfaces are solid; internal parts (systems, payload, structure, hardware, the ducts, the seal, the ballast
  cup) are dashed.
- 14 numbered systems with leaders to each part's centroid, and a legend whose numbers come from
  `analysis/v21_g5.json` and `analysis/v21_g14.json`.
- The CG target, the four lift-fan centres, the waterline at rest, and the overall dimensions:
  1,223 mm long, 1,000 mm span, 317 mm high (the fins up).
- A title block with the mass, T/W, CG, the G14 counts and the status line.

**Sheet 2, systems schematic** (`V21_BLUEPRINT_SYSTEMS.svg`)

![Systems schematic](blueprint/V21_BLUEPRINT_SYSTEMS.svg)

- Power (heavy lines): the pack, the total-current sensor, the star junction, the 4-in-1 lift ESC, the 60 A EDF ESC,
  the FC power branch and the isolated servo UBEC.
- Signal (thin lines): the flight controller's S1 to S12 outputs, its serial ports and its ADC pads. These are read
  from `config/ardupilot/ryujin_v21_mini_BENCH_ONLY.param`, so the sheet follows the param file. A test fails if the
  committed sheet goes stale.
- The sealed-body boundary, and the peripherals outside it.

The blueprint.io page was only a style reference. Nothing was taken from it, and no account there is needed.

## Bug found while drawing: the setup sheet's datum

The setup sheet said "CG target **346 mm** behind the nose tip" and "pack 126 mm behind the nose". Those are **model
x** values. Since the G7 nose stretch, model x 0 sits **50 mm aft of the nose tip**: the nose piece's STL starts at
x −50. Anyone measuring from the tip would have balanced the aircraft 50 mm forward of the fan centre, far outside the
3 mm gate.

The sheet now reads:

| | Before | G23 |
|---|---|---|
| CG target | 346 mm behind the nose tip | **396 mm behind the nose tip** (model x 346) |
| Pack centre | 126 mm behind the nose | **176 mm behind the nose tip** (model x 126) |
| Neutral point, ballast cup | bare mm | labelled model x |

`g17.nose_tip_x_mm()` reads the tip from `cad/v21/mini/stl/fuselage_p6.stl`, and a test checks −50 mm and the sheet's
wording. The hang check was never affected: it uses the aft float struts, which sit on the CG line.

## Unchanged

No CAD or sizing change: 1,989.9 g, lift T/W 1.910, CG +0.4 mm, G14 0 FAIL, 12 FLAG, 19 PASS, G17 3 PASS, G18 4 PASS.
The FLAGs are the same 12 as G22.

## Not in CI

The GA sheet needs the CAD venv, so CI does not redraw it. Re-run `g23_blueprint.py` after any G5 rebuild. The systems
sheet is checked by `tests/v21/test_g23.py` with the standard library.
