"""MARCHLAND core: the Quantity type (Addendum Z).

A Quantity is a *known* number plus how it is known. It is the promotion of the
M4 belief triple `(value, confidence, source)` already used by BeliefDB into a
first-class, frozen type, adding the two axes Addendum Z requires:

  * grade    — A/B/C, how good this *class* of source is in this scenario
               (an epistemic/historiographic property, set in calibration.json).
               Orthogonal to `confidence`. The muster roll is grade A even when
               a particular reading of it is stale (low confidence).
  * t_known  — the tick at which this belief was last refreshed, so a value can
               decay (the muster roll is gospel at the muster, stale by Harfleur).
  * observer — whose belief this is (player | patron | enemy | cohort:<id>),
               so the same fact carries different confidence for different holders.

INVARIANT (Law 4 / Park's line): Quantity is a BELIEF-LAYER type. It lives at the
belief/presentation boundary — BeliefDB, the Table renderer, the chronicle. It
MUST NOT enter the BP-Lattice hot loop or the Trace, which stay scalar/array for
determinism and performance. The trace is exact (the substrate, never a
historical claim, Bible §"hard to explain"); Quantity is what you get when the
trace is *projected* into something the player sees.

Backward compatibility: `as_triple()` returns the exact M4 `(value, confidence,
source)` tuple, so BeliefDB's public API (`get()` → `(value, confidence)`) is
unchanged. Existing call sites keep working; new ones can ask for grade/interval.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Tuple

# Per-source defaults: source -> (grade, observe_confidence).
#
#   grade              default grade *fallback*. The authoritative grade is
#                      per-scenario in calibration.json; this is only used when
#                      a scenario does not override. Casualty observations are
#                      capped at B in the precision audit regardless
#                      (Delbrück's law).
#   observe_confidence confidence BeliefDB.observe() assigns to a direct
#                      observation with this source tag; None where the caller
#                      supplies confidence itself (a dispatch carries its own).
SOURCE_DEFAULTS = {
    "muster_roll": ("A", None),
    "pay_record": ("A", None),
    "indenture": ("A", None),
    "nearby_units": ("A", 0.95),   # immediate vicinity, clear but narrow
    "sightlines": ("B", 0.85),     # cohort-level, noise on numbers
    "scout": ("B", None),
    "herald": ("B", None),
    "subordinate_report": ("B", None),
    "landscape": ("C", 0.75),      # broad positional view, no fine detail
    "dispatch": ("B", None),       # a rider's account; freshness lives in confidence
    "rumor": ("C", None),
    "chronicle": ("C", None),
    "inference": ("C", None),
}

# Confidence for an observation whose source has no observe_confidence above.
UNKNOWN_SOURCE_CONFIDENCE = 0.60

# Derived view of SOURCE_DEFAULTS, kept for existing importers.
DEFAULT_GRADE_BY_SOURCE = {src: grade for src, (grade, _c) in SOURCE_DEFAULTS.items()}


def observe_confidence(source: str) -> float:
    """Confidence of a direct observation tagged `source` (0.60 if unlisted)."""
    conf = SOURCE_DEFAULTS.get(source, (None, None))[1]
    return UNKNOWN_SOURCE_CONFIDENCE if conf is None else conf


def confidence_glyph(confidence: float, stale: bool = False) -> str:
    """The uncertainty glyph for a confidence level.

    The single definition of the `* ~ ? .` bands, used by Quantity.glyph and
    by the Table renderer (clients/cli/table.py):

        stale, or confidence <= 0   '.'   stale (dust)
        confidence >= 0.85          '*'   confirmed (painted miniature)
        confidence >= 0.70          '~'   scouted (unpainted lead)
        otherwise                   '?'   rumoured (charcoal sketch)
    """
    if stale or confidence <= 0.0:
        return "."
    if confidence >= 0.85:
        return "*"
    if confidence >= 0.70:
        return "~"
    return "?"


_VALID_GRADES = frozenset({"A", "B", "C"})


@dataclass(frozen=True)
class Quantity:
    """A value and its provenance. Frozen: project a new one, never mutate."""

    value: Any                       # int | float | bool | str
    source: str                      # see SOURCE_DEFAULTS keys
    grade: str = "C"                 # A | B | C (set from calibration.json per scenario)
    observer: str = "player"         # player | patron | enemy | cohort:<id>
    t_known: float = 0.0             # tick of last refresh (for decay)
    confidence: float = 1.0          # [0,1] freshness/clarity — the M4 axis
    lo: Optional[float] = None       # interval low (None for categorical/bool)
    hi: Optional[float] = None       # interval high

    def __post_init__(self) -> None:
        if self.grade not in _VALID_GRADES:
            raise ValueError(f"grade must be one of {sorted(_VALID_GRADES)}, got {self.grade!r}")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError(f"confidence must be in [0,1], got {self.confidence}")
        # Consolidation fix (review round B): a half-set interval would render
        # None through the interval branch and crash at the presentation layer.
        if (self.lo is None) != (self.hi is None):
            raise ValueError("interval requires both lo and hi, or neither")
        if self.lo is not None and self.lo > self.hi:
            raise ValueError(f"interval lo {self.lo} > hi {self.hi}")

    # -- backward-compatible projections -------------------------------------

    def as_triple(self) -> Tuple[Any, float, str]:
        """The exact M4 belief triple. Keeps BeliefDB's public API unchanged."""
        return (self.value, self.confidence, self.source)

    def as_pair(self) -> Tuple[Any, float]:
        """The (value, confidence) pair BeliefDB.get() returns."""
        return (self.value, self.confidence)

    # -- interval --------------------------------------------------------------

    def with_interval(self, lo: float, hi: float) -> "Quantity":
        """Return a copy carrying an explicit interval (frozen → new instance)."""
        return Quantity(self.value, self.source, self.grade, self.observer,
                        self.t_known, self.confidence, lo, hi)

    @property
    def is_pointlike(self) -> bool:
        """True if no interval is attached (categorical, boolean, or exact)."""
        return self.lo is None and self.hi is None

    # -- presentation ----------------------------------------------------------

    @property
    def glyph(self) -> str:
        """Uncertainty glyph for this value; bands are in confidence_glyph()."""
        return confidence_glyph(self.confidence)

    def render(self) -> str:
        """Player-facing string: glyph + value (+ interval when present).

        This is the ONLY sanctioned way a Quantity's number reaches the player;
        precision_grep (Delbrück's law, rule b) enforces that enforced modules
        emit through a Quantity, not a bare scalar.
        """
        if self.is_pointlike:
            return f"{self.glyph}{self.value}"
        return f"{self.glyph}{self.value} [{self.lo:g}\u2013{self.hi:g}]"


def from_triple(value: Any, confidence: float, source: str,
                *, observer: str = "player", t_known: float = 0.0,
                grade: Optional[str] = None) -> Quantity:
    """Lift an existing M4 `(value, confidence, source)` belief into a Quantity.

    `grade` defaults from DEFAULT_GRADE_BY_SOURCE when not supplied by the
    scenario's calibration. This is the one-line migration shim for the ~dozen
    existing BeliefDB read sites.
    """
    g = grade if grade is not None else DEFAULT_GRADE_BY_SOURCE.get(source, "C")
    return Quantity(value=value, source=source, grade=g, observer=observer,
                    t_known=t_known, confidence=confidence)
