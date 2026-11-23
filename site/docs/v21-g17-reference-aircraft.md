# V21 G17: a reference aircraft (Darkwing) and the setup sheet

**Status: ESTIMATE. A comparison with a commercial kit's vendor-listed figures, and a generated setup sheet. Nothing
built or flown.**

```
python3 tools/v21/g17.py              # report + analysis/v21_g17.json + docs/V21_SETUP_SHEET.md
python3 tools/v21/g17.py --tilt 4     # hang check: nose-down degrees -> CG offset and pack move
```

## Which "Darkwing"

There is no public drone software or design repository called Darkwing. GitHub search turns up Darkwing Duck games, a
USB pentest cable and a feature-flag library, and nothing in Alek's account has the name. The closest real aircraft
is the **H-King Darkwing**, a 1727 mm FPV delta flying wing sold as a composite kit
([vendor page](https://www.hobbyking.com/en_us/darkwing-fpv-drone-1727mm-composite-arf.html), read 2026-11-23). It
is a fair reference: a delta like the mini, the same 4S and 60 A power class, and a big bay for FPV gear and
payload. Its figures are vendor data, treated as untrusted. `config/v21_reference_aircraft.json` records only what
the page lists.

| | H-King Darkwing (listed) | Ryujin V21 mini (model) |
|---|---|---|
| Span | 1727 mm | 1000 mm |
| Wing area | 49.3 dm² | 56.8 dm² |
| Aspect ratio | 6.05 | 1.76 |
| Mass | 1400 g dry; about 2.1-2.3 kg ready to fly (ESTIMATE: listed pack and class power/FPV masses) | 1999 g all-up |
| Wing loading | 28 g/dm² dry; about 43-46 g/dm² ready to fly | 35 g/dm² |
| Power | 4S 3700-5000 mAh, 60-80 A ESC, 42 mm outrunner | 4S2P 9 Ah, 60 A EDF ESC (59 A), 4 lift fans |
| Take-off | launch ramp, no undercarriage | VTOL, and water |

**What it says about the mini.** The wing loading is lower than the reference's, so the mini is in a class that
flies. Its aspect ratio is about a third of the reference's, so it will not glide like the reference. Its induced
drag at low speed is far higher, which is why the cruise and transition numbers come from the mini's own polar (G4)
and corridor (G16), never from the reference.

## What G17 takes from it

1. **A "Manual and CG" sheet.** The kit ships with a CG sheet; the mini now has one too,
   [`docs/V21_SETUP_SHEET.md`](V21_SETUP_SHEET.md). It is generated from the analysis files and checked in CI, so it
   cannot drift from them. It holds the CG target and tolerance, the pack position, the speeds, the current limits,
   the param load order and the pre-flight gates.
2. **A CG check with no jig.**
   - G15 already put the primary spar and the aft float struts on the fan centre, which is the CG target (x 346 mm).
     So the struts mark the CG line on the outside.
   - The quick check is a fingertip balance next to the struts.
   - The measured check: hang the aircraft from string loops round the wing at the struts. The loops bear on the top
     skin about 26 mm above the CG, so it hangs level when the CG is right, at about 2.2° of tilt per mm of error.
   - `--tilt` converts the angle into a CG offset and a pack move, at about 3.4 mm of pack per mm of CG.
3. **A reference-aircraft benchmark** (`config/v21_reference_aircraft.json` + `g17.py`). Wing loading, aspect ratio
   and power class are checked against a flying design, with the source and the retrieval date recorded.

**Not taken.**
- The launch ramp: the mini is VTOL.
- The balsa wing: the mini's wings are printed with spar sockets.
- The plug-in wing joint: the mini's breakaway saddles already do that job, and also act as a fuse.

## Result

G17: **0 FAIL, 0 FLAG, 3 PASS**. G14 is unchanged at 0 FAIL, 12 FLAG, 17 PASS, and G16 at 0 FAIL, 2 FLAG, 3 PASS.
