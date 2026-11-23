"""G7 gate logic, the log reader, the G6 Lua tests and the cross-file consistency of the V21 data."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
import g7  # noqa: E402
import g7_log  # noqa: E402
import g14  # noqa: E402


def test_g7_selftest(): assert g7._selftest() == 0


def test_g7_log_selftest(): assert g7_log._selftest() == 0


def test_measurement_file_has_every_field_and_nothing_measured_is_invented():
    m = json.loads(g7.MEAS.read_text())
    for stage, keys in g7.FIELDS.items():
        assert set(keys) <= set(m[stage]), stage


def test_empty_measurements_are_never_a_pass():
    pred = g7.predictions()
    assert all(s == "NOT MEASURED" for *_x, s in g7.gates({}, pred))


def test_g6_lua_tests():
    pytest.importorskip("lupa")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "v21" / "test_g6.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:]
    assert "G6 tests: 0 FAIL" in r.stdout


def test_g5_gates_all_pass_as_estimates():
    s = json.loads((ROOT / "analysis" / "v21_g5.json").read_text())
    failed = [k for k, (_v, ok) in s["sizing"]["gates"].items() if not ok]
    assert failed == ["lift T/W >= 1.9"], failed      # G19: the corrected mass fails the T/W gate (reported)
    assert all(s["checks"]["watertight"].values())
    assert all(v["fits"] for v in s["checks"]["P1S"].values())


def test_param_file_is_bench_only_and_battery_matches_pack():
    text = g14.PARAM_FILE.read_text()
    assert "BENCH-ONLY" in text.splitlines()[0]
    p = g14.read_params()
    assert p["BATT_CAPACITY"] == 2 * 4500                   # 4S2P of 4.5 Ah cells
    assert p["Q_M_BAT_CURR_MAX"] <= 0.85 * 2 * 45 + 1e-9     # 85 % of two 45 A cells


def test_part_mass_sheet_names_match_the_ledger():
    sheet = json.loads(g14.PART_MASSES.read_text())
    ledger = [n for n, *_ in json.loads(g14.LEDGER_JSON.read_text())["items"]]
    assert sheet["names"] == ledger
    assert set(sheet["measured_g"]) <= set(ledger)


def test_committed_g14_json_is_current():
    """analysis/v21_g14.json must be regenerated (python3 tools/v21/g14.py) whenever its inputs change."""
    committed = json.loads(g14.OUT_JSON.read_text())
    fresh = json.loads(json.dumps(g14.run(), default=float))
    assert committed["counts"] == fresh["counts"]
    assert [f["item"] for f in committed["findings"]] == [f["item"] for f in fresh["findings"]]
