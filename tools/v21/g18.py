#!/usr/bin/env python3
"""V21 G18: the nose-hatch seal and the wing-bolt holes (ESTIMATE).

    python3 tools/v21/g18.py              # report + analysis/v21_g18.json (standard library)
    python3 tools/v21/g18.py --selftest

1. Nose-hatch seal. The G5 hatch is cut from the fuselage by a box: its sides lie in the plane z 24 mm, but its two
   ends are vertical cuts. Screwing the lid down cannot squeeze a face seal on a vertical face, and the 1.2 mm skin
   edge has no room for a groove anyway. A face seal on a flange is also hostage to the printed flange's warp.

   G18 sizes a radial (piston) seal instead:
   - a printed coaming is bonded inside the opening;
   - a printed skirt is bonded under the lid, and closes the lid's two vertical ends as bulkheads;
   - a silicone cord sits in a groove on the skirt's outer face and is squeezed sideways against the coaming wall.
   The whole seal loop lies in one horizontal band under the cut, so the vertical end faces are outside it. The
   squeeze is set by printed widths in plan, not by the clamp force or the lid's warp. Two external latches only
   hold the lid down.

   The seal outline is measured from the CAD: the planar cut face of cad/v21/mini/stl/nose_hatch.stl.

2. Wing bolts. Since G15 the spar saddles are the breakaway fuse and the nylon M4 bolts only retain the wing, so
   their holes can be ISO 273 coarse (4.8 mm) instead of medium (4.5 mm). The holes are transfer-drilled: heat-set
   inserts go into the glued fuselage first, transfer screws in the inserts mark the wing, and the wing holes are
   drilled at the marks. The glued-fuselage positional error then drops out of the stack.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import g14  # noqa: E402

ROOT = g14.ROOT
HATCH_STL = ROOT / "cad" / "v21" / "mini" / "stl" / "nose_hatch.stl"
G5_JSON = ROOT / "analysis" / "v21_g5.json"
OUT_JSON = ROOT / "analysis" / "v21_g18.json"
PASS, FLAG, FAIL, finding = g14.PASS, g14.FLAG, g14.FAIL, g14.finding

# --- seal (mini mm; ESTIMATE until the W0 seal coupon and the W3 leak test) -----------------------------------------
SQUEEZE_OK = g14.SQUEEZE_OK          # 15-40 % of the cord, soft static seal (same window as G14)
CORD_TOL = 0.10                      # silicone cord diameter +/- (ESTIMATE, no part chosen)
CORDS = (3.0, 3.5, 4.0, 4.5)         # cord sizes tried
STRAIGHT = 0.10                      # out-of-straightness of a printed wall along the hatch side, each part (ESTIMATE)
MARGIN_MIN = 0.025                   # pick the smallest cord that keeps 2.5 points of squeeze margin on both edges
FILL_MAX = 0.85                      # cord section over gland section at the largest cord and smallest gland
GAP = 0.30                           # nominal radial gap, skirt outer face to coaming wall
SKIN = 1.2                           # G5 skin wall
COAMING_T = 1.6                      # coaming wall
SKIRT_WALL = 1.2                     # skirt wall behind the groove root
LIP = 1.0                            # skirt lips above and below the groove
LEAD_IN = 2.0                        # coaming lead-in below the skirt
PETG = 1.27e-3                       # g/mm3, solid thin walls
SILICONE = 1.15e-3                   # g/mm3
LATCHES_G = 2 * 2.5                  # two small over-centre latches (ESTIMATE, no part chosen)
SEAL_PERIMETER_G18_MM = 424.0        # the G18 cut outline (nose_hatch.stl), used before the CAD exists in a build
PACK_CLEAR_G5 = 2.5                  # g5.PACK_CLEAR on the mini: cell to outer skin
LIFT_CLEAR = 1.0                     # the pack must pass the coaming with this much to spare a side
T_FAN_KG = g14.HOVER_FAN_T_MAX_KG

# --- wing bolts --------------------------------------------------------------------------------------------------------
M4_COARSE = 4.8                      # ISO 273 coarse clearance hole for M4
BOLT_DEV = (-0.15, 0.0)              # nylon M4 major diameter (ESTIMATE)
# transfer-drill error at the wing hole, radial worst case (mm, ESTIMATE until the W0 coupon)
TRANSFER = {"transfer-screw point off the insert axis": 0.05, "centre punch on the mark": 0.05,
            "2 mm pilot drilled on a drill press": 0.05, "wing reseat on the bedded spars": 0.10}


# =================================================================================================================
# CAD: the hatch cut face
# =================================================================================================================
def read_stl(path: Path) -> list:
    """Triangles [(n, v0, v1, v2)] from a binary STL."""
    b = path.read_bytes()
    (count,) = struct.unpack_from("<I", b, 80)
    tris, off = [], 84
    for _ in range(count):
        f = struct.unpack_from("<12f", b, off)
        tris.append((f[0:3], f[3:6], f[6:9], f[9:12]))
        off += 50
    return tris


def cut_outline(tris: list, tol: float = 0.05) -> dict:
    """The planar bottom face of the lid (the cut): perimeter, area, length and width, and the vertical end faces."""
    z0 = min(v[2] for t in tris for v in t[1:])
    flat = [t for t in tris if all(abs(v[2] - z0) < tol for v in t[1:])]
    edges = {}
    area = 0.0
    for _n, a, b, c in flat:
        area += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
        for p, q in ((a, b), (b, c), (c, a)):
            k = tuple(sorted((tuple(round(x, 3) for x in p[:2]), tuple(round(x, 3) for x in q[:2]))))
            edges[k] = edges.get(k, 0) + 1
    perim = sum(math.dist(p, q) for (p, q), k in edges.items() if k == 1)
    xs = [v[0] for t in flat for v in t[1:]]
    ys = [v[1] for t in flat for v in t[1:]]
    ends = [t for t in tris if abs(t[0][0]) > 0.95]            # faces looking fore or aft
    end_area = sum(math.sqrt(sum(x * x for x in _cross(_sub(t[2], t[1]), _sub(t[3], t[1])))) / 2 for t in ends)
    return {"z_mm": z0, "perimeter_mm": perim, "area_mm2": area, "length_mm": max(xs) - min(xs),
            "width_mm": max(ys) - min(ys), "x_mm": [min(xs), max(xs)], "vertical_end_face_mm2": end_area,
            "height_mm": max(v[2] for t in tris for v in t[1:]) - z0}


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


# =================================================================================================================
# Seal design
# =================================================================================================================
def radial_gland_range() -> tuple:
    """(minus, plus) deviation of the radial gland depth from nominal: coaming wall face (an internal printed feature),
    skirt groove root (an external one), half the G14 diameter deviations each, plus both walls' straightness."""
    minus = -g14.HOLE_DEV[0] / 2 + g14.SHAFT_DEV[1] / 2 + 2 * STRAIGHT
    plus = g14.HOLE_DEV[1] / 2 - g14.SHAFT_DEV[0] / 2 + 2 * STRAIGHT
    return minus, plus


