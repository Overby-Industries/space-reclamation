#!/usr/bin/env python3
"""How long would each debris registry entry stay in orbit with nothing done to it?

For every entry with an orbit, a mass and a cross-section, this runs abep_sweep from the ion-propulsion-simulator
(version 0.2.0 or newer) in the low, moderate and high long-term solar-activity atmospheres of ECSS-E-ST-10-04C, down
to 120 km, and says whether the object comes down within 5 and within 25 years in all three. The answers are
sensitivities, not forecasts: see docs/research/orbital-lifetime.md.

Usage:
    python tools/lifetime.py [file_or_dir ...] [--abep-sweep PATH] [--years N] [--format markdown|csv] [--out FILE]

abep_sweep is taken from --abep-sweep, else the environment variable ABEP_SWEEP, else the PATH. With no files,
data/examples/ is read. Exit codes: 0 done (entries without the data to compute are listed as not computed), 1 an entry
has values that make no sense, 2 abep_sweep is missing, too old or failed. Standard library only.
"""
import argparse
import csv
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PROFILES = ((1, "low"), (2, "moderate"), (3, "high"))  # abep_sweep's atmosphere numbers
LIMITS_YEARS = (5, 25)       # ESA's limit for its new missions; the guideline ESA quotes (docs/research/sources.md)
END_ALTITUDE_KM = 120.0      # the lowest altitude at which the ECSS model (JB-2006) is stated to be valid
MODEL_TOP_KM = 900.0         # where the ECSS tables end
DEFAULT_DRAG_COEFFICIENT = 2.2
DEFAULT_INCLINATION_DEG = 51.6
NEEDED = ("perigeeAltitude_km", "estimatedMass_kg", "crossSection_m2")


class ToolError(Exception):
    """abep_sweep is missing, too old, or did not do its job."""


def collect_files(paths):
    if not paths:
        return sorted((REPO_ROOT / "data" / "examples").glob("*.json"))
    files = []
    for path in map(Path, paths):
        files.extend(sorted(path.glob("*.json")) if path.is_dir() else [path])
    return files


