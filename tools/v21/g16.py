#!/usr/bin/env python3
"""V21 G16: the power-side FLAGs that design work can close before anything is bought (ESTIMATE).

    python3 tools/v21/g16.py                                   # report + analysis/v21_g16.json (standard library)
    python3 tools/v21/g16.py --calibrate "0:0.33,10.2:0.74,30.5:1.56"   # inline-meter amps : ADC volts pairs
    python3 tools/v21/g16.py --selftest

1. Transition current. A time-stepped transition from the hover to AIRSPEED_MIN on the G5 sizing's quasi-steady
   corridor (tools/v21/sizing.py: at each speed the cheapest split between wing, lift fans and EDF, with the lift
   ducts' ram drag). Two cases: the EDF at full throttle (what Plane may command; how it really commands the forward
   motor in this aircraft's transition is UNCONFIRMED), and the EDF held back by config/ardupilot/scripts/
   ryujin_current.lua so the total stays under RYC_AMAX. Without the share, Q_M_BAT_CURR_MAX would cut the LIFT fans.
2. Current-sensor scaling from bench readings (inline meter vs the ADC 14 voltage): BATT_AMP_PERVLT and
   BATT_AMP_OFFSET by least squares. Nothing here invents the sensor's scaling: it comes from the measurement.
3. Pack heat over a normal sortie (adiabatic, so high), next to G14's full-pack hover.
4. Primary spar tube options: the breakaway window and lift T/W for each tube size (availability is for the buyer
   to confirm; G15 drew 10 x 9 mm).

Quasi-steady and adiabatic: no pitch dynamics, gusts, sensor lag or cooling. SITL and the G7 bench tests replace it.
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

ROOT = g14.ROOT
OUT_JSON = ROOT / "analysis" / "v21_g16.json"
LUA_SHARE = ROOT / "config" / "ardupilot" / "scripts" / "ryujin_current.lua"
PASS, FLAG, FAIL, finding = g14.PASS, g14.FLAG, g14.FAIL, g14.finding

AVIONICS_W = sum(g14.OTHER_BAY_W.values())
CELL_A_MAX = 45.0               # A continuous per cell, the class the param file's Q_M_BAT_CURR_MAX was set from
# G16 cell specification (what to buy; no part number is named here): 21700, >= 4.5 Ah, >= 45 A continuous,
# DCIR <= 10 mOhm at 50 % charge (datasheet AC/DC IR; measure each cell before building the pack)
CELL_SPEC = {"format": "21700", "capacity_ah_min": 4.5, "continuous_a_min": CELL_A_MAX, "dcir_mohm_max": 10.0}
SORTIE = (("hover take-off and climb", 60.0), ("transition", None), ("cruise", 15 * 60.0),
          ("back-transition", 8.0), ("hover approach and landing", 60.0))
TUBES = ((8.0, 7.0), (9.0, 8.0), (10.0, 9.0), (10.0, 8.0))   # OD x ID mm; G15 drew 10 x 9
CARBON_KG_MM3 = 1.55e-6
SPAR_LEN_MM = 580.0


def lua_default(name: str, path: Path = LUA_SHARE):
    """A parameter default as the Lua script declares it (add_param(KEY, idx, "NAME", value))."""
    m = re.search(rf'add_param\(PARAM_KEY,\s*\d+,\s*"{name}",\s*([-0-9.]+)\)', path.read_text())
    return float(m.group(1)) if m else None


def _interp(rows: list, v: float, key: str) -> float:
    if v <= rows[0]["V"]:
        return rows[0].get(key, 0.0)
    for a, b in zip(rows, rows[1:]):
        if v <= b["V"]:
            f = (v - a["V"]) / (b["V"] - a["V"])
            return a.get(key, 0.0) + f * (b.get(key, 0.0) - a.get(key, 0.0))
    return rows[-1].get(key, 0.0)


def transition(sz: dict, amax: float | None = None, v_end: float | None = None, dt: float = 0.02,
               lift_cap_a: float | None = None) -> dict:
    """Accelerate level from the hover to v_end. The lift fans take what the corridor says at each speed; the EDF gets
    full power, or (amax set) whatever is left under amax. With lift_cap_a set and no share, the lift fans are the
    ones cut back when the total goes over it (Q_M_BAT_CURR_MAX): the lost lift is reported as a share of the weight."""
    rows = sorted((r for r in sz["corridor"] if r.get("forward_ok")), key=lambda r: r["V"])
    m = sz["mass_g"] / 1000
    W = m * g14.G
    vl, pmax, tst, vj = sz["v_load"], sz["cruise_max_w"], sz["cruise_static_n"], sz["cruise_jet_ms"]
    v_end = v_end or sz["airspeeds"]["AIRSPEED_MIN"]
    V = t = 0.0
    peak_a, worst_lift_loss, amp_s = 0.0, 0.0, 0.0
    while V < v_end:
        pf = 1000 * _interp(rows, V, "fan_kw")
        drag = _interp(rows, V, "drag_n")
        t_av = tst * max(0.0, 1 - V / vj)
        pe = pmax if amax is None else min(pmax, max(0.0, amax * vl - pf - AVIONICS_W))
        i = (pf + pe + AVIONICS_W) / vl
        if amax is None and lift_cap_a is not None and i > lift_cap_a and pf > 0:
            pf_ok = max(0.0, lift_cap_a * vl - pe - AVIONICS_W)
            fan_n = W * (1 - _interp(rows, V, "wing_share"))
            worst_lift_loss = max(worst_lift_loss, fan_n * (1 - (pf_ok / pf) ** (2 / 3)) / W)
        thrust = t_av * (pe / pmax) ** (2 / 3) if pmax > 0 else 0.0
        a = (thrust - drag) / m
        if a <= 1e-3:
            return {"completed": False, "stalled_at_ms": V, "t_s": t, "peak_a": peak_a, "lift_loss_frac": worst_lift_loss}
        peak_a = max(peak_a, i)
        amp_s += i * dt
        V += a * dt
        t += dt
        if t > 120:
            break
    return {"completed": V >= v_end, "t_s": t, "v_end": v_end, "peak_a": peak_a, "mean_a": amp_s / max(t, dt),
            "lift_loss_frac": worst_lift_loss}


def calibrate(points: list[tuple[float, float]]) -> dict:
    """Least-squares fit amps = PERVLT * (volts - OFFSET) through (amps, volts) pairs from an inline meter."""
    if len(points) < 2:
        raise ValueError("need at least two (amps, volts) readings")
    n = len(points)
    mv = sum(v for _a, v in points) / n
    ma = sum(a for a, _v in points) / n
    sxx = sum((v - mv) ** 2 for _a, v in points)
    if sxx <= 0:
        raise ValueError("the readings need different voltages (different currents)")
    k = sum((v - mv) * (a - ma) for a, v in points) / sxx
    b = ma - k * mv
    if k <= 0:
        raise ValueError("amps fall as volts rise: check the wiring and the pin")
    off = -b / k
    resid = max(abs(a - k * (v - off)) for a, v in points)
    return {"BATT_AMP_PERVLT": k, "BATT_AMP_OFFSET": off, "max_residual_a": resid, "n": n}


def parse_points(text: str) -> list[tuple[float, float]]:
    out = []
    for tok in re.split(r"[,\s]+", text.strip()):
        if tok:
            a, v = tok.split(":")
            out.append((float(a), float(v)))
    return out


def sortie_pack_c(sz: dict, trans: dict, r_cell: float) -> float:
    """Adiabatic pack temperature at the end of a normal sortie (hover / transition / cruise / back / hover)."""
    vl = sz["v_load"]
    i_hover = sz["hover_w"] / vl
    i_cruise = sz["battery_wh_usable"] * 60 / sz["cruise_min"] / vl
    r = 4 * r_cell / 2 + g14.PACK_R_EXTRA
    joules = 0.0
    for name, secs in SORTIE:
        if name == "transition":
            i, secs = trans["mean_a"], trans["t_s"]
        elif name == "cruise":
            i = i_cruise
        else:
            i = i_hover
        joules += i * i * r * secs
    return g14.T_AMB + joules / (g14.PACK_KG * g14.PACK_CP)


def tube_options(sz: dict, fuse: dict, cap_now: float, od_id_now: tuple) -> list:
    spacing = fuse["spacing_mm"]
    body_half = fuse["protect_n"] - 0.8 * cap_now / spacing
    mass_now = math.pi / 4 * (od_id_now[0] ** 2 - od_id_now[1] ** 2) * SPAR_LEN_MM * CARBON_KG_MM3
    rows = []
    for od, idd in TUBES:
        cap = g14.tube_moment_capacity(od, idd)
        protect = 0.8 * cap / spacing + body_half
        dm = (math.pi / 4 * (od ** 2 - idd ** 2) * SPAR_LEN_MM * CARBON_KG_MM3 - mass_now) * 1000
        tw = sz["tw"] * sz["mass_g"] / (sz["mass_g"] + dm)
        ratio = protect / fuse["flight_ult_n"]
        rows.append({"tube_mm": f"{od:.0f}x{idd:.0f}", "cap_nm": cap / 1000, "protect_n": protect, "window_ratio": ratio,
                     "mass_delta_g": dm, "tw": tw, "fuse_ok": ratio > 1.15, "tw_ok": tw >= 1.9 - 1e-9})
    return rows


def run() -> dict:
    sz = json.loads(g14.G5_JSON.read_text())["sizing"]
    params = g14.read_params()
    g14res = g14.run()
    out, data = [], {}
    if "corridor" not in sz:
        out.append(finding("power", "transition current", FAIL, "no corridor in analysis/v21_g5.json",
                           "Re-run the G5 build (tools/v21/g5.py) so the sizing carries the transition corridor."))
        return {"findings": out, "data": data, "counts": _counts(out)}
    cap_lift = params.get("Q_M_BAT_CURR_MAX", 0.0)
    amax = lua_default("AMAX") if LUA_SHARE.exists() else None
    full = transition(sz, lift_cap_a=cap_lift)
    share = transition(sz, amax=amax) if amax else None
    data["transition"] = {"full_edf": full, "share": share, "RYC_AMAX": amax, "Q_M_BAT_CURR_MAX": cap_lift,
                          "Q_TRANS_FAIL": params.get("Q_TRANS_FAIL")}
    t_fail = params.get("Q_TRANS_FAIL", 0) or 1e9
    out.append(finding("power", "transition at full EDF throttle (no current share)",
                       FLAG if full["peak_a"] > cap_lift else PASS,
                       f"peak {full['peak_a']:.0f} A vs Q_M_BAT_CURR_MAX {cap_lift:.0f} A; the lift fans would lose up to "
                       f"{100 * full['lift_loss_frac']:.0f} % of the weight in thrust; {full['t_s']:.1f} s to "
                       f"{full['v_end']:.0f} m/s",
                       "Quasi-steady corridor from the G5 sizing, level, EDF at 780 W. Q_M_BAT_CURR_MAX cuts the lift motors, "
                       "so over the cap the aircraft sinks while the wing is not yet flying.",
                       "Fly with ryujin_current.lua (below), or confirm in SITL that Plane never asks for full EDF in a "
                       "transition."))
    if share:
        ok = share["completed"] and share["peak_a"] <= amax + 0.5 and share["t_s"] < t_fail
        out.append(finding("power", "transition with the EDF current share (ryujin_current.lua)",
                           PASS if ok else FAIL,
                           f"peak {share['peak_a']:.0f} A (RYC_AMAX {amax:.0f} A, lift cap {cap_lift:.0f} A); "
                           f"{share['t_s']:.1f} s to {share.get('v_end', 0):.0f} m/s (+{share['t_s'] - full['t_s']:.1f} s; "
                           f"Q_TRANS_FAIL {t_fail:.0f} s); {share['peak_a'] / 2:.0f} A per cell vs {CELL_A_MAX:.0f} A",
                           "The EDF gives way first: the lift fans keep their full share and never meet Q_M_BAT_CURR_MAX. "
                           "The script is mode-independent (current only), lowers but never raises the EDF output, and "
                           "does nothing without a current reading.",
                           "SITL: a transition with RYC_ACTIVE logged; bench: hold the stand at hover current and run the "
                           "EDF up, the total must settle under RYC_AMAX. How the override and the water taxi cap interact "
                           "is UNCONFIRMED until then."))
    scale = params.get("BATT_AMP_PERVLT")
    out.append(finding("power", "current-sensor scaling", PASS if scale else FLAG,
                       f"BATT_AMP_PERVLT {scale}" if scale else "not set: needs three inline-meter readings",
                       "Only a measurement sets it. g16.py --calibrate fits BATT_AMP_PERVLT and BATT_AMP_OFFSET from "
                       "(meter amps : ADC 14 volts) pairs and prints the param lines.",
                       "WIRING.md section 13 step 8: idle, about 10 A and about 30 A on the stand; read amps on the "
                       "inline meter and the ADC 14 voltage (with BATT_AMP_PERVLT 1 and BATT_AMP_OFFSET 0 the reported "
                       "current is the volts). Cross-check against the test sheet that ships with the sensor."))
    trans = share or full
    pk = {}
    for r in g14.CELL_DCIR:
        pk[f"{1000 * r:.0f} mOhm"] = sortie_pack_c(sz, trans, r)
    data["sortie_pack_c"] = pk
    spec_c = sortie_pack_c(sz, trans, CELL_SPEC["dcir_mohm_max"] / 1000)
    data["cell_spec"] = dict(CELL_SPEC, sortie_end_c=spec_c)
    out.append(finding("power", "pack heat over a normal sortie at the G16 cell spec (2 min hover, 15 min cruise)",
                       PASS if spec_c <= g14.CELL_LIMIT else FLAG,
                       f"spec cell (<= {CELL_SPEC['dcir_mohm_max']:.0f} mOhm) {spec_c:.0f} degC; for comparison "
                       + ", ".join(f"{k} {v:.0f} degC" for k, v in pk.items()) + f" (limit {g14.CELL_LIMIT:.0f} degC)",
                       "Adiabatic from 35 degC: no cooling, so high. A 15 mOhm cell would go over the limit, so the G16 "
                       "cell spec asks for DCIR <= 10 mOhm, >= 4.5 Ah and >= 45 A continuous (21700). The G14 FLAG (a "
                       "full-pack hover) is about the W1 hover test, not a normal flight.",
                       "Measure each cell's DCIR before building the pack (reject > 10 mOhm); log the pack temperature on "
                       "W1 and stop the W1 hover at 55 degC."))
    st = g14res["data"]["structure"]
    rows = tube_options(sz, st["fuse"], st["primary_spar"]["cap_nmm"], tuple(st["primary_spar"]["od_id_mm"]))
    data["tubes"] = rows
    good = [r["tube_mm"] for r in rows if r["fuse_ok"] and r["tw_ok"]]
    out.append(finding("structure", "primary spar tube options (fuse window and lift T/W)", PASS if good else FLAG,
                       "; ".join(f"{r['tube_mm']}: window x{r['window_ratio']:.2f}, {r['mass_delta_g']:+.1f} g, T/W "
                                 f"{r['tw']:.3f}" for r in rows),
                       "Window = the saddle release force over the 1.5 x flight force (needs > 1.15). G15 drew 10 x 9; "
                       f"sizes that pass both: {', '.join(good) or 'none'}. Which sizes can be bought is UNCONFIRMED.",
                       "Buy the first size that passes both and is in stock; measure OD and ID; if it differs, set "
                       "SPAR_OD_ID_MM in tools/v21/g5.py and re-run G5 and G14."))
    return {"basis": "ESTIMATE: G16 power-side checks (tools/v21/g16.py) on the G5 sizing with the G15 fixes",
            "counts": _counts(out), "findings": out, "data": data}


def _counts(out):
    return {s: sum(1 for f in out if f["status"] == s) for s in (PASS, FLAG, FAIL)}


def _selftest() -> int:
    c = calibrate([(0.0, 0.5), (10.0, 1.0), (20.0, 1.5)])
    flat = {"mass_g": 1000.0, "v_load": 10.0, "cruise_max_w": 100.0, "cruise_static_n": 10.0, "cruise_jet_ms": 1e9,
            "airspeeds": {"AIRSPEED_MIN": 5},
            "corridor": [{"V": 0.0, "forward_ok": True, "fan_kw": 0.0, "drag_n": 0.0}, {"V": 50.0, "forward_ok": True, "fan_kw": 0.0, "drag_n": 0.0}]}
    tr = transition(flat)
    checks = [
        ("calibration slope 20 A/V", abs(c["BATT_AMP_PERVLT"] - 20.0) < 1e-9),
        ("calibration offset 0.5 V", abs(c["BATT_AMP_OFFSET"] - 0.5) < 1e-9),
        ("no drag, 10 N on 1 kg: 5 m/s in 0.5 s", abs(tr["t_s"] - 0.5) < 0.03),
        ("a current share caps the peak", transition(flat, amax=5.0)["peak_a"] <= 5.0 + 1e-9),
        ("the Lua script declares RYC_AMAX", lua_default("AMAX") is not None),
    ]
    bad = [n for n, ok in checks if not ok]
    for n in bad:
        print("FAIL", n)
    print(f"g16 self-test: {len(checks) - len(bad)}/{len(checks)} pass")
    return 1 if bad else 0


def main(argv) -> int:
    if "--selftest" in argv:
        return _selftest()
    if "--calibrate" in argv:
        i = argv.index("--calibrate")
        if i + 1 >= len(argv):
            print('usage: g16.py --calibrate "amps:volts,amps:volts,..."')
            return 2
        try:
            c = calibrate(parse_points(argv[i + 1]))
        except ValueError as e:
            print(f"calibration refused: {e}")
            return 2
        print(f"# from {c['n']} inline-meter readings; worst residual {c['max_residual_a']:.2f} A")
        print(f"BATT_AMP_PERVLT,{c['BATT_AMP_PERVLT']:.3f}")
        print(f"BATT_AMP_OFFSET,{c['BATT_AMP_OFFSET']:.4f}")
        return 0
    res = run()
    OUT_JSON.write_text(json.dumps(res, indent=1, default=float))
    for f in res["findings"]:
        print(f"{f['status']:4s}  [{f['area']}] {f['item']}: {f['value']}")
    c = res["counts"]
    print(f"\nG16: {c[FAIL]} FAIL, {c[FLAG]} FLAG, {c[PASS]} PASS (ESTIMATE; see docs/V21_G16_POWER.md)")
    print(f"wrote {OUT_JSON.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
