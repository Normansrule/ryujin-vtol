#!/usr/bin/env python3
"""V21 G17: a reference aircraft and the one-page setup sheet (ESTIMATE).

    python3 tools/v21/g17.py              # report + analysis/v21_g17.json + docs/V21_SETUP_SHEET.md (standard library)
    python3 tools/v21/g17.py --tilt 6.5   # spar-hang CG check: nose-down degrees -> CG offset in mm
    python3 tools/v21/g17.py --selftest

1. Reference aircraft (config/v21_reference_aircraft.json): the H-King Darkwing, a 1727 mm FPV delta flying wing
   sold as a composite kit. Only the figures its vendor page lists are recorded. It is a sanity reference for the
   mini's wing loading, aspect ratio and power system class, not a design input.
2. The setup sheet. The Darkwing ships with a "Manual and CG" sheet; the mini gets one too, generated from the
   analysis files so it can never disagree with them: CG target and tolerance, a CG check that needs no jig, pack
   position, speeds, current limits, the param load order and the pre-flight gates.

The hang CG check: G15 put the primary spar and the aft float struts on the fan-centre line, and the CG target is
that same line (x 346 mm), so the aft struts mark it on the outside. Hang the aircraft from two string loops round
the wing at the aft struts: the loops bear on the top skin, well above the CG, so the aircraft swings level when the
CG is on target and pitches nose-down (CG forward) or nose-up (CG aft) otherwise. The offset is dz x tan(angle),
dz = top skin minus CG height (ESTIMATE until the aircraft is weighed and hung). The buried spar's tips cannot be
reached, so they are not the hang points.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import g14  # noqa: E402
import water  # noqa: E402  (read-only: the gate's own thresholds)

ROOT = g14.ROOT
REF_JSON = ROOT / "config" / "v21_reference_aircraft.json"
G16_JSON = ROOT / "analysis" / "v21_g16.json"
OUT_JSON = ROOT / "analysis" / "v21_g17.json"
SHEET = ROOT / "docs" / "V21_SETUP_SHEET.md"
PASS, FLAG, FAIL, finding = g14.PASS, g14.FLAG, g14.FAIL, g14.finding
NOSE_STL = ROOT / "cad" / "v21" / "mini" / "stl" / "fuselage_p6.stl"
NOSE_TIP_X_MM = -50.0   # model x of the nose tip (g5.NOSE_STRETCH 0.50 m full scale = 50 mm ahead of x 0); fallback only


def nose_tip_x_mm() -> float:
    """Model x of the nose tip, from the printed nose piece's STL (G23). The setup sheet measures from the tip, the
    analysis files from model x 0, which is 50 mm aft of the tip since the G7 nose stretch."""
    if not NOSE_STL.exists():
        return NOSE_TIP_X_MM
    import g18  # local import: g18 imports g14 too
    return min(v[0] for tri in g18.read_stl(NOSE_STL) for v in tri[1:])

# Reference AUW: the listed dry weight plus what the listing says to add. Pack and equipment masses are class
# figures, not listed (ESTIMATE): 4S LiPo about 0.108 g per mAh, 42 mm outrunner + 60-80 A ESC + prop about 260 g,
# FPV camera, VTX, receiver and antenna about 80 g.
LIPO_4S_G_PER_MAH = 0.108
POWER_SET_G = 260.0
FPV_SET_G = 80.0
CG_TOL_MM = 3.0                 # the G4/G5 gate: CG within 3 mm of the fan centroid
HANG_DZ_BAND = 0.25            # +/- fraction on the hang height (CG height and loop seating, ESTIMATE)


def reference_derived(ref: dict) -> dict:
    L = ref["listed"]
    span_m, area_m2 = L["wingspan_mm"] / 1000, L["wing_area_dm2"] / 100
    lo, hi = L["battery_mah"]
    auw = [L["dry_weight_g"] + POWER_SET_G + FPV_SET_G + LIPO_4S_G_PER_MAH * m for m in (lo, hi)]
    return {"AR": span_m ** 2 / area_m2, "dry_g_dm2": L["dry_weight_g"] / L["wing_area_dm2"],
            "auw_g_est": auw, "auw_g_dm2_est": [a / L["wing_area_dm2"] for a in auw],
            "esc_a": L["esc_a"], "cells_s": L["cells_s"]}


def spar_hang_offset_mm(tilt_deg: float, dz_mm: float) -> float:
    """CG offset from the spar axis (+ = forward of it) for a nose-down tilt in degrees."""
    return dz_mm * math.tan(math.radians(tilt_deg))


def spar_hang_tilt_deg(offset_mm: float, dz_mm: float) -> float:
    return math.degrees(math.atan2(offset_mm, dz_mm))


def run() -> dict:
    g5 = json.loads(g14.G5_JSON.read_text())
    sz, g15 = g5["sizing"], g5.get("g15", {})
    params = g14.read_params()
    refs = json.loads(REF_JSON.read_text())["aircraft"]
    out, data = [], {}
    w = sz["wing"]
    mass = sz["mass_g"]
    mini = {"span_mm": w["span_m"] * 1000, "area_dm2": w["S_m2"] * 100, "AR": w["AR"], "mass_g": mass,
            "g_dm2": mass / (w["S_m2"] * 100), "stall_ms": sz["stall_ms"], "pack": sz["pack"],
            "edf_a": sz["cruise_max_w"] / sz["v_load"], "hover_a": sz["hover_w"] / sz["v_load"]}
    data["mini"] = mini
    data["references"] = []
    for ref in refs:
        d = reference_derived(ref)
        data["references"].append({"name": ref["name"], "source": ref["source"], "listed": ref["listed"], "derived": d})
        lo, hi = d["auw_g_dm2_est"]
        out.append(finding("benchmark", f"wing loading vs {ref['name'].split(' (')[0]}",
                           PASS if mini["g_dm2"] <= hi else FLAG,
                           f"mini {mini['g_dm2']:.1f} g/dm2 ({mass:.0f} g on {mini['area_dm2']:.1f} dm2) vs reference "
                           f"{d['dry_g_dm2']:.1f} dry, {lo:.0f}-{hi:.0f} ready to fly (ESTIMATE)",
                           f"Reference figures from its vendor page ({ref['retrieved']}): {ref['listed']['wing_area_dm2']} dm2, "
                           f"{ref['listed']['dry_weight_g']} g dry; ready-to-fly adds a {ref['listed']['battery']} pack and a "
                           "power and FPV set (class masses, ESTIMATE). A delta of this size flies at the mini's loading.",
                           "None: a sanity reference. The mini's own stall speed comes from its trimmed CL (G4), "
                           f"{mini['stall_ms']:.1f} m/s."))
        out.append(finding("benchmark", "power system class vs the reference (and what the low aspect ratio costs)",
                           PASS if d["cells_s"] == 4 and mini["edf_a"] <= d["esc_a"][1] else FLAG,
                           f"mini AR {mini['AR']:.2f} vs {d['AR']:.2f}; EDF {mini['edf_a']:.0f} A on 4S vs a "
                           f"{d['esc_a'][0]}-{d['esc_a'][1]} A ESC on {d['cells_s']}S",
                           "The mini's wing is a blended-body delta at about a third of the reference's aspect ratio, so its "
                           "induced drag at low speed is far higher: it cannot glide like the reference, and the cruise "
                           "numbers come from its own polar (G4), not from the reference. Same 4S, same ESC class.",
                           "First cruise flights: log airspeed against EDF current and compare with the G4 polar "
                           "(AIRSPEED_CRUISE 17 m/s at about 19 A)."))
    # CG and the spar-hang check
    cg_pred = sz["cg_m"][0] * 1000
    cg_off = sz.get("cg_offset_mm", 0.0)
    cg_x = cg_pred - cg_off               # the CG target: the fan centre (G21: the sizing CG sits cg_off from it)
    cg_z = sz["cg_m"][2] * 1000
    spar = g15.get("primary_spar", {})
    strut_x = (g15.get("strut_x_mm") or [None, None])[1]
    top_z = g15.get("wing_top_z_mm_at_aft_strut")
    dz = (top_z - cg_z) if isinstance(top_z, (int, float)) and top_z == top_z else None
    data["cg"] = {"x_mm": cg_x, "predicted_x_mm": cg_pred, "predicted_offset_mm": cg_off, "z_mm": cg_z, "aft_strut_x_mm": strut_x, "hang_z_mm": top_z, "dz_mm": dz,
                  "tilt_per_mm_deg": spar_hang_tilt_deg(1.0, dz) if dz else None,
                  "pack_mm_per_cg_mm": mass / (1000 * g14.PACK_KG)}
    ok = strut_x is not None and abs(cg_x - strut_x) <= 0.5 and dz and dz > 0
    out.append(finding("setup", "CG check: hang from loops round the wing at the aft float struts", PASS if ok else FLAG,
                       (f"CG target x {cg_x:.1f} mm, aft struts x {strut_x:.0f} mm; hang point {dz:.1f} mm above the CG: "
                        f"{spar_hang_tilt_deg(1.0, dz):.1f} deg of tilt per mm, the 3 mm gate is "
                        f"{spar_hang_tilt_deg(CG_TOL_MM, dz):.0f} deg; the sizing puts the CG {cg_off:+.1f} mm from it "
                        f"(about {spar_hang_tilt_deg(abs(cg_off), dz):.1f} deg nose-{'up' if cg_off > 0 else 'down'})") if ok else "the G15 strut line or the wing top "
                       "height is missing from analysis/v21_g5.json (re-run the full G5 build)",
                       "The CG target and the aft float struts share one line, so the struts mark the CG on the outside "
                       "and the aircraft hangs level when the CG is right. The hang height is from the CAD mass model "
                       f"(+/-{100 * HANG_DZ_BAND:.0f} %, ESTIMATE): it scales the reading, not the level point.",
                       "Pack in, hatch shut; two string loops round the wing tight against the aft struts; read the tilt "
                       "with a phone inclinometer on the canopy; move the pack until it hangs level (g17.py --tilt "
                       "converts). Since G21 the pack sits at its forward limit (the hatch seal band): trim an aft CG with "
                       "nose ballast."))
    # setup values gathered for the sheet
    g16 = json.loads(G16_JSON.read_text()) if G16_JSON.exists() else {}
    data["sheet"] = {
        "mass_g": mass, "cg_x_mm": cg_x, "sm_pct": sz["sm_pct"], "x_np_mm": w["x_np_m"] * 1000,
        "battery_x_mm": sz["battery_x_mm"], "nose_tip_x_mm": nose_tip_x_mm(), "pack": sz["pack"], "airspeeds": sz["airspeeds"], "stall_ms": sz["stall_ms"],
        "hover_min": sz["hover_min"], "cruise_min": sz["cruise_min"], "payload_max_g": sz["payload_max_g"],
        "params": {k: params.get(k) for k in ("Q_M_BAT_CURR_MAX", "BATT_CAPACITY", "BATT_LOW_VOLT", "BATT_CRT_VOLT",
                                              "Q_ASSIST_SPEED", "Q_TRANS_FAIL", "BATT_CURR_PIN", "BATT_VOLT_PIN")},
        "cell_spec": g16.get("data", {}).get("cell_spec"),
        "transition_s": (g16.get("data", {}).get("transition", {}).get("share") or {}).get("t_s"),
        "touchdown_ms": 0.5,
        "trim": g5.get("g22_trim", {}),
    }
    counts = {s: sum(1 for f in out if f["status"] == s) for s in (PASS, FLAG, FAIL)}
    return {"basis": "ESTIMATE: G17 reference benchmark and setup sheet (tools/v21/g17.py); nothing built or flown",
            "counts": counts, "findings": out, "data": data}


def sheet_md(res: dict) -> str:
    s = res["data"]["sheet"]
    cg = res["data"]["cg"]
    p = s["params"]
    a = s["airspeeds"]
    cs = s["cell_spec"] or {}
    dz = cg["dz_mm"]
    k = cg["pack_mm_per_cg_mm"]
    trm = s.get("trim") or {}
    ballast_per_mm = s["mass_g"] / max(1.0, cg["x_mm"] - trm.get("cup_x_mm", 0.0))
    rows = "\n".join(f"| {t:.0f} deg | {spar_hang_offset_mm(t, dz):.1f} mm | {ballast_per_mm * spar_hang_offset_mm(t, dz):.0f} g | "
                     f"{k * spar_hang_offset_mm(t, dz):.0f} mm |" for t in (1, 2, 4, 7, 10))
    tr = f"{s['transition_s']:.1f} s" if s["transition_s"] else "see G16"
    return f"""# Ryujin V21 mini: setup sheet

