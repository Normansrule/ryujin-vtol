#!/usr/bin/env python3
"""V21 "Ryujin" G14: is the assembled mini buildable as drawn? Fits, joints, struts, heat, harness, mass and CG.

    python3 tools/v21/g14.py                   # analysis/v21_g14.json + a PASS / FLAG / FAIL table (seconds, stdlib only)
    python3 tools/v21/g14.py --refresh-ledger  # re-derive analysis/v21_mass_ledger.json from the G5 model (needs the
                                               # CAD venv: numpy, trimesh, manifold3d; about 1 minute)
    python3 tools/v21/g14.py --selftest

Screening hand calculations, not a stress analysis or a flight clearance. Every input below is an ESTIMATE unless it
says otherwise: the printer deviations come from no coupon yet, the material allowables are handbook-class values for
the material family (not for a chosen filament or tube), and the loads come from simple momentum and impact reasoning,
not from a certification basis. Each finding names the test that replaces its ESTIMATE. A PASS here means "the hand
calculation does not stop the build", never "proven".

Inputs: analysis/v21_g5.json (the G5 sizing: mass, CG, fan thrust), analysis/v21_mass_ledger.json (every mass item
with its position, from the G5 model), config/ardupilot/ryujin_v21_mini_BENCH_ONLY.param (the port map),
config/v21_part_masses.json (weighed part masses replace the estimates as they come in).
Positions in the ledger are full-scale metres (the V20 frame); this file works in mini millimetres (x 100).
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
G5_JSON = ROOT / "analysis" / "v21_g5.json"
LEDGER_JSON = ROOT / "analysis" / "v21_mass_ledger.json"
OUT_JSON = ROOT / "analysis" / "v21_g14.json"
PARAM_FILE = ROOT / "config" / "ardupilot" / "ryujin_v21_mini_BENCH_ONLY.param"
PART_MASSES = ROOT / "config" / "v21_part_masses.json"

G = 9.80665
PASS, FLAG, FAIL = "PASS", "FLAG", "FAIL"


def finding(area: str, item: str, status: str, value: str, basis: str, action: str = "") -> dict:
    assert status in (PASS, FLAG, FAIL)
    return {"area": area, "item": item, "status": status, "value": value, "basis": basis, "action": action}


# =================================================================================================================
# 1. Fits: tolerance stack-ups (mini mm)
# =================================================================================================================
# Bambu Lab P1S, 0.4 mm nozzle, no compensation (ESTIMATE until the W0 fit coupons): an internal diameter prints
# 0.05-0.20 mm under size, an external one 0.05 under to 0.15 mm over. Positional error of a feature on one printed
# piece +/-0.15 mm; across two pieces glued together +/-0.30 mm.
HOLE_DEV = (-0.20, +0.05)       # deviation of a printed hole diameter from CAD (mm)
SHAFT_DEV = (-0.05, +0.15)      # deviation of a printed external diameter from CAD (mm)
POS_ONE_PIECE = 0.15
POS_GLUED = 0.30


def clearance(hole_nom: float, shaft_nom: float, hole_dev=HOLE_DEV, shaft_dev=SHAFT_DEV) -> dict:
    """Diametral clearance (mm) of a shaft in a hole, nominal and worst-case min / max. Negative = interference."""
    return {"nominal": hole_nom - shaft_nom,
            "min": (hole_nom + hole_dev[0]) - (shaft_nom + shaft_dev[1]),
            "max": (hole_nom + hole_dev[1]) - (shaft_nom + shaft_dev[0])}


# Lift-fan pod: the duct bore is opened by exactly the liner wall (g5.POD_T), so liner OD = bore = 158.6 mm in CAD.
DUCT_ID_MM = 157.0              # v20params.DUCT_ID (mini)
POD_T_MM = 0.8                  # g5.POD_T (mini; G19, was 1.5)
POD_BORE_OPEN_MM = 0.20         # G14 proposal: open the bore a further 0.20 mm on radius (0.40 mm on diameter)
PROP_D_MM = 152.4               # 6-inch prop
TIP_GAP_CAD_MM = 2.1            # G12: measured in the CAD from the blade tip to the pod liner
# radial tip-gap losses, worst case (mm, ESTIMATE): liner bore under size (radius), liner out of round / warp, motor
# spider concentricity on the liner, bearing + shaft play, prop tip radius over nominal
TIP_LOSSES = {"liner bore under size (radius)": 0.10, "liner out of round / warp": 0.20,
              "motor spider concentricity": 0.20, "bearing and shaft play": 0.05, "prop radius over nominal": 0.25}

SPAR_FITS = {"main spar 6 mm tube in 6.6 mm hole": (6.6, 6.0, (-0.05, 0.05)),
             "centre spar 4 mm tube in 4.6 mm hole": (4.6, 4.0, (-0.05, 0.05))}
M4_CLEAR_HOLE = 4.5             # ISO 273 medium clearance hole for M4 (G14; G18 uses coarse 4.8, see g18.py)
M4_MAJOR = 4.0

# Nose-hatch seal: a round silicone cord in a printed groove, the hatch screwed down. Squeeze window 15-40 % of the cord
# (ESTIMATE for a soft static face seal). Each mating face +/-0.15 mm; flange warp over the 155 mm hatch 0.30 mm.
SQUEEZE_OK = (0.15, 0.40)
FACE_TOL = 0.15
HATCH_WARP = 0.30


def squeeze_range(cord_d: float, groove_depth: float, warp: float = HATCH_WARP) -> tuple:
    """(min, max) squeeze fraction of a cord in a groove with both faces' tolerance and the flange warp stacked."""
    var = 2 * FACE_TOL + warp
    return (cord_d - (groove_depth + var)) / cord_d, (cord_d - (groove_depth - var)) / cord_d


def tip_gap(radial_clearance_max: float) -> dict:
    """Tip gap (mm): CAD value, worst case (all losses + the liner shifted fully to one side) and RSS."""
    losses = dict(TIP_LOSSES, **{"liner shift in its bore": radial_clearance_max})
    wc = TIP_GAP_CAD_MM - sum(losses.values())
    rss = TIP_GAP_CAD_MM - math.sqrt(sum(v * v for v in losses.values()))
    return {"cad": TIP_GAP_CAD_MM, "worst": wc, "rss": rss, "losses": losses}


