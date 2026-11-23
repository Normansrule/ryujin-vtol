# V21 G16: transition current, current-sensor scaling, pack heat, spar tube

**Status: ESTIMATE. Quasi-steady hand checks plus a new Lua script tested against a mock of the ArduPilot API.
Nothing has been flown, run in SITL or run on the bench. Not flight-ready, not waterproof.**

```
python3 tools/v21/g16.py                     # the G16 report + analysis/v21_g16.json (standard library)
python3 tools/v21/g16.py --calibrate "0:0.33,10.2:0.74,30.5:1.56"   # bench readings -> BATT_AMP_* lines
python3 tools/v21/test_g6.py                 # the Lua scripts in Lua 5.4 (lupa), now with ryujin_current.lua
python3 -m pytest tests/v21 -q               # 65 tests + 1 expected fail
```

G16 result: **0 FAIL, 2 FLAG, 3 PASS**. G14 on the same design: **0 FAIL, 12 FLAG, 17 PASS** (the transition
FLAG is closed).

## 1. Transition current (FLAG closed by a new script)

The G5 sizing now carries its transition corridor. At each airspeed, the corridor gives the cheapest split of the
load between the wing, the lift fans and the EDF, including the ram drag of the lift ducts. `g16.py` steps a level
transition along it from the hover to `AIRSPEED_MIN` (15 m/s).

| Case | Peak current | Time to 15 m/s | What happens |
|---|---|---|---|
| EDF at full throttle | 86 A | 5.7 s | Over the 76 A `Q_M_BAT_CURR_MAX`. ArduPilot then cuts the **lift** motors: up to 27 % of the weight in lift lost while the wing is not yet flying |
| EDF current share (`ryujin_current.lua`, `RYC_AMAX` 70 A) | 70 A | 6.2 s | The EDF gives way and the lift fans keep their full share. 35 A per cell (45 A rated). Well inside `Q_TRANS_FAIL` (15 s) |

The new script `config/ardupilot/scripts/ryujin_current.lua` watches the total battery current only, whatever the
flight mode:
- When the current goes over `RYC_AMAX`, it lowers a cap on the EDF output by `RYC_KP` µs per amp over, every 50 ms.
- When the current is back under, it lets the cap rise again at `RYC_REL` µs/s.
- It only ever lowers the EDF output, never raises it.
- It never takes the EDF below `RYC_FLOOR`.
- It acts only while armed.
- Without a current reading it does nothing and warns once.
- In cruise (EDF at most 59 A) and in water taxi (a few amps) it never engages.

Nine new mock tests cover these behaviours (`tools/v21/test_g6.py`).

**UNCONFIRMED until SITL and the bench:**
- How Plane really commands the forward motor in this transition.
- How the override interacts with Plane's own throttle output and with `ryujin_water.lua`'s taxi cap.
- `RYC_KP` and `RYC_REL`. Tune them on the stand: hold the lift motors at hover current, run the EDF up, and the
  total must settle under 70 A without hunting.
- Whether three scripts fit the F405's scripting memory. Watch for an out-of-memory message at boot.

## 2. Current-sensor scaling (stays a FLAG until measured)

`BATT_AMP_PERVLT` comes from a measurement only. With `BATT_AMP_PERVLT 1` and `BATT_AMP_OFFSET 0`, the reported
current is the ADC 14 voltage. On the stand (WIRING.md section 13, step 8):
1. Read the inline meter and that voltage at idle, at about 10 A and at about 30 A.
2. Run `g16.py --calibrate "A:V,A:V,A:V"`. It fits both parameters by least squares, prints the two param lines
   and the worst residual, and refuses readings that cannot give a scale.
3. Cross-check against the test sheet that ships with the sensor.

`ryujin_current.lua`, `Q_M_BAT_CURR_MAX`, battery % and the water gate all depend on this number.

## 3. Pack heat: a cell specification

A normal sortie is 1 min of hover take-off, the transition, 15 min of cruise, the back-transition and 1 min of hover
landing. This is adiabatic from 35 °C, so the numbers are high:

| Cell DCIR | 10 mΩ | 15 mΩ | 25 mΩ |
|---|---|---|---|
| Pack at the end of the sortie | 55 °C | 63 °C | 79 °C |

So G16 sets the cell specification (no part named): **21700, ≥ 4.5 Ah, ≥ 45 A continuous, DCIR ≤ 10 mΩ.** Measure
each cell's DCIR before building the pack, and reject any over 10 mΩ.

The G14 FLAG for a full-pack hover still stands. It concerns the W1 hover test, not a normal flight: log the pack
temperature on W1 and stop at 55 °C.

## 4. Primary spar tube options

The window is the saddle release force over 1.5 × the flight force, and it needs to be above 1.15.

| Tube (OD × ID) | Window | Mass vs 10×9 | Lift T/W | Verdict |
|---|---|---|---|---|
| 8×7 | ×1.00 | −2.8 g | 1.903 | No fuse window |
| 9×8 | ×1.27 | −1.4 g | 1.902 | Passes both |
| **10×9** (G15 CAD) | ×1.58 | 0 | 1.901 | Passes both |
| 10×8 | ×2.67 | **+12.0 g** | 1.889 | T/W under 1.9 |

The G15 note said 10×8 would add "about 7 g". The right figure is 12 g.

A web search found 10 mm tubes with an 8 mm bore and thin-wall 9 mm-bore tubes listed by hobby and composite
suppliers. It did not confirm a 10×9 or a 9×8 tube: **availability is UNCONFIRMED.** Buy the first size that passes
both checks and is in stock, then measure its OD and ID. If they differ from 10×9, set `SPAR_OD_ID_MM` in
`tools/v21/g5.py` and re-run G5 and G14. The saddle and the strut socket follow the tube.

## Still open after G16 (12 G14 FLAGs)

These all need a measurement, a print or a part in hand:
- wing-bolt match-drill
- hatch seal squeeze
- 2.5 mm pack allowance
- main-spar halves
- float bow
- full-pack hover heat
- current-sensor scaling
- pass-throughs
- breakaway leads
- unweighed mass
- P(T/W ≥ 1.9) = 51 %
- pack travel

The hatch seal and the wing-bolt jig are the next geometry candidates.
