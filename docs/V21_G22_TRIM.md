# V21 G22: CG trim now that the pack cannot slide

**Status: ESTIMATE. The CAD, the ledger, G14 and the setup sheet changed. Nothing printed, weighed, hung or flown.
Not flight-ready, not waterproof.**

```
/path/to/cad-venv/bin/python tools/v21/g5.py   # rebuild the mini (CAD venv), about 2 min
python3 tools/v21/g14.py --refresh-ledger      # (CAD venv) the ledger from the new G5
python3 tools/v21/g14.py                       # 0 FAIL, 12 FLAG, 19 PASS
python3 tools/v21/g17.py                       # 0 FAIL, 0 FLAG, 3 PASS, and the setup sheet
python3 -m pytest tests/v21 -q                 # 85 tests + 1 expected fail
```

## Why

Since G21 the pack sits at its forward limit (the hatch seal band) inside a hatch cut round it, so it cannot slide.
But the G14 Monte Carlo over the unweighed ledger puts the real CG anywhere from about **16 mm forward to 16 mm aft**
of the model (P5 to P95, ESTIMATE). Something has to take that up.

## What G22 adds

1. **A nose ballast cup** (`nose_ballast_cup`, `g5.NOSE_POCKET`): a printed solid-PETG stepped cup on the nose axis,
   closed at the tip and open aft into the hatch bay.
   - Cavity 16.8 cm³ (Ø16 mm from x −12 to 0 mm, then Ø24 mm to x 32 mm), centre at x 13 mm.
   - At 6.5 g/cm³ for lead shot set in epoxy (ESTIMATE, UNCONFIRMED), that holds about **109 g**.
   - It weighs 4.3 g empty and sits at least 2.4 mm inside the outer surface, so 1.2 mm under the skin.
   - Fill it through the hatch, then glue on a cap.
   - It handles an aft CG, the side the pack can no longer reach.
2. **The nose piece is printed last.** `fuselage_p6` (x −50 to 232.5 mm) holds the whole hatch and pack bay. Weigh
   every other part into `config/v21_part_masses.json`, re-run G5, and print the nose with its hatch cut where the
   weighed CG puts the pack. The pack can then go up to **19.8 mm further aft** before the hatch comes within 5 mm of
   the joint. The fit with the seal band was checked at +10, +20 and +30 mm. This handles a forward CG, and it costs
   no mass.
3. **G14 trims every Monte Carlo case** to within 1 mm of the fan centre (`g14.trim_ballast`). The sampled CG is also
   now measured from the fan centre; before, it was measured from the model CG, which sits 0.4 mm off it.
4. **The setup sheet** gives nose-cup grams per degree of nose-up hang (about 6.0 g per mm), and the pack shift for
   the nose-piece re-cut when the nose hangs down. `g17.py --tilt` says the same.

## Results

| | G21 | G22 |
|---|---|---|
| Mass | 1,985.6 g | 1,989.9 g (+4.3 g cup) |
| Lift T/W (gate 1.9) | 1.914 | 1.910 |
| CG from the fan centre (gate 3 mm) | +1.2 mm | +0.4 mm (the cup's own mass) |
| CAD | 81 parts | 82 parts, no collisions, all 62 print pieces watertight and on the plate |

G14 trim finding: **FLAG**.

| Case | Result |
|---|---|
| Aft CG, nose ballast P50 / P90 / P95 | 0 / 69 / 90 g; the 109 g cup holds it in 98 % of cases |
| Forward CG beyond the 20 mm of pack room | tail ballast needed in **23 %** of cases, P95 27 g. No tail pocket is drawn |
| P(T/W ≥ 1.9) after trim | 52 % (54 % before trim: ballast costs T/W) |

## What it means

- The trim now has a designed path for an aft CG, and a zero-mass path for most forward cases.
- The FLAG stays for two reasons:
  - about a quarter of cases would still need tail ballast;
  - the ballast costs T/W, which is already only 54 % likely to pass.
- Both come from the same thing: about 1.99 kg of parts that have not been weighed. **The weigh-in is the next real
  step.** Each weighed part narrows the CG spread and the T/W spread together.

## Tests that replace these numbers

- Weigh every printed and bought part into `config/v21_part_masses.json` before printing the nose piece.
- Fill a test cup with shot and epoxy, and weigh it, to replace the 6.5 g/cm³.
- Hang check (setup sheet) with everything fitted; top up the cup to level.
