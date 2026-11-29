#!/usr/bin/env python3
"""V21 G23: blueprint sheets of the whole mini, generated from the CAD and the analysis files (nothing drawn by hand).

    /path/to/cad-venv/bin/python tools/v21/g23_blueprint.py     # docs/blueprint/V21_BLUEPRINT_GA.svg + _SYSTEMS.svg

Sheet 1 (general arrangement): top, side and front views. Each part's outline is the silhouette of its CAD mesh
(site/models/raw/v21_mini.glb, mini mm), with the internal systems dashed. Numbered callouts, the CG target, the fan
centres, the waterline, overall dimensions and a title block all come from analysis/v21_g5.json, analysis/v21_g14.json
and cad/v21/mini/parts.json.

Sheet 2 (systems schematic): power and signal wiring as a block diagram. The flight-controller outputs, serial ports and
ADC pads are read from config/ardupilot/ryujin_v21_mini_BENCH_ONLY.param, so the sheet follows the parameter file.

Every dimension is an ESTIMATE from the CAD; nothing is built or measured. Needs trimesh and shapely (the CAD venv).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GLB = ROOT / "site" / "models" / "raw" / "v21_mini.glb"
G5_JSON = ROOT / "analysis" / "v21_g5.json"
G14_JSON = ROOT / "analysis" / "v21_g14.json"
PARTS_JSON = ROOT / "cad" / "v21" / "mini" / "parts.json"
PARAMS = ROOT / "config" / "ardupilot" / "ryujin_v21_mini_BENCH_ONLY.param"
OUT_DIR = ROOT / "docs" / "blueprint"

W, H = 1600, 1000                      # sheet units (px); landscape
BG, GRID, INK, HID, ACC = "#0d3b78", "#1f5290", "#eaf2ff", "#9cc3f0", "#ffd479"
FONT = "Consolas, 'DejaVu Sans Mono', 'Courier New', monospace"
INTERNAL_LAYERS = ("systems", "payload", "structure", "hardware")
INTERNAL_NAMES = ("edf_e7206", "thrust_tube", "intake_duct_", "fan_hub_", "fan_stators_", "esc_heat_patch",
                  "nose_ballast_cup", "hatch_coaming", "hatch_skirt", "spar_saddle_", "duct_pod_")
SKIP = ("stand_",)

# ArduPilot SERVOn_FUNCTION codes used in the param file (ArduPilot parameter reference)
SERVO_FN = {33: "Motor1", 34: "Motor2", 35: "Motor3", 36: "Motor4", 77: "ElevonLeft", 78: "ElevonRight",
            79: "VTailLeft", 80: "VTailRight", 28: "Gripper", 94: "Script1", 95: "Script2", 70: "Throttle", 0: "unused"}
SERVO_USE = {"Motor1": "lift fan M1 (4-in-1, DShot)", "Motor2": "lift fan M2", "Motor3": "lift fan M3",
             "Motor4": "lift fan M4", "ElevonLeft": "elevon servo L", "ElevonRight": "elevon servo R",
             "VTailLeft": "ruddervator servo L", "VTailRight": "ruddervator servo R",
             "Gripper": "payload port (drop / bay door module)", "Script1": "louvre + vane servo L (ryujin_vanes.lua)",
             "Script2": "louvre + vane servo R (ryujin_vanes.lua)", "Throttle": "EDF ESC (cruise jet)"}
SERIAL_FN = {23: "RC input", 5: "GPS"}


# =================================================================================================================
# helpers
# =================================================================================================================
def esc(t: str) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, t, size=12, fill=INK, anchor="start", weight="normal", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" {extra}>{esc(t)}</text>')


def line(x1, y1, x2, y2, stroke=INK, w=1.0, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{w}"{d}/>'


def rect(x, y, w, h, stroke=INK, sw=1.0, fill="none", dash=None, rx=0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def arrow_dim(x1, y1, x2, y2, label, off=0.0, size=11, vertical=False):
    """A dimension line with arrow heads and a centred label."""
    out = [line(x1, y1, x2, y2, INK, 0.8)]
    ang = math.atan2(y2 - y1, x2 - x1)
    for (px, py), a in (((x1, y1), ang), ((x2, y2), ang + math.pi)):
        for s in (0.4, -0.4):
            out.append(line(px, py, px + 9 * math.cos(a + s), py + 9 * math.sin(a + s), INK, 0.8))
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    if vertical:
        out.append(text(mx - 6 + off, my, label, size, anchor="middle", extra=f'transform="rotate(-90 {mx - 6 + off:.1f} {my:.1f})"'))
    else:
        out.append(text(mx, my - 5 + off, label, size, anchor="middle"))
    return out


def grid():
    g = [f'<rect width="{W}" height="{H}" fill="{BG}"/>']
    for x in range(0, W + 1, 20):
        g.append(line(x, 0, x, H, GRID, 1.0 if x % 100 == 0 else 0.4))
    for y in range(0, H + 1, 20):
        g.append(line(0, y, W, y, GRID, 1.0 if y % 100 == 0 else 0.4))
    g.append(rect(14, 14, W - 28, H - 28, INK, 2.0))
    g.append(rect(20, 20, W - 40, H - 40, INK, 0.6))
    return g


def svg(body: list) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">\n'
            + "\n".join(body) + "\n</svg>\n")


# =================================================================================================================
# geometry: silhouettes of the CAD meshes
# =================================================================================================================
def load_parts() -> dict:
    import trimesh
    sc = trimesh.load(GLB)
    out = {}
    for node in sc.graph.nodes_geometry:
        if node.startswith(SKIP):
            continue
        T, g = sc.graph[node]
        out[node] = sc.geometry[g].copy().apply_transform(T)
    return out


def silhouette(mesh, axes: tuple, tol: float = 0.25):
    """The outline of a mesh projected on two of its axes (mini mm): the union of its projected triangles."""
    import numpy as np
    from shapely import union_all
    from shapely.geometry import Polygon
    p = mesh.vertices[:, list(axes)][mesh.faces]
    a = np.abs((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 2, 0] - p[:, 0, 0]) * (p[:, 1, 1] - p[:, 0, 1]))
    polys = [Polygon(t) for t in p[a > 1e-6]]
    if not polys:
        return None
    return union_all([q.buffer(0.01) for q in polys]).simplify(tol)


def path_of(geom, tf) -> str:
    """SVG path data for a shapely (Multi)Polygon through the sheet transform tf(u, v) -> (X, Y)."""
    if geom is None or geom.is_empty:
        return ""
    polys = getattr(geom, "geoms", [geom])
    d = []
    for poly in polys:
        if not hasattr(poly, "exterior"):
            continue
        for ring in [poly.exterior, *poly.interiors]:
            pts = [tf(u, v) for u, v in ring.coords]
            if len(pts) < 3:
                continue
            d.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z")
    return " ".join(d)


def is_internal(name: str, layer: str) -> bool:
    return layer in INTERNAL_LAYERS or name.startswith(INTERNAL_NAMES)


class View:
    """One orthographic view: model axes (a, b) -> sheet, with a sign on each and a scale."""

    def __init__(self, name, axes, sign, origin, scale):
        self.name, self.axes, self.sign, self.o, self.s = name, axes, sign, origin, scale

    def tf(self, u, v):
        return self.o[0] + self.sign[0] * u * self.s, self.o[1] - self.sign[1] * v * self.s

    def pt(self, p3):
        return self.tf(p3[self.axes[0]], p3[self.axes[1]])


# =================================================================================================================
# sheet 1: general arrangement
# =================================================================================================================
CALLOUTS = [   # number, label, parts (name prefixes), which data line
    (1, "Nose ballast cup (G22)", ("nose_ballast_cup",), "cup"),
    (2, "4S2P Li-ion pack, 8 x 21700", ("battery_4S2P",), "pack"),
    (3, "Nose hatch + radial seal (G21)", ("nose_hatch",), "hatch"),
    (4, "Lift fans x4 in printed ducts", ("duct_front_R",), "fans"),
    (5, "Bottom louvres + exit vanes", ("louvres_rear_R",), "louvres"),
    (6, "64 mm EDF + side intakes", ("edf_e7206",), "edf"),
    (7, "Thrust tube + raised oval nozzle", ("nozzle",), "nozzle"),
    (8, "Centre spar 9x8 + breakaway saddles", ("spar_centre_9mm",), "spar"),
    (9, "Outrigger floats + strut rods", ("float_R",), "floats"),
    (10, "V-belly hull + skid shoe", ("belly",), "belly"),
    (11, "ESCs on the belly heat patch", ("esc_heat_patch",), "esc"),
    (12, "Flight controller, GPS, FPV camera", ("fc_speedybee",), "avionics"),
    (13, "Payload bay, doors, camera module", ("bay_door_R",), "payload"),
    (14, "Elevons + ruddervators", ("elevon_R",), "controls"),
]


def data_lines(g5: dict, g14: dict, parts: dict) -> dict:
    sz = g5["sizing"]
    tr = g5.get("g22_trim", {})
    seal = g5.get("g20_seal", {})
    pj = {p["name"]: p for p in parts}
    fans = sorted({round(p["centroid_mm"][0]) for n, p in pj.items() if n.startswith("fan_hub_")})
    return {
        "cup": f"x {tr.get('cup_x_mm', float('nan')):.0f} mm, holds ~{tr.get('cup_capacity_g', float('nan')):.0f} g shot+epoxy",
        "pack": f"580 g, centre x {sz['battery_x_mm']:.1f} mm (forward limit)",
        "hatch": f"x {seal.get('x_mm', [0, 0])[0]:.0f}-{seal.get('x_mm', [0, 0])[1]:.0f} mm, 4 mm cord; NOT leak-tested",
        "fans": f"fan centres x {', '.join(str(f) for f in fans)} mm; 0.95 kg each (ESTIMATE)",
        "louvres": "0.8 mm LW-ASA slats, one servo per side",
        "edf": "Freewing E7206 class, x 440 mm",
        "nozzle": "0.2 mm PET film tube",
        "spar": f"x {g5['g15']['primary_spar']['x_mm']:.0f} mm, half-span {g5['g15']['primary_spar']['half_span_mm']:.0f} mm",
        "floats": f"struts at x {', '.join(f'{v:.0f}' for v in g5['g15']['strut_x_mm'])} mm",
        "belly": f"sealed {sz['hydro']['volume_sealed_l']:.2f} L, reserve {sz['hydro']['reserve_sealed_pct']:.0f} %",
        "esc": f"EDF ESC x {g5['g15']['esc_positions_mm']['edf_esc'][0]:.0f}, 4-in-1 x {g5['g15']['esc_positions_mm']['esc_4in1'][0]:.0f} mm",
        "avionics": "SpeedyBee F405 WING, M10 GPS",
        "payload": f"up to {sz.get('payload_max_g', float('nan')):.0f} g at the CG (model)",
        "controls": "5 g digital servos",
    }


def sheet_ga(meshes: dict, parts: list, g5: dict, g14: dict) -> str:
    import numpy as np
    layer = {p["name"]: p["layer"] for p in parts}
    allv = np.vstack([m.vertices for m in meshes.values()])
    lo, hi = allv.min(axis=0), allv.max(axis=0)
    s = 0.52
    top = View("TOP", (0, 1), (1, 1), (80 - lo[0] * s, 140 + hi[1] * s), s)
    side = View("SIDE (from starboard)", (0, 2), (1, 1), (80 - lo[0] * s, 736 + hi[2] * s), s)
    front = View("FRONT (looking aft)", (1, 2), (-1, 1), (1300, 616 + hi[2] * s), s)
    body = grid()
    body.append(f'<g fill="none" stroke-linejoin="round">')
    for v in (top, side, front):
        ext, hid = [], []
        for n, m in meshes.items():
            g = silhouette(m, v.axes)
            d = path_of(g, v.tf)
            if not d:
                continue
            (hid if is_internal(n, layer.get(n, "")) else ext).append(d)
        if v is not front:
            body += [f'<path d="{d}" stroke="{HID}" stroke-width="0.7" stroke-dasharray="4 3"/>' for d in hid]
        body += [f'<path d="{d}" stroke="{INK}" stroke-width="1.1"/>' for d in ext]
    body.append("</g>")
    sz = g5["sizing"]
    dl = data_lines(g5, g14, parts)
    # view titles
    body.append(text(top.tf(lo[0], 0)[0], 62, "TOP VIEW", 15, weight="bold"))
    body.append(text(side.tf(lo[0], 0)[0], side.tf(0, hi[2])[1] - 22, "SIDE VIEW (FROM STARBOARD)", 15, weight="bold"))
    body.append(text(front.o[0], front.tf(0, lo[2])[1] + 26, "FRONT VIEW (LOOKING AFT)", 15, weight="bold", anchor="middle"))
    # centre lines
    body.append(line(top.tf(lo[0] - 20, 0)[0], top.o[1], top.tf(hi[0] + 20, 0)[0], top.o[1], HID, 0.6, "18 4 3 4"))
    body.append(line(front.o[0], front.tf(0, lo[2] - 15)[1], front.o[0], front.tf(0, hi[2] + 10)[1], HID, 0.6, "18 4 3 4"))
    # CG target and fan centres
    cg_t = sz["cg_m"][0] * 1000 - sz["cg_offset_mm"]
    for v, p in ((top, (cg_t, 0, 0)), (side, (cg_t, 0, sz["cg_m"][2] * 1000))):
        x, y = v.pt(p)
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="none" stroke="{ACC}" stroke-width="1.4"/>')
        body.append(f'<path d="M{x:.1f},{y - 9:.1f} A9,9 0 0,1 {x + 9:.1f},{y:.1f} L{x:.1f},{y:.1f} Z M{x:.1f},{y + 9:.1f} A9,9 0 0,1 {x - 9:.1f},{y:.1f} L{x:.1f},{y:.1f} Z" fill="{ACC}"/>')
    x, y = top.pt((cg_t, 0, 0))
    # label in the clear space left of the lower fan, with a leader back to the mark
    lx, ly = top.tf(lo[0], 0)[0], y + 96
    body.append(line(x - 6, y + 7, lx + 104, ly - 4, ACC, 0.8))
    body.append(text(lx, ly, "CG target", 11, ACC))
    body.append(text(lx, ly + 14, f"x {cg_t:.0f} ({cg_t - lo[0]:.0f} from the tip)", 11, ACC))
    for n, p in ((n, p) for p in parts for n in [p["name"]] if n.startswith("fan_hub_")):
        x, y = top.pt(p["centroid_mm"])
        body += [line(x - 7, y, x + 7, y, ACC, 1.0), line(x, y - 7, x, y + 7, ACC, 1.0)]
    # waterline in the side view
    wl = sz["hydro"]["waterline_z_at_cg_mm"]
    x0, y0 = side.tf(lo[0] - 10, wl)
    x1, _ = side.tf(hi[0] + 10, wl)
    body.append(line(x0, y0, x1, y0, ACC, 0.9, "10 5"))
    body.append(text(x1 - 4, y0 + 14, f"WL at rest (model, {sz['mass_g']:.0f} g)", 10, ACC, "end"))
    # overall dimensions
    xa, _ = top.tf(lo[0], 0)
    xb, _ = top.tf(hi[0], 0)
    yd = top.tf(0, lo[1])[1] + 28
    body += arrow_dim(xa, yd, xb, yd, f"{hi[0] - lo[0]:.0f} mm overall (nose tip at x {lo[0]:.0f})", off=-2)
    xr = top.tf(hi[0], 0)[0] + 26
    body += arrow_dim(xr, top.tf(0, hi[1])[1], xr, top.tf(0, lo[1])[1], f"{hi[1] - lo[1]:.0f} mm span", vertical=True)
    yb = side.tf(0, lo[2])[1]
    yt = side.tf(0, hi[2])[1]
    xs = side.tf(lo[0], 0)[0] - 24
    body += arrow_dim(xs, yt, xs, yb, f"{hi[2] - lo[2]:.0f} mm", vertical=True)
    # callouts: balloons above the top view (odd) or below the side view (even), leader to the part centroid
    pj = {p["name"]: p for p in parts}
    legend_x, legend_y = 1035, 92
    body.append(text(legend_x, 70, "SYSTEMS (numbers on the views)", 15, weight="bold"))
    placed_top, placed_side = [], []
    for num, label, names, key in CALLOUTS:
        p = next((pj[n] for n in pj if n.startswith(names)), None)
        if p is None:
            continue
        c = p["centroid_mm"]
        use_top = num % 2 == 1
        v = top if use_top else side
        px, py = v.pt(c)
        row = placed_top if use_top else placed_side
        bx = px
        while any(abs(bx - q) < 30 for q in row):
            bx += 30
        row.append(bx)
        by = 96 if use_top else side.tf(0, lo[2])[1] + 40
        body.append(line(px, py, bx, by + (11 if use_top else -11), ACC, 0.8))
        body.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.2" fill="{ACC}"/>')
        body.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="11" fill="{BG}" stroke="{ACC}" stroke-width="1.2"/>')
        body.append(text(bx, by + 4, str(num), 11, ACC, "middle", "bold"))
        body.append(text(legend_x, legend_y, f"{num:>2}  {label}", 12, weight="bold"))
        body.append(text(legend_x + 28, legend_y + 15, dl[key], 11, HID))
        legend_y += 34
    body.append(text(legend_x, legend_y + 6, "Solid: outer surfaces. Dashed: internal parts.", 11, HID))
    body.append(text(legend_x, legend_y + 21, "Cross: lift-fan centre. Quartered circle: CG target.", 11, HID))
    body.append(text(legend_x, legend_y + 36, f"x = model x, mm; the nose tip is at x {lo[0]:.0f}.", 11, HID))
    body += title_block(g5, g14, "GENERAL ARRANGEMENT", "1 OF 2", f"1:{1 / s:.2f} (mini mm on the sheet)")
    return svg(body)


def title_block(g5: dict, g14: dict, title: str, sheet: str, scale: str) -> list:
    sz = g5["sizing"]
    counts = g14.get("counts", {})
    x, y, w, h = 1035, 846, 545, 134
    b = [rect(x, y, w, h, INK, 1.4, BG)]
    b += [line(x, y + 34, x + w, y + 34, INK, 0.8), line(x, y + 100, x + w, y + 100, INK, 0.8),
          line(x + 360, y + 100, x + 360, y + h, INK, 0.8)]
    b.append(text(x + 10, y + 24, f"RYUJIN V21 MINI  -  {title}", 17, weight="bold"))
    tw = sz["gates"]["lift T/W >= 1.9"][0]
    b.append(text(x + 10, y + 54, f"Mass {sz['mass_g']:.0f} g   Lift T/W {tw:.3f} (gate 1.9)   CG {sz['cg_offset_mm']:+.1f} mm (gate 3)", 12))
    b.append(text(x + 10, y + 72, f"G14: {counts.get('FAIL', '?')} FAIL / {counts.get('FLAG', '?')} FLAG / {counts.get('PASS', '?')} PASS"
                  + "   SM " + f"{sz.get('sm_pct', float('nan')):.1f} %", 12))
    b.append(text(x + 10, y + 90, "ESTIMATE from the CAD. Not flight-ready, not waterproof.", 12, ACC, weight="bold"))
    b.append(text(x + 10, y + 120, f"Rev G23  Scale {scale}", 11))
    b.append(text(x + 370, y + 120, f"Sheet {sheet}", 12, weight="bold"))
    b.append(text(x + 10, 838, "Generated by tools/v21/g23_blueprint.py from the CAD and analysis/: do not edit by hand.", 10, HID))
    return b


# =================================================================================================================
# sheet 2: systems schematic (from the parameter file)
# =================================================================================================================
def read_params(path: Path = PARAMS) -> dict:
    kv = {}
    for raw in path.read_text().splitlines():
        s = raw.split("#", 1)[0].strip()
        if "," in s:
            k, v = s.split(",", 1)
            kv[k.strip()] = v.strip()
    return kv


def outputs(kv: dict) -> list:
    """[(output number, function name, what it drives)] from SERVOn_FUNCTION."""
    out = []
    for n in range(1, 17):
        f = kv.get(f"SERVO{n}_FUNCTION")
        if f is None:
            continue
        fn = SERVO_FN.get(int(float(f)), f"function {f}")
        out.append((n, fn, SERVO_USE.get(fn, fn)))
    return out


def box(b, x, y, w, h, title, lines=(), dash=None, accent=False):
    b.append(rect(x, y, w, h, ACC if accent else INK, 1.3, BG, dash, rx=4))
    b.append(text(x + 8, y + 18, title, 12, ACC if accent else INK, weight="bold"))
    for i, t in enumerate(lines):
        b.append(text(x + 8, y + 34 + 14 * i, t, 10.5, HID))


def wire(b, pts, heavy=False, dash=None, colour=None):
    d = " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    b.append(f'<path d="M{d}" fill="none" stroke="{colour or (ACC if heavy else INK)}" stroke-width="{2.4 if heavy else 1.0}"'
             + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
    x, y = pts[-1]
    px, py = pts[-2]
    a = math.atan2(y - py, x - px)
    for s in (0.45, -0.45):
        b.append(line(x, y, x - 8 * math.cos(a + s), y - 8 * math.sin(a + s), colour or (ACC if heavy else INK), 1.0))


def sheet_systems(g5: dict, g14: dict, kv: dict) -> str:
    sz = g5["sizing"]
    b = grid()
    b.append(text(40, 60, "SYSTEMS SCHEMATIC  -  POWER (heavy) AND SIGNAL (thin)", 18, weight="bold"))
    b.append(text(40, 80, "Outputs, serial ports and ADC pads read from config/ardupilot/ryujin_v21_mini_BENCH_ONLY.param."
                  " Pad names: check the silk screen of the board you hold (docs/WIRING.md).", 11, HID))
    cap = kv.get("BATT_CAPACITY", "?")
    # sealed bay boundary
    b.append(rect(30, 100, 1000, 700, HID, 1.2, "none", "10 6", 8))
    glands = next((f["value"] for f in g14.get("findings", []) if f.get("item") == "sealed-bay pass-throughs"), "")
    b.append(text(40, 118, f"SEALED BODY: power and flight control. Pass-throughs: {glands}", 11, HID))
    b.append(text(1080, 118, "PERIPHERALS", 12, weight="bold"))
    b.append(text(1080, 132, "canopy + dorsal spine: inside the seal; wings, payload bay: free-flooding", 9.5, HID))
    box(b, 60, 140, 220, 92, "4S2P PACK", [f"8 x 21700, {cap} mAh", f"x {sz['battery_x_mm']:.0f} mm, nose hatch",
                                           f"low {kv.get('BATT_LOW_VOLT', '?')} V / crit {kv.get('BATT_CRT_VOLT', '?')} V"], accent=True)
    box(b, 60, 280, 220, 78, "TOTAL-CURRENT SENSOR", ["in the + lead, ahead of the star", f"signal -> ADC {kv.get('BATT_CURR_PIN', '?')} (BATT_CURR_PIN)"])
    box(b, 60, 400, 220, 64, "STAR JUNCTION", ["all high-current returns here", "one battery, one star"])
    box(b, 360, 140, 240, 92, "4-IN-1 LIFT ESC", ["DShot (Q_M_PWM_TYPE " + kv.get("Q_M_PWM_TYPE", "?") + ")",
                                                  "belly, on the heat patch", f"x {g5['g15']['esc_positions_mm']['esc_4in1'][0]:.0f} mm"])
    box(b, 360, 280, 240, 78, "EDF ESC 60 A", ["belly, on the heat patch", f"x {g5['g15']['esc_positions_mm']['edf_esc'][0]:.0f} mm"])
    box(b, 360, 400, 240, 64, "FC POWER (board PDB)", ["fused branch; FC + VTX BECs"])
    box(b, 360, 500, 240, 64, "SERVO UBEC 5.0 V", ["isolated servo bus; measure before", "connecting any servo"])
    wire(b, [(170, 232), (170, 280)], True)
    wire(b, [(170, 358), (170, 400)], True)
    wire(b, [(280, 420), (320, 420), (320, 186), (360, 186)], True)
    wire(b, [(320, 319), (360, 319)], True)
    wire(b, [(320, 432), (360, 432)], True)
    wire(b, [(320, 432), (320, 532), (360, 532)], True)
    # motors
    for i, lab in enumerate(("M1 front R", "M2 rear L", "M3 front L", "M4 rear R")):
        y = 140 + i * 30
        box(b, 680, y, 150, 24, lab)
        wire(b, [(600, 160 + i * 14), (640, 160 + i * 14), (640, y + 12), (680, y + 12)], True)
    box(b, 680, 290, 150, 50, "64 mm EDF", ["cruise jet, x 440 mm"])
    wire(b, [(600, 319), (680, 315)], True)
    b.append(text(680, 270, "lift fans: Quad X order (check on the bench, props off)", 9.5, HID))
    # flight controller
    fc_x, fc_y = 640, 400
    box(b, fc_x, fc_y, 370, 380, "FLIGHT CONTROLLER (F405 WING class)", [
        f"SERIAL1 {SERIAL_FN.get(int(kv.get('SERIAL1_PROTOCOL', 0)), kv.get('SERIAL1_PROTOCOL'))}",
        f"SERIAL3 {SERIAL_FN.get(int(kv.get('SERIAL3_PROTOCOL', 0)), kv.get('SERIAL3_PROTOCOL'))}",
        f"ADC {kv.get('BATT_VOLT_PIN', '?')} battery volts, ADC {kv.get('BATT_CURR_PIN', '?')} total current",
        f"ADC {kv.get('RYW_LEAK_ANA', '15')} bilge leak sensor (RYW_LEAK_ANA, 2nd load)",
        "Lua: ryujin_water, ryujin_vanes, ryujin_current,", "     ryujin_heat (pack heat guard, G25)"], accent=True)
    wire(b, [(600, 432), (640, 432)], True)
    wire(b, [(280, 330), (300, 330), (300, 620), (640, 620)], False, "5 3")
    b.append(text(306, 612, "current signal", 9.5, HID))
    y = fc_y + 120
    for n, fn, use in outputs(kv):
        b.append(text(fc_x + 12, y, f"S{n:<2} {fn:<11} -> {use}", 10.5))
        y += 16
    # outside the sealed body
    box(b, 1080, 140, 230, 92, "RC RECEIVER", ["serial RC into SERIAL1", "antennas out of the canopy"])
    box(b, 1080, 260, 230, 64, "GPS + COMPASS (M10)", ["under the canopy, x 263 mm"])
    box(b, 1080, 352, 230, 80, "WING SERVOS", ["elevons L/R, louvre-vane L/R", "via the breakaway root plugs"])
    box(b, 1080, 460, 230, 64, "TAIL SERVOS", ["ruddervators in the dorsal spine"])
    box(b, 1080, 552, 230, 64, "PAYLOAD PORT (S9)", ["drop / bay-door / camera module"])
    box(b, 1080, 644, 230, 64, "FPV CAMERA + VTX", ["camera at the pilot's eye point"])
    for yy in (186, 292, 392, 492, 584, 676):
        wire(b, [(1010, min(max(yy, 420), 760)), (1050, min(max(yy, 420), 760)), (1050, yy), (1080, yy)], False)
    b.append(text(40, 836, "NOTES", 14, weight="bold"))
    notes = ["1. Bench-only port map: not a flight tune. Props off for every bench step.",
             "2. Never parallel two regulator outputs. Each ESC and servo signal has its own ground back to the FC.",
             f"3. The EDF gives way first (ryujin_current.lua, RYC_AMAX 70 A default); lift cap Q_M_BAT_CURR_MAX {kv.get('Q_M_BAT_CURR_MAX', '?')} A.",
             "4. The current-sensor scale (BATT_AMP_PERVLT) is not set: calibrate with g16.py --calibrate (UNCONFIRMED).",
             "5. Pad and connector names: docs/WIRING.md, checked against the board's silk screen.",
             "6. x = model x in mm (the CAD datum); the nose tip is at x -50. All values ESTIMATE until weighed."]
    for i, t in enumerate(notes):
        b.append(text(40, 858 + 18 * i, t, 11, HID))
    b += title_block(g5, g14, "SYSTEMS SCHEMATIC", "2 OF 2", "none (schematic)")
    return svg(b)


# =================================================================================================================
def build() -> dict:
    g5 = json.loads(G5_JSON.read_text())
    g14 = json.loads(G14_JSON.read_text())
    parts = json.loads(PARTS_JSON.read_text())
    kv = read_params()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ga = sheet_ga(load_parts(), parts, g5, g14)
    sysm = sheet_systems(g5, g14, kv)
    (OUT_DIR / "V21_BLUEPRINT_GA.svg").write_text(ga)
    (OUT_DIR / "V21_BLUEPRINT_SYSTEMS.svg").write_text(sysm)
    return {"ga": OUT_DIR / "V21_BLUEPRINT_GA.svg", "systems": OUT_DIR / "V21_BLUEPRINT_SYSTEMS.svg"}


def main(argv) -> int:
    out = build()
    for k, p in out.items():
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size // 1024} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