def fits(g15: dict | None = None) -> tuple[list, dict]:
    out, data = [], {}
    g15 = g15 or {}
    open_r = g15.get("pod_clear_mm_radius", 0.0)
    bore = DUCT_ID_MM + 2 * POD_T_MM
    drawn = clearance(bore + 2 * open_r, bore)
    proposed = drawn
    data["pod_in_duct"] = {"bore_open_mm_radius": open_r, "clearance": drawn,
                           "line_to_line_g5": clearance(bore, bore)}
    out.append(finding("fits", "fan pod liner in the duct bore", FAIL if drawn["min"] < 0 else PASS,
                       f"bore opened {open_r:.2f} mm on radius: {drawn['nominal']:+.2f} nominal, {drawn['min']:+.2f} to "
                       f"{drawn['max']:+.2f} mm diametral (G5 line-to-line was {data['pod_in_duct']['line_to_line_g5']['min']:+.2f} worst)",
                       f"G15 opens the duct bore 0.20 mm on radius past the {POD_T_MM} mm liner wall (G19: was 1.5 mm): a slip fit that swaps by hand. "
                       "The liner is located by its flange and the pod connector.",
                       "W0 fit coupon (a 30 mm-tall ring of each) first; W0 pods_interchangeable with all four pods in all four ducts."))
    tg_now, tg_new = tip_gap(0.0), tip_gap(max(0.0, proposed["max"]) / 2)
    data["tip_gap_mm"] = {"line_to_line": tg_now, "proposed": tg_new}
    st = PASS if tg_new["worst"] >= 1.0 else (FLAG if tg_new["worst"] > 0.3 else FAIL)
    out.append(finding("fits", "prop tip gap with the slip-fit liner", st,
                       f"CAD {tg_new['cad']:.2f}, RSS {tg_new['rss']:.2f}, worst case {tg_new['worst']:.2f} mm",
                       "Worst case stacks every radial loss plus the liner shifted fully to one side of its bore. The G7 W0 band "
                       "is 1.5-3.0 mm (1.0 mm = fix): the RSS sits in it, the worst case on its edge.",
                       "W0 tip_gap_mm_min with a feeler gauge at 8 positions per pod; shim the liner with tape if one side is under 1.0 mm."))
    out.append(finding("fits", "0.8 mm slats and pod liner wall (G19)", FLAG,
                       f"slats 0.8 mm and liner {POD_T_MM} mm, both LW-ASA (liner since G20), counted solid at their drawn volume",
                       "G19 thinned them from 1.2 / 1.5 mm to two 0.4 mm perimeters to claw back mass. A 145 mm slat that thin "
                       "may flutter or sag, and a thin liner may not hold round out of its bore (UNCONFIRMED).",
                       "Print one vane set and one liner: weigh both into config/v21_part_masses.json, run the vanes on the stand "
                       "at full lift power and watch for flutter, check the liner round to 0.2 mm in its bore."))
    out.append(finding("fits", "float shells in LW-ASA (G20)", FLAG, "both floats LW-ASA (were PETG), -30 g; the belly stays PETG",
                       "G20 (Alek's choice) to win back mass. A foamed shell is weaker at a bow-first touchdown than PETG and may "
                       "take up water (UNCONFIRMED); the struts and their sockets are unchanged.",
                       "Float coupon: print a 60 mm float nose in LW-ASA, drop it bow-first at 1.0 m/s equivalent and soak it 24 h; "
                       "weigh before and after. W3 float soak with the real floats."))
    data["spars"] = {}
    fits_now = dict(SPAR_FITS)
    if g15.get("primary_spar"):
        od = g15["primary_spar"]["od_id_mm"][0]
        fits_now.pop("centre spar 4 mm tube in 4.6 mm hole")
        fits_now[f"primary spar {od:.0f} mm tube in {od + 0.6:.1f} mm hole and saddles"] = (od + 0.6, od, (-0.05, 0.05))
    for name, (hole, shaft, sdev) in fits_now.items():
        c = clearance(hole, shaft, shaft_dev=sdev)
        data["spars"][name] = c
        out.append(finding("fits", name, PASS if c["min"] > 0.1 else FLAG,
                           f"{c['min']:+.2f} to {c['max']:+.2f} mm", "G5 cuts spar holes 0.3 mm over on radius. Tube OD +/-0.05 mm (ESTIMATE).",
                           "Bed the spars in the fuselage sockets with a thin epoxy/microballoon sleeve only after the dry fit, or "
                           "the up-to-0.7 mm slop lets the wing rock under the bolts."))
    import g18  # late: g18 imports this module
    wb = g18.wing_bolts()
    data["wing_bolts"] = wb
    out.append(finding("fits", "nylon M4 wing bolts: coarse holes, transfer-drilled", PASS if wb["ok"] else FLAG,
                       f"{wb['transfer_worst_mm']:.2f} mm worst against {wb['allowance_radial_mm']:.2f} mm radial allowance "
                       f"(medium holes on the glued pattern were {wb['g14_medium_hole_glued']['clearance_min']:.2f} mm against "
                       f"{wb['g14_medium_hole_glued']['positional_mm']:.2f} mm)",
                       "G18: the bolts only retain since G15, so ISO 273 coarse 4.8 mm holes; the inserts go into the glued "
                       "fuselage first and the wing is marked from them, so the glued-piece error drops out (tools/v21/g18.py).",
                       "Bed the spars, then transfer screws, punch, 2 mm pilot on a drill press, open to 4.8 mm."))
    seal = g18.seal_design(g18.cut_outline(g18.read_stl(g18.HATCH_STL)))
    pk = seal["pick"]
    data["hatch_seal"] = {"g18_radial": {"cord_mm": pk["cord_mm"], "gland_depth_mm": pk["depth_mm"], "squeeze": pk["squeeze"],
                                         "added_g": seal["added_g"], "pack_clear_needed_mm": seal["pack_clear_needed_mm"]}}
    for cord, depth in ((2.0, 1.5), (3.0, 2.2)):
        data["hatch_seal"][f"G14 face seal: {cord:.0f} mm cord, {depth} mm groove"] = list(squeeze_range(cord, depth))
    g20 = json.loads(g18.G5_JSON.read_text()).get("g20_seal", {})
    lift = g20.get("lift_out_margin_mm")
    drawn = bool(g20.get("drawn")) and bool(g20.get("pack_fits_with_seal_band")) and lift is not None and lift >= 0
    data["hatch_seal"]["g21_drawn"] = {"drawn": bool(g20.get("drawn")), "lift_out_margin_mm": lift, "hatch_end_mm": g20.get("hatch_end_mm")}
    sq = (f"G18 radial seal: {pk['cord_mm']:g} mm cord {100 * pk['squeeze'][0]:.0f}-{100 * pk['squeeze'][1]:.0f} % "
          f"(window {100 * SQUEEZE_OK[0]:.0f}-{100 * SQUEEZE_OK[1]:.0f} %)")
    if drawn:
        out.append(finding("fits", "nose-hatch seal", PASS,
                           sq + f", drawn in the CAD (G21): {seal['added_g']:.0f} g in the ledger, pack clear of the seal band, "
                           f"lift-out {lift:.2f} mm to spare",
                           "The G5 lid has vertical end faces and a 1.2 mm edge: no face seal can be squeezed there, so G18 sized a "
                           "radial cord on a bonded coaming. G21 lengthens the hatch ends to clear the seal's end bands and refits the "
                           "pack aft (docs/V21_G21_SEAL.md). Design check only: NOT leak-tested, so not waterproof.",
                           "Seal coupon (60 mm coaming + skirt with the cord), then the W3 leak test on the real hatch."))
    else:
        out.append(finding("fits", "nose-hatch seal", FLAG,
                           sq + f", but not in the CAD: +{seal['added_g']:.0f} g "
                           f"and {seal['pack_clear_needed_mm']:.1f} mm of pack room against 2.5 mm",
                           "The G5 lid has vertical end faces and a 1.2 mm edge: no face seal can be squeezed there. G18 sizes a radial "
                           "cord on a bonded coaming that passes the squeeze window; tools/v21/g5.py does not draw it (DRAW_SEAL).",
                           "Draw the seal (docs/V21_G21_SEAL.md)."))
    out.append(finding("fits", "4S2P pack in the nose bay", FLAG, "2.5 mm cell-to-skin allowance",
                       "G5 fit allows 1.2 mm wall + 1.3 mm foam round bare 21.7 mm cells. Nickel strip, fish paper and the pack "
                       "wrap take about 1 mm a side (ESTIMATE), leaving about 0.3 mm of foam.",
                       "W0 pack_fits with the real wrapped pack before printing the rest of the fuselage."))
    return out, data


# =================================================================================================================
# 2. Structure: wing root, carry-through, breakaway bolts, float struts (mini N, mm)
# =================================================================================================================
# Allowables (ESTIMATE, material-family values knocked down for printing and moisture; replace with coupon tests):
CARBON_SIGMA = 600.0            # MPa, pultruded carbon tube in bending (typical vendor flexural 1,000-1,500 MPa)
SPAR_MAIN = (6.0, 4.0)          # OD, ID mm (wall UNCONFIRMED: measure the tube; a solid rod is about 25 % stronger)
SPAR_CENTRE = (4.0, 2.0)
BEARING_LWASA = 10.0            # MPa, foamed LW-ASA under a pin
BEARING_SOLID = 25.0            # MPa, solid ASA / PETG under a pin
PETG_Z = 20.0                   # MPa, PETG across layers (a vertical strut bends across its layers)
NYLON_UTS_DRY = 75.0            # MPa, PA66 bolt; wet nylon loses about a third (it absorbs water: an amphibian is wet)
NYLON_WET = 0.65
NYLON_SHEAR = 0.6               # shear / tensile
M_STRESS_AREA = {"M3": 5.03, "M4": 8.78}   # mm2 (ISO 898 tensile stress area)
SF_ULT = 1.5                    # ultimate / limit load

Y_JOINT = 54.0                  # mm: the fuselage side wall at the spar line (CAD section x 310-540 mm: half width 53.3-54)
SOCKET_LEN = 13.0               # mm: main-spar halves start at y 40 (hole) inside a 53 mm half-width: 13 mm engagement
SPAR_MAIN_X, SPAR_CENTRE_X = 540.5, 346.0
WING_OUTBOARD_FRACTION = 0.85   # of the wing_R/L ledger mass that lies outboard of the joint (ESTIMATE)

