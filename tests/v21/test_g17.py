"""tools/v21/g17.py: the reference aircraft benchmark and the generated setup sheet."""
import json

import pytest
import g14
import g17


@pytest.fixture(scope="module")
def res():
    return g17.run()


def test_selftest(): assert g17._selftest() == 0


def test_reference_file_records_only_listed_figures():
    refs = json.loads(g17.REF_JSON.read_text())["aircraft"]
    assert refs and all(r["source"].startswith("https://") and r["retrieved"] for r in refs)
    d = refs[0]["listed"]
    assert (d["wingspan_mm"], d["wing_area_dm2"], d["dry_weight_g"]) == (1727, 49.3, 1400)


def test_reference_derived_numbers(res):
    d = res["data"]["references"][0]["derived"]
    assert d["AR"] == pytest.approx(1.727 ** 2 / 0.493)
    assert d["dry_g_dm2"] == pytest.approx(1400 / 49.3)
    assert d["auw_g_est"][0] < d["auw_g_est"][1]


def test_mini_wing_loading_from_the_g5_wing(res):
    m = res["data"]["mini"]
    s = json.loads(g14.G5_JSON.read_text())["sizing"]
    assert m["g_dm2"] == pytest.approx(s["mass_g"] / (100 * s["wing"]["S_m2"]))
    assert m["AR"] == pytest.approx(s["wing"]["span_m"] ** 2 / s["wing"]["S_m2"], rel=1e-6)


def test_cg_line_is_the_aft_strut_line_and_hang_is_stable(res):
    cg = res["data"]["cg"]
    assert abs(cg["x_mm"] - cg["aft_strut_x_mm"]) <= 0.5
    assert cg["dz_mm"] > 0                       # hang point above the CG: a pendulum, not a balance on a knife edge
    assert res["counts"][g17.FAIL] == 0


def test_tilt_cli(capsys):
    assert g17.main(["--tilt", "0"]) == 0
    assert "on target" in capsys.readouterr().out
    assert g17.main(["--tilt", "4"]) == 0
    out = capsys.readouterr().out
    assert "forward" in out and "pack" in out and "aft" in out
    assert g17.main(["--tilt"]) == 2


def test_setup_sheet_is_current(res):
    """docs/V21_SETUP_SHEET.md is generated: re-run python3 tools/v21/g17.py when its inputs change."""
    assert g17.SHEET.read_text() == g17.sheet_md(res)


def test_setup_sheet_has_no_unfilled_values(res):
    text = g17.sheet_md(res)
    assert "None" not in text and "nan" not in text and "{" not in text


def test_committed_g17_json_is_current(res):
    committed = json.loads(g17.OUT_JSON.read_text())
    assert committed["counts"] == res["counts"]
    assert [f["item"] for f in committed["findings"]] == [f["item"] for f in res["findings"]]


def test_setup_sheet_measures_from_the_nose_tip(res):
    """G23: the sheet's distances are from the nose tip, which sits at model x -50 (the G7 nose stretch)."""
    assert g17.nose_tip_x_mm() == pytest.approx(-50.0, abs=0.01)
    s = res["data"]["sheet"]
    text = g17.SHEET.read_text()
    assert f"**{s['cg_x_mm'] - s['nose_tip_x_mm']:.0f} mm behind the nose tip** (model x {s['cg_x_mm']:.0f})" in text
    assert f"{s['battery_x_mm'] - s['nose_tip_x_mm']:.0f} mm behind the nose tip" in text
