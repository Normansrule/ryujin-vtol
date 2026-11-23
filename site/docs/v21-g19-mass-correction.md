# V21 G19: the thin printed parts, counted at their real volume

**Status: ESTIMATE. The CAD and the mass ledger changed. Nothing printed or weighed. Not flight-ready.**

```
/path/to/cad-venv/bin/python tools/v21/g5.py   # rebuild the mini (CAD venv), about 1.5 min
python3 tools/v21/g14.py --refresh-ledger      # (CAD venv) the ledger from the new G5
python3 tools/v21/g14.py                       # 1 FAIL, 11 FLAG, 18 PASS
python3 -m pytest tests/v21 -q                 # 83 tests + 1 expected fail
```

**Result: the mini is 2,019.8 g, and lift T/W is 1.881. The 1.9 gate now FAILS.**
- The G5 sizing gate fails.
- G14 fails it too: P(T/W ≥ 1.9) = 44 %, and a fan must make 1,037 g at P90.
- Every other G5 gate and CAD check still passes: 79 parts, no collisions, all pieces watertight and on the plate.

## What was wrong

The sizing gives every printed part an areal mass meant for thin skins (layer density × wetted area). That is right
for the wings, fuselage and hull, which are LW-ASA shells. It is wrong for two kinds of thin part, which print solid:
- the louvre and exit-vane slats, drawn as 1.2 mm plates;
- the fan-pod liners, drawn with a 1.5 mm wall.

These parts were counted far lighter than their volume.

## What G19 changes

- **Counted at their drawn volume** (`sizing.mass_items`, `GEO.SOLID_PARTS`; `g5.g5_mass_items`):
  - the slats are LW-ASA at 0.65 g/cm³ (the chosen skin material, ESTIMATE);
  - the liners are PETG at 1.27 g/cm³.
- **Thinned to two 0.4 mm perimeters:**
  - slats 1.2 → 0.8 mm (`GEO.SLAT_T`);
  - liner wall 1.5 → 0.8 mm (`g5.POD_T`). The duct bore follows, and the fit and the tip gap still pass (worst case
    1.05 mm).

| Parts | Ledger before | Solid as drawn (1.2 / 1.5 mm) | G19 (0.8 mm, solid) |
|---|---|---|---|
| 8 louvre and vane sets (LW-ASA) | 68.0 g | about 113 g | 75.3 g |
| 4 pod liners (PETG) | 38.6 g | 89.6 g | 51.6 g |
| **Change** | | **about +96 g** | **+20.5 g** |

**Correction to my earlier message:** it put the slats at 221 g "as drawn". That used PETG density, but the slats
are LW-ASA, so the right figure is about 113 g.

## What it means

| | Mass | Lift T/W |
|---|---|---|
| G18 | 1,999.3 g | 1.901 |
| G19 | 2,019.8 g | **1.881** |
| G19 + the G18 hatch seal | 2,041.6 g | 1.861 |

To pass the 1.9 gate, about **20 g** must be found. With the hatch seal, it is about **42 g**. That search is the
next round. Both thinnings are new risks, now a FLAG: a 145 mm slat 0.8 mm thick may flutter or sag, and a thin liner
may not hold round out of its bore.

## Tests that replace these numbers

- Print one vane set and one pod liner, and weigh them into `config/v21_part_masses.json`.
- Run the vanes on the stand at full lift power, and watch for flutter.
- Check that the liner is round to 0.2 mm in its bore.
