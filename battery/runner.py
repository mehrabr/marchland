"""Battery runner: executes all scenarios and grades against calibration targets.

Usage:
    python -m battery.runner               # all scenarios, 12 seeds each
    python -m battery.runner agincourt     # one scenario
    python -m battery.runner agincourt --seeds 50
    python -m battery.runner --entry cannae_216bc --seeds 24
    python -m battery.runner --entry cannae_216bc --counterfactual kill_mago --seeds 24
    python -m battery.runner --filter officer_   # all officer probes
"""
import argparse, sys, json
from pathlib import Path
from typing import Any, NamedTuple
import numpy as np

from core.lattice import Battle
from core.siege import run_siege
from core.march import run_march
from core.scenarios import SCN_BATTLE, SCN_MARCH, SCN_SIEGE, SCN_DISSOLUTION
from core.sentiment import run_dissolution
from core.chain import run_chain_1415
from battery.targets import TARGETS
from battery.officer_probes import OFFICER_PROBES
from battery.numbers_probes import NUMBERS_PROBES

ENTRIES_DIR = Path(__file__).parent / "entries"


def load_entries() -> dict:
    """Load all battery entry JSON files from battery/entries/.

    Returns a flat dict mapping target_key -> [range, grade, source_note, actual, pass].
    """
    entries = {}
    if not ENTRIES_DIR.exists():
        return entries
    for path in sorted(ENTRIES_DIR.glob("*.json")):
        data = json.loads(path.read_text())
        entries.update(data)
    return entries


class EntryRecord(NamedTuple):
    """One battery entry row, with the positional JSON fields named.

    The JSON row is ``[expect, grade, note, actual, passed]``; `source` is the
    file the row came from.
    """
    expect: Any        # target range ([lo, hi]) or a text description
    grade: str         # "A" | "B" | "C"
    note: str          # source note
    actual: Any        # value recorded when the entry was written
    passed: bool       # whether `actual` met `expect` when recorded
    source: Path | None = None


_ENTRY_ROW_LEN = 5


def load_entry_records(entries_dir=None) -> dict:
    """Load battery entries as named records: target_key -> EntryRecord.

    The single place that knows the positional layout of an entry row. Raises
    ValueError for a row that is not a 5-element list, naming the file and key.
    """
    entries_dir = ENTRIES_DIR if entries_dir is None else Path(entries_dir)
    records = {}
    if not entries_dir.exists():
        return records
    for path in sorted(entries_dir.glob("*.json")):
        for key, row in json.loads(path.read_text()).items():
            if not isinstance(row, list) or len(row) != _ENTRY_ROW_LEN:
                raise ValueError(
                    f"{path}:{key}: entry must be a list "
                    f"[expect, grade, note, actual, passed], got {row!r}")
            records[key] = EntryRecord(*row, source=path)
    return records

# Chain runners live here (not in core/scenarios) to avoid circular imports.
SCN_CHAIN = {'chain_1415': run_chain_1415}

# Officer probe runner: each function takes a seed and returns a decision dict.
SCN_OFFICER = OFFICER_PROBES

# Addendum Z numbers probes: dual-headcount-profile comparison probes.
SCN_NUMBERS = NUMBERS_PROBES


def run_scenario(name, seeds=12, counterfactual=None):
    """Run a named scenario for `seeds` seeds and return results list."""
    # Officer probes
    if name in SCN_OFFICER:
        return [SCN_OFFICER[name](s) for s in range(seeds)]

    # Addendum Z numbers probes
    if name in SCN_NUMBERS:
        return [SCN_NUMBERS[name](s) for s in range(seeds)]

    # Battle scenarios (with optional counterfactual variant)
    if name in SCN_BATTLE:
        scn_fn = SCN_BATTLE[name]
        if counterfactual and hasattr(scn_fn, '__module__'):
            # Try to find a counterfactual variant: e.g. cannae_kill_mago
            variant_name = f"{name}_{counterfactual}"
            if variant_name in SCN_BATTLE:
                scn_fn = SCN_BATTLE[variant_name]
        return [Battle(scn_fn(), s).run() for s in range(seeds)]

    if name in SCN_MARCH:
        return [run_march(SCN_MARCH[name](), s) for s in range(seeds)]
    if name in SCN_SIEGE:
        return [run_siege(SCN_SIEGE[name](), s) for s in range(seeds)]
    if name in SCN_CHAIN:
        return [SCN_CHAIN[name](s) for s in range(seeds)]
    if name in SCN_DISSOLUTION:
        return [run_dissolution(SCN_DISSOLUTION[name](), s) for s in range(seeds)]
    raise ValueError(f"Unknown scenario: {name!r}")


def _grade_color(grade, passed):
    if grade == "A":
        return "PASS" if passed else "FAIL"
    if grade == "B":
        return "pass" if passed else "warn"
    return "info"