# Loads (ESTIMATE)
HOVER_FAN_T_MAX_KG = 0.95       # sizing rotor_tmax_kg (ESTIMATE until W1)
N_MANOEUVRE = 2.5               # fixed-wing pull-up limit load factor for the mini (ESTIMATE; no ArduPilot limit relied on)
TOUCH_V = 1.0                   # m/s sink rate onto water: twice ArduPilot's default Q_LAND_SPEED (0.5 m/s)
STOP_D = 0.010                  # m over which the float/hull stops it (ESTIMATE: a quarter of the 39 mm draft)
FLOAT_SHARE = 0.5               # of the aircraft's mass one float stops in a heeled touchdown (the V-belly takes the rest)
FLOAT_X0, FLOAT_X1, FLOAT_Y = 155.0, 355.0, 275.0
STRUT_X, STRUT_D = 310.0, 9.0   # G5: one 9 mm printed strut per float at x 310 mm
WING_LE_AT_FLOAT = 244.0        # CAD section of the wing at y 275 mm: leading edge x 244, trailing edge 784
TWO_STRUTS = (262.0, 346.0)     # G14 proposal: forward strut 18 mm behind the LE, aft strut on the centre-spar line
CARBON_ROD_D = 4.0              # proposed strut rods (mm, solid)
EPOXY_PETG_SHEAR = 5.0          # MPa bonded socket (ESTIMATE, abraded PETG)
SOCKET_EMBED = 15.0             # mm


def tube_I(od: float, idd: float) -> float:
    return math.pi * (od ** 4 - idd ** 4) / 64


def tube_moment_capacity(od: float, idd: float, sigma: float = CARBON_SIGMA) -> float:
    """N mm at which the extreme fibre reaches sigma."""
    return sigma * tube_I(od, idd) / (od / 2)


def socket_bearing(moment_nmm: float, d: float, length: float) -> float:
    """Peak bearing pressure (MPa) of a rigid pin carrying a moment in a socket: p = 6 M / (d L^2)."""
    return 6 * moment_nmm / (d * length ** 2)


def impact_accel(v: float = TOUCH_V, d: float = STOP_D) -> float:
    """m/s2 to stop v over d at constant deceleration."""
    return v * v / (2 * d)


def outboard_items(ledger: list, side: int = 1) -> list:
    """(name, kg, x_mm, y_mm) of the items that ride on one wing outboard of the joint. Pod liners (lumped on the
    centreline in G5) are put back on their ducts; items whose side is unknown stay inboard (conservative for relief)."""
    out = []
    for n, kg, p, _g in ledger:
        x, y = p[0] * 100, p[1] * 100
        if n.startswith("G5 drop-in fan pod liners"):
            for dx, dy in ((256.0, 143.0), (436.0, 233.0)):
                out.append((n + " (one)", kg / 4, dx, side * dy))
            continue
        if side * y <= Y_JOINT:
            continue
        if n in ("wing_R", "wing_L"):
            kg *= WING_OUTBOARD_FRACTION
        out.append((n, kg, x, y))
    return out


def fan_positions(side: int = 1) -> list:
    return [(256.0, side * 143.0), (436.0, side * 233.0)]


def root_moment(thrusts_n: list, items: list, n_g: float, point_loads: list = ()) -> float:
    """Wing-root bending (N mm, positive = tip up) at Y_JOINT on the right wing: fan thrusts up, inertia of the outboard
    items down at n_g, plus extra point loads [(F up N, y mm)]."""
    m = sum(t * (y - Y_JOINT) for t, (_x, y) in zip(thrusts_n, fan_positions()))
    m -= sum(kg * G * n_g * (y - Y_JOINT) for _n, kg, _x, y in items)
    m += sum(f * (y - Y_JOINT) for f, y in point_loads)
    return m


def touchdown_limit(items: list, mass_kg: float, capacity_nmm: float, fuse_frac: float = 1.0,
                    stop_d: float = STOP_D) -> float:
    """Highest sink rate (m/s) whose one-float touchdown keeps SF_ULT x root moment under capacity_nmm.
    M = (g + a) * K with K = share * mass * (y_float - y_joint) - sum(m (y - y_joint)); a = v^2 / (2 d)."""
    k = FLOAT_SHARE * mass_kg * (FLOAT_Y - Y_JOINT) - sum(kg * (y - Y_JOINT) for _n, kg, _x, y in items)
    a = fuse_frac * capacity_nmm / (SF_ULT * k) - G
    return math.sqrt(2 * stop_d * a) if a > 0 else 0.0


def strut_bending_stress(moment_nmm: float, d: float = STRUT_D) -> float:
    return moment_nmm / (math.pi * d ** 3 / 32)


def two_strut_reactions(f: float, x_cp: float, xa: float, xb: float) -> tuple[float, float]:
    """Axial reactions (N, + = compression) of two struts at xa < xb carrying a vertical float load f at x_cp."""
    rb = f * (x_cp - xa) / (xb - xa)
    return f - rb, rb


PETG_SHEAR = 25.0               # MPa, PETG in-plane shear (a saddle web printed flat; ESTIMATE)
SADDLE_LEN = 14.0               # mm along x of each saddle block (g5 SADDLE 2 x dx)
OP_TOUCH_V = 0.5                # m/s: the G15 operating limit for water touchdowns (ArduPilot's default Q_LAND_SPEED)


def saddle_forces(m_right: float, m_left: float, v_body: float, spacing: float) -> float:
    """Worst saddle force (N): the body hangs on the continuous spar at two saddles; the imbalance of the two root
    moments is a couple over the saddle spacing, plus half the body's own inertia."""
    return abs(m_right - m_left) / spacing + v_body / 2