def face_gland_range() -> tuple:
    """The G14 face-seal stack: both faces +/-0.15 and the 0.30 mm flange warp, for comparison."""
    v = 2 * g14.FACE_TOL + g14.HATCH_WARP
    return v, v


def squeeze_window(d: float, h: float, rng: tuple) -> tuple:
    """(min, max) squeeze of a d +/- CORD_TOL cord in a gland of nominal depth h that varies by rng."""
    lo = (d - CORD_TOL - (h + rng[1])) / (d - CORD_TOL)
    hi = (d + CORD_TOL - (h - rng[0])) / (d + CORD_TOL)
    return lo, hi


def best_depth(d: float, rng: tuple) -> dict:
    """The gland depth (0.01 mm steps) that leaves the most margin on both edges of the squeeze window."""
    best = None
    for i in range(int(d * 100)):
        h = i / 100
        lo, hi = squeeze_window(d, h, rng)
        m = min(lo - SQUEEZE_OK[0], SQUEEZE_OK[1] - hi)
        if best is None or m > best["margin"]:
            best = {"cord_mm": d, "depth_mm": h, "squeeze": [lo, hi], "margin": m}
    best["ok"] = best["margin"] >= 0
    return best


def seal_design(outline: dict) -> dict:
    rng = radial_gland_range()
    rows = [best_depth(d, rng) for d in CORDS]
    face = [best_depth(d, face_gland_range()) for d in CORDS]
    ok = [r for r in rows if r["ok"]]
    good = [r for r in ok if r["margin"] >= MARGIN_MIN]
    pick = min(good, key=lambda r: r["cord_mm"]) if good else max(rows, key=lambda r: r["margin"])
    d, h = pick["cord_mm"], pick["depth_mm"]
    h_min = h - rng[0]
    a_max = math.pi * (d + CORD_TOL) ** 2 / 4
    groove_w = math.ceil(a_max / (FILL_MAX * h_min) * 10) / 10
    groove_d = h - GAP                                    # groove depth in the skirt
    skirt_t = groove_d + SKIRT_WALL
    band = groove_w + 2 * LIP
    p = outline["perimeter_mm"]
    coaming_g = p * COAMING_T * (band + LEAD_IN) * PETG
    skirt_g = p * (skirt_t * band - groove_d * groove_w) * PETG
    cord_g = p * math.pi * d * d / 4 * SILICONE
    build = SKIN + COAMING_T + GAP + skirt_t
    return {"gland_range_mm": list(rng), "rows": rows, "face_seal_rows": face, "pick": pick,
            "groove_width_mm": groove_w, "groove_depth_mm": groove_d, "skirt_t_mm": skirt_t, "band_mm": band,
            "fill_max": a_max / (groove_w * h_min),
            "radial_build_from_skin_mm": build, "pack_clear_needed_mm": build + LIFT_CLEAR,
            "pack_clear_g5_mm": PACK_CLEAR_G5,
            "mass_g": {"coaming": coaming_g, "skirt": skirt_g, "latches": LATCHES_G, "cord (in the G5 20 g seal item)": cord_g},
            "added_g": coaming_g + skirt_g + LATCHES_G}