**Generated by `tools/v21/g17.py` from the analysis files: do not edit by hand. Every number is an ESTIMATE from the
CAD and the sizing until the aircraft is weighed, hung and flown. BENCH ONLY: not flight-ready, not waterproof.**

## Balance (CG)

| Item | Value |
|---|---|
| All-up mass (model) | {s['mass_g']:.0f} g |
| CG target | **{s['cg_x_mm'] - s['nose_tip_x_mm']:.0f} mm behind the nose tip** (model x {s['cg_x_mm']:.0f}), on the centreline: the line of the aft float struts and the primary spar |
| CG predicted (model) | {cg['predicted_offset_mm']:+.1f} mm from the target (+ = aft): about {spar_hang_tilt_deg(abs(cg['predicted_offset_mm']), dz):.1f} deg nose-{'up' if cg['predicted_offset_mm'] > 0 else 'down'} on the hang check |
| CG tolerance | ±{CG_TOL_MM:.0f} mm (the lift fans' centre; outside it the hover trim runs out) |
| Neutral point (louvres shut) | model x {s['x_np_mm']:.0f} mm, static margin {s['sm_pct']:.1f} % |
| Pack (cell block centre) | {s['battery_x_mm'] - s['nose_tip_x_mm']:.0f} mm behind the nose tip (model x {s['battery_x_mm']:.0f}); no tray travel since G21 (forward limit: the hatch seal band) |
| Trim (G22) | nose ballast cup at model x {trm.get('cup_x_mm', float('nan')):.0f} mm, up to {trm.get('cup_capacity_g', float('nan')):.0f} g; the pack up to {trm.get('pack_aft_room_mm', float('nan')):.0f} mm further aft if the nose piece is printed after the weigh-in |

Model x is the CAD and analysis datum: it starts {-s['nose_tip_x_mm']:.0f} mm aft of the nose tip (the G7 nose stretch).
Measure on the aircraft from the nose tip.

**Quick check.** The aft float struts sit on the CG line. Lift the aircraft on two fingertips under the wing, just
inboard of the aft struts: it should balance level.

**Hang check (measures the offset, no jig).**
1. Put the pack in and latch the hatch.
2. Pass a string loop round each wing, tight against the aft strut, and hang the aircraft from both loops.
3. The loops bear on the top skin about {dz:.0f} mm above the CG, so the aircraft hangs **level** when the CG is on
   target. Nose down means the CG is forward; nose up means it is aft.
4. Read the angle with a phone inclinometer on the canopy, or run `python3 tools/v21/g17.py --tilt <degrees>`.
5. **Nose up (CG aft):** add lead shot set in epoxy to the nose cup, about {ballast_per_mm:.1f} g per mm of offset,
   then hang it again. **Nose down (CG forward):** the pack cannot move inside a printed nose. This is why the nose piece
   ({trm.get('nose_piece')}) is printed last: weigh every other part into `config/v21_part_masses.json`, re-run G5, and
   print the nose with its hatch cut where the weighed CG puts the pack ({k:.1f} mm of pack per 1 mm of CG, up to
   {trm.get('pack_aft_room_mm', float('nan')):.0f} mm aft). Past that, tail ballast (no pocket drawn).

| Tilt | CG off by (ESTIMATE) | Nose up: nose ballast | Nose down: pack aft by (nose piece re-cut) |
|---|---|---|---|
{rows}

The 3 mm gate is about {spar_hang_tilt_deg(CG_TOL_MM, dz):.0f} deg of tilt. The hang height comes from the CAD
(ESTIMATE), so it scales these offsets, but it does not move the level point.

## Battery and power

| Item | Value |
|---|---|
| Pack | {s['pack']}: {cs.get('format', '21700')} cells, >= {cs.get('capacity_ah_min', 4.5)} Ah, >= {cs.get('continuous_a_min', 45):.0f} A continuous, DCIR <= {cs.get('dcir_mohm_max', 10):.0f} mOhm (measure every cell) |
| BATT_CAPACITY | {p['BATT_CAPACITY']:g} mAh |
| Low / critical voltage | {p['BATT_LOW_VOLT']:g} V / {p['BATT_CRT_VOLT']:g} V |
| Current sensor | BATT_CURR_PIN {p['BATT_CURR_PIN']:g}, BATT_VOLT_PIN {p['BATT_VOLT_PIN']:g}; scale from `g16.py --calibrate` |
| Lift motor current cap | Q_M_BAT_CURR_MAX {p['Q_M_BAT_CURR_MAX']:g} A; the EDF gives way first at RYC_AMAX 70 A |
| Hover / cruise endurance (model) | {s['hover_min']:.1f} min / {s['cruise_min']:.1f} min |
| Payload, most (model) | {s['payload_max_g']:.0f} g, at the CG |

## Speeds and limits

| Item | Value |
|---|---|
| Stall (trimmed, model) | {s['stall_ms']:.1f} m/s |
| AIRSPEED_MIN / CRUISE / MAX | {a['AIRSPEED_MIN']} / {a['AIRSPEED_CRUISE']} / {a['AIRSPEED_MAX']} m/s |
| Q_ASSIST_SPEED | {p['Q_ASSIST_SPEED']:g} m/s |
| Transition to AIRSPEED_MIN | about {tr} with the current share (Q_TRANS_FAIL {p['Q_TRANS_FAIL']:g} s) |
| Water touchdown | <= {s['touchdown_ms']} m/s sink rate (the primary spar and the saddle fuse are sized for it) |

## Param load order

1. Load `config/ardupilot/ryujin_v21_mini_BENCH_ONLY.param`. Reboot after Q_ENABLE, then after SCR_ENABLE.
2. Copy `ryujin_water.lua`, `ryujin_vanes.lua`, `ryujin_current.lua` and `ryujin_heat.lua` to APM/scripts on the SD card. Reboot, then
   re-load the file so that the RYW_ / RYV_ / RYC_ parameters take.
3. Second load: RYW_LEAK_ANA 15, and the BATT_AMP_PERVLT / BATT_AMP_OFFSET lines from the calibration.

## Before every flight (all must pass)

- The CG hangs level at the aft struts (above), the nose ballast cup is capped, and the hatch is latched.
- Battery at least {water.MIN_BATTERY_PCT:g} % before any water operation (the water gate refuses below it).
- Wind at most {water.MAX_WIND_M_S:g} m/s and waves at most {1000 * water.MAX_WAVE_HEIGHT_M:.0f} mm for water operations. Wave height is the pilot's reading (RYW_WAVE_MM).
- The leak sensor reads dry, and the bilge is dry after the last flight.
- The breakaway saddles are intact, with no whitening and no movement on the spar. Replace one after any hard
  touchdown.
- Props off for every bench and param change.
"""


def main(argv) -> int:
    if "--selftest" in argv:
        return _selftest()
    if "--tilt" in argv:
        i = argv.index("--tilt")
        try:
            t = float(argv[i + 1])
        except (IndexError, ValueError):
            print("usage: g17.py --tilt <nose-down degrees, negative for nose-up>")
            return 2
        res = run()
        cg = res["data"]["cg"]
        sh = res["data"]["sheet"]
        cup_x = (sh.get("trim") or {}).get("cup_x_mm")
        dz = cg["dz_mm"]
        off = spar_hang_offset_mm(t, dz)
        lo, hi = sorted(abs(spar_hang_offset_mm(t, dz * f)) for f in (1 - HANG_DZ_BAND, 1 + HANG_DZ_BAND))
        side = "forward" if off > 0 else "aft" if off < 0 else "on target"
        move = "aft" if off > 0 else "forward"
        print(f"CG about {abs(off):.1f} mm {side} of the strut line ({lo:.1f}-{hi:.1f} mm, ESTIMATE)"
              + (f"; move the pack about {abs(off) * cg['pack_mm_per_cg_mm']:.0f} mm {move}" if off else "")
              + (f" (it cannot go forward: add about {abs(off) * sh['mass_g'] / (cg['x_mm'] - cup_x):.0f} g to the nose cup)"
                 if off < 0 and cup_x is not None else "")
              + (" (in a printed nose: re-cut the nose piece after the weigh-in, or tail ballast)" if off > 0 else ""))
        return 0
    res = run()
    OUT_JSON.write_text(json.dumps(res, indent=1, default=float))
    SHEET.write_text(sheet_md(res))
    for f in res["findings"]:
        print(f"{f['status']:4s}  [{f['area']}] {f['item']}: {f['value']}")
    c = res["counts"]
    print(f"\nG17: {c[FAIL]} FAIL, {c[FLAG]} FLAG, {c[PASS]} PASS (ESTIMATE)")
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {SHEET.relative_to(ROOT)}")
    return 0


def _selftest() -> int:
    ref = {"listed": {"wingspan_mm": 1000, "wing_area_dm2": 50.0, "dry_weight_g": 1000, "battery_mah": [1000, 1000],
                      "esc_a": [60, 60], "cells_s": 4}}
    d = reference_derived(ref)
    checks = [
        ("AR = b^2/S", abs(d["AR"] - 2.0) < 1e-9),
        ("dry loading", abs(d["dry_g_dm2"] - 20.0) < 1e-9),
        ("tilt round trip", abs(spar_hang_offset_mm(spar_hang_tilt_deg(3.0, 12.0), 12.0) - 3.0) < 1e-9),
        ("level = on target", spar_hang_offset_mm(0.0, 12.0) == 0.0),
        ("nose-down = forward (+)", spar_hang_offset_mm(5.0, 12.0) > 0),
    ]
    bad = [n for n, ok in checks if not ok]
    for n in bad:
        print("FAIL", n)
    print(f"g17 self-test: {len(checks) - len(bad)}/{len(checks)} pass")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
