"""tools/v21/g16.py: transition current with and without the EDF current share, current-sensor calibration, pack heat
over a sortie and the primary-spar tube options."""
import json

import pytest
import g14
import g16


@pytest.fixture(scope="module")
def res():
    return g16.run()


@pytest.fixture(scope="module")
def sizing():
    return json.loads(g14.G5_JSON.read_text())["sizing"]


def by_item(res, prefix):
    hits = [f for f in res["findings"] if f["item"].startswith(prefix)]
    assert hits, prefix
    return hits[0]


def test_selftest(): assert g16._selftest() == 0


def test_corridor_is_in_the_g5_sizing(sizing):
    assert sizing["corridor"] and all(r["hover_ok"] and r["forward_ok"] for r in sizing["corridor"])


def test_full_edf_transition_goes_over_the_lift_cap(sizing):
    cap = g14.read_params()["Q_M_BAT_CURR_MAX"]
    full = g16.transition(sizing, lift_cap_a=cap)
    assert full["completed"] and full["peak_a"] > cap and full["lift_loss_frac"] > 0


def test_current_share_keeps_the_total_under_the_cap_and_still_transitions(sizing):
    p = g14.read_params()
    amax = g16.lua_default("AMAX")
    assert amax < p["Q_M_BAT_CURR_MAX"]
    sh = g16.transition(sizing, amax=amax)
    assert sh["completed"] and sh["peak_a"] <= amax + 1e-6
    assert sh["t_s"] < p["Q_TRANS_FAIL"]
    assert sh["peak_a"] / 2 <= g16.CELL_A_MAX


def test_share_costs_time_not_lift(sizing):
    full = g16.transition(sizing)
    sh = g16.transition(sizing, amax=g16.lua_default("AMAX"))
    assert sh["t_s"] >= full["t_s"]


def test_g14_transition_finding_uses_the_share():
    r = g14.run()
    f = next(f for f in r["findings"] if f["item"].startswith("transition: hover lift plus full EDF"))
    assert f["status"] == g14.PASS and "ryujin_current.lua" in f["value"]


def test_calibration_fit_and_refusals():
    c = g16.calibrate([(1.0, 0.6), (21.0, 1.6), (41.0, 2.6)])
    assert c["BATT_AMP_PERVLT"] == pytest.approx(20.0) and c["BATT_AMP_OFFSET"] == pytest.approx(0.55)
    assert c["max_residual_a"] == pytest.approx(0.0, abs=1e-9)
    for bad in ([(1.0, 0.6)], [(1.0, 0.6), (5.0, 0.6)], [(1.0, 1.0), (5.0, 0.5)]):
        with pytest.raises(ValueError):
            g16.calibrate(bad)
    assert g16.parse_points("0:0.33, 10.2:0.74") == [(0.0, 0.33), (10.2, 0.74)]


def test_calibrate_cli_prints_param_lines(capsys):
    assert g16.main(["--calibrate", "1:0.6,21:1.6"]) == 0
    out = capsys.readouterr().out
    assert "BATT_AMP_PERVLT,20.000" in out and "BATT_AMP_OFFSET,0.5500" in out
    assert g16.main(["--calibrate", "1:0.6"]) == 2


def test_current_scaling_stays_a_flag_until_measured(res):
    assert "BATT_AMP_PERVLT" not in g14.read_params()
    assert by_item(res, "current-sensor scaling")["status"] == g16.FLAG


def test_sortie_pack_heat_rises_with_dcir(res):
    pk = res["data"]["sortie_pack_c"]
    vals = [pk[k] for k in sorted(pk, key=lambda k: float(k.split()[0]))]
    assert vals == sorted(vals)
    assert res["data"]["cell_spec"]["sortie_end_c"] <= g14.CELL_LIMIT


def test_tube_options(res):
    rows = {r["tube_mm"]: r for r in res["data"]["tubes"]}
    assert not rows["8x7"]["fuse_ok"]              # the G15 finding: no window at 8 x 7
    assert rows["10x9"]["fuse_ok"] and rows["9x8"]["fuse_ok"]
    assert rows["8x7"]["tw"] > rows["9x8"]["tw"] > rows["10x9"]["tw"] > rows["10x8"]["tw"]   # lighter tube, higher T/W
    assert rows["9x8"]["mass_delta_g"] == 0 and rows["9x8"]["tw_ok"]                       # G20 draws 9 x 8
    assert rows["10x8"]["mass_delta_g"] > 10


def test_committed_g16_json_is_current(res):
    committed = json.loads(g16.OUT_JSON.read_text())
    assert committed["counts"] == res["counts"]
    assert [f["item"] for f in committed["findings"]] == [f["item"] for f in res["findings"]]
