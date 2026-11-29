"""tools/v21/g14.py: build-readiness hand checks. The regression locks keep known FAILs visible until the design
changes; when a fix lands in the CAD, update the lock in the same commit."""
import json

import pytest
import g14


@pytest.fixture(scope="module")
def res():
    return g14.run()


def by_item(res, prefix):
    hits = [f for f in res["findings"] if f["item"].startswith(prefix)]
    assert hits, prefix
    return hits[0]


def test_selftest(): assert g14._selftest() == 0


def test_every_finding_well_formed(res):
    for f in res["findings"]:
        assert f["status"] in (g14.PASS, g14.FLAG, g14.FAIL)
        assert f["area"] and f["item"] and f["value"] and f["basis"]
    assert sum(res["counts"].values()) == len(res["findings"])


def test_ledger_reproduces_g5(res):
    assert by_item(res, "ledger reproduces")["status"] == g14.PASS


# --- fits ---------------------------------------------------------------------------------------------------------
def test_clearance_math():
    c = g14.clearance(10.0, 9.0)
    assert c["nominal"] == pytest.approx(1.0)
    assert c["min"] == pytest.approx(1.0 - 0.20 - 0.15)
    assert c["max"] == pytest.approx(1.0 + 0.05 + 0.05)


def test_pod_fit_is_a_slip_fit_after_g15(res):
    f = by_item(res, "fan pod liner in the duct bore")
    assert f["status"] == g14.PASS
    g15 = json.loads(g14.G5_JSON.read_text())["g15"]
    assert g15["pod_clear_mm_radius"] == pytest.approx(0.2)


def test_tip_gap_worst_case_positive():
    tg = g14.tip_gap(0.25)
    assert 0 < tg["worst"] < tg["rss"] < tg["cad"]


def test_squeeze_wider_with_warp():
    a, b = g14.squeeze_range(3.0, 2.2, warp=0.0), g14.squeeze_range(3.0, 2.2, warp=0.3)
    assert b[0] < a[0] and b[1] > a[1]


# --- structure ----------------------------------------------------------------------------------------------------
def test_tube_capacity_scales_with_cube():
    assert g14.tube_moment_capacity(8, 0) / g14.tube_moment_capacity(4, 0) == pytest.approx(8.0)


def test_hover_root_moment_is_tip_up(res):
    m = res["data"]["structure"]["root_moment_nmm"]
    assert m["hover 1 g"] > 0
    assert m["full lift thrust (T/W 1.9 climb)"] > m["hover 1 g"]


def test_water_touchdown_dominates_root(res):
    m = res["data"]["structure"]["root_moment_nmm"]
    assert max(m, key=lambda k: abs(m[k])).startswith("one-float water touchdown")


def test_touchdown_limit_inverts_the_moment():
    items = [("w", 0.2, 400.0, 200.0)]
    cap = 10000.0
    v = g14.touchdown_limit(items, 2.0, cap)
    a = v * v / (2 * g14.STOP_D)
    k = g14.FLOAT_SHARE * 2.0 * (g14.FLOAT_Y - g14.Y_JOINT) - 0.2 * (200.0 - g14.Y_JOINT)
    assert g14.SF_ULT * (g14.G + a) * k == pytest.approx(cap, rel=1e-9)


def test_two_carbon_struts_pass_with_the_shallow_aft_socket(res):
    assert by_item(res, "float struts: two carbon rods per float")["status"] == g14.PASS
    g15 = json.loads(g14.G5_JSON.read_text())["g15"]
    emb = g15["strut_embed_wing_mm"]
    assert emb["F"] == pytest.approx(15.0) and 5.0 < emb["A"] < 15.0     # the aft socket stops under the spar
    fs = res["data"]["structure"]["float_struts"]
    assert fs["socket_pullout_n"] == pytest.approx(3.14159265 * 4.0 * emb["A"] * g14.EPOXY_PETG_SHEAR, rel=1e-6)