def number(entry, key):
    """The entry's value for key as a float, or None if it is not there. Raises ValueError if it is not a finite number."""
    if key not in entry:
        return None
    value = entry[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("%s is not a finite number" % key)
    return float(value)


def plan(entry):
    """What to do with an entry: a dict with 'status' ('run', 'above', 'missing') and what goes with it.

    Raises ValueError for values that make no sense.
    """
    if not isinstance(entry, dict):
        raise ValueError("the entry is not a JSON object")
    values = {key: number(entry, key) for key in
              ("perigeeAltitude_km", "apogeeAltitude_km", "estimatedMass_kg", "crossSection_m2", "dragCoefficient",
               "inclination_deg")}
    missing = [key for key in NEEDED if values[key] is None]
    if missing:
        return {"status": "missing", "reason": "no " + ", ".join(missing)}
    perigee, apogee = values["perigeeAltitude_km"], values["apogeeAltitude_km"]
    if perigee < 0.0:
        raise ValueError("perigeeAltitude_km is below the equatorial radius")
    if apogee is not None and apogee < perigee:
        raise ValueError("apogeeAltitude_km is below perigeeAltitude_km")
    for key in ("estimatedMass_kg", "crossSection_m2"):
        if values[key] <= 0.0:
            raise ValueError("%s must be more than 0" % key)
    drag, inclination = values["dragCoefficient"], values["inclination_deg"]
    if drag is not None and drag <= 0.0:
        raise ValueError("dragCoefficient must be more than 0")
    if inclination is not None and not 0.0 <= inclination <= 180.0:
        raise ValueError("inclination_deg must be from 0 to 180")
    assumed = []
    if apogee is None:
        apogee = perigee
        assumed.append("circular (no apogee given)")
    if drag is None:
        drag = DEFAULT_DRAG_COEFFICIENT
        assumed.append("drag coefficient %g" % drag)
    if inclination is None:
        inclination = DEFAULT_INCLINATION_DEG
        assumed.append("inclination %g deg" % inclination)
    # An apogee is always given to abep_sweep, circle or not: it then flies the atmosphere with its tail above the top
    # of the table, so an orbit just under the top is not cut off there.
    settings = {"altitude_km": perigee, "apogee_altitude_km": apogee, "inclination_deg": inclination,
                "mass_kg": values["estimatedMass_kg"], "frontal_area_m2": values["crossSection_m2"],
                "drag_coefficient": drag}
    status = "above" if perigee >= MODEL_TOP_KM else "run"
    return {"status": status, "settings": settings, "assumed": assumed}


def find_abep_sweep(given):
    path = given or os.environ.get("ABEP_SWEEP") or shutil.which("abep_sweep")
    if not path:
        raise ToolError("abep_sweep not found: give --abep-sweep PATH or set ABEP_SWEEP (build it from "
                        "https://github.com/Overby-Industries/ion-propulsion-simulator, version 0.2.0 or newer)")
    return [sys.executable, path] if str(path).endswith(".py") else [str(path)]


def run(command, timeout):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ToolError("could not run %s: %s" % (command[0], error)) from error


def check_abep_sweep(command):
    help_text = run(command + ["--help"], 60)
    if help_text.returncode != 0 or "apogee_altitude_km" not in help_text.stdout:
        raise ToolError("this abep_sweep has no apogee_altitude_km: it needs ion-propulsion-simulator 0.2.0 or newer")


def lifetimes(command, settings, years):
    """abep_sweep's answer for one object: {atmosphere number: (decayed, years, days)}."""
    with tempfile.TemporaryDirectory() as folder:
        table = Path(folder) / "lifetime.csv"
        arguments = ["%s=%r" % (key, value) for key, value in settings.items()]
        arguments += ["atmosphere=" + ",".join(str(code) for code, _ in PROFILES),
                      "decay_altitude_km=%r" % END_ALTITUDE_KM, "decay_max_years=%r" % float(years),
                      "duration_days=0.01", "out=%s" % table]
        done = run(command + arguments, 3600)
        if done.returncode != 0:
            raise ToolError("abep_sweep stopped with code %d: %s" % (done.returncode, done.stderr.strip()))
        try:
            with open(table, newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            found = {}
            for row in rows:
                if row["decay_above_table"] != "0":
                    raise ToolError("abep_sweep says an orbit with a tail is above the table: " + str(row))
                found[int(float(row["atmosphere"]))] = (row["decayed"] == "1", float(row["decay_time_years"]),
                                                        float(row["decay_time_days"]))
        except (OSError, KeyError, ValueError) as error:
            raise ToolError("abep_sweep's table could not be read: %s" % error) from error
    if sorted(found) != [code for code, _ in PROFILES]:
        raise ToolError("abep_sweep gave %s atmospheres, not one row for each of the three" % sorted(found))
    return found


def verdict(found, limit):
    """'yes' if it comes down within the limit in every profile, 'no' if in none, else 'depends on the Sun'."""
    within = [decayed and years <= limit for decayed, years, _ in found.values()]
    if all(within):
        return "yes"
    return "depends on the Sun" if any(within) else "no"


def life_text(result, horizon):
    decayed, years, days = result
    if not decayed:
        return "> %g y" % horizon
    if years < 1.0:
        return "%.0f d" % days
    return "%.1f y" % years if years < 10.0 else "%.0f y" % years


def assess(files, command, horizon):
    """One result per file, and whether any entry had values that make no sense."""
    results, invalid = [], False
    for path in files:
        result = {"file": path, "name": path.stem}
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(entry, dict):
                result["name"] = str(entry.get("catalogId") or path.stem)
            result.update(plan(entry))
        except (OSError, ValueError) as error:
            result.update(status="invalid", reason=str(error))
            invalid = True
        if result["status"] == "run":
            found = lifetimes(command(), result["settings"], horizon)
        elif result["status"] == "above":
            found = {code: (False, float(horizon), 365.25 * horizon) for code, _ in PROFILES}
        else:
            found = None
        if found is not None:
            result["found"] = found
            result["verdicts"] = {limit: verdict(found, limit) for limit in LIMITS_YEARS}
        results.append(result)
    return results, invalid


def cell(text):
    return str(text).replace("|", "\\|")


def markdown(results, horizon):
    out = ["# Orbital lifetime of registry entries", "",
           "How long each object would stay in orbit with nothing done to it, down to %g km, in the low, moderate and "
           "high long-term solar-activity atmospheres of ECSS-E-ST-10-04C, from abep_sweep of the "
           "ion-propulsion-simulator. \"yes\" means within the limit in all three profiles." % END_ALTITUDE_KM, "",
           "| Object | Perigee x apogee, km | Mass, kg | Cross-section, m^2 | Low | Moderate | High | "
           "Within %d years | Within %d years |" % LIMITS_YEARS,
           "|---|---:|---:|---:|---:|---:|---:|---|---|"]
    notes = []
    for result in results:
        name = cell(result["name"])
        if "found" not in result:
            notes.append("- %s: not computed (%s)." % (name, cell(result["reason"])))
            continue
        s = result["settings"]
        if result["status"] == "above":
            lives = ["> %g y (above the model's air)" % horizon] * len(PROFILES)
        else:
            lives = [life_text(result["found"][code], horizon) for code, _ in PROFILES]
        out.append("| %s | %g x %g | %g | %.3g | %s | %s | %s |" % (
            name, s["altitude_km"], s["apogee_altitude_km"], s["mass_kg"], s["frontal_area_m2"], " | ".join(lives),
            result["verdicts"][LIMITS_YEARS[0]], result["verdicts"][LIMITS_YEARS[1]]))
        if result["assumed"]:
            notes.append("- %s: assumed %s." % (name, ", ".join(result["assumed"])))
        if result["status"] == "above":
            notes.append("- %s: its perigee is at or above %g km, where the atmosphere tables end; the model gives no "
                         "number there." % (name, MODEL_TOP_KM))
    if notes:
        out += ["", "## Notes", ""] + notes
    out += ["", "These are sensitivities, not forecasts: one fixed atmosphere is flown for the whole life, and the "
            "cross-section and drag coefficient are assumptions. Read docs/research/orbital-lifetime.md before quoting "
            "a number."]
    return "\n".join(out) + "\n"


def csv_table(results, horizon):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["object", "file", "status", "perigee_km", "apogee_km", "mass_kg", "cross_section_m2",
                     "drag_coefficient", "inclination_deg", "assumed"]
                    + ["%s_years" % name for _, name in PROFILES]
                    + ["within_%d_years" % limit for limit in LIMITS_YEARS] + ["reason"])
    words = {"run": "computed", "above": "above the model's air", "missing": "not computed", "invalid": "invalid"}
    for result in results:
        s = result.get("settings", {})
        lives = ["", "", ""]
        if "found" in result:
            lives = [(">%g" % horizon) if not result["found"][code][0] else "%.4g" % result["found"][code][1]
                     for code, _ in PROFILES]
        writer.writerow([result["name"], result["file"].name, words[result["status"]]]
                        + [("%g" % s[key]) if key in s else "" for key in
                           ("altitude_km", "apogee_altitude_km", "mass_kg", "frontal_area_m2", "drag_coefficient",
                            "inclination_deg")]
                        + ["; ".join(result.get("assumed", []))] + lives
                        + [result.get("verdicts", {}).get(limit, "") for limit in LIMITS_YEARS]
                        + [result.get("reason", "")])
    return buffer.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", help="registry entries or folders of them (default: data/examples)")
    parser.add_argument("--abep-sweep", help="path of abep_sweep (default: $ABEP_SWEEP, then the PATH)")
    parser.add_argument("--years", type=float, default=25.0, help="how far ahead to look, years (at least 25)")
    parser.add_argument("--format", choices=("markdown", "csv"), default="markdown")
    parser.add_argument("--out", help="write the table to this file instead of the screen")
    args = parser.parse_args(argv)
    if not (math.isfinite(args.years) and args.years >= max(LIMITS_YEARS)):
        parser.error("--years must be at least %d, the longer of the two limits" % max(LIMITS_YEARS))

    files = collect_files(args.paths)
    if not files:
        print("No entries to read.", file=sys.stderr)
        return 0

    checked = []

    def command():
        # looked for only when an entry has to be run, so that a registry with nothing to compute needs no abep_sweep
        if not checked:
            found = find_abep_sweep(args.abep_sweep)
            check_abep_sweep(found)
            checked.append(found)
        return checked[0]

    try:
        results, invalid = assess(files, command, args.years)
    except ToolError as error:
        print("lifetime.py: %s" % error, file=sys.stderr)
        return 2
    text = (markdown if args.format == "markdown" else csv_table)(results, args.years)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 1 if invalid else 0


if __name__ == "__main__":
    sys.exit(main())