def tw_after(sizing: dict, added_g: float) -> float:
    return 4 * T_FAN_KG / ((sizing["mass_g"] + added_g) / 1000)


# =================================================================================================================
# Wing bolts
# =================================================================================================================
def wing_bolts() -> dict:
    c = g14.clearance(M4_COARSE, g14.M4_MAJOR, shaft_dev=BOLT_DEV)
    allow = c["min"] / 2                       # fixed fastener (insert) in a clearance hole: H_min - F_max, radial
    worst = sum(TRANSFER.values())
    rss = math.sqrt(sum(v * v for v in TRANSFER.values()))
    medium = g14.clearance(g14.M4_CLEAR_HOLE, g14.M4_MAJOR, shaft_dev=BOLT_DEV)
    return {"hole_mm": M4_COARSE, "clearance": c, "allowance_radial_mm": allow, "transfer_terms_mm": TRANSFER,
            "transfer_worst_mm": worst, "transfer_rss_mm": rss, "margin_mm": allow - worst,
            "g14_medium_hole_glued": {"clearance_min": medium["min"], "positional_mm": 2 * g14.POS_GLUED},
            "ok": worst <= allow}


# =================================================================================================================
def run() -> dict:
    sizing = json.loads(G5_JSON.read_text())["sizing"]
    outline = cut_outline(read_stl(HATCH_STL))
    seal = seal_design(outline)
    g20 = json.loads(G5_JSON.read_text()).get("g20_seal", {})
    drawn = bool(g20.get("drawn"))
    seal["tw_after"] = tw_after(sizing, 0.0 if drawn else seal["added_g"])   # G21: once drawn, the seal is in the sizing mass
    seal["tw_now"] = tw_after(sizing, 0.0)
    wb = wing_bolts()
    pk = seal["pick"]
    out = []
    out.append(finding("hatch", "seal squeeze (radial cord on a bonded coaming)", PASS if pk["ok"] else FLAG,
                       f"{pk['cord_mm']:g} mm cord, gland {pk['depth_mm']:.2f} mm deep x {seal['groove_width_mm']:.1f} mm wide: "
                       f"{100 * pk['squeeze'][0]:.1f}-{100 * pk['squeeze'][1]:.1f} % worst case "
                       f"(window {100 * SQUEEZE_OK[0]:.0f}-{100 * SQUEEZE_OK[1]:.0f} %), fill {100 * seal['fill_max']:.0f} % max",
                       f"Gland depth varies {-seal['gland_range_mm'][0]:+.3f}/{seal['gland_range_mm'][1]:+.3f} mm (two printed walls in plan + "
                       f"{STRAIGHT} mm straightness each), cord +/-{CORD_TOL} mm. No clamp force or flange warp in the stack. "
                       "Face seal, same cords and window: " + ", ".join(
                           f"{r['cord_mm']:g} mm {'fits' if r['ok'] else 'no fit'}" for r in seal["face_seal_rows"]) + ".",
                       "Print a 60 mm straight coupon of coaming + skirt; measure the squeeze with the cord fitted and feel the "
                       "insertion force; W3 leak test is the proof."))
    out.append(finding("hatch", "vertical lid end faces", PASS,
                       f"{outline['vertical_end_face_mm2']:.0f} mm2 of vertical end face (CAD) lies outside the seal loop",
                       f"The seal loop runs in one horizontal band {seal['band_mm']:.1f} mm tall under the {outline['z_mm']:.0f} mm cut; "
                       "the skirt's end bars close the lid's two vertical ends as bulkheads.", ""))
    seal["g20"] = {k: g20.get(k) for k in ("drawn", "pack_fits_with_seal_band")}
    lift = g20.get("lift_out_margin_mm")
    clear_ok = drawn and bool(g20.get("pack_fits_with_seal_band")) and lift is not None and lift >= 0
    tw_ok = seal["tw_after"] >= 1.9
    if drawn:
        value = (f"drawn (G21): {seal['added_g']:.1f} g in the ledger, lift T/W {seal['tw_now']:.3f}; the pack clears the seal band "
                 f"({seal['pack_clear_needed_mm']:.1f} mm from the skin) {'and lifts out with ' + format(lift, '.2f') + ' mm to spare' if lift is not None else ''}; "
                 f"hatch ends {g20.get('hatch_end_mm', float('nan')):.1f} mm past the pack")
        note = ("G20's 'no fit' came from the hatch running only 6 mm past the pack ends, inside the seal's end band. G21 "
                f"lengthens both ends, refits the 2 x 2 pack clear of the band (centre {sizing['battery_x_mm'] / 10:.1f} mm, so the CG "
                f"sits {sizing['cg_offset_mm']:+.1f} mm from the fan centre, gate 3 mm) and draws hatch_coaming + hatch_skirt.")
        nxt = "Not leak-tested, so not waterproof: seal coupon, then the W3 leak test on the real hatch."
    else:
        value = (f"+{seal['added_g']:.1f} g (lift T/W {seal['tw_now']:.3f} -> {seal['tw_after']:.3f}); the pack needs "
                 f"{seal['pack_clear_needed_mm']:.1f} mm to the skin in the seal band, G5 leaves {seal['pack_clear_g5_mm']:.1f} mm; "
                 "not drawn")
        note = "Not drawn (tools/v21/g5.py DRAW_SEAL)."
        nxt = "Draw the seal (docs/V21_G21_SEAL.md)."
    out.append(finding("hatch", "seal in the CAD: mass and pack room", PASS if clear_ok and tw_ok else FLAG, value,
                       f"Seal outline from the CAD cut face: {outline['perimeter_mm']:.0f} mm round, {outline['length_mm']:.0f} x "
                       f"{outline['width_mm']:.0f} mm. Coaming {COAMING_T} mm + skirt {seal['skirt_t_mm']:.2f} mm, solid PETG; the cord "
                       "is already in the G5 20 g seal item. " + note, nxt))
    out.append(finding("fits", "nylon M4 wing bolts: coarse holes, transfer-drilled", PASS if wb["ok"] else FLAG,
                       f"{wb['transfer_worst_mm']:.2f} mm worst / {wb['transfer_rss_mm']:.2f} mm RSS against {wb['allowance_radial_mm']:.2f} mm "
                       f"radial allowance (G14 medium holes on the glued pattern: {wb['g14_medium_hole_glued']['clearance_min']:.2f} mm "
                       f"against {wb['g14_medium_hole_glued']['positional_mm']:.2f} mm)",
                       "Since G15 the saddles are the fuse and the bolts only retain, so ISO 273 coarse 4.8 mm holes cost nothing. "
                       "Inserts first, then the wing is marked from them, so the glued-piece error drops out.",
                       "Bed the spars first. Transfer screws in the inserts, press the wing on, punch, 2 mm pilot on a drill press, "
                       "open to 4.8 mm, nylon washer under each head."))
    data = {"outline": outline, "seal": seal, "wing_bolts": wb}
    res = {"findings": out, "data": data}
    OUT_JSON.write_text(json.dumps({"basis": "ESTIMATE: V21 G18 hatch seal and wing-bolt hand checks; nothing printed", **res},
                                   indent=1, default=float) + "\n")
    return res


