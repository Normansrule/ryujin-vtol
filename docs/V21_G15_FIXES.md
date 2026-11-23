# V21 G15: geometry fixes for the G14 FAILs

**Status: ESTIMATE. The CAD and the hand checks changed. Nothing has been printed, assembled, weighed or tested.
Not flight-ready, not waterproof.**

G15 makes the fixes that G14 proposed and that Alek chose ("all five fixes as proposed"), rebuilds the G5 mini, and
re-runs the G14 checks on the new drawing.

```
/path/to/cad-venv/bin/python tools/v21/g5.py   # rebuild the mini (CAD venv: trimesh + manifold3d), about 1 min
python3 tools/v21/g14.py --refresh-ledger      # (CAD venv) re-derive the mass ledger from the new G5
python3 tools/v21/g14.py                       # the report: 0 FAIL, 13 FLAG, 16 PASS
python3 -m pytest tests/v21 -q                 # 53 tests + 1 expected fail
```

Result: **0 FAIL, 13 FLAG, 16 PASS** (G14 on the G5 drawing: 9 FAIL, 13 FLAG, 12 PASS). Model mass 1,999.3 g,
lift T/W 1.901 (the gate is 1.9, so there are only 1.3 g to spare), static margin 7.3 %, CG on the fan centre,
reserve buoyancy 366 %. CAD checks PASS: 79 parts, nothing outside the shell, no internal collisions, every print
piece watertight and on the P1S plate.

## What changed

| # | G14 FAIL | G15 change (CAD) | G14 re-run (ESTIMATE) |
|---|---|---|---|
| 1 | One 9 mm printed float strut | Two 4 mm carbon rods per float at x 262 and 346 mm, in epoxied sockets 15 mm deep in the float. The wing socket is 15 mm deep at the front. At the back it is 11.7 mm, because it stops 0.5 mm under the primary spar. `float_strut_R/L.stl` are gone | PASS: +88 / −29 N at a 1.0 m/s bow-first touchdown, 133 N ultimate against 732 N pull-out (shallow socket) |
| 2 | Wing root in 13 mm printed sockets | **The centre spar becomes the primary spar**: one 10×9 mm carbon tube from tip to tip (y ±290 mm) at x 346 mm, raised 1.2 mm so that it clears the EDF intake ducts | PASS: 6.10 N m ultimate (one-float touchdown at 0.5 m/s) against 20.26 N m, +232 %. The spar alone takes touchdowns up to 1.13 m/s (×1.5) |
| 3 | The breakaway does not break away | Two printed saddle blocks (`spar_saddle_R/L.stl`, 14 × 12 × 15 mm, PETG) hold the body on the spar. They are the fuse. The nylon bolts are retainers only | PASS: window 116-183 N per saddle. Rate it 145 N (shear web about 0.21 mm × 2 × 14 mm, set by the coupon test). A 1.0 m/s touchdown puts 207 N on it, so it breaks the fuse, not the spar |
| 4 | Sealed ESCs, no heat path | Both ESCs move down into the belly (4-in-1 at x 271, EDF ESC at x 222, z −55 mm) onto a 0.5 mm aluminium patch on the two V faces, 58 cm² (`esc_heat_patch`, 8 g with pads) | PASS: 4-in-1 73 °C, bay air 58 °C after a full-pack hover at 35 °C (115 °C without the patch). EDF ESC 52 °C after 30 min of cruise |
| 5 | Line-to-line pod liner | Duct bore opened 0.20 mm on radius | PASS: +0.05 to +0.50 mm diametral |
| - | S9 drives two servos | The bay-door servo moves into the drop module (−5.5 g in camera configuration) | PASS: one S9 consumer per configuration |

### Where G15 departs from the G14 proposal (form, not intent)

- **The primary spar is the centre spar, not the main spar.** A one-piece main spar at x 540 mm cannot pass the
  thrust tube inside the wing's depth. The centre spar at x 346 mm already runs through the body, so it becomes the
  one-piece spar, and the 6 mm main-spar halves stay as aft pitch and torsion pins in their loose sockets. How much
  bending the halves pick up once their clearance closes is UNCONFIRMED (FLAG).
- **10×9 mm instead of the lighter 8×7 mm.** An 8×7 tube passed the root check, but at 80 % of its strength it sat
  level with the flight ultimate load, so no fuse rating fitted between the two (116 N against 115 N). The 10×9 tube
  is 62 % stronger for 2.8 g more. **That a 10×9 mm tube can be bought is UNCONFIRMED.** If it cannot, a 9×8 tube
  also passes, and a 10×8 tube works structurally but adds 12 g (lift T/W 1.889). G16 tabulates the options:
  [V21_G16_POWER.md](V21_G16_POWER.md).

## Still open (FLAGs, unchanged by G15)

Wing-bolt match-drill (0.60 mm positional error against 0.30 mm clearance). Hatch seal squeeze (7-47 % against
15-40 %). 2.5 mm pack allowance. Main-spar halves (above). Float bow 89 mm ahead of the leading edge. Pack self-heating
(choose a ≤ 10 mΩ cell). `BATT_AMP_PERVLT` unset (UNCONFIRMED). Transition current 86 A against the 76 A cap. Six potted
pass-throughs. Breakaway leads (4 connectors per root). Every part still unweighed. P(T/W ≥ 1.9) = 51 %. Pack
travel P95 62 mm.

## Tests that replace these numbers

- **Saddle coupons:** shear the printed saddle web on the bench. The web thickness is set by test so that the fuse
  goes at about 145 N per saddle, not by the 0.21 mm hand number.
- **Root test:** the bare 10×9 spar plus both saddles, loaded to 1.5 × the 0.5 m/s touchdown moment. Then load it
  to fuse release: the saddle must go, and the spar must survive.
- **W0b bay soak** with thermocouples on both ESCs (pass ESC ≤ 85 °C, bay air ≤ 60 °C), and the **W3b touchdown
  drop** at 0.5 and 0.7 m/s, both as in [V21_G14_BUILD_READINESS.md](V21_G14_BUILD_READINESS.md).
- Measure the spar tube's wall: the 0.5 mm wall and the 600 MPa allowable are ESTIMATE.