def test_two_strut_statics():
    ra, rb = g14.two_strut_reactions(10.0, 222.0, 262.0, 346.0)
    assert ra + rb == pytest.approx(10.0)
    assert ra * 262.0 + rb * 346.0 == pytest.approx(10.0 * 222.0)
    assert ra > 10.0 and rb < 0         # a bow load ahead of both struts: front in compression, rear in tension


def test_primary_spar_is_one_piece_and_carries_the_root(res):
    f = by_item(res, "wing-root bending on the one-piece primary spar")
    assert f["status"] == g14.PASS
    sp = res["data"]["structure"]["primary_spar"]
    assert sp["one_piece"] and sp["od_id_mm"] == [9.0, 8.0]      # G20: 9 x 8 (was 10 x 9)
    assert res["data"]["structure"]["touchdown_limit_m_s"]["spar_x1.5"] > g14.OP_TOUCH_V


def test_saddle_forces_couple_plus_body():
    assert g14.saddle_forces(1000.0, -1000.0, 20.0, 100.0) == pytest.approx(30.0)
    assert g14.saddle_forces(1000.0, 1000.0, 20.0, 100.0) == pytest.approx(10.0)    # symmetric: no couple


def test_breakaway_fuse_window_open(res):
    f = by_item(res, "breakaway fuse")
    fz = res["data"]["structure"]["fuse"]
    assert f["status"] == g14.PASS
    assert fz["flight_ult_n"] < fz["rating_n"] < fz["protect_n"]
    assert fz["abuse_1ms_n"] > fz["rating_n"]           # a 1.0 m/s touchdown breaks the fuse, not the spar


def test_no_fail(res):
    # G20 won back the G19 mass (floats and pod liners in LW-ASA, 9 x 8 spar): no FAIL again.
    assert res["counts"][g14.FAIL] == 0, [f["item"] for f in res["findings"] if f["status"] == g14.FAIL]


# --- thermal ------------------------------------------------------------------------------------------------------
def test_esc_loss_grows_with_current():
    assert g14.esc_loss_w(60) > g14.esc_loss_w(30) > g14.esc_loss_w(0) == pytest.approx(4 * g14.ESC_P_SW + g14.ESC_P_LOGIC)


def test_heat_patch_holds_the_escs(res):
    assert by_item(res, "ESCs on the belly heat patch")["status"] == g14.PASS
    assert by_item(res, "EDF ESC on the belly heat patch")["status"] == g14.PASS


def test_spreader_cools_the_esc():
    a = g14.bay_transient(2.0, 5.0, 10.0, 1000)
    b = g14.bay_transient(2.0, 5.0, 10.0, 1000, spreader_m2=0.004)
    assert b["esc_c"] < a["esc_c"]
    assert g14.bay_transient(0.0, 0.0, 10.0, 1000)["esc_c"] == pytest.approx(g14.T_AMB)


def test_pack_heating_square_law():
    d1 = g14.pack_temp_after(10, 600, 0.015) - g14.T_AMB
    d2 = g14.pack_temp_after(20, 600, 0.015) - g14.T_AMB
    assert d2 == pytest.approx(4 * d1)


# --- harness ------------------------------------------------------------------------------------------------------
def test_port_map_complete_and_no_timer_conflicts():
    omap = g14.output_map(g14.read_params())
    assert sorted(omap) == list(range(1, 13))
    assert g14.timer_group_conflicts(omap) == []
    assert all(omap[n] in g14.DSHOT_FUNCS for n in (1, 2, 3, 4))
    assert omap[11] == 70


def test_current_sensor_pin_set(res):
    p = g14.read_params()
    assert p["BATT_CURR_PIN"] == 14 and p["BATT_VOLT_PIN"] == 10
    assert "BATT_AMP_PERVLT" not in p         # scaling deliberately left for the sensor's datasheet (UNCONFIRMED)
    assert by_item(res, "battery current sensing")["status"] == g14.FLAG


