# V21 G24: the weigh-in kit

**Status: ESTIMATE. A tool and a bench sheet. Nothing printed, weighed or flown. Not flight-ready, not waterproof.**

```
python3 tools/v21/g24_weighin.py                          # report + docs/V21_WEIGH_SHEET.md
python3 tools/v21/g24_weighin.py --set fuselage_p3 41.7   # record one weight (grams), one command per part
python3 tools/v21/g24_weighin.py --list                   # every row and its expected grams
python3 -m pytest tests/v21 -q                            # 96 tests + 1 expected fail
```

## Why this round

Three of the twelve G14 FLAGs come from one thing: all 1,990 g of the mini is still an estimate.

- the mass is still an estimate;
- P(lift T/W ≥ 1.9) is only 54 %;
- the CG trim (G22).

No design change can clear them. Weighing can. G22 also plans to print the nose piece last, with its hatch cut where
the weighed CG puts the pack. So the weigh-in is the next real step, and G24 makes it quick and hard to get wrong.

## What it does

**98 rows, one per thing on the scale.**

- Each print piece is its own row (one STL each, without the stand): the fuselage in 6 pieces, each wing in 7, and so
  on. Its expected grams are its part's estimate split by surface area, the same area × density rule as the estimate.
  Each piece sits at its own x, so a weighed nose piece moves the CG by the right amount.
- The nose hatch lid is cut out of the fuselage mesh, so it is a fuselage row.
- Each bought or non-printed item is one row (B01 to B38), and the pack is one row (PACK).
- When every row of a part is weighed, the tool writes the part's total into `measured_g` in
  `config/v21_part_masses.json`. That is what G14 already reads. A part that is only partly weighed stays an estimate
  in G14.

**After each entry it reports:**

1. **Weigh these first:** the open rows with the biggest share of what is still uncertain. The ranking counts mass and
   CG together, and printed rows include the shared filament-density factor. The pack comes first, then the belly
   halves, the big wing pieces and the wiring allowance.
2. **Check this weight:** any entry more than 3 sigma from its estimate. That usually means the wrong part on the
   scale, or an estimate that is badly off.
3. **The trim:** the best mass, CG and T/W so far. For an aft CG it gives grams of nose ballast. For a forward CG it
   says how far aft to cut the pack bay in the nose piece (up to its 19.8 mm room), then any tail ballast.

`docs/V21_WEIGH_SHEET.md` is the bench sheet. It is generated from the same data, CI checks that it is current, and it
gets rewritten after every `--set`.

## A G14 bug fixed on the way

G14's Monte Carlo set the CG target to the ledger CG minus the sizing offset. With nothing weighed, that is the fan
centre. But once parts are weighed, the ledger CG moves and the target moved with it, so a heavy weighed pack would
never have asked for any trim.

The target is now fixed at the fan centre from the sizing. G14 can also read a weighed pack (`measured_g` key
`battery`, written by the `PACK` row); before, it always used 580 g at 3 %. With nothing weighed, the G14 results do
not change: 0 FAIL, 12 FLAG, 19 PASS.

## Results

There is no design change: 1,989.9 g, lift T/W 1.910, CG +0.4 mm.

| Gate | Result |
|---|---|
| G14 | 0 FAIL, 12 FLAG, 19 PASS |
| G16 | 0 FAIL, 2 FLAG, 3 PASS |
| G17 | 3 PASS |
| G18 | 4 PASS |

With nothing weighed, the open uncertainty is 1 sigma 39 g of mass and 3.5 mm of CG (ESTIMATE).

## Order at the bench

1. Weigh the pack (it ranks first), and every bought part as it arrives.
2. Weigh every printed piece straight off the plate, except `fuselage_p6`.
3. Read the trim line. Cut the nose piece's pack bay where it says (G22), print it, weigh it.
4. Fill the nose cup if the trim line asks for ballast, then do the hang check on the setup sheet.
