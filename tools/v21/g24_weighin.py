#!/usr/bin/env python3
"""V21 G24: the weigh-in kit. Standard library only.

    python3 tools/v21/g24_weighin.py                      # report + analysis/v21_g24.json + docs/V21_WEIGH_SHEET.md
    python3 tools/v21/g24_weighin.py --set fuselage_p3 41.7   # record one weighed row (grams); repeat per part
    python3 tools/v21/g24_weighin.py --unset fuselage_p3      # take a row back out
    python3 tools/v21/g24_weighin.py --list                   # every row id, what goes on the scale, expected grams

Why: about 1.99 kg of the mini is still estimated, and that one fact drives three G14 FLAGs (mass still an estimate,
P(T/W >= 1.9), CG trim). G22 also plans to print the nose piece last, with its hatch cut where the weighed CG puts the
pack. This tool turns weighing into one command per part and says, after every entry:

1. which rows are still open, and which to weigh first (largest share of the mass and CG uncertainty);
2. whether a weight looks wrong (more than 3 sigma off its estimate: the wrong part on the scale, or a bad estimate);
3. the best mass, CG and lift T/W so far, and the trim: nose ballast, or how far aft to cut the pack bay in the nose.

The rows. G14 keeps one ledger item per CAD part, but several parts print as pieces (the fuselage in 6, each wing in
7). Each print piece is its own row here (one STL in cad/v21/mini/stl, minus the stand), and its expected grams are its
item's estimate split by surface area, the same area x density rule as the estimate. The nose hatch lid is cut out of
the fuselage mesh, so it is a fuselage row. Everything bought or not printed is one row per ledger item, and the pack
is one row. When every row of an item is weighed, the tool writes the item's sum into measured_g in
config/v21_part_masses.json, which is what G14 reads. A part-weighed item stays an estimate in G14.

All expected grams are ESTIMATES from the CAD and the G5 sizing.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import g14  # noqa: E402
import g18  # noqa: E402  (read_stl, standard library)

ROOT = g14.ROOT
STL_DIR = ROOT / "cad" / "v21" / "mini" / "stl"
OUT_JSON = ROOT / "analysis" / "v21_g24.json"
SHEET = ROOT / "docs" / "V21_WEIGH_SHEET.md"
SKIP_STL = ("stand_",)
OUTLIER_SIGMA = 3.0

# print pieces whose ledger item is not named like the STL (prefix of the ledger name -> STL name pattern)
PIECE_ITEM = [
    (r"belly_p\d+", "hull: belly shell"),
    (r"float_R", "hull: float_R shell"),
    (r"float_L", "hull: float_L shell"),
    (r"skid_shoe_p\d+", "replaceable skid shoe"),
    (r"spar_saddle_[LR]", "G15 spar saddle blocks"),
    (r"nose_ballast_cup", "G22 nose ballast cup"),
    (r"hatch_(coaming|skirt)", "G20 hatch seal"),
    (r"duct_pod_(front|rear)_[LR]", "G5 drop-in fan pod liners"),
    (r"nose_hatch", "fuselage"),
]
# items that also hold bought bits: what to put on the scale with the printed pieces
WITH_PIECES = {"G20 hatch seal": "weigh the 2 latches and the cord with the seal parts (one row each is fine)"}


def stl_area_x(path: Path) -> tuple[float, float]:
    """Surface area (mm2) and the x of the surface centroid (mm) of one print piece: the area x density rule."""
    a = ax = 0.0
    for _n, p, q, r in g18.read_stl(path):
        u = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        v = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
        c = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        da = math.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2) / 2
        a += da
        ax += da * (p[0] + q[0] + r[0]) / 3
    return a, ax / a if a else 0.0


def item_of_piece(piece: str, names: list) -> str | None:
    for pat, prefix in PIECE_ITEM:
        if re.fullmatch(pat, piece):
            hits = [n for n in names if n.startswith(prefix)]
            return hits[0] if len(hits) == 1 else None
    for n in names:
        if piece == n or re.fullmatch(re.escape(n) + r"_p\d+", piece):
            return n
    return None


def short(name: str) -> str:
    return name.split(" (")[0]


def build_rows(ledger: dict, stl_dir: Path = STL_DIR) -> list:
    """[{id, item, what, expected_g, x_mm, basis}] for every row on the scale, the pack last."""
    items = ledger["items"]
    names = [n for n, *_ in items]
    by_item: dict = {}
    for f in sorted(stl_dir.glob("*.stl")):
        if f.stem.startswith(SKIP_STL):
            continue
        it = item_of_piece(f.stem, names)
        if it is None:
            raise ValueError(f"print piece {f.stem} has no ledger item: add it to PIECE_ITEM")
        by_item.setdefault(it, []).append((f.stem, *stl_area_x(f)))
    rows, b_n = [], 0
    for name, kg, p, g in items:
        basis = g14.basis_of(name, g, {})
        pieces = by_item.get(name)
        if pieces:
            # each piece at its own x, shifted together so the item's moment matches the ledger (G14 stays exact)
            tot = sum(a for _s, a, _x in pieces)
            shift = p[0] * 100 - sum(a * x for _s, a, x in pieces) / tot
            for s, a, x in pieces:
                rows.append({"id": s, "item": name, "what": f"{s} (print piece)", "expected_g": 1000 * kg * a / tot,
                             "x_mm": x + shift, "basis": basis})
            if name in WITH_PIECES:
                rows[-1]["what"] += f"; {WITH_PIECES[name]}"
        else:
            b_n += 1
            rows.append({"id": f"B{b_n:02d}", "item": name, "what": short(name), "expected_g": 1000 * kg,
                         "x_mm": p[0] * 100, "basis": basis})
    rows.append({"id": "PACK", "item": g14.BATTERY_KEY, "what": "4S2P pack, wrapped, with its leads",
                 "expected_g": 1000 * ledger["battery_kg"], "x_mm": ledger["battery_x_m"] * 1000,   # mini m
                 "basis": "battery (class)"})
    return rows


def band(r: dict) -> float:
    return {**g14.BASIS_BAND, "battery (class)": 0.03}[r["basis"]]


def load_cfg(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"measured_g": {}}


def roll_up(rows: list, weighed: dict) -> dict:
    """measured_g per ledger item whose rows are all weighed (grams)."""
    out = {}
    for item in dict.fromkeys(r["item"] for r in rows):
        rs = [r for r in rows if r["item"] == item]
        if all(r["id"] in weighed for r in rs):
            out[item] = round(sum(weighed[r["id"]] for r in rs), 2)
    return out


def record(path: Path, rows: list, rid: str, grams: float | None) -> dict:
    ids = {r["id"] for r in rows}
    if rid not in ids:
        near = [i for i in ids if rid.lower() in i.lower()][:6]
        raise SystemExit(f"no row '{rid}'. " + (f"Did you mean: {', '.join(sorted(near))}?" if near else "See --list."))
    if grams is not None and not (0 < grams < 5000):
        raise SystemExit(f"{grams} g is not a part weight (0 to 5000 g)")
    cfg = load_cfg(path)
    w = cfg.setdefault("weighed_rows_g", {})
    if grams is None:
        w.pop(rid, None)
    else:
        w[rid] = grams
    item_ids = {r["item"] for r in rows}
    rolled = roll_up(rows, w)
    m = {k: v for k, v in cfg.get("measured_g", {}).items() if k not in item_ids}   # keep hand entries for other keys
    m.update(rolled)
    cfg["measured_g"] = m
    cfg["_note_g24"] = ("G24: weighed_rows_g holds one entry per row (tools/v21/g24_weighin.py --set); measured_g is "
                        "written from it when every row of an item is weighed.")
    path.write_text(json.dumps(cfg, indent=1) + "\n")
    return cfg


def analyse(rows: list, weighed: dict, sizing: dict, trim: dict, t_fan_kg: float) -> dict:
    """Best estimate with what is weighed, outliers, and the weigh-first ranking (all grams / mm)."""
    m = sum(weighed.get(r["id"], r["expected_g"]) for r in rows)
    mx = sum(weighed.get(r["id"], r["expected_g"]) * r["x_mm"] for r in rows)
    x = mx / m
    target = sizing["cg_m"][0] * 1000 - sizing.get("cg_offset_mm", 0.0)
    outliers = []
    for r in rows:
        if r["id"] in weighed:
            s = band(r) * r["expected_g"]
            z = (weighed[r["id"]] - r["expected_g"]) / s if s > 0 else 0.0
            if abs(z) > OUTLIER_SIGMA:
                outliers.append({"id": r["id"], "expected_g": r["expected_g"], "weighed_g": weighed[r["id"]], "sigma": z})
    # weigh-first: each open row's 1-sigma share of the mass spread and of the CG spread (printed rows also share the
    # common density factor, so they count at their combined band)
    rank = []
    for r in rows:
        if r["id"] in weighed:
            continue
        b = band(r)
        if r["basis"].startswith("printed"):
            b = math.hypot(b, g14.PRINTED_COMMON)
        sm = b * r["expected_g"]
        sx = sm * abs(r["x_mm"] - x) / m
        rank.append({"id": r["id"], "what": r["what"], "sigma_mass_g": sm, "sigma_cg_mm": sx})
    tot_m = math.sqrt(sum(q["sigma_mass_g"] ** 2 for q in rank)) or 1.0
    tot_x = math.sqrt(sum(q["sigma_cg_mm"] ** 2 for q in rank)) or 1.0
    for q in rank:
        q["score"] = (q["sigma_mass_g"] / tot_m) ** 2 + (q["sigma_cg_mm"] / tot_x) ** 2
    rank.sort(key=lambda q: -q["score"])
    # trim advice (the nose piece is printed last, so the pack can still go aft by up to its room)
    off = x - target
    nose_g = tail_g = pack_aft = 0.0
    if trim:
        nb, tb = g14.trim_ballast(m / 1000, x, target, trim)
        nose_g, tail_g = 1000 * nb, 1000 * tb
        if off < -g14.TRIM_TOL_MM:
            pack_g = weighed.get("PACK", rows[-1]["expected_g"])
            pack_aft = min(trim["pack_aft_room_mm"], (-off - g14.TRIM_TOL_MM) * m / pack_g)
    tw = 4 * t_fan_kg * 1000 / (m + nose_g + tail_g)
    done = sum(r["expected_g"] for r in rows if r["id"] in weighed)
    return {"mass_g": m, "cg_x_mm": x, "target_x_mm": target, "cg_offset_mm": off, "tw": tw,
            "rows": len(rows), "rows_weighed": sum(1 for r in rows if r["id"] in weighed),
            "expected_g_weighed": done, "expected_g_total": sum(r["expected_g"] for r in rows),
            "outliers": outliers, "weigh_first": rank[:12], "sigma_mass_open_g": tot_m, "sigma_cg_open_mm": tot_x,
            "trim": {"nose_ballast_g": nose_g, "tail_ballast_g": tail_g, "pack_aft_mm": pack_aft,
                     "cup_capacity_g": trim.get("cup_capacity_g"), "pack_aft_room_mm": trim.get("pack_aft_room_mm")}}


def trim_text(a: dict, nose_tip_x: float) -> str:
    t = a["trim"]
    if t["nose_ballast_g"] > 0:
        s = f"CG {a['cg_offset_mm']:+.1f} mm (aft): about {t['nose_ballast_g']:.0f} g in the nose cup (holds {t['cup_capacity_g']:.0f} g)"
        return s + ("" if t["nose_ballast_g"] <= t["cup_capacity_g"] else "; MORE THAN THE CUP HOLDS")
    if t["pack_aft_mm"] > 0 or t["tail_ballast_g"] > 0:
        s = (f"CG {a['cg_offset_mm']:+.1f} mm (forward): cut the nose piece with the pack {t['pack_aft_mm']:.1f} mm "
             f"further aft (room {t['pack_aft_room_mm']:.0f} mm)")
        return s + (f", then about {t['tail_ballast_g']:.0f} g of tail ballast" if t["tail_ballast_g"] > 0 else "")
    return f"CG {a['cg_offset_mm']:+.1f} mm: inside the {g14.TRIM_TOL_MM:.0f} mm trim tolerance, nothing to add"


def sheet(rows: list, weighed: dict, a: dict, nose_tip_x: float) -> str:
    L = ["# V21 mini weigh-in sheet",
         "",
         "**Generated by `tools/v21/g24_weighin.py` (G24). Do not edit by hand.** Expected grams are ESTIMATES from the CAD",
         "and the G5 sizing; the band is 1 sigma. Kitchen scale to 0.1 g for parts, 1 g for the pack.",
         "",
         "Record each weight with one command, for example:",
         "",
         "```",
         "python3 tools/v21/g24_weighin.py --set fuselage_p3 41.7",
         "```",
         "",
         "## Where it stands",
         "",
         f"- Weighed: {a['rows_weighed']} of {a['rows']} rows, {a['expected_g_weighed']:.0f} of {a['expected_g_total']:.0f} g "
         "of the estimate.",
         f"- Best mass so far {a['mass_g']:.0f} g, lift T/W {a['tw']:.3f} (gate 1.9) after trim.",
         f"- CG model x {a['cg_x_mm']:.1f} mm ({a['cg_x_mm'] - nose_tip_x:.0f} mm from the nose tip); the target, the "
         f"fan centre, is model x {a['target_x_mm']:.1f} mm.",
         f"- Trim: {trim_text(a, nose_tip_x)}.",
         f"- Still open: 1 sigma {a['sigma_mass_open_g']:.0f} g of mass and {a['sigma_cg_open_mm']:.1f} mm of CG.",
         ""]
    if a["outliers"]:
        L += ["**Check these weights** (more than 3 sigma off the estimate: the wrong part on the scale, or a bad estimate):", ""]
        L += [f"- {o['id']}: weighed {o['weighed_g']:.1f} g, expected {o['expected_g']:.1f} g ({o['sigma']:+.1f} sigma)"
              for o in a["outliers"]] + [""]
    L += ["## Weigh these first", "",
          "The open rows with the biggest share of what is still uncertain (mass and CG together).", "",
          "| Row | What | 1 sigma mass (g) | 1 sigma CG (mm) |", "|---|---|---|---|"]
    L += [f"| {q['id']} | {q['what']} | {q['sigma_mass_g']:.1f} | {q['sigma_cg_mm']:.2f} |" for q in a["weigh_first"]]
    L += ["", "## Every row", "",
          "The nose piece (`fuselage_p6`) prints last: weigh everything else, then cut its hatch where the trim line above says.",
          "", "| Row | What goes on the scale | Expected g | Band | Model x mm | Weighed g |", "|---|---|---|---|---|---|"]
    for r in rows:
        w = weighed.get(r["id"])
        L.append(f"| {r['id']} | {r['what']} | {r['expected_g']:.1f} | ±{100 * band(r):.1f} % | {r['x_mm']:.0f} | "
                 f"{'' if w is None else f'{w:.1f}'} |")
    return "\n".join(L) + "\n"


def run(cfg_path: Path = g14.PART_MASSES, write: bool = True) -> dict:
    ledger = json.loads(g14.LEDGER_JSON.read_text())
    g5 = json.loads(g14.G5_JSON.read_text())
    rows = build_rows(ledger)
    weighed = load_cfg(cfg_path).get("weighed_rows_g", {})
    import g17  # noqa: E402  (nose tip datum)
    tip = g17.nose_tip_x_mm()
    a = analyse(rows, weighed, g5["sizing"], g5.get("g22_trim", {}), g14.HOVER_FAN_T_MAX_KG)
    if write:
        OUT_JSON.write_text(json.dumps({"basis": "ESTIMATE: V21 G24 weigh-in kit; expected grams from the CAD and G5",
                                        "rows": rows, "analysis": a}, indent=1) + "\n")
        SHEET.write_text(sheet(rows, weighed, a, tip))
    return {"rows": rows, "analysis": a, "tip": tip}


def main(argv: list) -> int:
    if argv[:1] in (["--set"], ["--unset"]):
        rows = build_rows(json.loads(g14.LEDGER_JSON.read_text()))
        if argv[0] == "--set":
            if len(argv) != 3:
                raise SystemExit("usage: --set <row> <grams>")
            record(g14.PART_MASSES, rows, argv[1], float(argv[2]))
            print(f"recorded {argv[1]} = {float(argv[2]):.1f} g")
        else:
            record(g14.PART_MASSES, rows, argv[1], None)
            print(f"removed {argv[1]}")
    res = run()
    a = res["analysis"]
    if argv[:1] == ["--list"]:
        for r in res["rows"]:
            print(f"{r['id']:<20} {r['expected_g']:7.1f} g  {r['what']}")
        return 0
    print(f"G24 weigh-in: {a['rows_weighed']} of {a['rows']} rows weighed ({a['expected_g_weighed']:.0f} of "
          f"{a['expected_g_total']:.0f} g); best mass {a['mass_g']:.0f} g, T/W {a['tw']:.3f}")
    print(f"  trim: {trim_text(a, res['tip'])}")
    for o in a["outliers"]:
        print(f"  CHECK {o['id']}: {o['weighed_g']:.1f} g against {o['expected_g']:.1f} g ({o['sigma']:+.1f} sigma)")
    print("  weigh first: " + ", ".join(q["id"] for q in a["weigh_first"][:6]))
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {SHEET.relative_to(ROOT)} (ESTIMATE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
