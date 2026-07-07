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
