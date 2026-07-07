"""Precision grep (Addendum Z): enforces Delbrück's law.

Companion to receipts_grep (Law 1). Where receipts_grep forbids hidden quality
*coefficients*, precision_grep forbids unwarranted *precision*. The trace may be
exact — it is the substrate, never a historical claim (Bible §"easy to explain",
Addendum Z §1) — but every number shown to the player must carry a source grade,
and no casualty count may ever be graded A. Hans Delbrück's Sachkritik denied
not only inflated army sizes but inflated *loss* figures; a model that asserts a
grade-A casualty count claims a certainty the sources never provide.

Delbrück's law has two rules:

  (a) Casualty grades            [enforced repo-wide, now]
      Any graded target whose key names a casualty magnitude
      (dead | loss | casualt | slain | killed | asymmetry | kill_concentration)
      must be graded B or C — never A. Scans battery/entries/*.json and
      data/calibration.json. Integrity checks (e.g. *_have_cause) are not
      magnitudes and are excluded.

  (b) Sourced player surfaces    [opt-in per module; tightens as Addendum Z lands]
      A module that opts in with the marker comment `# precision: enforced`
      must route every player-facing number through core.quantity.Quantity. A
      bare numeric format emission (an f-string field like f"...{n}..." or a
      "{..}".format(...) / "%d" % ... on a raw value) must either render a
      Quantity or be exempted with a trailing `# sourced: <why>` comment, or it
      fails. The emission heuristic is DELIBERATELY broad: it matches any
      interpolation, not just numeric ones, because in an enforced module every
      rendered claim — "victory" as much as "450 dead" — should be sourced or
      carry an explicit `# sourced:` exemption. No enforced module exists yet,
      so this rule is dormant (green) on the current tree and activates
      file-by-file as the Table and chronicle migrate to Quantity.

Usage:
    python -m tools.precision_grep          # scans entries, calibration, enforced modules
"""
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Rule (a): casualty magnitudes may not be graded A.

# Magnitude patterns, suffix-anchored so they match casualty *counts/fractions*
# (english_dead, defender_dead_frac, zulu_loss_frac, asymmetry, kill_concentration)
# but NOT incidental 'dead' inside a scenario name like 'officer_dead_repertoire'
# or 'dead_cannot_withdraw', nor integrity checks like 'trace_deaths_have_cause'.
_CASUALTY_MAGNITUDE = re.compile(
    r"(_dead\b|_dead_frac|_losses|loss_frac|_loss\b"
    r"|casualt|asymmetry|kill_concentration|_slain\b|killed_frac)",
    re.IGNORECASE,
)
# (Consolidation fix: the bare `dead_frac` alternative was redundant — every real
#  key carries `_dead_frac` — and was the last substring hazard, matching
#  hypothetical keys like `officer_undead_frac`. Regression-tested.)
# Belt-and-suspenders: never treat these as magnitude targets even if matched.
_NOT_A_MAGNITUDE = ("have_cause", "_cause", "integrity", "trace_deaths",
                    "repertoire", "withdraw")

ENTRIES_DIR = Path("battery/entries")
CALIBRATION = Path("data/calibration.json")


def _is_casualty_key(key: str) -> bool:
    if any(tok in key for tok in _NOT_A_MAGNITUDE):
        return False
    return bool(_CASUALTY_MAGNITUDE.search(key))


def scan_entries() -> list[tuple[str, str, str]]:
    """Return (location, message, rule) for casualty targets graded A.

    Entry shape:  {"key": [target, grade, note, actual, pass]}   (grade at [1])
    Calibration:  {"scn": {"key": [target, grade, actual, pass]}} (grade at [1])
    """
    violations: list[tuple[str, str, str]] = []

    # battery/entries/*.json
    if ENTRIES_DIR.exists():
        for path in sorted(ENTRIES_DIR.glob("*.json")):
            data = json.loads(path.read_text())
            for key, row in data.items():
                if not _is_casualty_key(key):
                    continue
                grade = row[1] if isinstance(row, list) and len(row) > 1 else None
                if grade == "A":
                    violations.append(
                        (f"{path}:{key}",
                         f"casualty target '{key}' is graded A; Delbrück's law caps casualties at B",
                         "casualty-grade-A"))

    # data/calibration.json (nested by scenario)
    if CALIBRATION.exists():
        cal = json.loads(CALIBRATION.read_text())
        for scn, targets in cal.items():
            if not isinstance(targets, dict):
                continue
            for key, row in targets.items():
                if not _is_casualty_key(key):
                    continue
                grade = row[1] if isinstance(row, list) and len(row) > 1 else None
                if grade == "A":
                    violations.append(
                        (f"{CALIBRATION}:{scn}.{key}",
                         f"casualty target '{scn}.{key}' is graded A; cap is B",
                         "casualty-grade-A"))

    return violations


# ---------------------------------------------------------------------------
# Rule (b): enforced modules must source player-facing numbers.

_ENFORCE_MARKER = re.compile(r"#\s*precision:\s*enforced", re.IGNORECASE)
_SOURCED_EXEMPT = re.compile(r"#\s*sourced:", re.IGNORECASE)
# A numeric format emission heuristic: an f-string/format/`%` placing a value
# into player-facing text. Conservative — only fires inside enforced modules.
_NUMERIC_EMISSION = re.compile(
    r"""(f["'][^"']*\{[^}]+\}[^"']*["'])"""      # f"...{x}..."
    r"""|(\.format\s*\()"""                       # "...".format(
    r"""|(%\s*\([^)]*\)?\s*[sdif])""",            # "%d" % ...
    re.VERBOSE,
)

# Modules eligible for rule (b) — the player-facing surfaces. The rule only
# fires on files in this set that also carry the `# precision: enforced` marker.
ENFORCE_CANDIDATES = [
    Path("clients/cli/table.py"),
    Path("clients/cli/season.py"),
    Path("clients/cli/inspect.py"),
    Path("tools/chronicle.py"),
]


def scan_enforced_modules() -> list[tuple[str, str, str]]:
    violations: list[tuple[str, str, str]] = []
    for path in ENFORCE_CANDIDATES:
        if not path.exists():
            continue
        text = path.read_text()
        if not _ENFORCE_MARKER.search(text):
            continue  # module has not opted in yet — dormant
        for i, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if _SOURCED_EXEMPT.search(line):
                continue  # explicitly justified as already-sourced
            if "Quantity" in line or ".render(" in line:
                continue  # rendering through the sanctioned path
            if _NUMERIC_EMISSION.search(line):
                violations.append(
                    (f"{path}:{i}",
                     "player-facing numeric emission not routed through Quantity "
                     "(add `# sourced: <why>` or render a Quantity)",
                     "unsourced-emission"))
    return violations


# ---------------------------------------------------------------------------

def main() -> None:
    violations = scan_entries() + scan_enforced_modules()
    if violations:
        for loc, msg, rule in violations:
            label = {
                "casualty-grade-A": "VIOLATION[delbruck-casualty]",
                "unsourced-emission": "VIOLATION[delbruck-unsourced]",
            }.get(rule, "VIOLATION")
            print(f"{label}  {loc}  {msg}")
        print("\nFAIL: precision violations found (Delbrück's law). "
              "Cap casualties at grade B; route player-facing numbers through Quantity.")
        sys.exit(1)
    print("precision-check: OK (no grade-A casualty targets; enforced surfaces sourced)")


if __name__ == "__main__":
    main()
