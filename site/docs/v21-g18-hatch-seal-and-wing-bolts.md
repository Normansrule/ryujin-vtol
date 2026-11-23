# V21 G18: the nose-hatch seal and the wing-bolt holes

**Status: ESTIMATE. Hand checks on the G17 CAD. Nothing printed, assembled or leak-tested. Not waterproof.**

```
python3 tools/v21/g18.py              # report + analysis/v21_g18.json (standard library)
python3 tools/v21/g14.py              # G14 now 0 FAIL, 11 FLAG, 18 PASS
python3 -m pytest tests/v21 -q        # 83 tests + 1 expected fail
```

G18: **0 FAIL, 1 FLAG, 3 PASS**. G14: **0 FAIL, 11 FLAG, 18 PASS** (the wing-bolt FLAG is closed; the hatch-seal FLAG
stays, with a sized design and a decision for Alek).

## 1. Wing bolts (FLAG closed)

G14 flagged the two-bolt pattern: the bolts at x 310 and 490 mm sit in two fuselage pieces joined by glue, each up to
±0.30 mm out, against 0.30 mm of clearance in a 4.5 mm (ISO 273 medium) hole.

Two changes:
- **Coarse holes, 4.8 mm (ISO 273 coarse for M4).** Since G15 the spar saddles are the breakaway fuse and the nylon
  bolts only retain the wing, so the bigger hole costs nothing structurally. Put a nylon washer under each head.
- **Transfer-drill the wing from the inserts.** Glue the fuselage and bed the spars first. Then:
  1. Set the heat-set inserts in the fuselage.
  2. Screw M4 transfer screws into them (a generic tool; no part chosen).
  3. Press the wing on and centre-punch the marks.
  4. Drill a 2 mm pilot on a drill press, then open it to 4.8 mm.

  Because the wing is marked from the actual inserts, the glued-piece error drops out of the stack.

| Error at the wing hole (radial, ESTIMATE) | mm |
|---|---|
| Transfer-screw point off the insert axis | 0.05 |
| Centre punch on the mark | 0.05 |
| 2 mm pilot on a drill press | 0.05 |
| Wing reseat on the bedded spars | 0.10 |
| **Worst case** (RSS 0.13) | **0.25** |
| Allowance: (4.6 min hole − 4.0 max bolt) / 2 | 0.30 |

## 2. Nose-hatch seal (FLAG stays: a decision for Alek)

**What is wrong with the G5 hatch.**
- The lid is cut from the fuselage by a box. Its sides lie in the 24 mm plane, but its two ends are vertical, with
  721 mm² of vertical end face measured in the CAD. Screwing the lid down cannot squeeze a face seal on a vertical
  face.
- The 1.2 mm skin edge has no room for a groove.
- The G14 face-seal stack is dominated by the printed flange's 0.30 mm warp. With the cord's own ±0.10 mm, **no cord
  from 3 to 4.5 mm holds the 15-40 % window** as a face seal.

**What G18 sizes: a radial (piston) seal.**
- A printed coaming (1.6 mm wall) is bonded inside the opening.
- A printed skirt is bonded under the lid. Its end bars close the lid's two vertical ends as bulkheads.
- A silicone cord sits in a groove on the skirt's outer face and is squeezed sideways against the coaming.
- The seal loop lies in one horizontal band under the cut, so the vertical end faces are outside it.
- The squeeze is set by printed widths in plan: no clamp force and no flange warp in the stack. Two small external
  latches only hold the lid down (no part chosen).
- The seal outline is measured from the CAD cut face: 424 mm round, 155 × 70 mm.

| Cord (±0.10 mm) | Worst-case margin to the 15-40 % window |
|---|---|
| 3 mm | −0.5 points (does not fit) |
| 3.5 mm | +1.5 points |
| **4 mm (picked: the smallest with ≥ 2.5 points)** | **+2.8 points: 17.9-37.2 %** |
| 4.5 mm | +3.9 points |

The gland is 2.95 mm deep (radial) and 6.1 mm wide, with 84 % fill at the largest cord. The gland depth varies by
−0.375 / +0.25 mm: two printed walls in plan, plus 0.10 mm straightness each (ESTIMATE).

**Why it is not in the CAD yet.**

| Cost | Value |
|---|---|
| Coaming + skirt (solid PETG) + 2 latches | +21.8 g (the 6 g cord is already in the G5 20 g seal item) |
| Lift T/W | 1.901 → **1.880**, under the 1.9 gate |
| Pack room in the seal band | 8.0 mm from the skin needed; G5 leaves 2.5 mm, so the bundles would have to drop |

**Correction.** The T/W margin at 1,999.3 g is **0.7 g**, not the 1.3 g that G15 stated: 4 × 0.95 kg / 1.9 =
2,000.0 g.

**The choice.** Either:
- find about 22 g first and re-fit the pack below the seal band, then G5 draws the coaming and skirt; or
- accept a lower lift T/W gate; or
- leave the hatch as drawn, and do no water work with the pack fitted until a seal is drawn and leak-tested.

## Tests that replace these numbers

- **Seal coupon:** a 60 mm straight length of coaming + skirt with the cord fitted. Measure the squeeze, and feel the
  insertion force.
- **W3 leak test** on the real hatch.
- **Wing-bolt coupon:** transfer-drill one root on a scrap fuselage piece, and check that every bolt drops in by hand.
