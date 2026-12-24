"""Tests for core/quantity.py (Addendum Z §3).

Verifies the Quantity type: M4-triple round-trip, glyph bands, interval
validation (both-or-neither, lo <= hi), and grade defaulting by source.
"""
import pytest
from core.quantity import Quantity, from_triple, DEFAULT_GRADE_BY_SOURCE


def test_triple_round_trip():
    q = from_triple(9000, 0.95, "muster_roll")
    assert q.as_triple() == (9000, 0.95, "muster_roll")
    assert q.as_pair() == (9000, 0.95)


def test_grade_defaults_by_source():
    assert from_triple(1, 0.9, "muster_roll").grade == "A"
    assert from_triple(1, 0.9, "scout").grade == "B"
    assert from_triple(1, 0.9, "rumor").grade == "C"
    assert from_triple(1, 0.9, "unknown_source").grade == "C"


def test_glyph_bands():
    assert Quantity(1, "scout", confidence=0.99).glyph == "*"
    assert Quantity(1, "scout", confidence=0.80).glyph == "~"
    assert Quantity(1, "scout", confidence=0.30).glyph == "?"
    assert Quantity(1, "scout", confidence=0.0).glyph == "."


def test_render_pointlike_and_interval():
    q = from_triple(9000, 0.95, "muster_roll")
    assert q.render() == "*9000"
    qi = q.with_interval(8500, 9500)
    assert qi.render() == "*9000 [8500\u20139500]"


def test_half_interval_rejected():
    with pytest.raises(ValueError):
        Quantity(5, "scout", lo=3.5)


def test_inverted_interval_rejected():
    with pytest.raises(ValueError):
        Quantity(5, "scout", lo=9.0, hi=3.0)


def test_bad_grade_and_confidence_rejected():
    with pytest.raises(ValueError):
        Quantity(5, "scout", grade="D")
    with pytest.raises(ValueError):
        Quantity(5, "scout", confidence=1.5)


def test_glyph_cutoffs_single_definition():
    """One set of bands for Quantity and the Table, pinned at the confidences
    the game produces."""
    from core.quantity import confidence_glyph
    from clients.cli.table import _confidence_glyph
    assert _confidence_glyph is confidence_glyph
    produced = {0.60: "?", 0.70: "~", 0.75: "~", 0.85: "*", 0.90: "*", 0.95: "*", 1.0: "*"}
    for conf, glyph in produced.items():
        assert confidence_glyph(conf) == glyph
        assert Quantity(1, "scout", confidence=conf).glyph == glyph
    assert confidence_glyph(0.0) == "."
    assert confidence_glyph(0.99, stale=True) == "."


def test_source_defaults_single_table():
    from core.quantity import SOURCE_DEFAULTS, observe_confidence
    from core.belief_db import BeliefDB
    assert DEFAULT_GRADE_BY_SOURCE == {s: g for s, (g, _c) in SOURCE_DEFAULTS.items()}
    expected = {"landscape": 0.75, "sightlines": 0.85, "nearby_units": 0.95,
                "dispatch": 0.60, "unknown_source": 0.60}
    for source, conf in expected.items():
        assert observe_confidence(source) == conf
        db = BeliefDB()
        db.observe("battle", {"won": True}, source)
        assert db.get("battle", "won") == (True, conf)


def test_belief_db_observer_label():
    from core.belief_db import BeliefDB
    assert BeliefDB().observer == "patron"
    assert BeliefDB(observer="commander").observer == "commander"
