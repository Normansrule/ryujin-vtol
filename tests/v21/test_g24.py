"""tools/v21/g24_weighin.py: the weigh-in kit (standard library)."""
import json

import pytest
import g14
import g24_weighin as g24


@pytest.fixture(scope="module")
def ledger():
    return json.loads(g14.LEDGER_JSON.read_text())


@pytest.fixture(scope="module")
def rows(ledger):
    return g24.build_rows(ledger)


@pytest.fixture(scope="module")
def g5():
    return json.loads(g14.G5_JSON.read_text())


def an(rows, g5, weighed):
    return g24.analyse(rows, weighed, g5["sizing"], g5["g22_trim"], g14.HOVER_FAN_T_MAX_KG)


def test_every_print_piece_is_a_row_and_the_totals_match_the_ledger(rows, ledger):
    pieces = {f.stem for f in g24.STL_DIR.glob("*.stl") if not f.stem.startswith(g24.SKIP_STL)}
    assert pieces <= {r["id"] for r in rows}
    assert len({r["id"] for r in rows}) == len(rows)
    total = 1000 * (sum(k for _n, k, _p, _g in ledger["items"]) + ledger["battery_kg"])
    assert sum(r["expected_g"] for r in rows) == pytest.approx(total, abs=0.01)
    for name, kg, p, _g in ledger["items"]:
        rs = [r for r in rows if r["item"] == name]
        assert sum(r["expected_g"] * r["x_mm"] for r in rs) == pytest.approx(1000 * kg * p[0] * 100, rel=1e-9)


def test_nothing_weighed_reproduces_g14(rows, g5):
    a = an(rows, g5, {})
    g = json.loads(g14.OUT_JSON.read_text())
    assert a["mass_g"] == pytest.approx(g5["sizing"]["mass_g"], abs=0.5)
    assert a["cg_x_mm"] - a["target_x_mm"] == pytest.approx(g5["sizing"]["cg_offset_mm"], abs=0.05)
    assert a["rows_weighed"] == 0 and a["weigh_first"][0]["id"] == "PACK"
    assert "mass" in json.dumps(g)


def test_record_rolls_up_only_complete_items(tmp_path, rows):
    cfg = tmp_path / "masses.json"
    cfg.write_text(json.dumps({"measured_g": {"something else": 5.0}}))
    fus = [r["id"] for r in rows if r["item"] == "fuselage"]
    for rid in fus[:-1]:
        g24.record(cfg, rows, rid, 10.0)
    d = json.loads(cfg.read_text())
    assert "fuselage" not in d["measured_g"] and d["measured_g"]["something else"] == 5.0
    g24.record(cfg, rows, fus[-1], 10.0)
    assert json.loads(cfg.read_text())["measured_g"]["fuselage"] == pytest.approx(10.0 * len(fus))
    g24.record(cfg, rows, fus[0], None)
    assert "fuselage" not in json.loads(cfg.read_text())["measured_g"]
    g24.record(cfg, rows, "PACK", 575.0)
    assert json.loads(cfg.read_text())["measured_g"][g14.BATTERY_KEY] == 575.0
    with pytest.raises(SystemExit):
        g24.record(cfg, rows, "fuselage_p99", 1.0)
    with pytest.raises(SystemExit):
        g24.record(cfg, rows, "PACK", -3.0)


def test_outliers_and_trim_directions(rows, g5):
    a = an(rows, g5, {"canopy": 40.0})                        # 16 g expected
    assert [o["id"] for o in a["outliers"]] == ["canopy"]
    light = an(rows, g5, {"PACK": 520.0})                      # light pack in the nose: CG aft, nose ballast
    assert light["cg_offset_mm"] > 1 and light["trim"]["nose_ballast_g"] > 0 and light["trim"]["pack_aft_mm"] == 0
    heavy = an(rows, g5, {"PACK": 640.0})                      # heavy pack: CG forward, cut the pack further aft
    assert heavy["cg_offset_mm"] < -1 and 0 < heavy["trim"]["pack_aft_mm"] <= g5["g22_trim"]["pack_aft_room_mm"]
    assert heavy["trim"]["nose_ballast_g"] == 0
    # once the pack is weighed it drops off the weigh-first list
    assert "PACK" not in [q["id"] for q in heavy["weigh_first"]]


def test_weigh_sheet_is_current():
    """docs/V21_WEIGH_SHEET.md matches the generator (re-run g24_weighin.py when this fails)."""
    res = g24.run(write=False)
    assert g24.sheet(res["rows"], g24.load_cfg(g14.PART_MASSES).get("weighed_rows_g", {}), res["analysis"],
                     res["tip"]) == g24.SHEET.read_text()


def test_g14_cg_target_does_not_move_with_weighed_parts(monkeypatch, ledger, g5):
    """G24 fix: the trim target is the fan centre from the sizing, not the ledger CG, which moves as parts are weighed."""
    items = [tuple(i) for i in ledger["items"]]
    _o, d0 = g14.mass_cg(items, g5["sizing"], n=200)
    monkeypatch.setattr(g14, "load_measured", lambda: {g14.BATTERY_KEY: 0.64})
    _o, d1 = g14.mass_cg(items, g5["sizing"], n=200)
    assert d1["mass_g"] == pytest.approx(d0["mass_g"] + 60, abs=0.01)
    assert d1["cg_x_mm"] < d0["cg_x_mm"] - 1
    assert d1["ledger_g_by_basis"]["measured"] == pytest.approx(640)
    # before the fix the target followed the ledger CG, so a heavy weighed pack never asked for any trim
    assert d1["monte_carlo"]["g22_trim"]["p_tail_needed"] > d0["monte_carlo"]["g22_trim"]["p_tail_needed"] + 0.2
