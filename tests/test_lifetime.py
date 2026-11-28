"""tools/lifetime.py with a stand-in for abep_sweep (tests/fake_abep_sweep.py)."""
import csv
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lifetime  # noqa: E402

FAKE = ROOT / "tests" / "fake_abep_sweep.py"
OBJECT = {"catalogId": "TEST-1", "objectType": "spent-stage", "source": "test", "perigeeAltitude_km": 400,
          "apogeeAltitude_km": 700, "inclination_deg": 98.0, "estimatedMass_kg": 800.0, "crossSection_m2": 6.0,
          "dragCoefficient": 2.4}


@pytest.fixture
def fake(monkeypatch, tmp_path):
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.delenv("ABEP_SWEEP", raising=False)
    for name in ("FAKE_OLD", "FAKE_FAIL", "FAKE_YEARS"):
        monkeypatch.delenv(name, raising=False)

    def calls():
        return [dict(a.split("=", 1) for a in json.loads(line)) for line in log.read_text().splitlines()] \
            if log.exists() else []

    return calls


def write(folder, name, entry):
    path = folder / name
    path.write_text(json.dumps(entry), encoding="utf-8")
    return path


def run_tool(capsys, *arguments):
    code = lifetime.main(["--abep-sweep", str(FAKE), *map(str, arguments)])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def csv_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_the_settings_abep_sweep_gets(fake, tmp_path, capsys):
    code, _, _ = run_tool(capsys, write(tmp_path, "a.json", OBJECT))
    assert code == 0
    [call] = fake()
    assert float(call["altitude_km"]) == 400.0
    assert float(call["apogee_altitude_km"]) == 700.0
    assert float(call["inclination_deg"]) == 98.0
    assert float(call["mass_kg"]) == 800.0
    assert float(call["frontal_area_m2"]) == 6.0
    assert float(call["drag_coefficient"]) == 2.4
    assert call["atmosphere"] == "1,2,3"
    assert float(call["decay_altitude_km"]) == 120.0
    assert float(call["decay_max_years"]) == 25.0
    assert float(call["duration_days"]) == 0.01


def test_a_circle_gets_its_perigee_as_apogee_and_says_what_it_assumed(fake, tmp_path, capsys):
    entry = {k: v for k, v in OBJECT.items() if k not in ("apogeeAltitude_km", "dragCoefficient", "inclination_deg")}
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", entry), "--format", "csv")
    assert code == 0
    [call] = fake()
    assert float(call["apogee_altitude_km"]) == float(call["altitude_km"]) == 400.0
    assert float(call["drag_coefficient"]) == 2.2
    assert float(call["inclination_deg"]) == 51.6
    assert csv_rows(out)[0]["assumed"] == "circular (no apogee given); drag coefficient 2.2; inclination 51.6 deg"


@pytest.mark.parametrize("years, within5, within25", [
    ("1:3,2:2,3:1", "yes", "yes"),
    ("1:20,2:12,3:6", "no", "yes"),
    ("1:12,2:4,3:2", "depends on the Sun", "yes"),
    ("1:80,2:20,3:6", "no", "depends on the Sun"),
    ("1:80,2:60,3:40", "no", "no"),
    ("1:5,2:5,3:5", "yes", "yes"),          # the limit itself is within it
    ("1:25,2:6,3:6", "no", "yes"),
])
def test_the_verdicts(fake, tmp_path, capsys, monkeypatch, years, within5, within25):
    monkeypatch.setenv("FAKE_YEARS", years)
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", OBJECT), "--format", "csv")
    assert code == 0
    row = csv_rows(out)[0]
    assert (row["within_5_years"], row["within_25_years"]) == (within5, within25)


