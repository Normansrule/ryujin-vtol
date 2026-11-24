"""tools/v21/g18.py: the nose-hatch seal and the wing-bolt holes."""
import json

import pytest
import g14
import g18


@pytest.fixture(scope="module")
def res():
    return g18.run()


def test_selftest(): assert g18._selftest() == 0


def test_outline_is_measured_from_the_cad(res):
    o = res["data"]["outline"]
    assert o["z_mm"] == pytest.approx(24.0, abs=0.1)              # g5.HATCH_Z on the mini
    assert 2 * (o["length_mm"] + 0.5 * o["width_mm"]) < o["perimeter_mm"] < 2 * (o["length_mm"] + o["width_mm"])
    assert o["vertical_end_face_mm2"] > 0                          # the G5 lid really has vertical ends


def test_radial_seal_holds_the_window_at_the_worst_case(res):
    s = res["data"]["seal"]
    lo, hi = s["pick"]["squeeze"]
    assert g18.SQUEEZE_OK[0] + g18.MARGIN_MIN <= lo + 1e-9 and hi <= g18.SQUEEZE_OK[1] - g18.MARGIN_MIN + 1e-9
    assert s["fill_max"] <= g18.FILL_MAX
    assert lo == pytest.approx(g18.squeeze_window(s["pick"]["cord_mm"], s["pick"]["depth_mm"], s["gland_range_mm"])[0])


def test_smallest_cord_with_margin_is_picked(res):
    s = res["data"]["seal"]
    smaller = [r for r in s["rows"] if r["cord_mm"] < s["pick"]["cord_mm"]]
    assert all(r["margin"] < g18.MARGIN_MIN for r in smaller)


def test_face_seal_cannot_hold_the_window(res):
    assert not any(r["ok"] for r in res["data"]["seal"]["face_seal_rows"])


def test_seal_is_drawn_and_the_pack_clears_it(res):
    """G21: the seal is in the CAD and the ledger (so T/W is not reduced again), the pack clears the band and lifts out."""
    s = res["data"]["seal"]
    assert s["tw_after"] == pytest.approx(s["tw_now"]) and s["tw_now"] >= 1.9
    assert s["g20"] == {"drawn": True, "pack_fits_with_seal_band": True}
    st = {f["item"]: f["status"] for f in res["findings"]}
    assert st["seal in the CAD: mass and pack room"] == g18.PASS
    g20 = json.loads(g18.G5_JSON.read_text())["g20_seal"]
    assert g20["lift_out_margin_mm"] >= 0
    assert g20["hatch_end_mm"] >= g20["geo_mm"]["keepout"] + 2.5      # the seal's end bands clear the cells


def test_wing_bolts_pass_with_coarse_holes():
    wb = g18.wing_bolts()
    assert wb["clearance"]["min"] == pytest.approx(4.8 - 0.20 - 4.0)
    assert wb["ok"] and wb["margin_mm"] > 0
    assert wb["g14_medium_hole_glued"]["clearance_min"] < wb["g14_medium_hole_glued"]["positional_mm"]


def test_g14_picks_up_g18():
    out, data = g14.fits({})
    st = {f["item"]: f["status"] for f in out}
    assert st["nylon M4 wing bolts: coarse holes, transfer-drilled"] == g14.PASS
    assert st["nose-hatch seal"] == g14.PASS          # G21: drawn (design check only, not leak-tested)
    assert data["hatch_seal"]["g18_radial"]["cord_mm"] >= 3.0


def test_pack_clear_matches_g5():
    src = (g14.ROOT / "tools" / "v21" / "g5.py").read_text()
    assert "PACK_CLEAR = 0.025" in src and g18.PACK_CLEAR_G5 == 2.5