def structure(ledger: list, mass_kg: float, g15: dict | None = None) -> tuple[list, dict]:
    out, data = [], {}
    g15 = g15 or {}
    W = mass_kg * G
    items = outboard_items(ledger)
    items_l = outboard_items(ledger, -1)
    m_out = sum(i[1] for i in items)
    t_hover, t_max = W / 4, HOVER_FAN_T_MAX_KG * G
    y_lift = 4 * 500.0 / (3 * math.pi)
    wing_lift_frac = 0.85

    def touchdown(v):
        a = impact_accel(v)
        n = 1 + a / G
        f = FLOAT_SHARE * mass_kg * (G + a)
        return root_moment([0, 0], items, n, [(f, FLOAT_Y)]), n, f

    m_op, n_op, f_op = touchdown(OP_TOUCH_V)
    m_abuse, n_ab, f_ab = touchdown(TOUCH_V)
    cases = {
        "hover 1 g": root_moment([t_hover, t_hover], items, 1.0),
        "full lift thrust (T/W 1.9 climb)": root_moment([t_max, t_max], items, 4 * t_max / W),
        "roll saturation: one side at full thrust": root_moment([t_max, t_max], items, 1.0),
        f"cruise pull-up {N_MANOEUVRE} g": root_moment([0, 0], items, N_MANOEUVRE, [(N_MANOEUVRE * W / 2 * wing_lift_frac, y_lift)]),
        f"one-float water touchdown {OP_TOUCH_V} m/s (operating limit)": m_op,
    }
    crit = max(cases, key=lambda k: abs(cases[k]))
    m_ult = SF_ULT * abs(cases[crit])
    data["root_moment_nmm"] = cases
    data["abuse_touchdown_nmm"] = {f"{TOUCH_V} m/s": m_abuse}
    data["outboard_mass_g"] = m_out * 1000
    data["impact"] = {"op": {"v": OP_TOUCH_V, "n": n_op, "float_force_n": f_op}, "abuse": {"v": TOUCH_V, "n": n_ab, "float_force_n": f_ab}}
    prim = g15.get("primary_spar")
    od, idd = prim["od_id_mm"] if prim else SPAR_CENTRE
    cap = tube_moment_capacity(od, idd)
    data["primary_spar"] = {"od_id_mm": [od, idd], "cap_nmm": cap, "one_piece": bool(prim)}
    ms = cap / m_ult - 1
    out.append(finding("structure", f"wing-root bending on the one-piece primary spar (critical: {crit})",
                       PASS if (prim and ms >= 0) else FAIL,
                       f"ultimate {m_ult / 1000:.2f} N m vs {cap / 1000:.2f} N m ({od:.0f}x{idd:.0f} mm); margin {100 * ms:+.0f} %",
                       "Limit moments at y 54 mm: " + ", ".join(f"{k} {v / 1000:.2f}" for k, v in cases.items()) +
                       f" N m. G15: the centre spar is one 10 mm tube through the body to y +/-290 mm, so the root moment stays in "
                       f"carbon. {CARBON_SIGMA:.0f} MPa allowable, x{SF_ULT}; tube wall UNCONFIRMED until measured.",
                       "Root bending test on the bare spar + saddles before skins (to 1.5 x the 0.5 m/s touchdown moment)."))
    out.append(finding("structure", "main-spar halves carry no bending (loose sockets, aft pitch/torsion pins)", FLAG,
                       "6 mm halves in 6.6 mm holes, 13 mm in the body",
                       "G15 gives all root bending to the primary spar. The halves only take load once their 0.35-0.70 mm "
                       "clearance closes; how much they then pick up is UNCONFIRMED (stiffness sharing, not modelled).",
                       "Leave the halves unbonded in the body; check in the root test that the sockets stay unmarked."))
    # the fuse: two saddle blocks hold the body on the spar
    spacing = sum(g15.get("saddle_mm", {}).get("y", [40.0, 52.0]))     # y0 + y1 = the distance between saddle centres
    m_body = mass_kg - 2 * m_out
    m_left_op = root_moment([0, 0], items_l, n_op)       # the other wing: inertia only (its float is off the water)
    f_flight = SF_ULT * max(saddle_forces(m_op, -m_left_op, m_body * G * n_op, spacing),
                            saddle_forces(cases["roll saturation: one side at full thrust"], cases["hover 1 g"], m_body * G, spacing))
    f_protect = 0.8 * cap / spacing + m_body * G / 2     # the fuse must go before the spar reaches 80 % (body at 1 g)
    f_fuse = math.sqrt(f_flight * f_protect) if f_protect > f_flight else f_flight
    web_t = f_fuse / (2 * PETG_SHEAR * SADDLE_LEN)
    f_abuse = saddle_forces(m_abuse, -root_moment([0, 0], items_l, n_ab), m_body * G * n_ab, spacing)
    data["fuse"] = {"spacing_mm": spacing, "flight_ult_n": f_flight, "protect_n": f_protect, "rating_n": f_fuse,
                    "web_mm": web_t, "abuse_1ms_n": f_abuse}
    st = PASS if f_protect > 1.15 * f_flight else (FLAG if f_protect > f_flight else FAIL)
    out.append(finding("structure", "breakaway fuse: saddle blocks let go between flight loads and spar strength",
                       st if g15.get("saddle_mm") else FAIL,
                       f"window {f_flight:.0f}-{f_protect:.0f} N per saddle; rate it {f_fuse:.0f} N: shear web {web_t:.2f} mm "
                       f"x 2 x {SADDLE_LEN:.0f} mm in PETG; a {TOUCH_V} m/s touchdown puts {f_abuse:.0f} N on it",
                       "The body hangs on the continuous spar at two printed saddles. A tip strike or a hard touchdown bends the "
                       "spar; before it reaches 80 % of its strength the saddle web shears and the wing-and-spar unit leaves the "
                       "body. The nylon bolts are retainers only. Low end: 1.5 x the worst of the 0.5 m/s touchdown and roll "
                       "saturation.",
                       "Print saddle coupons and shear them on the bench: the web is set by test, not by this number. A 1.0 m/s "
                       "touchdown is meant to break the fuse (replaceable), not the spar."))
    v_ok = touchdown_limit(items, mass_kg, cap)
    data["touchdown_limit_m_s"] = {"spar_x1.5": v_ok}
    out.append(finding("structure", "highest one-float water touchdown the primary spar takes (x1.5)",
                       PASS if v_ok >= OP_TOUCH_V else FAIL,
                       f"{v_ok:.2f} m/s (operating limit {OP_TOUCH_V} m/s, stopped in {1000 * STOP_D:.0f} mm)",
                       "The water touchdown sets the wing root; flight loads are small.",
                       "Water landings at <= 0.5 m/s sink rate (Q_LAND_SPEED 50 cm/s; slower final over water); the W3b drop "
                       "test replaces the 10 mm stopping distance."))
    # float struts as drawn
    sx = g15.get("strut_x_mm")
    x_cp_bow = FLOAT_X0 + (FLOAT_X1 - FLOAT_X0) / 3
    if sx:
        ra, rb = two_strut_reactions(f_ab, x_cp_bow, *sx)
        d = g15.get("strut_rod_d_mm", CARBON_ROD_D)
        emb = min([g15.get("strut_embed_mm", SOCKET_EMBED)] + list(g15.get("strut_embed_wing_mm", {}).values()))
        pull = math.pi * d * emb * EPOXY_PETG_SHEAR
        worst = max(abs(ra), abs(rb)) * SF_ULT
        data["float_struts"] = {"x_mm": sx, "reactions_abuse_n": [ra, rb], "socket_pullout_n": pull, "ultimate_n": worst}
        out.append(finding("structure", "float struts: two carbon rods per float", PASS if worst < pull else FAIL,
                           f"bow-first at {TOUCH_V} m/s: {ra:+.0f} / {rb:+.0f} N (+ = compression); ultimate {worst:.0f} N vs "
                           f"{pull:.0f} N bonded-socket pull-out",
                           f"{d:.0f} mm carbon rods at x {sx[0]:.0f} and {sx[1]:.0f} mm in epoxied sockets (shallowest {emb:.1f} mm: the aft "
                           "wing socket stops 0.5 mm under the primary spar); checked at the abuse touchdown, not the operating one.",
                           "The forward socket sits 18 mm behind the leading edge with no spar: print that wing zone at 100 % "
                           "infill (slicer modifier, 25 mm round the socket) and include it in the W3b drop test."))
    else:
        m_lvl = f_ab * abs(STRUT_X - (FLOAT_X0 + FLOAT_X1) / 2)
        out.append(finding("structure", "float strut (one 9 mm printed post per float)", FAIL,
                           f"level {strut_bending_stress(SF_ULT * m_lvl):.0f} MPa vs {PETG_Z:.0f} MPa", "G5 single post.", "G15 struts."))
    if WING_LE_AT_FLOAT > FLOAT_X0:
        out.append(finding("structure", "float bow ahead of the wing", FLAG,
                           f"{WING_LE_AT_FLOAT - FLOAT_X0:.0f} mm of float ahead of the leading edge at y {FLOAT_Y:.0f} mm",
                           "A bow strike levers the forward strut to about 1.5 x the float load; shortening the bow moves the "
                           "float trim and CG (G4/G5 placed them).",
                           "Keep; revisit only if the W3b drop test shows the forward socket moving."))
    return out, data


# =================================================================================================================
# 3. Heat in the sealed bay and the nose (lumped, ESTIMATE)
# =================================================================================================================
T_AMB = 35.0                    # degC, a summer lake day
V_LOAD = 13.2                   # V under load (sizing)
ESC_R_EFF = 0.004               # ohm per channel: two MOSFETs + copper (ESTIMATE)
ESC_P_SW = 0.25                 # W per channel switching at hover throttle (ESTIMATE)
ESC_P_LOGIC = 0.3
OTHER_BAY_W = {"flight controller": 1.0, "VTX at 400 mW (input)": 3.5, "GPS + receiver": 0.5, "EDF ESC idling": 0.3}
ESC_BOARD_M2 = 2 * 0.052 * 0.042     # P06 case 52 x 42 mm, both faces
BAY_SKIN_M2 = 0.06              # outer skin round the avionics bay, x 200-400 mm (CAD perimeter ~300 mm x 200 mm)
BAY_C_J_K = 130.0               # J/K: local skin + the boards in the bay (ESTIMATE)
H_IN = 4.0                      # W/m2K still air inside a closed box
H_OUT = {"hover": 10.0, "cruise 17 m/s": 40.0}
ESC_C_J_K = 20.0                # J/K: ESC board + pad
BOARD_LIMIT = 85.0              # degC, keep well under the ESC's own thermal cut-back (value for this ESC UNCONFIRMED)
BAY_AIR_LIMIT = 60.0
PAD_R = 1.0                     # K/W thermal pad ESC -> spreader
SKIN_RA = 0.0012 / 0.12         # m2K/W: the 1.2 mm LW-ASA hull skin the patch is bonded to on the inside (k 0.12, ESTIMATE)
HOVER_S = None                  # filled from the sizing (full-pack hover time)
CELL_DCIR = (0.010, 0.015, 0.025)   # ohm per 21700 cell: low / nominal / high (no cell chosen)
PACK_R_EXTRA = 0.005            # ohm: nickel, wires, XT connector
PACK_KG, PACK_CP = 0.58, 1000.0
CELL_LIMIT = 60.0               # degC, typical Li-ion discharge limit; the chosen cell's datasheet replaces it