def grade_all(seeds=12, filter_prefix=None):
    """Run all scenarios and grade against TARGETS.

    filter_prefix: if given (e.g. 'officer_'), only run/grade matching targets.
    """
    cache = {}

    # Determine which scenario names to run
    all_scenarios = (
        list(SCN_BATTLE) + list(SCN_MARCH) + list(SCN_SIEGE)
        + list(SCN_CHAIN) + list(SCN_DISSOLUTION) + list(SCN_OFFICER)
        + list(SCN_NUMBERS)
    )
    for name in all_scenarios:
        if filter_prefix and not any(
            k.startswith(filter_prefix) for k in TARGETS
            if _resolve_scenario(k) == name
        ):
            continue
        try:
            cache[name] = run_scenario(name, seeds)
        except Exception as e:
            cache[name] = None

    rows = []
    a_failures = 0
    for key, spec in TARGETS.items():
        if filter_prefix and not key.startswith(filter_prefix):
            continue
        scn_name = _resolve_scenario(key)
        results = cache.get(scn_name)
        if results is None:
            rows.append((key, spec["grade"], "SKIP", "no results", spec["description"]))
            continue
        try:
            passed = spec["check"](results)
        except Exception as e:
            passed = False
            rows.append((key, spec["grade"], "ERROR", str(e)[:60], spec["description"]))
            if spec["grade"] == "A":
                a_failures += 1
            continue
        status = _grade_color(spec["grade"], passed)
        rows.append((key, spec["grade"], status, "", spec["description"]))
        if spec["grade"] == "A" and not passed:
            a_failures += 1

    return rows, a_failures


def grade_entry(entry_name, seeds=12, counterfactual=None):
    """Run and grade one specific battery entry (by scenario name prefix)."""
    results = run_scenario(entry_name, seeds, counterfactual=counterfactual)

    rows = []
    a_failures = 0
    for key, spec in TARGETS.items():
        if not key.startswith(entry_name):
            continue
        try:
            passed = spec["check"](results)
        except Exception as e:
            passed = False
            rows.append((key, spec["grade"], "ERROR", str(e)[:60], spec["description"]))
            if spec["grade"] == "A":
                a_failures += 1
            continue
        status = _grade_color(spec["grade"], passed)
        rows.append((key, spec["grade"], status, "", spec["description"]))
        if spec["grade"] == "A" and not passed:
            a_failures += 1

    return rows, a_failures, results


def _resolve_scenario(key):
    """Map a target key to the scenario name its check grades.

    The scenario is stated on the target itself (TARGETS[key]["scenario"]).
    """
    return TARGETS[key]["scenario"]


def known_scenarios() -> set:
    """Every scenario or probe name the runner can execute."""
    return (set(SCN_BATTLE) | set(SCN_MARCH) | set(SCN_SIEGE) | set(SCN_CHAIN)
            | set(SCN_DISSOLUTION) | set(SCN_OFFICER) | set(SCN_NUMBERS))


def print_table(rows):
    w = max(len(r[0]) for r in rows) + 2
    print(f"\n{'TARGET':<{w}} {'GR':<4} {'STATUS':<6}  DESCRIPTION")
    print("-" * (w + 50))
    for key, grade, status, err, desc in rows:
        line = f"{key:<{w}} [{grade}]  {status:<6}"
        if err:
            line += f"  ({err})"
        else:
            line += f"  {desc[:60]}"
        print(line)
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", nargs="?", help="run one scenario only")
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--entry", help="run and grade one battery entry by name")
    ap.add_argument("--counterfactual", help="select a counterfactual variant (e.g. kill_mago)")
    ap.add_argument("--filter", dest="filter_prefix", help="only run targets starting with prefix")
    args = ap.parse_args()

    if args.entry:
        rows, a_failures, _ = grade_entry(args.entry, args.seeds,
                                           counterfactual=args.counterfactual)
        print_table(rows)
        a_total = sum(1 for _, g, *_ in rows if g == "A")
        a_pass = sum(1 for _, g, s, *_ in rows if g == "A" and s == "PASS")
        print(f"Grade-A: {a_pass}/{a_total} pass")
        if a_failures:
            print(f"\nFAILED: {a_failures} grade-A target(s) did not pass.")
            sys.exit(1)
        print("All grade-A targets GREEN.")
        return

    if args.scenario:
        results = run_scenario(args.scenario, args.seeds)
        print(json.dumps(results[0], indent=2, default=str))
        print(f"\n{args.scenario}: {args.seeds} seeds run.")
        return

    rows, a_failures = grade_all(args.seeds, filter_prefix=args.filter_prefix)
    print_table(rows)

    a_total = sum(1 for _, g, *_ in rows if g == "A")
    a_pass = sum(1 for _, g, s, *_ in rows if g == "A" and s == "PASS")
    b_warn = sum(1 for _, g, s, *_ in rows if g == "B" and s == "warn")

    print(f"Grade-A: {a_pass}/{a_total} pass  |  Grade-B warnings: {b_warn}")
    if a_failures:
        print(f"\nFAILED: {a_failures} grade-A target(s) did not pass.")
        sys.exit(1)
    else:
        print("All grade-A targets GREEN.")


if __name__ == "__main__":
    main()
