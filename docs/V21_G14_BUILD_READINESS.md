# V21 G14: build readiness of the assembled mini

**Status: ESTIMATE. Hand checks on the G5 model. Nothing has been printed, assembled, weighed or tested. Not
flight-ready, not waterproof.**

G14 asks one question of the G4-G13 design: if every part is printed and bought as drawn, does it go together,
hold together, stay cool enough and wire up? It does not change any geometry. It finds what the next geometry gate
has to change.

```
python3 tools/v21/g14.py                   # the report + analysis/v21_g14.json (standard library, seconds)
python3 tools/v21/g14.py --refresh-ledger  # after a G5 change: re-derive analysis/v21_mass_ledger.json (CAD venv)
python3 -m pytest tests/v21 -q             # 49 tests + 1 expected fail (pytest; lupa for the Lua tests)
make v21-check / make v21-test
```

Result: **9 FAIL, 13 FLAG, 12 PASS.** The FAILs fall into four groups, and each has a proposed fix that the same
tool checks.

> **G15 update:** the fixes are now in the CAD, and the same tool now reports **0 FAIL, 13 FLAG, 16 PASS**. See
> [V21_G15_FIXES.md](V21_G15_FIXES.md). The tables below describe the G5 drawing that G14 checked.

## What fails, and the fix for each

| # | Problem (as drawn) | Number (ESTIMATE) | Proposed fix | Fix checks |
|---|---|---|---|---|
| 1 | **Float strut.** One 9 mm printed post per float, 55 mm behind the float's middle. A water touchdown is a pitching moment on that post. | 69 MPa level, 110 MPa bow-first (ultimate) against 20 MPa across PETG layers | Two 4 mm carbon struts per float, at x 262 mm (18 mm behind the leading edge) and x 346 mm (on the centre spar), in 15 mm epoxied sockets | PASS: +88 / −29 N per strut, 132 N ultimate against 942 N pull-out. The forward hardpoint rib is not checked yet |
| 2 | **Wing root.** Flight loads are small (hover 0.9, roll saturation 2.1, 2.5 g pull-up 2.3 N m). A one-float touchdown at 1.0 m/s gives 10.8 N m. The 6 mm main spar is two halves in **13 mm printed sockets** round the thrust tube, so the bending runs into a printed part. | Spars together −15 %. Centre spar alone −78 %. Socket bearing 78 MPa against 25 MPa | One-piece main spar (passing over or under the thrust tube), or about 40 mm solid sockets. Water touchdowns at **≤ 0.5 m/s** sink rate. Floats faced with EPP | The spars take 0.90 m/s, and 0.71 m/s leaves room for a fuse |
| 3 | **Breakaway wing does not break away.** The nylon M4 bolts are vertical and only stop the wing sliding off its spars. A cartwheel loads the spars, not the bolts. | A 31 N tip strike breaks the spars. The bolts need 514-790 N spanwise to shear | Make the weak link a cheap, replaceable printed carry-through block (a fuse), rated above the ultimate flight load and below the spars. Keep the bolts as retainers | The window is negative at a 1.0 m/s touchdown and exists at ≤ 0.71 m/s. Proof-test the fuse on the bench |
| 4 | **ESCs in the sealed bay with no way to shed heat.** On an open quad the ESC sits in prop wash. Here 2.0 W (4-in-1 at 26.6 A hover) and 5.3 W (FC, 400 mW VTX, receivers) go into a closed box. | 4-in-1 board 115 °C, bay air 61 °C after a full-pack hover at 35 °C. EDF ESC 143 °C after 30 min cruise | 40 cm² aluminium patch bonded and sealed into the belly under both ESCs, on thermal pads. Air-cooled in flight, water-cooled on the water. VTX at 25-100 mW for line-of-sight work | PASS: ESC 75 °C. Freshwater only: in salt water the patch must be isolated from every carbon part |
| 5 | **Fan pod liner fit is line-to-line.** G5 opens the duct bore by exactly the 1.5 mm liner wall. | −0.35 to +0.10 mm diametral (worst case) | Open the bore a further 0.20 mm on radius | PASS: +0.05 to +0.50 mm. Tip gap 2.10 CAD, 1.63 RSS, 1.05 worst case (W0 band 1.5-3.0 mm) |

## FLAGs worth acting on before buying parts

