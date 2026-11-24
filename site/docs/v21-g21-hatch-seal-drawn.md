# V21 G21: the nose-hatch seal drawn, with the pack moved aft

**Status: ESTIMATE. The CAD, the ledger and the setup sheet changed. Nothing printed, weighed or leak-tested. Not
flight-ready, not waterproof.**

```
/path/to/cad-venv/bin/python tools/v21/g5.py   # rebuild the mini (CAD venv), about 2 min
python3 tools/v21/g14.py --refresh-ledger      # (CAD venv) the ledger from the new G5
python3 tools/v21/g18.py                       # 0 FAIL, 0 FLAG, 4 PASS
python3 tools/v21/g17.py                       # 0 FAIL, 0 FLAG, 3 PASS, and the setup sheet
python3 tools/v21/g14.py                       # 0 FAIL, 12 FLAG, 19 PASS
python3 -m pytest tests/v21 -q                 # 83 tests + 1 expected fail
```

**Result: the G18 radial seal is drawn (`hatch_coaming`, `hatch_skirt`).**

| | G20 | G21 |
|---|---|---|
| Mass | 1,963.0 g | 1,985.6 g |
| Lift T/W (gate 1.9) | 1.936 | 1.914 |
| P(T/W ≥ 1.9) in G14 | 63 % | 54 % |
| Pack centre | 112.9 mm | 125.5 mm |
| CG from the fan centre (gate 3 mm) | 0.0 mm | +1.2 mm (aft) |
| Hatch | 154 mm long, 6 mm past the pack | 164 mm long, 11 mm past the pack |

- The CAD checks pass: 81 parts, no collisions, all 61 print pieces watertight and on the plate.
- The pack lifts out through the coaming with 0.97 mm to spare on top of the 1 mm clearance.

## What was wrong in G20

G20 refitted the pack with the seal band kept clear and found no fit. Part of that was a bug: the hatch ran only 6 mm
past each end of the pack, but the seal's band at each end reaches about 8 mm in from the skin, plus the 2.5 mm pack
clearance. So the end bands always hit the end cells, whatever the pack's height.

G21 sets `g5.HATCH_END` = the seal keep-out + `PACK_CLEAR` + 0.5 mm = **10.95 mm**. The perimeter grows from the
424 mm that G18 measured to 446 mm (from the CAD cut face), and the seal parts to 22.7 g (they were 21.8 g). The cord
grows by about 0.3 g, and that stays in the G5 20 g seal item.

`fit_pack(..., seal_fus=fus)` now checks each pair of bundle heights (highest first) against a seal band whose length
follows that pair, instead of the G20 fixed-point refit.

## The 1-wide pack (Alek's first pick): no good

The same 8 cells, 1 wide × 2 high × 4 long (22 × 43 × 282 mm), fit with the seal band clear only with their centre at
**185 mm**, 72 mm aft of the CG spot. Forward of that, the nose is too short and too thin for a 282 mm block. Holding
the CG would take about 120 g of nose ballast. A mixed layout (a 2-wide bottom row, a 1-wide top row) did not fit
either.

## The 2 × 2 pack, 12 mm aft (Alek's choice)

With the longer hatch, the existing two 2 × 2 bundles fit with the seal from a pack centre of **125 mm**. The scan in
0.01 steps found no fit at 124 mm. `g5.BAY_FWD` (the forward limit of the pack centre) is therefore 1.255. The sizing
clips the pack there and reports the CG offset that this leaves.

The seal's own 22 g in the nose already moves the CG spot from 112.9 to 121.5 mm. The last 4 mm leaves the CG
**1.2 mm aft** of the fan centre. That is inside the 3 mm gate, and the sizing passes every gate.

**Deviation: the ESCs were not moved.** The card's plan was to move them forward to hold the CG. Checked in the CAD,
the belly's bow taper stops the EDF ESC at about x 204 mm (from 222 mm) at its current height, and the 4-in-1 can
follow it to about 253 mm (from 271 mm). Together that buys about 0.5 mm of CG. But the G15 heat patch cannot follow:
its V faces get too narrow forward of 210 mm. The 60 A EDF ESC would then sit about 40 % on the patch instead of
about 70 %. G21 judges 0.5 mm of CG not worth a hotter ESC: both ESCs stay on the patch, and the CG stays 1.2 mm aft.
If you would rather have the 0.5 mm, it is two constants in `g5.py` (`EDF_ESC_POS`, `ESC4_POS`).

## New limits (FLAG and setup sheet)

- **The pack cannot slide any more.** It sits at its forward limit (the seal band) inside a hatch sized round it. The
  G14 pack-travel FLAG says so. The setup sheet now says "no tray travel, trim with nose ballast", and
  `g17.py --tilt` says the same when the CG reads aft.
- The hang check now compares the strut line with the CG target (the fan centre). It also shows the predicted offset:
  about 2.7° nose-up on the hang for the +1.2 mm.

## Tests that replace these numbers

- **Seal coupon:** 60 mm of coaming + skirt with the 4 mm cord fitted. Measure the squeeze and feel the insertion
  force.
- **W3 leak test** on the real hatch. Until it passes, no water work with the pack fitted.
- **Pack lift-out** with the real wrapped pack: the drawn margin is 0.97 mm.
- **Hang check** with everything fitted. If it hangs nose-up by more than about 7°, add nose ballast.
