import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import otf1_bridge  # noqa: E402

ENTRY = json.loads((ROOT / "data/examples/example-entry.json").read_text())
KW = dict(task_id="T-0042", node="A1", coordinator="fleet-coordinator", seq=95,
          timestamp="2025-02-18T14:05:00Z", accept_by="2025-02-18T14:05:10Z")


def otf1_schema_path():
    """Locate telemetry-protocol's schema: $OTF1_SCHEMA, else a sibling checkout."""
    candidates = [os.environ.get("OTF1_SCHEMA"),
                  ROOT.parent / "telemetry-protocol" / "schema" / "otf-1.schema.json"]
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    return None


def otf1_schema():
    path = otf1_schema_path()
    return json.loads(path.read_text(encoding="utf-8")) if path else None


def telemetry_validate():
    """telemetry-protocol's own tools/validate.py, beside the schema, or None.

    It checks timestamps as real instants (and refuses the year 10000), which
    the schema alone does not, so packets here are held to what the fleet's
    validator and libotf1 accept.
    """
    path = otf1_schema_path()
    script = path.resolve().parent.parent / "tools" / "validate.py" if path else None
    if script is None or not script.exists():
        return None
    spec = importlib.util.spec_from_file_location("telemetry_protocol_validate", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module if hasattr(module, "make_validator") else None


def validate_otf1(pkt):
    schema = otf1_schema()
    if schema is None:
        pytest.skip("telemetry-protocol schema not found (set OTF1_SCHEMA)")
    tp = telemetry_validate()
    if tp is not None:
        validator = tp.make_validator(schema)
    else:
        import jsonschema
        validator = jsonschema.Draft202012Validator(schema)
    validator.validate(pkt)


def test_assignment_matches_otf1_example_shape():
    pkt = otf1_bridge.entry_to_assignment(ENTRY, **KW)
    assert pkt["task"]["target"] == {"objectType": "fragment", "catalogId": "NORAD-33953", "mass_kg": 5.2}
    assert pkt["task"]["location"] == {"zone": "LEO"}
    assert pkt["task"]["action"] == "capture"


def test_assignment_is_valid_otf1():
    validate_otf1(otf1_bridge.entry_to_assignment(ENTRY, **KW))


def test_entry_without_regime_rejected():
    entry = {k: v for k, v in ENTRY.items() if k != "orbitalRegime"}
    with pytest.raises(ValueError):
        otf1_bridge.entry_to_assignment(entry, **KW)


def assign(timestamp, accept_by):
    return otf1_bridge.entry_to_assignment(ENTRY, **dict(KW, timestamp=timestamp, accept_by=accept_by))


def test_timestamps_are_written_in_canonical_form():
    pkt = assign("2025-02-18T08:05:00-06:00", "2025-02-18T14:05:10.2509Z")
    assert pkt["timestamp"] == "2025-02-18T14:05:00Z"
    assert pkt["acceptBy"] == "2025-02-18T14:05:10.250Z"
    validate_otf1(pkt)
    pkt = assign("2016-12-31T23:59:59Z", "2016-12-31T23:59:60Z")  # a leap second
    assert pkt["acceptBy"] == "2017-01-01T00:00:00Z"
    validate_otf1(pkt)


def test_the_edges_of_four_digit_years_are_accepted():
    pkt = assign("0000-01-01T00:00:00Z", "9999-12-31T23:59:59.999Z")
    assert (pkt["timestamp"], pkt["acceptBy"]) == ("0000-01-01T00:00:00Z", "9999-12-31T23:59:59.999Z")
    validate_otf1(pkt)
    assert assign("9999-12-31T22:59:58Z", "9999-12-31T23:59:59+01:00")["acceptBy"] == "9999-12-31T22:59:59Z"


@pytest.mark.parametrize("bad", [
    "9999-12-31T23:59:59-01:00",   # an offset that carries it into the year 10000
    "9999-12-31T23:59:60Z",        # a leap second that does the same
    "2025-02-30T00:00:00Z",        # a date that does not exist
    "2025-02-18 14:05:00Z",        # no T
    "2025-02-18T14:05:00",         # no Z or offset
    "tomorrow",
])
def test_timestamps_otf1_refuses_are_refused(bad):
    with pytest.raises(ValueError, match="accept-by"):
        assign("2025-02-18T14:05:00Z", bad)
    with pytest.raises(ValueError, match="timestamp"):
        assign(bad, "2025-02-18T14:05:10Z")


def test_an_offer_that_expires_before_it_is_sent_is_refused():
    with pytest.raises(ValueError, match="not after"):
        assign("2025-02-18T14:05:10Z", "2025-02-18T14:05:00Z")
    with pytest.raises(ValueError, match="not after"):
        assign("2025-02-18T14:05:00Z", "2025-02-18T08:05:00-06:00")  # the same instant


TIMESTAMPS = [
    "2025-02-18T14:05:00Z", "2025-02-18T14:05:00.5Z", "2025-02-18T14:05:00.123456Z",
    "2025-02-18T08:05:00-06:00", "2025-02-18T14:05:00+23:59", "2025-02-18T14:05:00+24:00",
    "2024-02-29T00:00:00Z", "2025-02-29T00:00:00Z", "2000-02-29T12:00:00Z", "1900-02-29T12:00:00Z",
    "2016-12-31T23:59:60Z", "2016-12-31T23:59:61Z", "2025-13-01T00:00:00Z", "2025-00-10T00:00:00Z",
    "0000-01-01T00:00:00Z", "0000-01-01T00:00:00-01:00", "0000-01-01T00:00:00+01:00",
    "9999-12-31T23:59:59Z", "9999-12-31T23:59:59+01:00", "9999-12-31T23:59:59-01:00",
    "9999-12-31T23:59:60Z", "2025-02-18t14:05:00Z", "2025-02-18T14:05:00z", "",
]


def test_timestamp_rules_match_telemetry_protocol():
    tp = telemetry_validate()
    if tp is None or not hasattr(tp, "parse_timestamp_ms"):
        pytest.skip("telemetry-protocol's tools/validate.py not found (set OTF1_SCHEMA)")
    for text in TIMESTAMPS:
        assert otf1_bridge.parse_timestamp_ms(text) == tp.parse_timestamp_ms(text), text


def test_format_timestamp_round_trips():
    for text in TIMESTAMPS:
        ms = otf1_bridge.parse_timestamp_ms(text)
        if ms is not None:
            assert otf1_bridge.parse_timestamp_ms(otf1_bridge.format_timestamp(ms)) == ms, text
    step = (otf1_bridge._LATEST_MS - otf1_bridge._EARLIEST_MS) // 997
    for ms in range(otf1_bridge._EARLIEST_MS, otf1_bridge._LATEST_MS, step):
        assert otf1_bridge.parse_timestamp_ms(otf1_bridge.format_timestamp(ms)) == ms


def test_cli_reports_a_bad_timestamp_without_a_traceback(capsys):
    code = otf1_bridge.main(["assign", str(ROOT / "data/examples/example-entry.json"), "--task-id", "T-1",
                             "--node", "A1", "--coordinator", "fleet-coordinator", "--seq", "1",
                             "--timestamp", "9999-12-31T23:59:59-01:00", "--accept-by", "9999-12-31T23:59:59Z"])
    assert code == 1
    assert "not an OTF-1 timestamp" in capsys.readouterr().err


def event(kg, product, status="stored", odci=0.0):
    return {"version": "OTF-1", "outcome": {"processedKg": kg, "repurposedAs": product, "status": status},
            "certifications": {"SMESSC": True, "ODCI_contribution": odci}}


def test_feedstock_summary_counts_only_finished_material():
    s = otf1_bridge.feedstock_summary([
        event(5.0, "shield_block", odci=5.0),
        event(3.0, "shield_block", "delivered", odci=3.0),
        event(7.0, "ingot", "in-transit"),
        event(2.0, "ingot", "failed"),
    ])
    assert s["events_counted"] == 2
    assert s["kg_by_product"] == {"shield_block": 8.0}
    assert s["odci_contribution_kg"] == 8.0


def test_feedstock_rejects_non_events():
    with pytest.raises(ValueError):
        otf1_bridge.feedstock_summary([{"kind": "status"}])