def esc_loss_w(i_total: float, channels: int = 4) -> float:
    i = i_total / channels
    return channels * (i * i * ESC_R_EFF + ESC_P_SW) + ESC_P_LOGIC


def bay_transient(q_esc: float, q_other: float, h_out: float, seconds: float, spreader_m2: float = 0.0,
                  dt: float = 1.0) -> dict:
    """Two lumped nodes (ESC board, bay air + skin) from T_AMB. With spreader_m2 > 0 the ESC also sheds heat through a
    thermal pad to an aluminium patch in the skin that faces the outside air."""
    r_esc_air = 1 / (H_IN * ESC_BOARD_M2)
    r_bay_out = 1 / (H_IN * BAY_SKIN_M2) + 1 / (h_out * BAY_SKIN_M2)
    r_esc_out = PAD_R + (SKIN_RA + 1 / h_out) / spreader_m2 if spreader_m2 > 0 else float("inf")
    te = tb = T_AMB
    t = 0.0
    while t < seconds:
        q_eb = (te - tb) / r_esc_air
        q_eo = (te - T_AMB) / r_esc_out
        te += dt * (q_esc - q_eb - q_eo) / ESC_C_J_K
        tb += dt * (q_eb + q_other - (tb - T_AMB) / r_bay_out) / BAY_C_J_K
        t += dt
    return {"esc_c": te, "bay_c": tb}


def spreader_needed_m2(q_esc: float, h_out: float, t_limit: float = BOARD_LIMIT) -> float:
    """Exposed spreader area that holds the ESC board at t_limit in steady state (ignores the path through the bay)."""
    dt = t_limit - T_AMB - q_esc * PAD_R
    return float("inf") if dt <= 0 else q_esc * (SKIN_RA + 1 / h_out) / dt


def pack_temp_after(i: float, seconds: float, r_cell: float) -> float:
    """Adiabatic pack temperature (degC) after seconds at current i (4S2P: R = 4 r / 2 + extra)."""
    r = 4 * r_cell / 2 + PACK_R_EXTRA
    return T_AMB + i * i * r * seconds / (PACK_KG * PACK_CP)


def pack_minutes_to_limit(i: float, r_cell: float) -> float:
    r = 4 * r_cell / 2 + PACK_R_EXTRA
    return (CELL_LIMIT - T_AMB) * PACK_KG * PACK_CP / (i * i * r) / 60


def thermal(sizing: dict, g15: dict | None = None) -> tuple[list, dict]:
    out, data = [], {}
    g15 = g15 or {}
    i_hover = sizing["hover_w"] / V_LOAD
    hover_s = sizing["hover_min"] * 60
    q_esc = esc_loss_w(i_hover)
    q_edf_idle = OTHER_BAY_W["EDF ESC idling"]
    q_other = sum(OTHER_BAY_W.values()) - q_edf_idle
    area = g15.get("esc_patch", {}).get("area_cm2", 0.0) / 1e4
    no_path = bay_transient(q_esc, q_other + q_edf_idle, H_OUT["hover"], hover_s)
    hov = bay_transient(q_esc + q_edf_idle, q_other, H_OUT["hover"], hover_s, spreader_m2=area)
    data["hover"] = {"current_a": i_hover, "seconds": hover_s, "esc_loss_w": q_esc, "other_w": q_other,
                     "no_heat_path_g5": no_path, "with_patch": hov, "patch_m2": area}
    need = {k: spreader_needed_m2(q_esc + q_edf_idle, h) for k, h in H_OUT.items()}
    st = FAIL if hov["esc_c"] > BOARD_LIMIT else (FLAG if hov["bay_c"] > BAY_AIR_LIMIT else PASS)
    out.append(finding("thermal", "ESCs on the belly heat patch, full-pack hover", st,
                       f"4-in-1 {hov['esc_c']:.0f} degC, bay air {hov['bay_c']:.0f} degC after {hover_s / 60:.1f} min at {T_AMB:.0f} degC "
                       f"({area * 1e4:.0f} cm2 patch; {need['hover'] * 1e4:.0f} cm2 needed for {BOARD_LIMIT:.0f} degC). "
                       f"G5 with no heat path: {no_path['esc_c']:.0f} degC",
                       f"{q_esc:.1f} W ESC loss at {i_hover:.1f} A through a pad, the 0.5 mm aluminium V-patch and the 1.2 mm skin to "
                       f"the outside (h {H_OUT['hover']:.0f} W/m2K in hover; water-cooled on the water). The patch is inside the skin: "
                       "no new leak path. The bay air still carries the FC, VTX and receivers.",
                       "W0b bay soak test (thermocouples on both ESCs, hatch shut, hover current on the stand); VTX at 25-100 mW "
                       "for line-of-sight work keeps the bay air down. Saltwater: isolate the patch from all carbon."))
    cruise_i = (sizing["battery_wh_usable"] * 60 / sizing["cruise_min"]) / V_LOAD
    q_edf = cruise_i ** 2 * ESC_R_EFF + 0.5
    cr = bay_transient(q_edf + ESC_P_LOGIC, q_other, H_OUT["cruise 17 m/s"], 1800, spreader_m2=area)
    data["cruise"] = {"edf_current_a": cruise_i, "edf_esc_loss_w": q_edf, "after_30_min": cr}
    out.append(finding("thermal", "EDF ESC on the belly heat patch, 30 min cruise", PASS if cr["esc_c"] <= BOARD_LIMIT else FAIL,
                       f"EDF ESC {cr['esc_c']:.0f} degC, bay {cr['bay_c']:.0f} degC at {cruise_i:.0f} A",
                       "Same model with forced convection outside at cruise speed.",
                       "Log both ESC temperatures (thermocouple) in the soak test and the first cruise flights."))
    data["pack"] = {}
    for r in CELL_DCIR:
        data["pack"][f"{1000 * r:.0f} mOhm"] = {"end_of_hover_c": pack_temp_after(i_hover, hover_s, r),
                                              "hover_min_to_limit": pack_minutes_to_limit(i_hover, r)}
    nom = data["pack"][f"{1000 * CELL_DCIR[1]:.0f} mOhm"]
    lo = data["pack"][f"{1000 * CELL_DCIR[0]:.0f} mOhm"]
    out.append(finding("thermal", "4S2P pack self-heating in the sealed nose, hover", FLAG if lo["end_of_hover_c"] > CELL_LIMIT or nom["end_of_hover_c"] > CELL_LIMIT else PASS,
                       f"nominal cell: {nom['end_of_hover_c']:.0f} degC after a full-pack hover, {CELL_LIMIT:.0f} degC reached after "
                       f"{nom['hover_min_to_limit']:.1f} min; a 10 mOhm cell reaches it after {lo['hover_min_to_limit']:.1f} min",
                       f"{i_hover:.1f} A through 2 cells in parallel ({i_hover / 2:.1f} A each), adiabatic (the sealed nose sheds "
                       "almost nothing). 4S2P doubles each cell's current against the V20 4S3P, and heat goes with the square.",
                       "Choose a cell with DCIR <= 10 mOhm; keep hover segments short (a normal QuadPlane sortie hovers 1-3 min). "
                       "G25: ryujin_heat.lua runs this same model on board (warns at RYH_WARN 55 degC, critical at RYH_LIMIT; "
                       "RYH_ACT 1 = QLAND in hover, off by default); set RYH_DCIR from the cell's datasheet. Stays a FLAG until "
                       "a thermocouple on the pack at the end of the W1 full-length hover confirms the model."))
    return out, data


# =================================================================================================================
# 4. Harness and outputs
# =================================================================================================================
# SpeedyBee F405 WING facts already used in docs/WIRING.md (from the ArduPilot hwdef): timer groups, ADC pins.
TIMER_GROUPS = [(1, 2), (3, 4), (5, 6, 7), (8, 9, 10), (11, 12)]
DSHOT_FUNCS = set(range(33, 39))          # Motor1-6 with Q_M_PWM_TYPE DShot
FUNC_NAMES = {33: "lift motor 1", 34: "lift motor 2", 35: "lift motor 3", 36: "lift motor 4", 77: "elevon left",
              78: "elevon right", 79: "V-tail left", 80: "V-tail right", 28: "gripper (payload)", 7: "mount tilt",
              70: "throttle (EDF)", 94: "script 1 (vanes left)", 95: "script 2 (vanes right)"}
