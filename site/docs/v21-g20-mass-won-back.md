# V21 G20: the mass won back, and why the hatch seal is still not drawn

**Status: ESTIMATE. The CAD, the ledger and the materials changed. Nothing printed, weighed or tested. Not
flight-ready, not waterproof.**

```
/path/to/cad-venv/bin/python tools/v21/g5.py   # rebuild the mini (CAD venv), about 2.5 min
python3 tools/v21/g14.py --refresh-ledger      # (CAD venv) the ledger from the new G5
python3 tools/v21/g14.py                       # 0 FAIL, 13 FLAG, 18 PASS
python3 -m pytest tests/v21 -q                 # 83 tests + 1 expected fail
```

**Result: the mini is 1,963.0 g, and lift T/W is 1.936. The 1.9 gate passes again.**
- The G5 sizing passes every gate.
- G14 has no FAIL: P(T/W ≥ 1.9) = 63 % (G19: 44 %).
- The CAD checks pass: 79 parts, no collisions, all 59 print pieces watertight and on the plate.

## The savings (Alek's choice)

| Change | Ledger | Saves |
|---|---|---|
| Float shells PETG → LW-ASA (the belly stays PETG) | 61.9 → 31.7 g | 30.2 g |
| Fan-pod liners PETG → LW-ASA, still 0.8 mm and solid | 51.6 → 26.4 g | 25.2 g |
| Primary spar 10×9 → 9×8 mm (`g5.SPAR_OD_ID_MM`). The saddles and strut sockets follow. The G16 fuse window is ×1.27 | 6.7 → 5.3 g | 1.4 g |
| **Total** | 2,019.8 → 1,963.0 g | **56.8 g** |

The pack moves 4.7 mm forward to keep the CG on the fan centre.

New FLAGs, each with a coupon test in G14:
- **LW-ASA floats:** a bow-first touchdown and water uptake. Drop a float nose and soak it for 24 h.
- **LW-ASA liners:** roundness in the bore. This goes with the G19 thin-part FLAG.

Whether a 9×8 tube can be bought is UNCONFIRMED, as it was for 10×9.

## Why the hatch seal is not drawn

**G21 update:** the seal is now drawn. The "no fit" below was partly a hatch-length bug; see
[V21_G21_SEAL.md](V21_G21_SEAL.md).

G20 drew the G18 radial seal in `g5.py`:
- `seal_parts`: a coaming and a skirt, lofted from the fuselage section along the opening;
- `seal_keep_out`: the band that the pack must keep clear of, 8.0 mm from the skin and 10.1 mm deep under the cut.

Then G20 refitted the 4S2P with that band kept clear. **No bundle height and no spacing fits:**
- The two 2 × 2 bundles are 43 mm wide and fill the nose's width right where the band is.
- Dropping them far enough runs them into the belly first.

The seal therefore stays undrawn (`DRAW_SEAL = False`), and its 21.6 g is not in the ledger. With the seal, T/W would
be 1.915, so the mass is no longer the problem: the space is.

The ways out are:
1. **A narrower pack.** The same 8 cells in one row, 1 cell wide, 2 high and 4 long (22 × 43 × 282 mm), would leave
   room either side for the band. Whether it fits the nose length and the CG is UNCONFIRMED until the fit search is
   run.
2. **A sealed pack in a draining bay.** Waterproof the pack itself, and let the nose bay flood and drain like the
   payload bay. No hatch seal is needed, but the reserve buoyancy and the pack case's mass need re-checking.
3. **Leave the hatch unsealed for now,** and do no water work with the pack fitted.