- **Battery current sensing (param file changed).** The wiring takes both ESCs off a star point ahead of the FC
  board, so the board's shunt sees only the avionics. The old default pin would have under-read battery %, so
  `Q_M_BAT_CURR_MAX` and the water gate's battery ≥ 50 % check would both have been wrong. Now `BATT_CURR_PIN 14`
  and `BATT_VOLT_PIN 10`. `BATT_AMP_PERVLT` is deliberately not set: it comes from the current sensor's own scaling
  (UNCONFIRMED). Check it against an inline meter (WIRING.md step 8). The leak sensor therefore goes on **ADC 15
  only** (`RYW_LEAK_ANA 15`, second load).
- **Transition current.** 27 A of hover lift plus 59 A of full EDF is 86 A, against the 76 A
  `Q_M_BAT_CURR_MAX`. That parameter cuts back the lift motors, not the EDF. How Plane commands the forward motor
  during this aircraft's transition is UNCONFIRMED: check it in SITL or on the bench before the first transition.
- **Pack heat.** 4S2P carries 13 A per cell in hover. A nominal 15 mΩ cell reaches 60 °C after 9.8 min of hover from
  35 °C, and a 10 mΩ cell after 13.7 min (adiabatic, sealed nose). So: pick a cell of ≤ 10 mΩ, keep hover segments
  short, and log the pack temperature at the end of the W1 full-length hover.
- **Mass uncertainty.** All 1,994 g are still estimates. Holding fan thrust at the 0.95 kg ESTIMATE,
  P(T/W ≥ 1.9) = 51 %, and a fan must make 1,024 g at the P90 mass. The pack would have to slide 22 mm (P50) or 62 mm
  (P95) to put the CG back. Give the pack tray ±10 mm of travel with marked stops, plan a ballast pocket, and **weigh
  every part** into `config/v21_part_masses.json` (the tool uses measured masses by name).
- **S9 conflict.** The G5 mass list carries a bay-door servo *and* the camera module's tilt servo, and S9 drives
  only one of them. Move the door servo into the drop module (−5.5 g in camera configuration).
- **Seals and leak paths.** No hatch cord or groove is in the CAD yet. With a 3 mm cord in a 2.2 mm groove the
  squeeze runs 7-47 %, against a 15-40 % window, and flange warp dominates. Fix it with screws or latches at ≤ 40 mm
  pitch and a flange flat to 0.15 mm. The sealed bay has 6 potted pass-throughs (both wing roots, the EDF tunnel,
  the spine, the pitot line, and the S9 lead into the wet payload bay). The W3 test must cover all of them.
- **Fits.** Match-drill the wing-bolt inserts using the wing root as the jig: 0.60 mm of positional error across
  glued fuselage pieces, against 0.30 mm of hole clearance. Fit-check the wrapped pack before printing the fuselage
  (about 0.3 mm of foam is left).

## Proposed additions to G7 (procedure text only; `g7.py` fields not added yet)

- **W0b bay soak:** hatch shut, thermocouples on both ESCs, the pack and the bay air, hover current on the stand
  for the full-pack hover time. Pass: ESC ≤ 85 °C, bay air ≤ 60 °C, pack ≤ 60 °C.
- **W3b touchdown drop:** the float-and-wing assembly with an accelerometer, dropped flat and bow-first onto water at
  0.5 m/s and then 0.7 m/s. Measure the peak deceleration and look for any strut-socket movement. This replaces the
  10 mm stopping-distance ESTIMATE.
- **S3-style root test:** bare spars plus the carry-through, loaded to 1.5 × the 0.5 m/s touchdown moment.

## Inputs that are ESTIMATE (each replaced by the named test)

Printer deviations (holes 0.05-0.20 under, outside +0.15; W0 coupons). Carbon tube walls (6×4 and 4×2 assumed;
measure them) and a 600 MPa allowable. Printed bearing 25 MPa solid and 10 MPa LW-ASA, and PETG 20 MPa across
layers (coupons). Nylon PA66 75 MPa dry, ×0.65 wet. Touchdown 1.0 m/s stopped in 10 mm, with one float taking half
the mass (W3b). ESC losses 4 mΩ per channel plus 0.25 W switching. Inside h 4 and outside h 10/40 W/m²K, 60 cm² of
bay skin (W0b). Cell DCIR 10/15/25 mΩ (cell datasheet). Wire ratings: silicone, bundled, 1.5× for bursts. Mass
bands: vendor 5 %, class 15 %, printed 15 % plus 15 % shared, allowances 40 %.

## Also found

`water.py` (Alek's gate) accepts a numeric string such as `"3"` as a wind speed (`float("3")` works). It is not
changed. A strict expected-fail test (`tests/v21/test_water.py`) records it until Alek decides.