AWG_MOHM_M = {10: 3.28, 12: 5.21, 14: 8.28, 16: 13.2, 18: 20.9, 20: 33.3, 22: 53.0, 26: 134.0}   # copper at 20 degC
AWG_AMPS = {10: 55, 12: 41, 14: 32, 16: 22, 18: 16, 20: 11, 22: 7, 26: 2.2}   # continuous, silicone, bundled (ESTIMATE)
PEAK_FACTOR = 1.5               # short bursts (< 10 s) above the continuous rating (ESTIMATE)
EDF_MAX_W = 780.0               # sizing cruise_max_w (vendor class figure)


def read_params(path: Path = PARAM_FILE) -> dict:
    out = {}
    for line in path.read_text().splitlines():
        line = line.split("#")[0].strip()
        if "," in line:
            k, v = line.split(",", 1)
            try:
                out[k.strip()] = float(v)
            except ValueError:
                pass
    return out


def output_map(params: dict) -> dict:
    return {n: int(params[f"SERVO{n}_FUNCTION"]) for n in range(1, 13) if f"SERVO{n}_FUNCTION" in params}


def timer_group_conflicts(omap: dict) -> list:
    """Groups that mix a DShot motor output with a PWM output (one timer runs one protocol)."""
    bad = []
    for grp in TIMER_GROUPS:
        kinds = {("dshot" if omap.get(n) in DSHOT_FUNCS else "pwm") for n in grp if omap.get(n, 0) > 0}
        if len(kinds) > 1:
            bad.append(grp)
    return bad


def lift_current_a(sizing: dict, thrust_frac: float) -> float:
    """Total lift-fan current at a fraction of full thrust (power ~ thrust^1.5 from the hover point)."""
    t_hover_frac = (sizing["mass_g"] / 1000) / (4 * HOVER_FAN_T_MAX_KG)
    p = sizing["hover_w"] * (thrust_frac / t_hover_frac) ** 1.5
    return p / V_LOAD


def harness(sizing: dict, ledger: list, params: dict | None = None) -> tuple[list, dict]:
    out, data = [], {}
    params = read_params() if params is None else params
    omap = output_map(params)
    data["outputs"] = {f"S{n}": FUNC_NAMES.get(f, f"function {f}") for n, f in omap.items()}
    out.append(finding("harness", "12 F405 WING outputs assigned", PASS if len(omap) == 12 and all(omap.values()) else FAIL,
                       f"{len(omap)} of 12: " + ", ".join(f"S{n} {FUNC_NAMES.get(f, f)}" for n, f in omap.items()),
                       "From the bench param file.", ""))
    bad = timer_group_conflicts(omap)
    out.append(finding("harness", "timer groups: DShot and PWM never share a group", FAIL if bad else PASS,
                       f"groups {TIMER_GROUPS}; conflicts {bad or 'none'}",
                       "S1-S4 DShot in groups 1-2 and 3-4; S5-S12 PWM. S11 (EDF ESC) shares group 11-12 with the right vane "
                       "servo: both run at the group's one PWM rate.",
                       "Keep SERVO_RATE at 50 Hz (5 g analog-class servos) unless both the EDF ESC and the vane servo accept more."))
    users = [n for n, *_ in ledger if "payload-bay doors" in n or "tilt servo" in n]
    out.append(finding("harness", "S9 consumers in the base aircraft (one output)", FLAG if len(users) > 1 else PASS,
                       "; ".join(users) or "one",
                       "The bay-door servo and the camera module's tilt servo both need S9, which carries one function at a time "
                       "(28 gripper or 7 mount tilt).",
                       "G15: the bay-door servo is part of the drop module, so the camera configuration carries only the tilt "
                       "servo."))
    curr_pin = params.get("BATT_CURR_PIN")
    scale = params.get("BATT_AMP_PERVLT")
    if curr_pin == 14 and scale:
        st, val = PASS, f"BATT_CURR_PIN 14, BATT_AMP_PERVLT {scale}"
    elif curr_pin == 14:
        st, val = FLAG, "BATT_CURR_PIN 14 (total-current sensor), BATT_AMP_PERVLT not set"
    else:
        st, val = FAIL, f"BATT_CURR_PIN {curr_pin or 'default (11, the FC board shunt)'}"
    out.append(finding("harness", "battery current sensing covers the lift and EDF ESCs", st, val,
                       "The wiring (docs/WIRING.md) takes the lift and EDF ESCs off a star point ahead of the FC board, so the "
                       "board's shunt (ADC 11) sees only the avionics branch; the total-current sensor is on the RSSI pad (ADC 14). "
                       "With the default pin, battery %, Q_M_BAT_CURR_MAX and the water gate's battery >= 50 % all read wrong.",
                       "BATT_CURR_PIN 14 (done in the param file) and BATT_AMP_PERVLT from the sensor's own scaling (UNCONFIRMED: "
                       "the sensor's datasheet; verify against an inline meter, WIRING.md step 8). Leak sensor on ADC 15 only."))
    out.append(finding("harness", "leak sensor and current sensor on different ADC pins", PASS if curr_pin == 14 else FLAG,
                       "current ADC 14, leak RYW_LEAK_ANA 15 (G9 allowed 14 or 15)",
                       "Two analog signals cannot share the RSSI pad.", "Set RYW_LEAK_ANA 15 after the second param load."))
    i_hover = sizing["hover_w"] / V_LOAD
    i_lift_max = lift_current_a(sizing, 1.0)
    i_edf = EDF_MAX_W / V_LOAD
    cap = params.get("Q_M_BAT_CURR_MAX", 0)
    data["currents_a"] = {"hover": i_hover, "lift_full": i_lift_max, "edf_full": i_edf, "Q_M_BAT_CURR_MAX": cap}
    share = None
    if "corridor" in sizing:
        import g16              # late import: g16 builds on this module
        amax = g16.lua_default("AMAX") if g16.LUA_SHARE.exists() else None
        share = g16.transition(sizing, amax=amax) if amax else None
    ok = bool(share and share["completed"] and share["peak_a"] <= cap + 1e-6)
    data["transition_share"] = share
    out.append(finding("harness", "transition: hover lift plus full EDF against Q_M_BAT_CURR_MAX",
                       PASS if (ok or i_hover + i_edf <= cap) else FLAG,
                       f"{i_hover:.0f} A hover + {i_edf:.0f} A EDF = {i_hover + i_edf:.0f} A vs {cap:.0f} A cap"
                       + (f"; with ryujin_current.lua the EDF gives way at {amax:.0f} A: peak {share['peak_a']:.0f} A, "
                          f"{share['t_s']:.1f} s to {share['v_end']:.0f} m/s" if ok else ""),
                       "Q_M_BAT_CURR_MAX limits the lift motors on the total battery current (ArduPilot parameter docs), so "
                       "at full EDF the lift fans would be the ones cut back. G16: ryujin_current.lua caps the EDF on the "
                       "total current instead, below the lift cap (tools/v21/g16.py, quasi-steady transition).",
                       "SITL transition with RYC_ACTIVE logged, then the stand test in docs/V21_G16_POWER.md. How Plane "
                       "commands the forward motor in this transition is still UNCONFIRMED."))
    branches = [("pack to star (both leads)", 0.30, 10, i_lift_max + 2), ("star to 4-in-1 ESC", 0.15, 10, i_lift_max),
                ("star to EDF ESC", 0.20, 12, i_edf), ("pod extension, one phase lead", 0.30, 18, i_lift_max / 4 * 0.82)]
    rows = []
    worst = PASS
    for name, length_m, awg, amps in branches:
        drop = amps * AWG_MOHM_M[awg] / 1000 * length_m * (2 if "phase" not in name else 1)
        ok_c = amps <= AWG_AMPS[awg] * PEAK_FACTOR
        rows.append({"branch": name, "awg": awg, "peak_a": amps, "drop_v": drop, "ok_burst": ok_c})
        if not ok_c:
            worst = FAIL
    data["wires"] = rows
    out.append(finding("harness", "wire gauges at peak current", worst,
                       "; ".join(f"{r['branch']} {r['awg']} AWG {r['peak_a']:.0f} A, {r['drop_v']:.2f} V drop" for r in rows),
                       f"Peaks: all four fans at full thrust {i_lift_max:.0f} A (power ~ thrust^1.5 from hover), EDF {i_edf:.0f} A; "
                       f"burst limit {PEAK_FACTOR} x the continuous silicone-wire rating (ESTIMATE). Phase current ~0.82 x DC.",
                       "Fan-pod connectors: 3 pins rated >= 20 A each (no part chosen)."))
    glands = ["left wing root (2 pod leads + elevon + vane servo)", "right wing root (same)", "EDF tunnel (motor leads)",
              "dorsal spine (2 ruddervator servos)", "pitot line", "S9 lead into the free-flooding payload bay"]
    data["sealed_bay_pass_throughs"] = glands
    out.append(finding("harness", "sealed-bay pass-throughs", FLAG, f"{len(glands)} potted glands + nose hatch + canopy + vent membrane",
                       "Every lead that leaves the sealed volume is a leak path: " + "; ".join(glands) + ".",
                       "Pot each gland; the W3 30 min float test must cover all of them, with the S9 connector in the wet bay a "
                       "sealed type."))
    out.append(finding("harness", "breakaway wing tears its leads", FLAG, "4 connectors per wing root",
                       "If the wing ever does break away (structure finding), the pod and servo leads cross the joint.",
                       "Root connectors that pull apart (no latch) at a force below the leads' own strength, with 30 mm of "
                       "slack loop each side."))
    return out, data


