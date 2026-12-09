"""Read-only local quorum and single-contact fragility queries."""
import argparse
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfoNotFoundError

from lab import instant, lookup, settings


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def outages(values, known):
    if not isinstance(values, list) or any(not isinstance(x, str) or x not in known for x in values):
        raise ValueError("outages must be arrays of known identifiers")
    return set(values)


def assess(config, raw):
    if not isinstance(raw, dict) or raw.keys() != {"at", "without_teams", "without_roles"}:
        raise ValueError("expected at, without_teams, without_roles")
    contacts = config[1]
    teams = outages(raw["without_teams"], {row[0]["team"] for row in contacts.values()})
    roles = outages(raw["without_roles"], {row[0]["role"] for row in contacts.values()})
    when = instant(raw["at"])
    baseline = lookup(config, when, teams, roles)
    critical = {}
    if not baseline["missing_quorum"]:
        for contact in sorted(baseline["reached"]):
            answer = lookup(config, when, teams, roles, disabled={contact})
            if answer["missing_quorum"]:
                critical[contact] = answer["missing_quorum"]
    return {"quorum": "gap" if baseline["missing_quorum"] else "met",
            "baseline": baseline, "single_contact_failures_break_quorum": critical}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    args = parser.parse_args()
    try:
        config = settings(json.loads(args.roster.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs))
        if len(config[1]) > 50:
            raise ValueError("console supports up to 50 fictional contacts")
    except (ValueError, TypeError, KeyError, OSError, ZoneInfoNotFoundError, RecursionError) as exc:
        parser.exit(2, f"Invalid roster: {exc}\n")
    while True:
        line = sys.stdin.readline(8193)
        if not line:
            return 0
        try:
            if len(line) > 8192:
                while line and not line.endswith("\n"):
                    line = sys.stdin.readline(8193)
                raise ValueError("request exceeds 8192 characters")
            result = assess(config, json.loads(line, object_pairs_hook=unique_pairs))
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
            result = {"error": str(exc)}
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    sys.exit(main())
