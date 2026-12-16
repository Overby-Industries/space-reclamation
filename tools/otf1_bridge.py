#!/usr/bin/env python3
"""Bridge between the debris registry and OTF-1 (telemetry-protocol).

Two directions, so a registry entry and the fleet's packets stay consistent:

  registry entry  -> OTF-1 `assignment`  (what a coordinator offers a reclaimer)
  OTF-1 `event`s  -> feedstock summary   (what captured debris became, in kg,
                                          plus the ODCI contribution)

The feedstock summary is the handoff to processing: a depot (outpost-core)
or refinery (miner-automation) ingests the same events and ends up with the
same totals.

Usage:
    python tools/otf1_bridge.py assign ENTRY.json --task-id T-1 --node A1 \\
        --coordinator fleet-coordinator --seq 1 --timestamp 2026-11-21T12:00:00Z \\
        --accept-by 2026-11-21T12:00:10Z
    python tools/otf1_bridge.py feedstock EVENT.json [EVENT.json ...]
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# OTF-1 timestamps, read by the same rules as telemetry-protocol's
# tools/validate.py and libotf1's parseTimestamp: RFC 3339 with an uppercase
# T, 'Z' or a numeric offset, an optional fraction (truncated to
# milliseconds), a date and time that exist, and a seconds value of 60 for a
# leap second. An instant whose UTC year is outside 0000 to 9999 is refused,
# because it has no Z form (9999-12-31T23:59:59-01:00 is in the year 10000).
# Kept in step with telemetry-protocol by tests/test_otf1_bridge.py.
_RFC3339 = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]+))?(?:Z|([+-])([0-9]{2}):([0-9]{2}))"
)
_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_MS_PER_DAY = 86400000


def _days_from_civil(year, month, day):
    """Days from 1970-01-01 to a proleptic-Gregorian date (any year)."""
    year -= month <= 2
    era = (year if year >= 0 else year - 399) // 400
    year_of_era = year - era * 400
    day_of_year = (153 * (month - 3 if month > 2 else month + 9) + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era - 719468


def _civil_from_days(days):
    """The (year, month, day) of a day count from 1970-01-01."""
    days += 719468
    era = days // 146097  # Python floors, so no adjustment for negative days
    day_of_era = days - era * 146097
    year_of_era = (day_of_era - day_of_era // 1460 + day_of_era // 36524 - day_of_era // 146096) // 365
    day_of_year = day_of_era - (365 * year_of_era + year_of_era // 4 - year_of_era // 100)
    mp = (5 * day_of_year + 2) // 153
    day = day_of_year - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    return year_of_era + era * 400 + (month <= 2), month, day


_EARLIEST_MS = _days_from_civil(0, 1, 1) * _MS_PER_DAY
_LATEST_MS = _days_from_civil(10000, 1, 1) * _MS_PER_DAY - 1


def parse_timestamp_ms(text):
    """An OTF-1 timestamp as milliseconds since the Unix epoch, or None if OTF-1 would refuse it."""
    match = _RFC3339.fullmatch(text) if isinstance(text, str) else None
    if not match:
        return None
    year, month, day, hour, minute, second = (int(g) for g in match.groups()[:6])
    fraction, sign, offset_hour, offset_minute = match.groups()[6:]
    leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
    if not 1 <= month <= 12:
        return None
    days_in_month = 29 if month == 2 and leap else _DAYS_IN_MONTH[month - 1]
    if not 1 <= day <= days_in_month or hour > 23 or minute > 59 or second > 60:
        return None
    offset = 0
    if sign is not None:
        if int(offset_hour) > 23 or int(offset_minute) > 59:
            return None
        offset = int(offset_hour) * 60 + int(offset_minute)
        if sign == "-":
            offset = -offset
    ms = int((fraction or "0")[:3].ljust(3, "0"))
    seconds = hour * 3600 + minute * 60 + second - offset * 60
    instant = _days_from_civil(year, month, day) * _MS_PER_DAY + seconds * 1000 + ms
    if not _EARLIEST_MS <= instant <= _LATEST_MS:
        return None
    return instant


def format_timestamp(ms):
    """An instant in OTF-1's canonical form: UTC, trailing Z, .mmm only when the milliseconds are not zero."""
    days, ms_of_day = divmod(ms, _MS_PER_DAY)
    year, month, day = _civil_from_days(days)
    seconds, millis = divmod(ms_of_day, 1000)
    text = "%04d-%02d-%02dT%02d:%02d:%02d" % (year, month, day, seconds // 3600, seconds // 60 % 60, seconds % 60)
    return text + (".%03dZ" % millis if millis else "Z")


def canonical_timestamp(text, name):
    """text in OTF-1's canonical form, with its instant in ms. Raises ValueError if OTF-1 would refuse it."""
    ms = parse_timestamp_ms(text)
    if ms is None:
        raise ValueError("%s %r is not an OTF-1 timestamp (RFC 3339, a real date and time, "
                         "UTC year 0000 to 9999)" % (name, text))
    return format_timestamp(ms), ms


def entry_to_assignment(entry, *, task_id, node, coordinator, seq, timestamp, accept_by):
    """Build an OTF-1 capture assignment from a registry entry.

    timestamp and accept_by are written in OTF-1's canonical form (UTC, with a
    trailing Z), so 2025-02-18T08:05:00-06:00 becomes 2025-02-18T14:05:00Z.
    Raises ValueError if either is a timestamp OTF-1 refuses, or if accept_by
    is not after timestamp: such an offer has expired before it is sent.
    """
    regime = entry.get("orbitalRegime")
    if regime is None:
        raise ValueError("entry has no orbitalRegime; cannot place the task (OTF-1 location.zone is required)")
    timestamp, sent_ms = canonical_timestamp(timestamp, "timestamp")
    accept_by, accept_ms = canonical_timestamp(accept_by, "accept-by")
    if accept_ms <= sent_ms:
        raise ValueError("accept-by %s is not after timestamp %s; no node could take the offer" % (accept_by, timestamp))
    target = {"objectType": entry["objectType"]}
    if "catalogId" in entry:
        target["catalogId"] = entry["catalogId"]
    if "estimatedMass_kg" in entry:
        target["mass_kg"] = entry["estimatedMass_kg"]
    return {
        "version": "OTF-1",
        "kind": "assignment",
        "timestamp": timestamp,
        "source": {"id": coordinator, "role": "coordinator"},
        "destination": node,
        "seq": seq,
        "task": {
            "id": task_id,
            "action": "capture",
            "location": {"zone": regime},
            "target": target,
        },
        "acceptBy": accept_by,
    }


def feedstock_summary(events):
    """Total processed mass by product, and total ODCI, over OTF-1 event packets.

    Only events whose outcome status is stored or delivered count: material
    that is failed or still in transit is not yet feedstock.
    """
    by_product = defaultdict(float)
    odci = 0.0
    counted = 0
    for ev in events:
        if ev.get("kind", "event") != "event":
            raise ValueError("feedstock_summary expects OTF-1 event packets only")
        out = ev["outcome"]
        if out["status"] not in ("stored", "delivered"):
            continue
        by_product[out.get("repurposedAs", "none")] += float(out.get("processedKg", 0.0))
        odci += float(ev["certifications"].get("ODCI_contribution", 0.0))
        counted += 1
    return {
        "events_counted": counted,
        "kg_by_product": dict(sorted(by_product.items())),
        "total_kg": sum(by_product.values()),
        "odci_contribution_kg": odci,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assign")
    a.add_argument("entry")
    for name in ("task-id", "node", "coordinator", "timestamp", "accept-by"):
        a.add_argument("--" + name, required=True)
    a.add_argument("--seq", type=int, required=True)
    f = sub.add_parser("feedstock")
    f.add_argument("events", nargs="+")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "assign":
            entry = json.loads(Path(args.entry).read_text(encoding="utf-8"))
            pkt = entry_to_assignment(entry, task_id=args.task_id, node=args.node,
                                      coordinator=args.coordinator, seq=args.seq,
                                      timestamp=args.timestamp, accept_by=args.accept_by)
            print(json.dumps(pkt, indent=2))
        else:
            events = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.events]
            print(json.dumps(feedstock_summary(events), indent=2))
    except ValueError as err:
        print("otf1_bridge: %s" % err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