def report(res: dict) -> None:
    n = {s: sum(1 for f in res["findings"] if f["status"] == s) for s in (FAIL, FLAG, PASS)}
    print(f"V21 G18: {n[FAIL]} FAIL, {n[FLAG]} FLAG, {n[PASS]} PASS (ESTIMATE)")
    for f in res["findings"]:
        print(f"  {f['status']:4}  [{f['area']}] {f['item']}: {f['value']}")
    print("  cords tried (radial):", ", ".join(f"{r['cord_mm']:g} mm {r['margin'] * 100:+.1f} %" for r in res["data"]["seal"]["rows"]))


def _selftest() -> int:
    assert squeeze_window(4.0, 3.0, (0.0, 0.0))[0] == (3.9 - 3.0) / 3.9
    r = best_depth(4.0, (0.0, 0.0))
    assert r["ok"] and SQUEEZE_OK[0] <= r["squeeze"][0] <= r["squeeze"][1] <= SQUEEZE_OK[1]
    assert not best_depth(2.0, (0.6, 0.6))["ok"]
    sq = [(0, 0, 0), (10, 0, 0), (10, 5, 0), (0, 5, 0), (0, 0, 2), (10, 0, 2), (10, 5, 2), (0, 5, 2)]
    tris = [((0, 0, -1), sq[0], sq[2], sq[1]), ((0, 0, -1), sq[0], sq[3], sq[2]),
            ((0, 0, 1), sq[4], sq[5], sq[6]), ((1, 0, 0), sq[1], sq[2], sq[6]), ((1, 0, 0), sq[1], sq[6], sq[5])]
    o = cut_outline(tris)
    assert abs(o["perimeter_mm"] - 30) < 1e-6 and abs(o["area_mm2"] - 50) < 1e-6 and abs(o["vertical_end_face_mm2"] - 10) < 1e-6
    assert wing_bolts()["allowance_radial_mm"] > 0
    print("g18 selftest ok")
    return 0


def main(argv) -> int:
    if "--selftest" in argv:
        return _selftest()
    res = run()
    report(res)
    return 1 if any(f["status"] == FAIL for f in res["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
