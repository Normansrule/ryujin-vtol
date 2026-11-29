"""tools/v21/g23_blueprint.py: the blueprint sheets. Standard library only: the GA sheet needs the CAD venv, but the
systems schematic and the parameter mapping do not, so they are checked here against the committed SVGs."""
import json
import re

import g23_blueprint as g23


def kv():
    return g23.read_params()


def test_every_servo_output_in_the_param_file_is_mapped():
    outs = g23.outputs(kv())
    assert [n for n, _f, _u in outs] == list(range(1, len(outs) + 1))
    fns = [f for _n, f, _u in outs]
    for f in ("Motor1", "Motor2", "Motor3", "Motor4", "ElevonLeft", "ElevonRight", "Throttle", "Script1", "Script2"):
        assert f in fns
    assert not any(f.startswith("function ") for f in fns), "an output code is missing from SERVO_FN"


def test_systems_sheet_is_current():
    """The committed sheet matches what the generator draws now (re-run g23_blueprint.py when this fails)."""
    g5 = json.loads(g23.G5_JSON.read_text())
    g14 = json.loads(g23.G14_JSON.read_text())
    assert g23.sheet_systems(g5, g14, kv()) == (g23.OUT_DIR / "V21_BLUEPRINT_SYSTEMS.svg").read_text()


def test_sheets_carry_the_status_and_the_outputs():
    sysm = (g23.OUT_DIR / "V21_BLUEPRINT_SYSTEMS.svg").read_text()
    ga = (g23.OUT_DIR / "V21_BLUEPRINT_GA.svg").read_text()
    for t in (sysm, ga):
        assert "ESTIMATE" in t and "Not flight-ready, not waterproof." in t and "Rev G23" in t
    for n, f, _u in g23.outputs(kv()):
        assert re.search(rf">S{n} +{f} +-&gt; ", sysm)
    g5 = json.loads(g23.G5_JSON.read_text())
    assert f"Mass {g5['sizing']['mass_g']:.0f} g" in ga
    assert len(re.findall(r"<circle[^>]*r=\"11\"", ga)) == len(g23.CALLOUTS)


def test_internal_parts_are_dashed():
    assert g23.is_internal("nose_ballast_cup", "skin")
    assert g23.is_internal("anything", "systems")
    assert not g23.is_internal("fuselage_p6", "skin")