# =================================================================================================================
# 5. Mass, CG and their uncertainty (Monte Carlo over the ledger)
# =================================================================================================================
BASIS_BAND = {   # fractional 1-sigma uncertainty by where a mass came from (ESTIMATE)
    "measured": 0.005, "vendor": 0.05, "class": 0.15, "printed (area x density)": 0.15, "allowance": 0.40,
}
PRINTED_COMMON = 0.15           # plus one shared factor on every printed part: the real filament density and wall (ESTIMATE)
VENDOR_KEYS = ("EDF Freewing E7206", "4-in-1 ESC (Hobbywing", "EDF ESC (Hobbywing")
ALLOWANCE_KEYS = ("wiring", "glue", "sealed bay", "conformal", "linkages", "hinge wires")
PRINTED_HINT = ("hull:", "G5 drop-in", "spray rails", "skid shoe")
BATTERY_KEY = "battery"         # G24: the weighed pack goes under this name in config/v21_part_masses.json measured_g


def basis_of(name: str, group: str, measured: dict) -> str:
    if name in measured:
        return "measured"
    if name.startswith(VENDOR_KEYS):
        return "vendor"
    if name.startswith(ALLOWANCE_KEYS) or any(k in name for k in ALLOWANCE_KEYS):
        return "allowance"
    if " " not in name or name.startswith(PRINTED_HINT):
        return "printed (area x density)"      # mesh parts are named like fuselage, wing_R, duct_front_L
    return "class"


def load_measured() -> dict:
    if not PART_MASSES.exists():
        return {}
    d = json.loads(PART_MASSES.read_text()).get("measured_g", {})
    return {k: v / 1000 for k, v in d.items() if isinstance(v, (int, float))}


TRIM_TOL_MM = 1.0              # G22: trim the CG to within this of the fan centre (the gate is 3 mm)
TAIL_BALLAST_X_MM = 1000.0     # where tail ballast would go (aft fuselage, no pocket drawn; ESTIMATE)


def trim_ballast(m: float, x: float, target: float, trim: dict) -> tuple[float, float]:
    """Ballast (kg) in the nose cup and at the tail to bring a CG at x (mm, mass m kg) to within TRIM_TOL_MM of target.
    A forward CG first uses the pack's aft room (the nose piece printed after the weigh-in)."""
    if not trim:
        return 0.0, 0.0
    off = x - target
    if off > TRIM_TOL_MM:                                    # aft: the pack cannot go forward, so nose ballast
        e = off - TRIM_TOL_MM
        return m * e / (target + TRIM_TOL_MM - trim["cup_x_mm"]), 0.0
    if off < -TRIM_TOL_MM:                                   # forward: slide the pack aft, then tail ballast
        e = -off - TRIM_TOL_MM - trim["pack_aft_room_mm"] * PACK_KG / m
        return (0.0, m * e / (TAIL_BALLAST_X_MM - target + TRIM_TOL_MM)) if e > 0 else (0.0, 0.0)
    return 0.0, 0.0


def mass_cg(ledger: list, sizing: dict, n: int = 4000, seed: int = 21) -> tuple[list, dict]:
    out, data = [], {}
    measured = load_measured()
    batt_kg = measured.get(BATTERY_KEY, PACK_KG)                # G24: the pack can be weighed too
    batt_band = BASIS_BAND["measured"] if BATTERY_KEY in measured else 0.03
    batt_x = sizing["battery_x_mm"]
    rows = []
    for name, kg, p, g in ledger:
        if name == BATTERY_KEY:
            continue
        b = basis_of(name, g, measured)
        rows.append({"name": name, "kg": measured.get(name, kg), "x_mm": p[0] * 100, "basis": b})
    by_basis = {}
    for r in rows:
        by_basis[r["basis"]] = by_basis.get(r["basis"], 0.0) + r["kg"] * 1000
    bb = "measured" if BATTERY_KEY in measured else "battery (class)"
    by_basis[bb] = by_basis.get(bb, 0.0) + batt_kg * 1000
    m0 = sum(r["kg"] for r in rows) + batt_kg
    x0 = (sum(r["kg"] * r["x_mm"] for r in rows) + batt_kg * batt_x) / m0
    data["ledger_g_by_basis"] = by_basis
    data["mass_g"] = m0 * 1000
    data["cg_x_mm"] = x0
    # the fan centre: fixed by the sizing (G21: its CG can sit off it, inside 3 mm). G24: not from x0, which moves as
    # parts are weighed
    target = sizing["cg_m"][0] * 1000 - sizing.get("cg_offset_mm", 0.0)
    trim = json.loads(G5_JSON.read_text()).get("g22_trim", {}) if G5_JSON.exists() else {}
    rng = random.Random(seed)
    masses, shifts, tws = [], [], []
    nose_g, tail_g, tws_trim = [], [], []
    t_fan = HOVER_FAN_T_MAX_KG
    for _ in range(n):
        m = batt_kg * (1 + rng.gauss(0, batt_band))
        mx = m * batt_x
        common = rng.gauss(0, PRINTED_COMMON)
        for r in rows:
            f = rng.gauss(0, BASIS_BAND[r["basis"]]) + (common if r["basis"].startswith("printed") else 0.0)
            k = max(0.0, r["kg"] * (1 + f))
            m += k
            mx += k * r["x_mm"]
        # the pack is slid to put the CG back on the fan centre: how far?
        shifts.append((target * m - mx) / batt_kg)
        masses.append(m)
        tws.append(4 * t_fan / m)
        nb, tb = trim_ballast(m, mx / m, target, trim)
        nose_g.append(1000 * nb)
        tail_g.append(1000 * tb)
        tws_trim.append(4 * t_fan / (m + nb + tb))
    masses.sort()
    shifts_abs = sorted(abs(s) for s in shifts)
    p = lambda arr, q: arr[min(len(arr) - 1, int(q * len(arr)))]  # noqa: E731
    p_tw = sum(1 for t in tws if t >= 1.9) / n
    fan_p90 = 1.9 * p(masses, 0.9) / 4
    data["monte_carlo"] = {"n": n, "mass_g_p10_p50_p90": [1000 * p(masses, q) for q in (0.1, 0.5, 0.9)],
                           "pack_shift_mm_p50_p95": [p(shifts_abs, 0.5), p(shifts_abs, 0.95)],
                           "p_tw_ge_1p9": p_tw, "fan_kg_needed_p90": fan_p90}
    if trim:
        nose_s, tail_s = sorted(nose_g), sorted(tail_g)
        data["monte_carlo"]["g22_trim"] = {
            "nose_ballast_g_p50_p90_p95": [p(nose_s, q) for q in (0.5, 0.9, 0.95)],
            "p_nose_fits_cup": sum(1 for g in nose_g if g <= trim["cup_capacity_g"]) / n,
            "tail_ballast_g_p95": p(tail_s, 0.95), "p_tail_needed": sum(1 for g in tail_g if g > 0) / n,
            "p_tw_ge_1p9_after_trim": sum(1 for t in tws_trim if t >= 1.9) / n}
    out.append(finding("mass", "ledger reproduces the G5 sizing", PASS if abs(m0 * 1000 - sizing["mass_g"]) < 1 and abs(x0 - sizing["cg_m"][0] * 1000) < 1.5 else FAIL,
                       f"{m0 * 1000:.1f} g, CG x {x0:.1f} mm (G5 {sizing['mass_g']:.1f} g, {sizing['cg_m'][0] * 1000:.1f} mm)",
                       "analysis/v21_mass_ledger.json is the G5 item list with positions; weighed parts in config/v21_part_masses.json "
                       "replace items by name.", ""))
    est = 1000 * m0 - by_basis.get("measured", 0)
    out.append(finding("mass", "how much of the mass is still an estimate", FLAG,
                       f"{est:.0f} of {m0 * 1000:.0f} g unweighed; " + ", ".join(f"{k} {v:.0f} g" for k, v in by_basis.items()),
                       f"1-sigma bands: {', '.join(f'{k} {100 * v:.1f} %' for k, v in BASIS_BAND.items())}, plus "
                       f"{100 * PRINTED_COMMON:.0f} % shared by all printed parts (ESTIMATE).",
                       "Weigh every printed part off the P1S and every bought part on arrival: "
                       "python3 tools/v21/g24_weighin.py --set <row> <grams> (docs/V21_WEIGH_SHEET.md lists the rows), "
                       "then re-run this tool."))
    out.append(finding("mass", "lift T/W >= 1.9 across the mass uncertainty", PASS if p_tw >= 0.9 else (FLAG if p_tw >= 0.5 else FAIL),
                       f"P(T/W >= 1.9) = {100 * p_tw:.0f} %; mass P10/P50/P90 "
                       + "/".join(f"{v:.0f}" for v in data["monte_carlo"]["mass_g_p10_p50_p90"])
                       + f" g; a fan must make {1000 * fan_p90:.0f} g at P90",
                       "Fan thrust held at the 0.95 kg ESTIMATE; G10 found only 5.9 g of mass headroom at T/W 1.9.",
                       "W1 measured thrust and W2 weighed mass decide it; water tests without the 25 g payload module (G10)."))
    s95 = data["monte_carlo"]["pack_shift_mm_p50_p95"][1]
    t = data["monte_carlo"].get("g22_trim")
    if not t:
        out.append(finding("mass", "pack travel needed to put the CG back on the fan centre", PASS if s95 <= 10 else FLAG,
                           f"P50 {data['monte_carlo']['pack_shift_mm_p50_p95'][0]:.1f} mm, P95 {s95:.1f} mm",
                           "The sizing slides the 580 g pack to set the CG; the printed nose has no slide range designed in.",
                           "Re-run the full G5 build: it sizes the G22 trim (nose ballast cup, pack placed by the weigh-in)."))
    else:
        nb = t["nose_ballast_g_p50_p90_p95"]
        ok = t["p_nose_fits_cup"] >= 0.95 and t["p_tail_needed"] <= 0.05
        out.append(finding("mass", "CG trim: nose ballast cup + pack placed by the weigh-in (G22)", PASS if ok else FLAG,
                           f"aft CG: nose ballast P50/P90/P95 {nb[0]:.0f}/{nb[1]:.0f}/{nb[2]:.0f} g against a {trim['cup_capacity_g']:.0f} g "
                           f"cup (fits in {100 * t['p_nose_fits_cup']:.0f} % of cases); forward CG: pack up to "
                           f"{trim['pack_aft_room_mm']:.0f} mm aft, then tail ballast in {100 * t['p_tail_needed']:.0f} % of cases "
                           f"(P95 {t['tail_ballast_g_p95']:.0f} g); P(T/W >= 1.9) after trim {100 * t['p_tw_ge_1p9_after_trim']:.0f} %",
                           f"Trim to within {TRIM_TOL_MM:.0f} mm of the fan centre. The pack cannot go forward of the seal band, so an "
                           f"aft CG takes ballast in the nose cup (x {trim['cup_x_mm']:.0f} mm, lead shot in epoxy at "
                           f"{trim['ballast_rho_g_cm3']} g/cm3, ESTIMATE). A forward CG is met by printing the nose piece "
                           f"({trim['nose_piece']}) last, with its hatch and pack bay cut where the weighed CG puts the pack, up to "
                           f"{trim['pack_aft_room_mm']:.0f} mm aft before the hatch reaches the joint. Past that, tail ballast "
                           f"(x {TAIL_BALLAST_X_MM:.0f} mm, no pocket drawn).",
                           "Weigh every part, re-run G5 with the weighed masses, then print the nose piece; hang-check and fill "
                           "the cup (setup sheet)."))
    return out, data