def test_lift_current_matches_hover_point():
    s = json.loads(g14.G5_JSON.read_text())["sizing"]
    hover_frac = (s["mass_g"] / 1000) / (4 * g14.HOVER_FAN_T_MAX_KG)
    assert g14.lift_current_a(s, hover_frac) == pytest.approx(s["hover_w"] / g14.V_LOAD)


# --- mass ---------------------------------------------------------------------------------------------------------
def test_basis_classification():
    assert g14.basis_of("fuselage", "airframe", {}) == "printed (area x density)"
    assert g14.basis_of("EDF Freewing E7206 64 mm 4S", "propulsion", {}) == "vendor"
    assert g14.basis_of("wiring, XT60, connectors", "systems", {}) == "allowance"
    assert g14.basis_of("fuselage", "airframe", {"fuselage": 0.08}) == "measured"


def test_measured_masses_replace_estimates(tmp_path, monkeypatch):
    sheet = tmp_path / "masses.json"
    sheet.write_text(json.dumps({"measured_g": {"fuselage": 100.0}}))
    monkeypatch.setattr(g14, "PART_MASSES", sheet)
    sizing, ledger = g14.load_inputs()
    _f, d = g14.mass_cg(ledger, sizing, n=200)
    est = next(k for n, k, *_ in ledger if n == "fuselage") * 1000
    assert d["mass_g"] == pytest.approx(sizing["mass_g"] - est + 100.0)
    assert d["ledger_g_by_basis"]["measured"] == pytest.approx(100.0)


def test_monte_carlo_is_repeatable():
    sizing, ledger = g14.load_inputs()
    a = g14.mass_cg(ledger, sizing, n=300, seed=1)[1]["monte_carlo"]
    b = g14.mass_cg(ledger, sizing, n=300, seed=1)[1]["monte_carlo"]
    assert a == b


def test_g22_trim_ballast_math():
    """Nose ballast brings an aft CG back to the tolerance edge; a forward CG uses the pack's aft room first."""
    trim = {"cup_x_mm": 13.0, "pack_aft_room_mm": 20.0, "cup_capacity_g": 109.0}
    m, target = 2.0, 346.0
    nb, tb = g14.trim_ballast(m, target + 5.0, target, trim)
    assert tb == 0 and (m * (target + 5.0) + nb * trim["cup_x_mm"]) / (m + nb) == pytest.approx(target + g14.TRIM_TOL_MM)
    room_cg = trim["pack_aft_room_mm"] * g14.PACK_KG / m          # CG shift the pack's aft room buys
    assert g14.trim_ballast(m, target - g14.TRIM_TOL_MM - 0.9 * room_cg, target, trim) == (0.0, 0.0)
    assert g14.trim_ballast(m, target - g14.TRIM_TOL_MM - room_cg - 2.0, target, trim)[1] > 0
    assert g14.trim_ballast(m, target, target, {}) == (0.0, 0.0)


def test_g22_trim_is_sized_from_the_build():
    sizing, ledger = g14.load_inputs()
    out, d = g14.mass_cg(ledger, sizing, n=500)
    t = d["monte_carlo"]["g22_trim"]
    trim = json.loads(g14.G5_JSON.read_text())["g22_trim"]
    assert trim["nose_piece"] and trim["pack_aft_room_mm"] > 0 and trim["cup_capacity_g"] > 0
    assert t["p_nose_fits_cup"] >= 0.95                      # the cup holds the aft-CG ballast in 95 % of cases
    st = {f["item"]: f["status"] for f in out}
    assert st["CG trim: nose ballast cup + pack placed by the weigh-in (G22)"] == (
        g14.PASS if t["p_nose_fits_cup"] >= 0.95 and t["p_tail_needed"] <= 0.05 else g14.FLAG)