def test_not_down_within_the_horizon_is_not_given_a_number(fake, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("FAKE_YEARS", "1:80,2:12.34,3:0.5")
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", OBJECT))
    assert code == 0
    assert "| TEST-1 | 400 x 700 | 800 | 6 | > 25 y | 12 y | 183 d | depends on the Sun | depends on the Sun |" in out


def test_above_the_models_air_is_not_run(fake, tmp_path, capsys):
    high = dict(OBJECT, perigeeAltitude_km=900.0, apogeeAltitude_km=1000.0)
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", high))
    assert code == 0
    assert fake() == []
    assert "> 25 y (above the model's air)" in out
    assert "| no | no |" in out


def test_just_under_the_top_is_run(fake, tmp_path, capsys):
    code, _, _ = run_tool(capsys, write(tmp_path, "a.json", dict(OBJECT, perigeeAltitude_km=899.0,
                                                                   apogeeAltitude_km=899.0)))
    assert code == 0 and len(fake()) == 1


def test_missing_data_is_listed_and_is_not_an_error(fake, tmp_path, capsys):
    entry = {k: v for k, v in OBJECT.items() if k not in ("perigeeAltitude_km", "apogeeAltitude_km", "crossSection_m2")}
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", entry))
    assert code == 0 and fake() == []
    assert "TEST-1: not computed (no perigeeAltitude_km, crossSection_m2)." in out


@pytest.mark.parametrize("change, says", [
    ({"apogeeAltitude_km": 300}, "apogeeAltitude_km is below perigeeAltitude_km"),
    ({"estimatedMass_kg": 0}, "estimatedMass_kg must be more than 0"),
    ({"crossSection_m2": -1}, "crossSection_m2 must be more than 0"),
    ({"perigeeAltitude_km": "400"}, "perigeeAltitude_km is not a finite number"),
    ({"dragCoefficient": True}, "dragCoefficient is not a finite number"),
    ({"inclination_deg": 181}, "inclination_deg must be from 0 to 180"),
    ({"dragCoefficient": 0}, "dragCoefficient must be more than 0"),
])
def test_values_that_make_no_sense(fake, tmp_path, capsys, change, says):
    code, out, _ = run_tool(capsys, write(tmp_path, "a.json", dict(OBJECT, **change)))
    assert code == 1 and fake() == []
    assert says in out


def test_a_file_that_is_not_json_is_listed_and_the_others_still_run(fake, tmp_path, capsys):
    (tmp_path / "a.json").write_text("{not json", encoding="utf-8")
    write(tmp_path, "b.json", OBJECT)
    code, out, _ = run_tool(capsys, tmp_path)
    assert code == 1 and len(fake()) == 1
    assert "a: not computed" in out and "| TEST-1 |" in out


def test_an_old_abep_sweep_is_refused(fake, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("FAKE_OLD", "1")
    code, _, err = run_tool(capsys, write(tmp_path, "a.json", OBJECT))
    assert code == 2 and "0.2.0 or newer" in err


def test_a_failing_run_says_why(fake, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("FAKE_FAIL", "1")
    code, _, err = run_tool(capsys, write(tmp_path, "a.json", OBJECT))
    assert code == 2 and "setting 'mass_kg' must be positive" in err


def test_without_abep_sweep_a_registry_with_nothing_to_run_still_works(fake, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(lifetime.shutil, "which", lambda name: None)
    code = lifetime.main([str(write(tmp_path, "a.json", {"objectType": "fragment", "source": "test"}))])
    assert code == 0
    capsys.readouterr()
    code = lifetime.main([str(write(tmp_path, "b.json", OBJECT))])
    assert code == 2 and "abep_sweep not found" in capsys.readouterr().err


def test_the_horizon_cannot_be_shorter_than_the_longer_limit(fake, tmp_path):
    with pytest.raises(SystemExit):
        lifetime.main(["--years", "24", str(write(tmp_path, "a.json", OBJECT))])


def test_the_repository_examples(fake, capsys, tmp_path):
    out_file = tmp_path / "table.md"
    code, _, _ = run_tool(capsys, "--out", out_file)
    assert code == 0
    text = out_file.read_text(encoding="utf-8")
    assert "NORAD-33953: not computed (no perigeeAltitude_km, crossSection_m2)." in text
    assert "historical-sputnik-1" in text and "historical-explorer-1" in text
    assert len(fake()) == 2