# =================================================================================================================
def load_inputs() -> tuple[dict, list]:
    g5 = json.loads(G5_JSON.read_text())
    ledger = json.loads(LEDGER_JSON.read_text())["items"]
    return g5["sizing"], ledger


def run() -> dict:
    sizing, ledger = load_inputs()
    params = read_params()
    g15 = json.loads(G5_JSON.read_text()).get("g15", {})
    findings, data = [], {}
    for key, fn in (("fits", lambda: fits(g15)), ("structure", lambda: structure(ledger, sizing["mass_g"] / 1000, g15)),
                    ("thermal", lambda: thermal(sizing, g15)), ("harness", lambda: harness(sizing, ledger, params)),
                    ("mass", lambda: mass_cg(ledger, sizing))):
        f, d = fn()
        findings += f
        data[key] = d
    counts = {s: sum(1 for f in findings if f["status"] == s) for s in (PASS, FLAG, FAIL)}
    return {"basis": "ESTIMATE: G14 hand checks on the G5 model with the G15 fixes (tools/v21/g14.py); nothing printed, assembled, weighed or tested",
            "counts": counts, "findings": findings, "data": data}


def refresh_ledger() -> int:
    """Re-run the G5 sizing (heavy imports) and store its mass items with positions."""
    sys.path.insert(0, str(ROOT / "tools"))
    import g5  # noqa: E402
    import sizing as S  # noqa: E402
    cap = {}
    orig = S.size_mini

    def wrap():
        r = orig()
        cap["r"] = r
        return r
    S.size_mini = wrap
    try:
        g5.GEO.set_variant("mini")
        g5.apply_shape()
        c = g5.size_and_float()
    finally:
        S.size_mini = orig
    r = cap["r"]
    LEDGER_JSON.write_text(json.dumps({
        "basis": "ESTIMATE: the G5 sizing's mass items (tools/v21/g14.py --refresh-ledger); positions full-scale metres, "
                 "masses mini kg; battery excluded (battery_kg at battery_x_m mini)",
        "mass_kg": r["mass_kg"], "battery_kg": r["battery_kg"], "battery_x_m": r["battery_x_m"], "g5_mass_g": c["mass_g"],
        "items": r["items"]}, indent=1))
    print(f"wrote {LEDGER_JSON.relative_to(ROOT)} ({len(r['items'])} items, {1000 * r['mass_kg']:.1f} g)")
    return 0


def report(res: dict) -> None:
    for f in res["findings"]:
        print(f"{f['status']:4s}  [{f['area']}] {f['item']}: {f['value']}")
    c = res["counts"]
    print(f"\nG14: {c[FAIL]} FAIL, {c[FLAG]} FLAG, {c[PASS]} PASS (ESTIMATE hand checks; see docs/V21_G14_BUILD_READINESS.md)")


def _selftest() -> int:
    checks = [
        ("line-to-line fit interferes", clearance(160.0, 160.0)["min"] < 0),
        ("0.4 mm opened bore clears", clearance(160.4, 160.0)["min"] > 0),
        ("tube capacity 6x4 ~ 10.2 N m", abs(tube_moment_capacity(6, 4) - 10210) < 50),
        ("socket bearing formula", abs(socket_bearing(1000, 6, 10) - 10.0) < 1e-9),
        ("impact 1 m/s over 10 mm = 50 m/s2", abs(impact_accel(1.0, 0.01) - 50) < 1e-9),
        ("two struts sum to the load", abs(sum(two_strut_reactions(10, 300, 262, 346)) - 10) < 1e-9),
        ("timer conflict caught", timer_group_conflicts({1: 33, 2: 77}) == [(1, 2)]),
        ("no timer conflict on the V21 map", timer_group_conflicts(output_map(read_params())) == []),
        ("squeeze window ordered", squeeze_range(3.0, 2.2)[0] < squeeze_range(3.0, 2.2)[1]),
    ]
    bad = [n for n, ok in checks if not ok]
    for n in bad:
        print("FAIL", n)
    print(f"g14 self-test: {len(checks) - len(bad)}/{len(checks)} pass")
    return 1 if bad else 0


def main(argv) -> int:
    if "--selftest" in argv:
        return _selftest()
    if "--refresh-ledger" in argv:
        return refresh_ledger()
    res = run()
    OUT_JSON.write_text(json.dumps(res, indent=1, default=float))
    report(res)
    print(f"wrote {OUT_JSON.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
