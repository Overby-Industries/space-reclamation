#!/usr/bin/env python3
"""A stand-in for abep_sweep in the tests of tools/lifetime.py: it needs no C++ build.

It records the arguments it was given (one JSON list a line, in $FAKE_LOG) and writes abep_sweep's columns that the
tool reads, with the lifetimes of $FAKE_YEARS ("atmosphere:years,..."); a lifetime past decay_max_years has not
decayed. $FAKE_OLD makes it an old abep_sweep without eccentric orbits, $FAKE_FAIL makes the run fail.
"""
import json
import os
import sys


def main(argv):
    if "--help" in argv:
        print("  altitude_km = 250   altitude")
        if not os.environ.get("FAKE_OLD"):
            print("  apogee_altitude_km = 0   apogee")
        return 0
    with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
        log.write(json.dumps(argv) + "\n")
    if os.environ.get("FAKE_FAIL"):
        print("abep_sweep: setting 'mass_kg' must be positive", file=sys.stderr)
        return 2
    settings = dict(argument.split("=", 1) for argument in argv)
    horizon = float(settings["decay_max_years"])
    years = dict(item.split(":") for item in os.environ.get("FAKE_YEARS", "1:3,2:2,3:1").split(","))
    with open(settings["out"], "w", encoding="utf-8", newline="") as table:
        table.write("atmosphere,end_reason,decayed,decay_time_days,decay_time_years,decay_above_table\n")
        for code in settings["atmosphere"].split(","):
            life = float(years[code])
            decayed = life <= horizon
            life = min(life, horizon)
            table.write("%s,Completed,%d,%r,%r,0\n" % (code, decayed, 365.25 * life, life))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
