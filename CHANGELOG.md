# Changelog

## Unreleased (branch v21-g14-build-readiness)

V21 G25: pack heat guard (ESTIMATE, bench only). config/ardupilot/scripts/ryujin_heat.lua runs G14's adiabatic pack
model on board from the battery current (or a pack thermistor if higher): a warning at RYH_WARN 55 degC with the
minutes left, a critical message at RYH_LIMIT 60 degC, and an optional QLAND in hover (RYH_ACT 1, off by default).
13 off-board Lua checks, matched to the G14 model. The G14 pack-heat FLAG stays until a thermocouple confirms it.
See docs/V21_G25_PACK_HEAT.md.

V21 G24: the weigh-in kit (ESTIMATE). tools/v21/g24_weighin.py: 98 rows (each print piece, each bought item, the
pack) with expected grams; `--set <row> <grams>` records one weight, rolls complete parts into measured_g for G14, flags
weights more than 3 sigma off, ranks what to weigh first, and gives the trim (nose ballast, or how far aft to cut the
nose piece's pack bay). Generated bench sheet docs/V21_WEIGH_SHEET.md. Fixed G14: the trim target no longer moves with
weighed parts, and a weighed pack is read. No design change: G14 0 FAIL, 12 FLAG, 19 PASS. See docs/V21_G24_WEIGHIN.md.

V21 G23: blueprint sheets (ESTIMATE). tools/v21/g23_blueprint.py draws a general arrangement (top, side, front, 14
numbered systems) from the CAD meshes and a power-and-signal schematic from the bench param file, in light line work on
blue (docs/blueprint/*.svg). Fixed the setup sheet datum: the CG target is 396 mm behind the nose tip (model x 346),
not 346 mm; the pack 176 mm (model x 126). No design change: 1,989.9 g, T/W 1.910, G14 0 FAIL, 12 FLAG, 19 PASS. See
docs/V21_G23_BLUEPRINT.md.

V21 G22: CG trim (ESTIMATE). A 109 g nose ballast cup (4.3 g empty), and the nose piece printed after the weigh-in so
its hatch goes where the weighed CG puts the pack (up to 20 mm aft). 1,989.9 g, lift T/W 1.910, CG +0.4 mm. G14 0 FAIL,
12 FLAG, 19 PASS: the trim FLAG stays (tail ballast in 23 % of cases, P(T/W >= 1.9) 52 % after trim). The weigh-in is
the next real step. See docs/V21_G22_TRIM.md.

V21 G21: the nose-hatch seal is drawn (ESTIMATE, not leak-tested). The hatch ends now clear the seal's end bands, and
the 2x2 pack sits 12.6 mm further aft (centre 125.5 mm). The mini is 1,985.6 g, lift T/W 1.914, and the CG is 1.2 mm aft
of the fan centre (gate 3 mm). G14 0 FAIL, 12 FLAG, 19 PASS; G18 4 PASS; G17 3 PASS. See docs/V21_G21_SEAL.md.

- The 1-wide pack only fits 72 mm aft of the CG spot: rejected. The ESCs stay on the heat patch (0.5 mm of CG not
  worth a hotter ESC). The pack has no slide room left: trim with nose ballast (setup sheet, g17.py --tilt).

V21 G20: 56.8 g won back (ESTIMATE). The mini is 1,963.0 g and lift T/W 1.936: the 1.9 gate passes again. G14 0 FAIL,
13 FLAG, 18 PASS. See docs/V21_G20_MASS.md.

- Float shells and fan-pod liners in LW-ASA (belly stays PETG); primary spar 9x8 mm. Two new FLAGs (float impact and
  soak, liner roundness), each with a coupon test.
- The G18 hatch seal is drawn in g5.py (coaming, skirt, pack keep-out), but with its band kept clear the 4S2P fits
  nowhere in the nose, so it stays off (`DRAW_SEAL = False`) and the hatch FLAG stays.

V21 G19: the mass ledger now matches the CAD for the thin printed parts (ESTIMATE). The mini is 2,019.8 g and lift
T/W 1.881: **the 1.9 gate now FAILS** (G5 sizing, and G14 P(T/W >= 1.9) = 44 %). G14 1 FAIL, 11 FLAG, 18 PASS.
See docs/V21_G19_MASS.md.

- The louvre and vane slats and the fan-pod liners print solid, but were counted at the skin areal density. They
  are now counted at their drawn volume (slats LW-ASA, liners PETG).
- Thinned to two 0.4 mm perimeters: slats 1.2 -> 0.8 mm, pod liner wall 1.5 -> 0.8 mm. Without the thinning the
  correction would have been about +96 g; with it, +20.5 g. Slat flutter and liner roundness are a new FLAG.
- Four tests that asserted the T/W gate passes now assert that it is the only FAIL.

V21 G18: the nose-hatch seal and the wing-bolt holes (ESTIMATE; nothing printed). G14 now 0 FAIL, 11 FLAG, 18 PASS;
G18 0 FAIL, 1 FLAG, 3 PASS. See docs/V21_G18_HATCH_BOLTS.md.

- `tools/v21/g18.py`: the hatch seal outline is measured from the CAD cut face (424 mm round). A face seal cannot
  hold the 15-40 % squeeze window with any cord tried; a radial 4 mm cord on a bonded coaming does (18-37 % worst
  case) and puts the lid's vertical end faces outside the seal. Drawing it costs about 22 g (lift T/W 1.880) and
  8 mm of pack room, so the hatch FLAG stays until Alek decides.
- Wing bolts: ISO 273 coarse 4.8 mm holes (the bolts only retain since G15), transfer-drilled from the inserts:
  0.25 mm worst against 0.30 mm. The G14 FLAG is now a PASS.
- Correction: the T/W margin at 1,999.3 g is 0.7 g, not the 1.3 g stated in G15.
- 10 new tests (83 + 1 expected fail); CI and `make v21-check` run g18.

V21 G17: a reference aircraft and the setup sheet (ESTIMATE). G17 0 FAIL, 0 FLAG, 3 PASS. See
docs/V21_G17_REFERENCE.md.

- Reference: the H-King Darkwing (1727 mm FPV delta kit), vendor-listed figures only, in
  `config/v21_reference_aircraft.json`. The mini's 35 g/dm2 sits under its ready-to-fly loading; the mini's aspect
  ratio is about a third of it.
- `docs/V21_SETUP_SHEET.md`, generated by `tools/v21/g17.py` (CI checks it is current): CG target and tolerance, a
  jig-free hang CG check on the aft-strut line, `--tilt` to convert the angle, pack, speeds, limits, param load
  order, pre-flight gates.
- The G5 sizing now records the wing geometry and the top-skin height at the aft strut; 9 new tests (74 + 1 expected
  fail).

V21 G16: transition current, current-sensor scaling, pack heat and spar tube options (ESTIMATE; nothing flown, run in
SITL or on the bench). G14 now 0 FAIL, 12 FLAG, 17 PASS; G16 0 FAIL, 2 FLAG, 3 PASS. See docs/V21_G16_POWER.md.

- `tools/v21/g16.py`: time-stepped transition on the G5 corridor (now stored in analysis/v21_g5.json). Full EDF peaks
  at 86 A against the 76 A lift cap and would cost up to 27 % of the weight in lift.
- `config/ardupilot/scripts/ryujin_current.lua` (BENCH ONLY): the EDF gives way at RYC_AMAX 70 A so the lift fans are
  never cut; transition 6.2 s instead of 5.7 s. Nine mock tests in tools/v21/test_g6.py.
- `g16.py --calibrate`: BATT_AMP_PERVLT / BATT_AMP_OFFSET from inline-meter readings (the scaling stays unset until
  measured).
- Cell specification: 21700, >= 4.5 Ah, >= 45 A continuous, DCIR <= 10 mOhm (sortie pack 55 degC adiabatic).
- Spar tube table: 9x8 and 10x9 pass; 10x8 adds 12 g (the G15 note said 7 g: corrected).
- 12 new pytest tests (65 + 1 expected fail); CI and `make v21-check` run g16.

V21 G15: the geometry fixes for the G14 FAILs (ESTIMATE; nothing printed or tested). G14 now reports 0 FAIL, 13 FLAG,
16 PASS. See docs/V21_G15_FIXES.md.

- Float struts: two 4 mm carbon rods per float (x 262 / 346 mm) in epoxied sockets, replacing the 9 mm printed post.
- The centre spar is the one-piece primary spar, a 10x9 mm carbon tube from tip to tip, raised 1.2 mm to clear the
  intake ducts. Two printed saddle blocks hold the body on it and act as the breakaway fuse (window 116-183 N per
  saddle). The main-spar halves stay as pitch and torsion pins. Tube availability UNCONFIRMED.
- ESCs moved into the belly onto a 0.5 mm aluminium heat patch (58 cm2): 4-in-1 73 degC (was 115 degC).
- Duct bore +0.20 mm on radius (pod liner slip fit). Bay-door servo moved into the drop module.
- Mini 1,999.3 g, lift T/W 1.901. CAD checks PASS (79 parts). Mass ledger and weigh-in sheet regenerated.

V21 G14: build-readiness hand checks of the assembled mini (ESTIMATE; nothing printed or tested). No geometry change.

- `tools/v21/g14.py`: fits and tolerance stack-ups, wing-root and float-strut loads, breakaway order, sealed-bay and
  pack heat, port map / timer groups / current sensing / wire gauges, mass ledger with a Monte Carlo CG and T/W.
  First result 9 FAIL, 13 FLAG, 12 PASS: see docs/V21_G14_BUILD_READINESS.md.
- `analysis/v21_mass_ledger.json` (G5 mass items with positions) and `config/v21_part_masses.json` (weigh-in sheet).
- Bench param file: `BATT_CURR_PIN 14`, `BATT_VOLT_PIN 10` (the total-current sensor; the FC shunt sees only the
  avionics). Scaling left unset (UNCONFIRMED). Leak sensor on ADC 15 only.
- `tests/v21/` pytest suite (water gate, G6 Lua, G7, G14, data consistency) and a `v21` job in the Checks workflow;
  `make v21-test`, `make v21-check`.

## 0.11.0 - 2026-11-15

Renamed: **SKYFORGE Falcon is now Ryujin** (repo `Normansrule/ryujin-vtol`). Names only - no geometry, sizing or
numbers changed. V21 "Ryujin" (amphibious electric VTOL) is the next design; V18, V19 and V20 stay as frozen history.

- README, web app (title, brand, meta description, new Open Graph tags), web manifest, desktop window title and
  productName "Ryujin", release names, publishing script and guide now say Ryujin, with "formerly SKYFORGE Falcon".
- New Pages address: https://normansrule.github.io/ryujin-vtol/ (GitHub does not forward the old Pages address).
- Kept on purpose (see "Legacy names" in docs/PUBLISHING.md): the Tauri identifier, Cargo crate names, localStorage
  keys, the V18/V20 ArduPilot param files and all V18/V19/V20 file names.
- The offline cache prefix is now `ryujin-`; the service worker drops the old caches on first load.

## 0.10.0 - 2026-10-27

V20 rev C.2: the lift fans placed for physics as well as looks.

- **Staggered chevron:** the rear fan pair moved 0.9 m outboard (full scale), so the four fans follow the wing's sweep.
  The rear fans leave the front fans' wake in transition (disk overlap 43 % instead of 100 %), their roll and yaw arm
  grows 1.6x, and the fan centroid - the hover balance point - and the pitch arm do not move.
- **Landing gear:** with the bay inboard of the rear fans free, the mains move forward from 1.85 to 1.10 m behind the
  CG and out of the rear fans' efflux; the mini's louvre servos sit there too.
- **Leading edge:** the leading-edge extension reaches further forward, so even the front fans have skin ahead of their
  lips (better inflow in transition, no duct showing at the edge); the outer wing moved aft to keep the stability
  margin (5.9 % mini, 5.9 % full, gate 5 %).
- **Grilles:** the top louvres run parallel to the outer leading edge and are cut round (no stepped ends); the bottom
  ones stay spanwise to turn the efflux aft. The body shoulders now ramp up faster behind the leading edge.
- Mini 1,995 g, 27 min hover, 36 min / 38 km cruise, payload up to
  265 g; full scale 2,235 kg. The hover-frame overlay draws the staggered layout.

## 0.9.0 - 2026-10-26

V20 rev C: a professional Fury / CCA-style shape, a payload bay, longer endurance, uses on the ground, a cleaner app.

- **Shape:** chined forebody running into the wing leading edge; the wing root blends into the body ahead of and
  behind the fans; low frameless canopy and dorsal spine; a wide aft body carrying the nozzle; a V-tail of two
  all-moving ruddervators replaces rev B's two stabilators and two fins (half the tail area, one servo fewer).
- **One shape at both scales:** the mini is an exact 1:10 model of the full-scale aircraft (6-inch props in 157 mm ducts).
- **Aero model:** the vortex lattice is now non-planar (per-panel normals), so the V-tail's pitch and yaw authority
  come from the solver; added a weathercock-stability check (Cn_beta, V-tail less fuselage). Static margin with the
  louvres shut: mini 5.5 %, full 5.5 % - the 5 % gate now holds at both scales.
- **Mini:** 1,991 g, 4S3P pack (also the nose weight), 27 min hover (rev B 16.8),
  36 min / 38 km cruise (rev B 25.7 min / 28.4 km), payload bay at the CG with four
  modules (camera, mapping, drop, sensor) up to 269 g with the corridor re-checked at that mass, one
  payload port (S9); perch-and-watch, power-bank and a printed balance / charging stand; 45 print pieces.
- **Full scale:** 2,237 kg series hybrid, L/D 7.9, 55 L cargo bay, uncrewed
  cargo version, ground power export; battery fill 42 % (rev B 31 %), turbine-out
  106 % of hover power. The wetted area now counts the blended body once
  (the union of its overlapping parts), which lowers the structure estimate; much of the mass drop from rev B is this
  correction.
- **App:** painted model (medium grey, smoked canopy), the engineering overlay is a toggle on V20, a spec sheet, a
  missions panel with the payload modules and ground uses.

## 0.8.0 - 2026-10-26

V20 rev B: the four lift fans hidden in an F-35-style blended body, one jet that works the way a jet should.

- **Layout:** the fans moved from open holes in a delta into the shoulders of a wide, blended body beside the cockpit,
  under louvres that shut in cruise (top louvres open by fan suction, bottom louvres are servo-driven and double as
  exit vanes). Trapezoidal outer wings, larger all-moving stabilators, canted fins, F-35-style side intakes.
- **Stability:** the gate is now the louvres-shut case (the forward-most neutral point): mini 6.7 % (gate 5 %), stuck-open
  louvres 17.3 %. Found by a planform search with the vortex lattice; open and closed duct lattices both in the model.
- **Engine:** the cruise fan sits near the CG fed by both intakes through internal ducts, with a thrust tube to the
  nozzle; its power now comes from momentum theory with the intake area measured from the outer mould line.
- **Mini:** 1,548 g, 4-inch props, 4S2P Li-ion, EDF behind the battery bay, Depron foam tail (SVG templates) to keep the
  CG on the fan centre without ballast; 35 watertight print pieces; no internal collisions; cruise 18 m/s at 242 W.
- **Full scale:** the mini's proportions do not close at full scale (disk loading), so the full scale widens the
  shoulders for 1.56 m fans: 2,844 kg series hybrid with a nose turbogenerator, 1,263 kW hover, 20 km + 20-minute
  reserve; static margin 1.9 % (fly-by-wire). Open items reported: only 31 % of the battery fits the nose bay;
  turbine failure in a low hover.
- Tools: shape variants (`v20params.use`), internal collision check, foam templates, the ruler measures the gap to
  the nearest edge of the CG window and takes a per-variant static-margin window.

## 0.7.0 - 2026-10-26

V20 "Falcon Jet": a fighter-styled lift + cruise VTOL, drawn once and sized at two scales.

- `tools/v20/`: master shape (`v20params.py`), vortex lattice of the cranked delta with the duct holes and stabilators
  plus Raymer's fuselage correction (`aero.py`), geometry for both scales with the mini's P1S print set (`geometry.py`),
  masses/CG, hover and motor-out power, drag build-up, the transition-corridor search, the full-scale sizing loop and a
  trade study (`sizing.py`), parts list and port map (`bom.py`), report and web data.
- **Mini (1:10, printable):** 1,540 g, four 6-inch props in 156 mm ducts with printed exit vanes, the 64 mm EDF, a
  4S2P 21700 Li-ion pack (90 A) in the nose; CG on the centre of the fans, static margin 5.5 % at 25 % duct blockage,
  level flight at every speed from hover to 23 m/s inside the pack's power limit; 33 watertight printed pieces, all fit
  the P1S; no internal collisions.
- **Full scale (single-seat concept):** 1,540 kg series hybrid - 397 kW turbogenerator behind the seat, 28 kWh battery
  in the nose, fuel in wing tanks - eight motors in four 1.56 m coaxial ducts (any one can fail), 503 kW hover,
  201 km/h cruise, 20 km hop + 20-minute VFR reserve (14 CFR 194.302 / 91.151(b)). A concept study, not a build package.
- Independent review fixes: fan figures of merit (0.48 mini / 0.70 full), cruise-fan efficiencies (0.30 / 0.55), the
  delta's drag due to lift with partial leading-edge suction, a usable CL from the trimmed lattice (stall 13.6 m/s mini),
  the stability gate at 25 % duct blockage, battery power limits in the corridor and in hover headroom, DShot300,
  airspeed parameters from the model, measured prop tip gap, watertight print pieces, an internal collision check.
- Layout findings: four ducts spread through a delta put the CG 15-25 % of the mean chord behind the neutral point; with
  1.06 m ducts the full scale did not close (disk loading over 350 kg/m2); all-electric does not close with the legal
  reserve at any size tried; the trade study covers size, distance and powertrain.
- Web app: a V20 tab with a Mini/Full switch, readouts, the corridor chart, mass breakdown, parts list, port map and the
  trade study; standalone variants in the 3D viewer (the full-scale aircraft shown at 1:10), pilot's-eye view, ruler in metres.
- `make v20`; repo checks for V20; `config/ardupilot/skyforge_v20_mini_BENCH_ONLY.param`.


## 0.6.0 - 2026-10-06

Hover first: the CG on the centre of the four motors, and three looks to choose from.

- The stoop-and-crest layout now balances the hover exactly: the battery slides up to 15 mm in your V18 tray so the CG
  sits where the diagonals between the four lift motors cross, and the search only picks configurations within 3 mm of
  that point.
- Three looks on that layout, all passing every model gate:
  - **V19-F deep stoop (recommended):** outer panels 340 mm back, slim 0.055 m2 crest (45 deg, aspect ratio 8).
    CG 0.2 mm from the motor centre, every motor 24.9-25.1 %, static margin 7.5 / 13.3 %, 2,829 g, 1,228 mm.
  - **V19-S:** 300 mm stoop and the 0.07 m2 crest from 0.5.0, now 1.0 mm from the motor centre.
  - **V19-G:** 300 mm stoop with the slim crest (concept look).
- The crest's leading edge now always crosses the fin tops 10 mm ahead of them, whatever its sweep.
- Web app: a hover frame (the motor rectangle and its diagonals) replaces the rotor bar, so the CG marker visibly sits on
  the crossing; the ruler reads "rotor centre". Screenshots reset the camera between views.


## 0.5.0 - 2026-10-06

V19-S: the four-rotor layout without the big tail.

- New variant V19-S, now the recommendation. It keeps V19-W's four lift motors in your V18 wing wells, the pilot's-eye
  camera and the single EDF, and drops the 0.18 m2 boom tail. Two features take over its job. The outer falcon panels
  and elevons sweep 300 mm back at the wrist (the "stoop"), carried by a swept 10 x 10 carbon spar per side. A 0.07 m2
  falcon crest sits on the tips of your V18 fins, 4 deg leading edge down, with a 30 % elevator on one slim servo.
  The wing group moves 235 mm aft and the battery stays in the V18 tray. Result: 2,832 g (183 g lighter than V19-W),
  1,188 mm long (168 mm shorter), static margin 8.0 / 13.9 %, heaviest motor 25.5 %, no new collisions.
- For the record: a fixed crest (no elevator) gets the margin but needs 16-38 deg of elevon at 16 m/s with the wells
  open, outside the 10 deg gate; the search keeps those rows in the V19 document.
- Fixes: tail incidence and position are now part of the aero cache key; the web viewer maps GLB node names with dots
  back to part names, so the outer servo cassettes follow their panels; F4 is no longer slotted for a removed gear
  crossbar (V19-W).
- Web app and docs: V19-S in the switcher, V19-S gates in TEST_GATES.md (wrist load, crest tufts, crest elevator).


## 0.4.0 - 2026-10-04

V19-W: four rotors in the wings, pilot's-eye camera, one EDF.

- New variant V19-W, now the recommendation. All four lift motors sit in your V18 wing wells, the front pair in the holes
  V19-R closes. The wing group moves 200 mm aft with a 0.18 m2 falcon tail on the EDF outrigger booms. Two short
  under-wing booms carry the rear motors, so the rear crossrail can sit ahead of the D1 intake; the main gear legs bolt to
  the rear motor backing plates, and the gear crossbar goes. Static margin 8.2 %, heaviest motor
  26.2 %, no new collisions.
- Cockpit: the FPV camera moves back to a pilot's eye point (x 120-140, z 44) on a printed pilot-seat mount, under a
  vacuum-formed clear PETG canopy on a printed frame cut from your C1 cover. The GPS moves off the nose (it sat in the
  camera's view) to the H2 hatch. All V19 variants get the cockpit.
- Cruise engine: one Freewing E7206 64 mm EDF stays in the jet bay (1,200 g, 44 A, 142 g). Twin 50 mm fans would draw
  about 80 A and add a second ESC, with no lift redundancy gained; the comparison is in the V19 document.
- The V19-R slug becomes `v19r_boom_rotors`. Large tails are split spanwise so every piece fits the P1S.
- Web app: Pilot view (look around from the FPV camera with a HUD); V19-W in the switcher.


## 0.3.0 - 2026-10-02

V19: the three requested directions, built and checked, and a recommendation that passes.

- `tools/v19/`: configuration engine, search over 44 configurations (long nose, falcon tail, forward rotors,
  combined) with masses from the V19 construction itself, variant geometry from the V18 meshes (moved parts,
  cut panels, new booms, pods, risers, hangers, well caps, glove, root fairings, tail booms, fins, stabiliser,
  elevator, nose-bay floor), full-assembly collision checks against the V18 baseline, and a generated report.
- **Result:** V19-R (wing 250 mm aft + forward rotors on booms + 0.05 m2 tail) and V19-C (wing 275 mm aft +
  forward rotors) pass every model gate; the long nose alone and the tail alone do not.
- Web app redesign: environment lighting, soft shadows, grid floor, intro, animated V18/V19 switching with an
  X-ray ghost of V18, a V19 tab with variant cards, change lists, part cards and a comparison table; refreshed
  visual style throughout (light and dark).
- Easy setup: `scripts/setup_ubuntu.sh`, `scripts/publish_github.sh`, `Makefile` (`make help`).
- Repo checks and tests cover the V19 data; CI's manual analysis job re-runs the V19 search and geometry.


## 0.2.0 - 2026-10-02

Rebuilt around the actual V18 assembly instead of a proxy layout.

- V18 geometry: extraction of all 90 objects, P1S placement search, G10 cutting DXFs, carbon cut list.
- Mass and CG model from V18 positions; vortex-lattice aero model (validated against AeroSandbox);
  geometry checks on both sides; balance study over 576 design combinations.
- **Finding:** the V18 CG (x418) is aft of the rotor centroid (x330) and of the neutral-point band
  (x285-332); no silhouette-preserving change passes both hover and wing-borne gates.
- BOM reconciled with the V18 BOM (APC B5x3E, Freewing E7206, Skywalker 60A V2, RP1 V2, generic M10 GNSS);
  added rows kept; every item placed on the V18 model.
- Interface parts redesigned for the V18 structure and fit-checked in place (the 0.1 beam/pad/cradle
  parts and the proxy layout are removed - they conflicted with the V18 crossrails).
- Harness cut list from V18 positions; wiring updated to V18 parts and trays.
- Thrust-stand firmware (Arduino Nano + HX711) and log ingest.
- Web app (GitHub Pages, offline) and Tauri desktop app; CI for checks, firmware, Pages and releases.

## 0.1.0 - 2026-09-30

First repo: improved BOM, budget tool, pin-by-pin wiring, interface CAD on a proxy layout, test gates.
