"""tools/v21/water.py: the go/no-go gate (Alek's logic; these tests lock its behaviour, they do not change it)."""
import math
import re
from pathlib import Path

import pytest
import water

LUA = (Path(__file__).resolve().parents[2] / "config" / "ardupilot" / "scripts" / "ryujin_water.lua").read_text()


def lua_default(name):
    return float(re.search(rf'"{name}", ([-0-9.]+)\)', LUA).group(1))


def test_selftest_passes():
    assert water._selftest() == 0


@pytest.mark.parametrize("args", [
    (0.0, 0.0, 100.0, False), (water.MAX_WIND_M_S, water.MAX_WAVE_HEIGHT_M, water.MIN_BATTERY_PCT, False)])
def test_go_inside_limits(args):
    assert water.water_ops_allowed(*args) is True


@pytest.mark.parametrize("args", [
    (water.MAX_WIND_M_S + 0.01, 0.0, 100.0, False),
    (0.0, water.MAX_WAVE_HEIGHT_M + 0.0005, 100.0, False),
    (0.0, 0.0, water.MIN_BATTERY_PCT - 0.01, False),
    (0.0, 0.0, 100.0, True), (0.0, 0.0, 100.0, None), (0.0, 0.0, 100.0, "no"),
    (math.inf, 0.0, 100.0, False), (0.0, -0.001, 100.0, False), (0.0, 0.0, -1.0, False),
    (0.0, 0.0, False, False)])
def test_no_go(args):
    assert water.water_ops_allowed(*args) is False


@pytest.mark.xfail(strict=True, reason="water.py takes a numeric string ('3') as a wind speed: float('3') works. "
                   "Reported to Alek (his gate); not changed. Remove this mark if he makes strings a NO-GO.")
def test_string_input_is_no_go():
    assert water.water_ops_allowed("3", 0.0, 100.0, False) is False


def test_always_returns_bool():
    for args in [(1, 0.01, 80, False), (None, None, None, None), (9, 9, 9, True)]:
        assert isinstance(water.water_ops_allowed(*args), bool)


def test_wave_limit_is_15_mm_and_rounds_down():
    assert water.MAX_WAVE_HEIGHT_M == pytest.approx(0.015)
    # rounding is down to 5 mm steps, never up
    for fb in (0.015, 0.0223, 0.03):
        for heel in (3.0, 4.4, 5.2, 7.0):
            w = water.wave_limit_m(fb, heel)
            assert round(w * 1000) % 5 == 0
            assert w <= 2 * (fb - water.SPLASH_KEEP_M) + 1e-12


def test_wave_limit_monotonic():
    assert water.wave_limit_m(0.0223, water.HEEL_FAN_WET_SCARFED_DEG) >= water.wave_limit_m(0.0223, water.HEEL_FAN_WET_DEG)
    assert water.wave_limit_m(0.0, 10.0) == 0.0


def test_lua_defaults_match_python():
    assert lua_default("WIND_MAX") == water.MAX_WIND_M_S
    assert lua_default("WAVE_MAX") == pytest.approx(water.MAX_WAVE_HEIGHT_M * 1000)
    assert lua_default("BATT_MIN") == water.MIN_BATTERY_PCT
