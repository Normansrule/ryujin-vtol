#!/usr/bin/env python3
"""V21 "Ryujin" G5: the V21 shape and the mini print set, on top of the G4 layout (tools/v21/g4.py RECOMMENDED).

    python3 tools/v21/g5.py            # analysis/v21_g5.json, cad/v21/mini/, site/models/raw/v21_mini.glb (about 10 minutes)
    python3 tools/v21/g5.py --no-build # sizing + float only (about 2 minutes)

What G5 changes against the V20 outer mould line (full-scale metres; mini = /10). Every number is ESTIMATE:
  * EDF intakes: lower lip raised from z -0.46 to -0.15 (the G4 float put it 11 mm mini under water). The mouth keeps
    the V20 area by growing upwards (top z +0.24) and sinks deeper into the body; the cheek fades into the body by
    x 2.25, ahead of the front lift duct, and the PET intake ducts run inside the fuselage to the fan.
  * Nozzle: axis raised from z -0.01 to +0.15 (lower lip at -0.15), lip radius 0.33 -> 0.30. The thrust tube keeps the
    V20 line past the ruddervator servos and kinks up 5 deg behind them; a tail fairing covers the raised section.
    The thrust line now sits about 25 mm (mini) above the CG: a nose-down moment in cruise, trimmed in G6.
  * Hull: V-belly (x 0.90-6.00, 40 mm deep mini) + two floats moved inboard to y 2.75, between the front and rear
    lift fans, so a short strut reaches the wing (at y 3.55 the G4 float sat wholly ahead of the leading edge).
  * Wheels off; a replaceable skid shoe under the belly keel.
  * Payload bay: free-flooding by design. It was never in the sealed volume (G4 counted it as flooded), so its doors
    get drain holes instead of a gasket: nothing to seal, nothing to fail. Payload modules must be waterproof.
  * 4S2P pack: a fit search for 8 x 21700 cells around the G4 battery x, inside the fuselage + belly.
  * Lift fans: each duct bore opens 1.5 mm (mini) and takes an identical printed drop-in pod liner (motor spider and
    stators ride on it), so the four fan pods are interchangeable. The tip gap is unchanged.
  * Wings: two nylon M4 shear bolts per side at the root (breakaway in a cartwheel; the carbon spars slide out).
  * Nose stretched 50 mm (mini) ahead of the V20 1.05 m station: the 4S2P (two 2 x 2 bundles) fits where the balance
    needs it (Alek's pick, 2026-11-17). The static margin now counts the longer nose and both floats as destabilising
    bodies (tools/v21/aero.py), and the V-tail span grows 230 -> 290 mm (mini) to win the margin back.
  * Roll on the water is computed (righting arm vs heel, wings flooded) and where a low-side fan exit floods.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))
import amphib as AM  # noqa: E402
import g4  # noqa: E402
import geometry as GEO  # noqa: E402
import hydro as H  # noqa: E402
import sizing as S  # noqa: E402
import v20params as P  # noqa: E402
from mesh import box, cyl, diff, inter, loft_rings, mirror_y, revolve, union  # noqa: E402

# --- V21 shape (full-scale m) --------------------------------------------------------------------------------------
INTAKE_V21 = {"x0": 1.40, "x_cheek": 1.75, "x1": 2.25, "y_out": 0.90, "y_cheek": 0.56, "z0": -0.15, "z1": 0.27,
              "z_cheek": 0.18, "bury": 0.30,
              # PET duct inside the body: mouth -> above the payload bay, inboard of the front duct lip -> fan face
              "duct_pts": [(1.65, 0.42, 0.045), (2.40, 0.38, -0.04), (3.36, 0.37, -0.14), (3.75, 0.34, -0.14),
                           (3.97, 0.13, P.CRUISE_FAN_Z)]}          # passes under the 4 mm centre spar at x 3.36
HATCH_Z = 0.24                         # nose hatch split height: the opening there (about 55 mm mini) passes the 43 mm bundles
ESC_X = 2.50                           # EDF ESC centre: G4 had 2.60, 100 mm ahead keeps it clear of the 4-in-1 ESC
# flattened (2D-style) nozzle: the V20 round nozzle squashed to an oval of the same areas (inlet 0.40 x 0.225 semi-axes,
# exit 0.36 x 0.20), its axis raised to z +0.03 so the top stays inside the V20 tail (no fairing, no extra mass aft)
NOZZLE_SY, NOZZLE_SZ = 4 / 3, 0.75
NOZZLE_V21 = {"r0": 0.30, "z": 0.03, "b0": 0.30 * NOZZLE_SZ}
TUBE_KINK = (8.30, -0.04)              # thrust tube: V20 line to here (clear of the spine servos), then into the oval
FLOAT_Y = 2.75                         # between the front duct (outer lip y 2.28) and the rear duct (x >= 3.52)
FLOAT_GAP = 0.06                       # float top below the wing's lower surface (the strut length)
POD_T = 0.008                          # drop-in pod liner wall (mini 0.8 mm, two perimeters; G19, was 1.5 mm)
# G10 option B (Alek, 2026-11-18): the outboard half of every lift-fan exit is cut up by 5 mm (mini), a scarf, so the
# rim that meets the water first in a heel sits higher. Same scarf on all four pods (one pod design; the left ones are
# the right ones turned 180 deg). The exit vanes move up by the same amount. ESTIMATE: its thrust cost is measured on
# the G7 W1 stand (scarfed pod vs plain pod); until it passes, the water-mode wave limit stays at the plain-exit value.
EXIT_SCARF = 0.05


def exit_points(n_rim: int = 16) -> list:
    """[(row, x, y, z)] sample points round every lift-fan exit rim, full scale, with the outboard half scarfed."""
    out = []
    for name, dx, dy in P.duct_centres():
        for a in np.linspace(0, 2 * math.pi, n_rim, endpoint=False):
            y_off = P.DUCT_ID / 2 * math.sin(a)
            outboard = y_off * dy > 1e-9
            out.append((name.split("_")[0], dx + P.DUCT_ID / 2 * math.cos(a), dy + y_off,
                        -P.BODY_HALF_T + (EXIT_SCARF if outboard else 0.0)))
    return out


def scarf_cutter(dx: float, dy: float):
    """The block the scarf removes below one exit: the outboard half of the duct footprint, up to 5 mm above the exit."""
    z_exit = -P.DUCT_DEPTH / 2 - 0.01
    r = GEO.R_OUT + 0.005
    y0, y1 = (dy, dy + r + 0.01) if dy > 0 else (dy - r - 0.01, dy)
    return inter(box(dx - r - 0.01, dx + r + 0.01, y0, y1, -1.0, z_exit + EXIT_SCARF),
                 cyl([dx, dy, -1.0], [dx, dy, 0.0], r, 128))
# --- G15 (Alek, 2026-11-22: "all five fixes as proposed" after the G14 build-readiness checks) ------------------------
# 1. pod bore opened a further 0.2 mm (mini) on radius: a slip fit instead of line-to-line
POD_CLEAR = 0.002
# 2. two 4 mm carbon struts per float (forward 18 mm behind the wing's leading edge, aft on the centre spar), in
#    epoxied sockets 15 mm deep in the float and the wing; replaces the one 9 mm printed post
STRUT_XS = (2.62, 3.46)
STRUT_ROD_R = 0.02
STRUT_SOCKET_R = 0.0215
STRUT_EMBED = 0.15
STRUT_EMBED_ACTUAL = {}          # wing-side socket depth per strut (F, A), set by hull_oml
STRUT_KG_G15 = 0.004             # per float: two rods (about 0.9 g each) + bosses and epoxy (ESTIMATE)
# 3. the centre spar becomes the one-piece primary bending spar (a one-piece main spar at x 540 mm cannot clear the
#    thrust tube inside the wing's depth): 10 x 9 mm carbon tube to y +/-290 mm, over the aft float strut. It sits in
#    two replaceable printed saddle blocks at the body sides (the breakaway fuse, rated in tools/v21/g14.py); the
#    main-spar halves stay as aft pitch/torsion pins in their loose sockets.
SPAR_OD_ID_MM = (9.0, 8.0)          # 0.5 mm wall. An 8 x 7 tube left no fuse window in g14 (flight ultimate = 80 % of the
                                    # spar). G15 drew 10 x 9; G20 takes 9 x 8 (window x1.27, passes both G16 checks, 1.4 g
                                    # lighter). Tube availability UNCONFIRMED for both sizes
CENTRE_SPAR_G15 = {"name": "spar_centre_9mm", "r": SPAR_OD_ID_MM[0] / 200, "y": 2.90, "z": 0.012}   # raised 1.2 mm: clears the EDF intake ducts
SADDLE = {"dx": 0.07, "y0": 0.40, "y1": 0.52, "dz": 0.075}    # each saddle block (full-scale half sizes / y span)
SADDLE_KG = 0.002                # each, solid PETG: 1.9 g at 1.27 g/cm3 (ESTIMATE)
SPAR_STRUT_GAP = 0.005           # the aft strut socket stops 0.5 mm (mini) under the spar tube
# 4. both ESCs move down into the belly, on a folded aluminium heat patch bonded into the two V faces of the hull
#    bottom beside the skid shoe (x 210-285 mm, 0.5 mm sheet): air-cooled in flight, water-cooled on the water
ESC4_POS = (2.71, -0.55)         # 4-in-1 centre x, z (was 2.98, -0.19)
EDF_ESC_POS = (2.22, -0.55)      # EDF ESC centre x, z (was 2.50, -0.22)
PATCH_X = (2.10, 2.85)
PATCH_Y = (0.08, 0.33)           # on each V face, outboard of the 7 mm skid shoe
PATCH_T_MM = 0.5
PATCH_KG = 0.008                 # two faces + the flat bridge the ESCs sit on + thermal pads (ESTIMATE)
# 5. the bay-door servo belongs to the drop module (S9 drives one function at a time): not in the base aircraft
DOOR_SERVO_PREFIX = "servo x1 payload-bay doors"

CELL_D, CELL_L = 0.217, 0.705          # 21700 cell with wrap (mini 21.7 x 70.5 mm)
PACK_CLEAR = 0.025                     # cell to outer skin (mini 2.5 mm: 1.2 mm wall + 1.3 mm foam pad)
WING_BOLTS = [(3.10, 0.66), (4.90, 0.66)]   # (x, |y|): clear of the front duct (x 2.32-2.80 at this y) and the intake
PETG_KG_M2 = AM.PETG_SHELL_KG_M2
PETG_SOLID_KG_M3 = 1270.0
LINER_KG_M3 = AM.MATERIALS["lw_asa"]["rho"] * 1000   # G20: pod liners in LW-ASA (were PETG)
# G20 nose-hatch radial seal (sized in tools/v21/g18.py): a coaming bonded inside the opening and a skirt bonded under
# the lid, both in one band under the cut; the pack is refitted to keep clear of the band.
import g18  # noqa: E402
DRAW_SEAL = True                 # G21: drawn. G20 found no pack fit because the hatch ran only 6 mm past the pack ends,
                                 # inside the seal's end band; with HATCH_END the 2 x 2 pack fits from a centre of 125 mm
_SD0 = g18.seal_design({"perimeter_mm": g18.SEAL_PERIMETER_G18_MM})
# G21: each hatch end runs past the pack by the seal's pack keep-out plus the pack clearance plus 0.5 mm, so the seal's
# end bands clear the cells. G18 measured the outline (424 mm) on a hatch 6 mm past each pack end: making both ends
# longer by e lengthens each of the two long sides by 2e, so the loop grows by 4e.
HATCH_END = (_SD0["pack_clear_needed_mm"] / 100 + PACK_CLEAR + 0.005) if DRAW_SEAL else 0.06
_SD = g18.seal_design({"perimeter_mm": g18.SEAL_PERIMETER_G18_MM + 4 * (HATCH_END - 0.06) * 100})
SEAL_GEO = {"skin": g18.SKIN / 100, "coaming_t": g18.COAMING_T / 100, "gap": g18.GAP / 100,
            "skirt_t": _SD["skirt_t_mm"] / 100, "band": _SD["band_mm"] / 100, "lead": g18.LEAD_IN / 100,
            "keepout": _SD["pack_clear_needed_mm"] / 100, "lift": g18.LIFT_CLEAR / 100}
SEAL_INFO: dict = {}             # filled while building: drawn volumes, pack lift-out margin


NOSE_STRETCH = 0.50                    # full-scale m inserted ahead of the 1.05 m station (mini 50 mm): room for the pack (40 mm was enough before the V-tail grew)
_FUS_V20 = list(P.FUS)


def stretch_nose(d: float) -> None:
    """Insert d of constant section ahead of the V20 1.05 m station: the nose tip moves to x = -d."""
    f = _FUS_V20
    P.FUS[:] = [(f[0][0] - d,) + f[0][1:], (f[1][0] - d,) + f[1][1:], (f[2][0] - d,) + f[2][1:]] + f[2:]
    P.FUS_LEN = P.FUS[-1][0]


def build_fuselage_v21():
    x0 = P.FUS[0][0]
    xs = np.concatenate([np.linspace(x0 + 0.04, x0 + 0.6, 10), np.linspace(x0 + 0.7, P.FUS_LEN, 50)])
    return loft_rings([GEO.fus_ring(x) for x in xs], cap_start=True, cap_end=True, start_point=(x0, 0.0, 0.0))


VTAIL_V21: dict = {"span": 2.9}                   # overrides of the V-tail (v20params.VTAIL keys)


def apply_shape() -> None:
    """Put the V21 outer mould line into the (copied) V20 modules. The hull itself stays in hydro/amphib."""
    if NOSE_STRETCH:
        stretch_nose(NOSE_STRETCH)
        GEO.build_fuselage = build_fuselage_v21
    P.INTAKE.update(INTAKE_V21)
    P.NOZZLE.update(NOZZLE_V21)
    P.VTAIL.update(VTAIL_V21)
    H.WET_BAY = True
    GEO.CENTRE_SPAR.update(CENTRE_SPAR_G15)
    AM.STRUT_KG = STRUT_KG_G15
    S._OML = None                       # the sizing caches the outer mould line: rebuild it with the new shape


def thrust_tube_tail():
    """The thrust tube's last section: round (r 0.30) at the kink, morphing into the oval nozzle inlet."""
    x0, z0 = TUBE_KINK
    x1, z1 = P.NOZZLE["x0"], P.NOZZLE["z"]
    rings = []
    for u in np.linspace(0, 1, 16):
        x, zc = x0 + u * (x1 - x0), z0 + u * (z1 - z0)
        a, b = 0.30 * (1 + u * (NOZZLE_SY - 1)), 0.30 * (1 + u * (NOZZLE_SZ - 1))
        rings.append(np.array([(x, a * math.cos(t), zc + b * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]))
    return loft_rings(rings)


_BUILD_OML = GEO.build_oml
_BUILD_NOZZLE = GEO.build_nozzle


def nozzle_v21():
    """The V20 nozzle and cone built on the axis, squashed into the oval, then raised."""
    z = P.NOZZLE["z"]
    P.NOZZLE["z"] = 0.0
    try:
        ms = _BUILD_NOZZLE()
    finally:
        P.NOZZLE["z"] = z
    out = []
    for m in ms:
        m = m.copy()
        m.apply_scale([1.0, NOZZLE_SY, NOZZLE_SZ])
        m.apply_translation([0, 0, z])
        out.append(m)
    return tuple(out)


def oml_v21(main_x: float):
    """V21 outer mould line for the sizing (no hull: amphib adds its mass): no wheels, the oval nozzle."""
    GEO.build_nozzle = nozzle_v21
    try:
        return [p for p in _BUILD_OML(main_x) if p[2] != "gear"]
    finally:
        GEO.build_nozzle = _BUILD_NOZZLE


def wing_bottom_z(oml, x0: float, x1: float, y: float) -> float:
    wing = next(m for n, m, _l in oml if n == "wing_R")
    v = wing.vertices
    sel = (np.abs(v[:, 1] - y) < 0.12) & (v[:, 0] >= x0) & (v[:, 0] <= x1)
    return float(v[sel, 2].min())


def place_floats(oml) -> dict:
    zb = wing_bottom_z(oml, 2.5, 3.3, FLOAT_Y)
    H.FLOAT.update({"y": FLOAT_Y, "z": zb - FLOAT_GAP - H.FLOAT["r"]})
    return {"wing_bottom_z": zb, "float_z": H.FLOAT["z"]}


def g5_mass_items(oml) -> list:
    """Extra V21 hardware (mini kg) for the sizing: pod liners, drain holes are free, wing bolts."""
    s = 0.1
    liner = pod_liner()
    cup = nose_pocket()[0]
    liner_kg = abs(float(liner.volume)) * s ** 3 * LINER_KG_M3   # G19: a 0.8 mm wall prints solid; G20: in LW-ASA
    xc = float(np.mean([x for _n, x, _y in P.duct_centres()]))
    od, idd = SPAR_OD_ID_MM
    spar_kg = math.pi / 4 * (od ** 2 - idd ** 2) * 2 * CENTRE_SPAR_G15["y"] * 100 * 1.55e-6
    old_kg = math.pi / 4 * (4.0 ** 2 - 2.0 ** 2) * 460 * 1.55e-6
    return [("G5 drop-in fan pod liners x4 (LW-ASA, ESTIMATE)", xc, 0.0, 0.0, 4 * liner_kg, "propulsion"),
            ("G5 nylon M4 wing shear bolts x4 + heat-set inserts (ESTIMATE)", 4.0, 0.0, 0.0, 0.006, "airframe"),
            (f"G15 centre spar {SPAR_OD_ID_MM[0]:.0f}x{SPAR_OD_ID_MM[1]:.0f} mm one-piece (added over the 4 mm tube, ESTIMATE)", GEO.SPAR_CENTRE_X, 0.0, 0.0, spar_kg - old_kg, "airframe"),
            ("G15 spar saddle blocks x2 (breakaway fuse, PETG, ESTIMATE)", GEO.SPAR_CENTRE_X, 0.0, 0.0, 2 * SADDLE_KG, "airframe"),
            ("G15 ESC heat patch, 0.5 mm aluminium + pads (ESTIMATE)", sum(PATCH_X) / 2, 0.0, ESC4_POS[1] - 0.05, PATCH_KG, "systems"),
            ("G22 nose ballast cup, empty (PETG, ESTIMATE)", float(cup.center_mass[0]), 0.0, 0.0,
             abs(float(cup.volume)) * s ** 3 * PETG_SOLID_KG_M3, "airframe"),
] + ([("G20 hatch seal: coaming + skirt (PETG) + 2 latches (ESTIMATE; cord in the seal item)", BAY_FWD, 0.0,
             HATCH_Z - SEAL_GEO["band"] / 2, (_SD["mass_g"]["coaming"] + _SD["mass_g"]["skirt"] + _SD["mass_g"]["latches"]) / 1000, "systems")]
           if DRAW_SEAL else [])


# G22 CG trim. The pack cannot slide since G21 (its forward limit is the seal band), so an aft CG is trimmed with
# ballast in a printed cup in the nose tip, filled through the hatch bay (open end aft) and capped with a glued disc.
# A forward CG is trimmed by placing the pack further aft: print the nose piece (fuselage_p6, hatch and pack bay) last,
# after the weigh-in, so its hatch is cut where the weighed CG puts the pack. Full-scale m.
NOSE_POCKET = {"x0": -0.12, "x_step": 0.0, "x1": 0.32, "r_small": 0.08, "r_big": 0.12, "wall": 0.010}
BALLAST_RHO_G_CM3 = 6.5          # lead shot set in epoxy (about 60 % packed lead + resin): ESTIMATE, UNCONFIRMED
JOINT_MARGIN_MM = 5.0            # the hatch's aft end stays this far ahead of the nose piece's joint


def nose_pocket():
    """The ballast cup (shell) and its cavity, on the nose axis (z 0), closed at the tip and open aft."""
    a = NOSE_POCKET
    w = a["wall"]
    outer = union(cyl([a["x0"] - w, 0, 0], [a["x_step"] + 0.005, 0, 0], a["r_small"] + w, 48),
                  cyl([a["x_step"], 0, 0], [a["x1"], 0, 0], a["r_big"] + w, 48))
    cavity = union(cyl([a["x0"], 0, 0], [a["x_step"] + 0.005, 0, 0], a["r_small"], 48),
                   cyl([a["x_step"], 0, 0], [a["x1"] + 0.01, 0, 0], a["r_big"], 48))
    return diff(outer, cavity), inter(outer, cavity)


def pod_liner():
    d2 = P.DUCT_DEPTH / 2
    r0 = GEO.R_ID
    prof = [(r0, -d2), (r0 + POD_T, -d2), (r0 + POD_T, d2 - 0.02), (r0, d2 - 0.02)]
    return revolve(prof, 128)


# --- sizing + float ------------------------------------------------------------------------------------------------
BAY_FWD = 1.255 if DRAW_SEAL else 1.00   # forward limit of the pack centre (full-scale m). G21: with the seal band kept
                                         # clear the 2 x 2 pack fits from 1.25 (fit scan, 0.01 steps), so the sizing clips
                                         # the pack here and reports the CG offset this leaves (gate: 3 mm)
BELLY_V21: dict = {"x1": 7.0}                   # overrides of the G4 belly (hydro.BELLY keys)
FLOAT_V21: dict = {"x0": 1.55, "x1": 3.55}                   # overrides of the G4 float x0 / x1 (full-scale m)


def size_and_float() -> dict:
    R = g4.RECOMMENDED
    GEO.build_oml = oml_v21
    S._OML = None
    oml = S.oml()
    g4.set_layout(BAY_FWD, R["float_x_m"], R["float_r_m"], R["belly_x_m"], ESC_X)
    _laid = S.mini_components

    def comps_g15(payload_kg=None):         # G15: ESCs down onto the heat patch, door servo into the drop module
        out = []
        for it in _laid(payload_kg):
            n = it[0]
            if n.startswith(DOOR_SERVO_PREFIX):
                continue
            if n.startswith("4-in-1 ESC"):
                it = (n, ESC4_POS[0], 0.0, ESC4_POS[1]) + tuple(it[4:])
            elif n.startswith("EDF ESC ("):
                it = (n, EDF_ESC_POS[0], 0.0, EDF_ESC_POS[1]) + tuple(it[4:])
            out.append(it)
        return out
    S.mini_components = comps_g15
    H.BELLY.update(BELLY_V21)
    H.FLOAT.update(FLOAT_V21)
    import aero as A
    A.EXTRA_BODIES[:] = [(2 * H.FLOAT["r"], H.FLOAT["x1"] - H.FLOAT["x0"], H.FLOAT["x0"])] * 2   # the two floats
    S._AERO.clear()                         # the belly sits inside the fuselage planform: not counted again
    fl = place_floats(oml)
    if not any(i[0].startswith("G5 ") for i in AM.WET_KIT):
        AM.WET_KIT.extend(g5_mass_items(oml))
    H.BELLY["depth"] = BELLY_V21.get("depth", R["belly_depth_m"])
    c = AM.size_case(**g4.LOCKED, gear=R["gear"])
    h = H.analyse(oml, "vbelly", c["mass_g"] / 1000, c["cg_m"])
    c["hydro"] = h
    c["float_mount"] = fl
    c["raise_needed_mm"] = {k: max(0.0, g4.SPRAY_MARGIN_MM - v) for k, v in h.get("freeboard_mm", {}).items()}
    c["taxi"] = [dict(t, edf_thrust_frac=t["total_n"] / g4.EDF_STATIC_N) for t in h.get("taxi", [])]
    c["gates"] = {
        "lift T/W >= 1.9": (c["tw"], c["tw_ok"]),
        "static margin >= 5 %": (c["sm_pct"], c["sm_ok"]),
        "CG within 3 mm of fan centroid": (c["cg_offset_mm"], abs(c["cg_offset_mm"]) <= g4.CG_TOL_MM),
        "reserve buoyancy >= 100 % (sealed)": (h["reserve_sealed_pct"], h["reserve_sealed_pct"] >= 100),
        **{f"freeboard >= {g4.SPRAY_MARGIN_MM:.0f} mm: {k}": (v, v >= g4.SPRAY_MARGIN_MM) for k, v in h.get("freeboard_mm", {}).items()},
    }
    c["intake_mouth_m2_full"] = GEO.intake_mouth_area_m2()
    return c


# --- 4S2P fit ------------------------------------------------------------------------------------------------------
def _cells(axis: str, grid: tuple, xc: float, zc: float):
    """Cell axes [(p0, p1)] for an n_a x n_z x n_axis block centred on (xc, 0, zc)."""
    na, nz, nl = grid
    out = []
    for i in range(na):
        for k in range(nz):
            for j in range(nl):
                a = (i - (na - 1) / 2) * CELL_D
                z = zc + (k - (nz - 1) / 2) * CELL_D
                l = (j - (nl - 1) / 2) * CELL_L
                if axis == "x":
                    out.append(((xc + l - CELL_L / 2, a, z), (xc + l + CELL_L / 2, a, z)))
                else:
                    out.append(((xc + a, l - CELL_L / 2, z), (xc + a, l + CELL_L / 2, z)))
    return out


def _probe(cells):
    """Points on every cell's outside, pushed out by the clearance."""
    r = CELL_D / 2 + PACK_CLEAR
    pts = []
    for p0, p1 in cells:
        p0, p1 = np.array(p0), np.array(p1)
        ax = (p1 - p0) / np.linalg.norm(p1 - p0)
        u = np.cross(ax, [0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.cross(ax, [0, 1.0, 0])
        u /= np.linalg.norm(u)
        w = np.cross(ax, u)
        for t in np.linspace(-PACK_CLEAR, 1 + PACK_CLEAR, 6):
            c = p0 + (p1 - p0) * t
            for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
                pts.append(c + r * (math.cos(a) * u + math.sin(a) * w))
    return np.array(pts)


def fit_pack(oml, battery_x: float, extra_keep_out: tuple = (), seal_fus=None) -> dict:
    """The 4S2P as two 4-cell bundles (2 x 2 cells lying fore-aft, wired in series), each free to sit at its own
    height, their mean x on the sizing's battery x. Tries the closest spacing first and, for each bundle, the highest
    position that clears the skin (fuselage + belly), the payload bay and the intake ducts by PACK_CLEAR.
    G21: with seal_fus (the fuselage) the pair must also clear the hatch seal band, whose length follows the pack
    itself, so each pair of bundle heights (highest first) is checked against its own seal_keep_out."""
    parts = {n: m for n, m, _l in oml}
    env = union(parts["fuselage"], H.belly())
    keep_out = [GEO.bay_box(), GEO.intake_duct(1), GEO.intake_duct(-1), *extra_keep_out]

    def frac(cells):
        pts = _probe(cells)
        good = GEO.inside_test(env, pts)
        for m in keep_out:
            good &= ~m.contains(pts)
        return float(good.mean())

    def highest(x):
        best = (0.0, None)
        for zc in np.arange(0.10, -0.80, -0.02):
            f = frac(_cells("x", (2, 2, 1), x, float(zc)))
            if f >= 0.999:
                return float(zc), f
            best = max(best, (f, float(zc)))
        return None, best[0]

    def heights(x):
        return [float(z) for z in np.arange(0.10, -0.80, -0.01) if frac(_cells("x", (2, 2, 1), x, float(z))) >= 0.999]

    def sealed(xf, xr):
        hr = heights(xr)
        for zf in heights(xf):
            for zr in hr:
                c = _cells("x", (2, 2, 1), xf, zf) + _cells("x", (2, 2, 1), xr, zr)
                ko = seal_keep_out(seal_fus, {"mesh": union(*[cyl(p0, p1, CELL_D / 2 - 0.002, 24) for p0, p1 in c])})
                pts = _probe(c)
                if float((~ko.contains(pts)).mean()) >= 0.999:
                    return zf, zr
        return None, None

    tried = []
    for half in np.arange(0.36, 0.84, 0.04):
        xf, xr = battery_x - half, battery_x + half
        if seal_fus is not None:
            zf, zr = sealed(xf, xr)
            ff = fr = 1.0 if zf is not None else 0.0
        else:
            zf, ff = highest(xf)
            zr, fr = highest(xr)
        tried.append({"half_spacing": round(float(half), 2), "front": [round(xf, 2), zf, round(ff, 3)], "rear": [round(xr, 2), zr, round(fr, 3)]})
        if zf is not None and zr is not None:
            cells = _cells("x", (2, 2, 1), xf, zf) + _cells("x", (2, 2, 1), xr, zr)
            zs = [p[2] for c in cells for p in c]
            return {"battery_x_m": battery_x, "fits": True, "axis": "x", "grid": [2, 2, 2], "bundles": tried[-1],
                    "tried": tried, "mesh": union(*[cyl(p0, p1, CELL_D / 2 - 0.002, 24) for p0, p1 in cells]),
                    "z_range": [min(zs) - CELL_D / 2, max(zs) + CELL_D / 2],
                    "below_fuselage_bottom_m": max(0.0, max(P.fus_at(x)[1] - (z - CELL_D) for x, z in ((xf, zf), (xr, zr))))}
    return {"battery_x_m": battery_x, "fits": False, "tried": tried}


# --- roll stability on the water -----------------------------------------------------------------------------------
def roll_stability(oml, mass_kg: float, cg_m_mini: list, s: float = 0.1, angles=(2, 4, 5, 6, 8, 10, 15, 20, 30)) -> dict:
    """Righting arm GZ (mini mm, positive = rights itself) at each heel angle, heeling about the CG with the wings
    flooded (only the sealed body and the hull float), and the heel at which the lowest lift-fan exit on the low side
    reaches the water (downflooding). Pitch trim is left at zero (it is under 1 deg). ESTIMATE."""
    import trimesh
    body = H.body_meshes(oml)
    meshes = [body["sealed"]] + [m for _n, m in H.hull_parts("vbelly")]
    zcg = cg_m_mini[2] / s
    exits = [(x, y, z) for _row, x, y, z in exit_points()]
    rows = []
    for deg in angles:
        R = trimesh.transformations.rotation_matrix(math.radians(deg), [1, 0, 0], [0, 0, zcg])   # starboard up, port down
        lv = H.float_level([m.copy().apply_transform(R) for m in meshes], mass_kg, s)
        if lv.get("sinks"):
            rows.append({"heel_deg": deg, "sinks": True})
            continue
        pts = trimesh.transform_points(np.array(exits), R)
        rows.append({"heel_deg": deg, "gz_mm": -lv["cb"][1] * s * 1000,
                     "lowest_fan_exit_mm": float((pts[:, 2] - lv["z_wl"]).min()) * s * 1000})
    flood, prev = None, None
    for r in rows:                      # interpolated between the rows where the lowest exit crosses the water
        if "lowest_fan_exit_mm" not in r:
            continue
        if prev and prev["lowest_fan_exit_mm"] > 0 >= r["lowest_fan_exit_mm"]:
            a, b = prev["lowest_fan_exit_mm"], r["lowest_fan_exit_mm"]
            flood = round(prev["heel_deg"] + (r["heel_deg"] - prev["heel_deg"]) * a / (a - b), 2)
            break
        prev = r
    return {"rows": rows, "downflooding_heel_deg": flood, "righting_all": all(r.get("gz_mm", -1) > 0 for r in rows)}


# --- the build -----------------------------------------------------------------------------------------------------
def names_hull(parts: list, name: str) -> int:
    return next(i for i, p in enumerate(parts) if p[0] == name)


def heat_patch():
    """The two V-face plates (full-scale m), PATCH_T_MM (mini) thick, on the belly's inner surface at PATCH_X / PATCH_Y."""
    import trimesh
    b = H.BELLY
    t = PATCH_T_MM / 100
    plates = []
    for sg in (1, -1):
        pts = []
        for x in PATCH_X:
            f = min(1.0, (x - b["x0"]) / b["bow_taper"])
            f = 0.15 + 0.85 * (3 * f * f - 2 * f ** 3)
            keel = P.fus_at(x)[1] - b["depth"] * f
            hw = b["half_width"] * f
            for y in PATCH_Y:
                z = keel + (b["z_top"] - keel) * y / hw           # the V face
                pts += [[x, sg * y, z], [x, sg * y, z + t]]
        plates.append(trimesh.convex.convex_hull(np.array(pts)))
    return union(*plates)


def half_widths(mesh, xs, z: float) -> np.ndarray:
    """Outer half-width of a body (full-scale m) at each x, on the plane z."""
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    out = []
    for x in xs:
        ys = []
        if sec is not None:
            for e in sec.entities:
                v = sec.vertices[e.points]
                for a, b in zip(v[:-1], v[1:]):
                    if (a[0] - x) * (b[0] - x) < 0:
                        ys.append(abs(a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1])))
        out.append(max(ys) if ys else 0.0)
    return np.array(out)


def hatch_x(pack: dict) -> tuple:
    return pack["mesh"].bounds[0][0] - HATCH_END, pack["mesh"].bounds[1][0] + HATCH_END


def seal_prism(fus, x0: float, x1: float, inset: float, z0: float, z1: float, n: int = 40):
    """A prism inside the hatch opening, inset from the outer skin (at the cut, the narrowest) and the two ends."""
    xs = np.linspace(x0 + inset, x1 - inset, n)
    w = np.minimum(half_widths(fus, xs, HATCH_Z), half_widths(fus, xs, z0)) - inset
    w = np.maximum(w, 0.005)
    return loft_rings([np.array([[x, -y, z0], [x, y, z0], [x, y, z1], [x, -y, z1]]) for x, y in zip(xs, w)])


def seal_keep_out(fus, pack: dict):
    """Where the pack may not go: the seal band, out to the seal's radial build plus the lift-out clearance."""
    g = SEAL_GEO
    x0, x1 = hatch_x(pack)
    z0 = HATCH_Z - g["band"] - g["lead"]
    return diff(box(x0 - 0.05, x1 + 0.05, -1, 1, z0, HATCH_Z + 0.001), seal_prism(fus, x0, x1, g["keepout"], z0 - 0.01, HATCH_Z + 0.01))


def seal_parts(fus, pack: dict) -> list:
    g = SEAL_GEO
    x0, x1 = hatch_x(pack)
    zc0 = HATCH_Z - g["band"] - g["lead"]
    zs0 = HATCH_Z - g["band"]
    i1 = g["skin"]
    i2 = i1 + g["coaming_t"]
    i3 = i2 + g["gap"]
    i4 = i3 + g["skirt_t"]
    coaming = diff(seal_prism(fus, x0, x1, i1, zc0, HATCH_Z), seal_prism(fus, x0, x1, i2, zc0 - 0.01, HATCH_Z + 0.01))
    skirt = diff(seal_prism(fus, x0, x1, i3, zs0, HATCH_Z), seal_prism(fus, x0, x1, i4, zs0 - 0.01, HATCH_Z + 0.01))
    # pack lift-out: the cells (no clearance) must pass the coaming bore with g["lift"] a side
    pb = pack["mesh"].bounds
    xs = np.linspace(pb[0][0], pb[1][0], 30)
    bore = np.minimum(half_widths(fus, xs, HATCH_Z), half_widths(fus, xs, zc0)) - i2
    SEAL_INFO.update({"coaming_cm3": float(coaming.volume) * 1000, "skirt_cm3": float(skirt.volume) * 1000,
                      "lift_out_margin_mm": float((bore - CELL_D - g["lift"]).min() * 100),
                      "x_mm": [x0 * 100, x1 * 100], "band_z_mm": [zc0 * 100, HATCH_Z * 100]})
    return [("hatch_coaming", coaming, "skin"), ("hatch_skirt", skirt, "skin")]


def hull_oml(oml_base, pack: dict) -> list:
    """Hull, skid, pods, drain holes, nose hatch and bolts added to the outer mould line for the print set and model."""
    parts = list(oml_base)
    names = {n: i for i, (n, _m, _l) in enumerate(parts)}
    for n, m in H.hull_parts("vbelly"):
        parts.append((n, m, "skin"))
    # G15 float struts: two 4 mm carbon rods per float in epoxied sockets (float and wing), replacing one printed post
    for sd, sg in (("R", 1), ("L", -1)):
        fi, wi = names_hull(parts, f"float_{sd}"), names_hull(parts, f"wing_{sd}")
        ftop = H.FLOAT["z"] + H.FLOAT["r"]
        for k, xs in zip("FA", STRUT_XS):
            zb = wing_bottom_z(oml_base, xs - 0.1, xs + 0.1, FLOAT_Y)
            top = zb + STRUT_EMBED
            if abs(xs - GEO.SPAR_CENTRE_X) < CENTRE_SPAR_G15["r"] + STRUT_SOCKET_R:     # under the spar: stop short of it
                top = min(top, CENTRE_SPAR_G15["z"] - CENTRE_SPAR_G15["r"] - SPAR_STRUT_GAP)
            STRUT_EMBED_ACTUAL[k] = top - zb
            if k == "A" and sg == 1:      # G17: the wing's top skin over the aft strut (the CG line), for the hang check
                wv = next(m for n, m, _l in oml_base if n == "wing_R").vertices
                sel = (np.abs(wv[:, 1] - FLOAT_Y) < 0.05) & (np.abs(wv[:, 0] - xs) < 0.05)
                STRUT_EMBED_ACTUAL["wing_top_z"] = float(wv[sel, 2].max())
            p0, p1 = [xs, sg * FLOAT_Y, ftop - STRUT_EMBED], [xs, sg * FLOAT_Y, top]
            sock = cyl(p0, [xs, sg * FLOAT_Y, p1[2] + 0.005], STRUT_SOCKET_R, 20)
            for i in (fi, wi):
                n, m, layer = parts[i]
                parts[i] = (n, diff(m, sock), layer)
            parts.append((f"strut_rod_{k}_{sd}", cyl(p0, p1, STRUT_ROD_R, 16), "hardware"))
    # G15 spar saddle blocks (the breakaway fuse): one each side, inside the body round the centre spar
    for sd, sg in (("R", 1), ("L", -1)):
        x, a = GEO.SPAR_CENTRE_X, SADDLE
        y0, y1 = sorted((sg * a["y0"], sg * a["y1"]))
        z = CENTRE_SPAR_G15["z"]
        blk = diff(box(x - a["dx"], x + a["dx"], y0, y1, z - a["dz"], z + a["dz"]),
                   cyl([x, y0 - 0.01, z], [x, y1 + 0.01, z], CENTRE_SPAR_G15["r"] + 0.003, 32))
        parts.append((f"spar_saddle_{sd}", blk, "skin"))
    # G15 heat patch: two 0.5 mm aluminium plates on the inside of the belly's V faces under the ESCs
    parts.append(("esc_heat_patch", heat_patch(), "hardware"))
    # skid shoe under the belly keel: a replaceable TPU wedge from x 1.6 to 5.4
    b = H.BELLY
    rings = []
    for x in np.linspace(1.6, 5.4, 24):
        f = min(1.0, (x - b["x0"]) / b["bow_taper"])
        f = 0.15 + 0.85 * (3 * f * f - 2 * f ** 3)
        keel = P.fus_at(x)[1] - b["depth"] * f
        rings.append(np.array([[x, -0.07, keel + 0.05], [x, 0.07, keel + 0.05], [x, 0.0, keel - 0.04]]))
    parts.append(("skid_shoe", loft_rings(rings), "skin"))
    # payload bay doors: four 4 mm (mini) drain holes each (the bay floods and drains by design)
    for sd in "RL":
        i = names[f"bay_door_{sd}"]
        n, m, layer = parts[i]
        sg = 1 if sd == "R" else -1
        holes = [cyl([x, sg * 0.14, -1.0], [x, sg * 0.14, 0.0], 0.02, 12) for x in np.linspace(P.PAYLOAD_BAY["x0"] + 0.12, P.PAYLOAD_BAY["x1"] - 0.12, 4)]
        parts[i] = (n, diff(m, *holes), layer)
    # lift ducts: bore opened by the liner wall + the G15 slip clearance; one identical drop-in pod liner per fan
    bore = cyl([0, 0, -1], [0, 0, 1], GEO.R_ID + POD_T + POD_CLEAR, 128)
    liner = pod_liner()
    for dn, dx, dy in P.duct_centres():
        i = names[f"duct_{dn}"]
        n, m, layer = parts[i]
        c = bore.copy()
        c.apply_translation([dx, dy, 0])
        parts[i] = (n, diff(m, c), layer)
        lp = liner.copy()
        lp.apply_translation([dx, dy, 0])
        if EXIT_SCARF > 0:          # G10 B: scarf the outboard half of the exit (duct ring and pod), vanes up to match
            cut = scarf_cutter(dx, dy)
            parts[i] = (n, diff(parts[i][1], cut), layer)
            lp = diff(lp, cut)
            j = names[f"vanes_{dn}"]
            vn, vm, vl = parts[j]
            parts[j] = (vn, vm.copy().apply_translation([0, 0, EXIT_SCARF]), vl)
        parts.append((f"duct_pod_{dn}", lp, "propulsion"))
    # nose hatch over the pack (gasketed lid, well above the waterline): the pack lifts out upwards
    if pack.get("fits"):
        x0, x1 = hatch_x(pack)
        zcut = HATCH_Z
        i = names["fuselage"]
        n, m, layer = parts[i]
        lid = box(x0, x1, -1, 1, zcut, 2)
        parts[i] = (n, diff(m, lid), layer)
        parts.append(("nose_hatch", inter(m, lid), "skin"))
        if DRAW_SEAL:
            parts += seal_parts(m, pack)      # G20: the radial seal's coaming and skirt
    parts.append(("nose_ballast_cup", nose_pocket()[0], "skin"))   # G22: printed solid, bonded in the nose tip
    # nylon shear bolts (hardware, not printed)
    for x, y in WING_BOLTS:
        for sd, sg in (("R", 1), ("L", -1)):
            parts.append((f"wing_bolt_M4_nylon_{sd}_{x:.1f}", cyl([x, sg * y, -0.12], [x, sg * y, 0.12], 0.02, 12), "hardware"))
    return parts


_INSIDE = GEO.inside_parts


def inside_v21(pack: dict, esc_x: float):
    def f(scale_key, sizing):
        out = []
        for n, m, layer, note in _INSIDE(scale_key, sizing):
            if n.startswith("battery_"):
                if pack.get("fits"):
                    g = "x".join(str(v) for v in pack["grid"])
                    out.append(("battery_4S2P_21700", pack["mesh"], "systems",
                                f"4S2P Li-ion pack: 8 x 21700 cells, {g} block lying {'fore-aft' if pack['axis'] == 'x' else 'across'}, "
                                "in the nose under a gasketed hatch (fit from tools/v21/g5.py; ESTIMATE until printed)"))
                continue
            if n == "edf_esc_60a":
                x, z = EDF_ESC_POS
                m = box(x - 0.29, x + 0.29, -0.13, 0.13, z - 0.05, z + 0.05)
                note = "EDF ESC down in the belly on the G15 aluminium heat patch (thermal pad)"
            if n == "esc_4in1":
                x, z = ESC4_POS
                m = box(x - 0.18, x + 0.18, -0.18, 0.18, z - 0.05, z + 0.05)
                note = "4-in-1 ESC down in the belly on the G15 aluminium heat patch (thermal pad), ahead of the payload bay"
            if n == "thrust_tube":
                a = [P.CRUISE_FAN_X + 0.37, 0, P.CRUISE_FAN_Z]
                k = [TUBE_KINK[0], 0, TUBE_KINK[1]]
                e = [P.NOZZLE["x0"], 0, P.NOZZLE["z"]]
                m = union(cyl(a, k, 0.30, 48), thrust_tube_tail(), GEO.trimesh.creation.icosphere(2, 0.30).apply_translation(k))
                note = "0.2 mm PET film thrust tube, V20 line to x 830 mm (mini), then morphing into the raised oval nozzle"
            out.append((n, m, layer, note))
        return out
    return f


def build(c: dict, pack: dict) -> dict:
    GEO.TAG = "v21"
    GEO.ENVELOPE_PARTS = GEO.ENVELOPE_PARTS + ("belly", "nose_hatch")
    base = oml_v21
    GEO.build_oml = lambda main_x: hull_oml(base(main_x), pack)
    GEO.inside_parts = inside_v21(pack, ESC_X)
    try:
        sizing = {"cg_m": c["cg_m"], "battery_x_m": c["battery_x_mm"] / 1000}
        return GEO.build("mini", sizing)
    finally:
        GEO.build_oml, GEO.inside_parts = base, _INSIDE


def main(argv) -> int:
    t0 = time.time()
    GEO.set_variant("mini")
    apply_shape()
    c = size_and_float()
    print(AM.row(c))
    for k, (v, ok) in c["gates"].items():
        print(f"  {'PASS' if ok else 'FAIL'}  {k}: {v:.1f}")
    h = c["hydro"]
    print(f"  float trim {h.get('trim_nose_up_deg', 0):+.1f} deg, sealed {h['volume_sealed_l']:.2f} L, displacement {h['displacement_l']:.2f} L; "
          f"floats y {FLOAT_Y} z {H.FLOAT['z']:.2f} (wing bottom {c['float_mount']['wing_bottom_z']:.2f})")
    for t in c["taxi"]:
        print(f"  taxi {t['V']:.1f} m/s: {t['total_n']:.2f} N = {100 * t['edf_thrust_frac']:.0f} % EDF static")
    print(f"  intake mouths {c['intake_mouth_m2_full']:.3f} m2 full scale (V20 0.222)")
    oml = S.oml()
    roll = roll_stability(oml, c["mass_g"] / 1000, c["cg_m"])
    c["roll"] = roll
    print("  roll (wings flooded): " + ", ".join(f"{r['heel_deg']} deg GZ {r.get('gz_mm', float('nan')):+.1f} mm" for r in roll["rows"])
          + f"; a low-side fan exit reaches the water at {roll['downflooding_heel_deg']} deg (exit scarf {EXIT_SCARF * 100:.0f} mm)")
    pack_g19 = {k: v for k, v in fit_pack(oml, c["battery_x_mm"] / 100).items() if k not in ("mesh", "tried")}
    fus = next(m for n, m, _l in oml if n == "fuselage")
    # G21: the pack clear of the hatch seal band (the band's length follows the pack)
    pack = fit_pack(oml, c["battery_x_mm"] / 100, seal_fus=fus if DRAW_SEAL else None)
    print("  pack fit:", {k: v for k, v in pack.items() if k not in ("mesh", "tried")})
    if not pack["fits"]:
        print("  tries:", pack["tried"])
    out = {"basis": "ESTIMATE: V21 G5 shape (tools/v21/g5.py) on the G4 layout; nothing printed, floated or flown",
           "sizing": {k: v for k, v in c.items() if k not in ("groups_g",)},
           "pack": {k: v for k, v in pack.items() if k != "mesh"},
           "g15": {"pod_clear_mm_radius": POD_CLEAR * 100, "strut_x_mm": [x * 100 for x in STRUT_XS],
                   "strut_rod_d_mm": STRUT_ROD_R * 200, "strut_embed_mm": STRUT_EMBED * 100,
                   "strut_embed_wing_mm": {},
                   "primary_spar": {"name": CENTRE_SPAR_G15["name"], "od_id_mm": SPAR_OD_ID_MM,
                                    "x_mm": GEO.SPAR_CENTRE_X * 100, "z_mm": CENTRE_SPAR_G15["z"] * 100,
                                    "half_span_mm": CENTRE_SPAR_G15["y"] * 100},
                   "saddle_mm": {"x_len": SADDLE["dx"] * 200, "y": [SADDLE["y0"] * 100, SADDLE["y1"] * 100], "z_len": SADDLE["dz"] * 200},
                   "esc_patch": {"x_mm": [x * 100 for x in PATCH_X], "y_mm": [y * 100 for y in PATCH_Y], "t_mm": PATCH_T_MM,
                                 "area_cm2": float(heat_patch().area) / 2 * 100},
                   "esc_positions_mm": {"esc_4in1": [ESC4_POS[0] * 100, ESC4_POS[1] * 100], "edf_esc": [EDF_ESC_POS[0] * 100, EDF_ESC_POS[1] * 100]},
                   "door_servo": "in the drop module, not the base aircraft"}}
    if "--no-build" not in argv:
        r = build(c, pack)
        out["g15"]["strut_embed_wing_mm"] = {k: v * 100 for k, v in STRUT_EMBED_ACTUAL.items() if k in ("F", "A")}  # set while building
        out["g20_seal"] = dict(SEAL_INFO, drawn=DRAW_SEAL, pack_g19=pack_g19, geo_mm={k: v * 100 for k, v in SEAL_GEO.items()},
                               hatch_end_mm=HATCH_END * 100, perimeter_mm=g18.SEAL_PERIMETER_G18_MM + 4 * (HATCH_END - 0.06) * 100,
                               pack_fits_with_seal_band=False if not DRAW_SEAL else pack["fits"])
        out["g15"]["wing_top_z_mm_at_aft_strut"] = STRUT_EMBED_ACTUAL.get("wing_top_z", float("nan")) * 100
        ch = r["checks"]
        out["checks"] = ch
        out["parts"] = r["parts"]
        print(f"  build: {len(r['parts'])} parts, checks {ch['status']}")
        bad = {n: v for n, v in ch["inside_fuselage_fraction"].items() if v < 0.98}
        print("  outside the shell:", bad or "none")
        print("  internal collisions (cm3):", ch["internal_collisions"] or "none")
        print("  tip gap", ch["prop_tip_gap_mm"], "mm; watertight", all(ch["watertight"].values()),
              [n for n, v in ch["watertight"].items() if not v], "; print pieces watertight", ch.get("watertight_print_pieces"))
        nf = [n for n, v in ch.get("P1S", {}).items() if not v["fits"]]
        print(f"  P1S pieces: {len(ch.get('P1S', {}))}, not fitting: {nf or 'none'}")
        # G7 W1 compares a scarfed pod with a plain one: one plain (unscarfed) pod liner, mini mm, centred on its axis.
        # It is also the fallback pod if the scarf costs thrust. Not part of the assembly.
        plain = pod_liner().copy()
        plain.apply_scale(100.0)
        out_dir = ROOT / "cad" / "v21" / "mini" / "test"
        out_dir.mkdir(parents=True, exist_ok=True)
        plain.export(out_dir / "duct_pod_PLAIN_W1_test_and_fallback.stl")
        print(f"  wrote cad/v21/mini/test/duct_pod_PLAIN_W1_test_and_fallback.stl (watertight {plain.is_watertight})")
        # G22 CG trim: the ballast cup's capacity, and how far aft the pack (and its hatch) can go inside the nose piece
        import trimesh
        hx0, hx1 = (v * 100 for v in hatch_x(pack)) if pack.get("fits") else (float("nan"), float("nan"))
        piece = None
        for f in sorted((ROOT / "cad" / "v21" / "mini" / "stl").glob("fuselage_p*.stl")):
            b = trimesh.load(f).bounds
            if b[0][0] <= hx0 <= b[1][0]:
                piece = (f.stem, float(b[1][0]))
        cup, cav = nose_pocket()
        cap_cm3 = abs(float(cav.volume)) * 1e3      # full-scale m3 -> mini cm3 (x 0.1^3 x 1e6)
        out["g22_trim"] = {"nose_piece": piece[0] if piece else None, "nose_piece_end_mm": piece[1] if piece else None,
                           "hatch_x_mm": [hx0, hx1], "joint_margin_mm": JOINT_MARGIN_MM,
                           "pack_aft_room_mm": (piece[1] - JOINT_MARGIN_MM - hx1) if piece else 0.0,
                           "cup_x_mm": float(cav.center_mass[0]) * 100, "cup_cavity_cm3": cap_cm3,
                           "ballast_rho_g_cm3": BALLAST_RHO_G_CM3, "cup_capacity_g": cap_cm3 * BALLAST_RHO_G_CM3,
                           "cup_empty_g": abs(float(cup.volume)) * 1e3 * PETG_SOLID_KG_M3 / 1000}
        print("  G22 trim:", out["g22_trim"])
    (ROOT / "analysis" / "v21_g5.json").write_text(json.dumps(out, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))
    print(f"wrote analysis/v21_g5.json ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
