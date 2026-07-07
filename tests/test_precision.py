"""Tests for tools/precision_grep.py (Delbrück's law).

Verifies that the precision audit:
  - passes on the committed battery entries and calibration (no grade-A casualties)
  - detects a casualty magnitude graded A
  - does NOT mis-flag dead-officer probe keys or death-integrity targets
  - rule (b) stays dormant until a module opts in with `# precision: enforced`
"""
import json
import textwrap
from pathlib import Path

import pytest

from tools.precision_grep import (
    _is_casualty_key, scan_entries, scan_enforced_modules,
    ENTRIES_DIR, ENFORCE_CANDIDATES,
)


# ── key classification ────────────────────────────────────────────────────────

@pytest.mark.parametrize("key", [
    "agincourt.english_dead",
    "agincourt.french_losses_incl_prisoners",
    "agincourt.asymmetry_min",
    "isandlwana_line.defender_dead_frac",
    "isandlwana_line.zulu_loss_frac",
    "carrhae.roman_dead_frac",
    "cannae_216bc.kill_concentration",
    "hastings.casualty_shape_prebreak",
])
def test_casualty_keys_recognised(key):
    assert _is_casualty_key(key), f"{key} should be a casualty magnitude"


@pytest.mark.parametrize("key", [
    "chain_1415.trace_deaths_have_cause",       # integrity, not a magnitude
    "officer_dead_repertoire.alive_can_withdraw",  # dead *officer*, not a count
    "officer_dead_repertoire.dead_cannot_withdraw",
    "agincourt.win",
    "harfleur_siege.negotiated_absent_relief",
    "agincourt_numbers.both_numberings_win",
    "officer_undead_frac",   # regression: bare `dead_frac` alt used to match this
])
def test_non_casualty_keys_excluded(key):
    assert not _is_casualty_key(key), f"{key} must NOT be treated as a casualty magnitude"


# ── clean-tree tests ──────────────────────────────────────────────────────────

def test_real_entries_clean():
    """No committed casualty target is graded A, and no enforced module leaks."""
    assert scan_entries() == [], "A committed casualty target is graded A — Delbrück's law violation"


def test_enforced_modules_dormant_or_clean():
    """Rule (b) only fires on opted-in modules; today none opt in (or all are sourced)."""
    assert scan_enforced_modules() == []


# ── violation-detection tests ─────────────────────────────────────────────────

def test_detects_grade_a_casualty(tmp_path, monkeypatch):
    bad = tmp_path / "entries"
    bad.mkdir()
    (bad / "bad.json").write_text(json.dumps({
        "made_up.spartan_dead_frac": [[0.5, 0.9], "A", "wrong", 0.6, True],
    }))
    monkeypatch.setattr("tools.precision_grep.ENTRIES_DIR", bad)
    monkeypatch.setattr("tools.precision_grep.CALIBRATION", tmp_path / "nope.json")
    hits = scan_entries()
    assert hits, "Expected a violation for a grade-A casualty target"
    assert any("spartan_dead_frac" in loc for loc, *_ in hits)


def test_grade_b_casualty_is_fine(tmp_path, monkeypatch):
    ok = tmp_path / "entries"
    ok.mkdir()
    (ok / "ok.json").write_text(json.dumps({
        "made_up.roman_dead_frac": [[0.5, 0.9], "B", "fine", 0.6, True],
    }))
    monkeypatch.setattr("tools.precision_grep.ENTRIES_DIR", ok)
    monkeypatch.setattr("tools.precision_grep.CALIBRATION", tmp_path / "nope.json")
    assert scan_enforced_modules() == []
    assert scan_entries() == [], "Grade-B casualty targets are permitted"


def test_rule_b_fires_on_opted_in_module(tmp_path, monkeypatch):
    mod = tmp_path / "table.py"
    mod.write_text(textwrap.dedent('''
        # precision: enforced
        def render(n):
            print(f"strength {n}")           # bare scalar — should fail
            print(f"sourced {n}")  # sourced: already a Quantity elsewhere
    '''))
    monkeypatch.setattr("tools.precision_grep.ENFORCE_CANDIDATES", [mod])
    hits = scan_enforced_modules()
    assert len(hits) == 1, f"Expected exactly one unsourced emission, got {hits}"
    assert "table.py" in hits[0][0]
