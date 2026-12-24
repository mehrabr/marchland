"""Battery numbers probes (Addendum Z): the headcount-controversy test.

`agincourt_numbers` instantiates the 1415 battle under the two live scholarly
hypotheses about army size and composition, and checks that the engine
*represents the disagreement* rather than hard-coding one numbering:

  * curry   — Anne Curry (administrative records): English ~9,000 vs French
              ~12,000 (~4:3), archer:MAA ~3:1 (relatively more men-at-arms).
  * barker  — Barker / Sumption / Rogers (chronicle eyewitness + gros valets):
              English ~6,000 (5,000 archers + 1,000 MAA), French up to ~24,000.

CONSOLIDATION FIX (review round B): the profiles instantiate the hypotheses at
their ABSOLUTE headcounts, asserted against the Battle's own reported per-side
totals (±5%) — not ratio alone. The first draft hit Curry's 4:3 ratio while
actually running ~6,670 vs ~9,070; a precision probe that is ratio-right and
scale-wrong is exactly the failure Delbrück's law exists to forbid.

The payoff is a real, defensible model finding: the English win under *both*
numberings (stakes + mud + arrow-storm decide it, not the raw ratio), while the
engine still distinguishes them — the French line deepens monotonically with the
headcount, which is the Sachkritik / tactical point that Agincourt's narrow,
wooded frontage neutralised French numbers (Delbrück's space test: a number is
only real if it fits the ground).

Probe convention (matches officer_probes):
    run_<name>(seed: int) -> dict
collected in NUMBERS_PROBES for registration in battery/runner.py.

Geometry is computed from scenario inputs (deterministic); outcome is one seeded
Battle. The probe never reads the trace — only the public Battle result. It
deep-copies the scenario and adds no RNG draw, so no committed stream moves.
"""
import copy

from core.lattice import Battle
from core.scenarios.agincourt import agincourt
from core.scenarios.sides import side_index, side_stats, won

# Frontage spacing constant (model units per file). Used only for the depth
# proxy in the Delbrück space test; scale-invariant in the monotonicity check.
_SPACING_Y = 1.0

# The hypotheses' absolute army sizes (battle-reported totals), asserted ±5%.
_ABSOLUTE_TOTALS = {
    "curry": (9000, 12000),
    "barker": (6000, 24000),
}
_ABS_TOL = 0.05


def _cohorts_of(scn, side_name: str) -> list:
    """The scenario's cohorts belonging to the side called `side_name`."""
    idx = side_index(scn, side_name)
    return [c for c in scn["cohorts"] if c["side"] == idx]


def _english_maa_and_archers(scn) -> tuple[int, int]:
    english = _cohorts_of(scn, "English")
    maa = sum(c["n"] for c in english
              if not c.get("ranged") and not c.get("mounted"))
    arch = sum(c["n"] for c in english if c.get("ranged"))
    return maa, arch


def _french_dismounted_total_and_frontage(scn) -> tuple[int, float]:
    foot = [c for c in _cohorts_of(scn, "French") if not c.get("mounted")]
    total = sum(c["n"] for c in foot)
    if not foot:
        return 0, 1.0
    y_lo = min(c["y"][0] for c in foot)
    y_hi = max(c["y"][1] for c in foot)
    return total, max(y_hi - y_lo, 1.0)


def _scale_side(scn, side: str, factor: float, *, ranged=None, mounted=None) -> None:
    """Scale cohort headcounts in place for a named side, optionally filtered by type."""
    for c in _cohorts_of(scn, side):
        if ranged is not None and bool(c.get("ranged")) != ranged:
            continue
        if mounted is not None and bool(c.get("mounted")) != mounted:
            continue
        c["n"] = max(1, int(round(c["n"] * factor)))


def _build_profile(profile: str):
    """Return an agincourt scenario scaled to the named headcount hypothesis."""
    scn = copy.deepcopy(agincourt())
    if profile == "curry":
        # English ~9,000 at archer:MAA ~3:1 (MAA 1,000→2,250; archers 5,000→6,760),
        # French ~12,000. Battle-reported totals: 9,010 vs 11,990.
        _scale_side(scn, "English", 2.25, ranged=False, mounted=False)  # English MAA up
        _scale_side(scn, "English", 1.35, ranged=True)          # English archers up
        _scale_side(scn, "French", 1.176)                       # French up to ~12,000
    elif profile == "barker":
        # English 6,000 (5,000 archers + 1,000 MAA — the base scenario exactly);
        # French swollen by the gros valets to ~24,000 (battle total 23,980).
        _scale_side(scn, "French", 2.35)
    else:
        raise ValueError(f"unknown profile {profile!r}")
    return scn


def _profile_metrics(profile: str, seed: int) -> dict:
    scn = _build_profile(profile)

    # --- composition / geometry (deterministic from inputs) ---
    maa, arch = _english_maa_and_archers(scn)
    archer_maa_ratio = arch / maa if maa else 0.0
    eng_n = sum(c["n"] for c in _cohorts_of(scn, "English"))
    fr_n = sum(c["n"] for c in _cohorts_of(scn, "French"))
    force_ratio = eng_n / fr_n if fr_n else 0.0
    fr_foot, fr_frontage = _french_dismounted_total_and_frontage(scn)
    french_depth = fr_foot / (fr_frontage / _SPACING_Y)

    # --- outcome (one seeded battle) ---
    r = Battle(scn, seed).run()
    english, french = side_stats(r, "English"), side_stats(r, "French")
    e_dead = english["dead"]
    f_dead = french["dead"]
    asymmetry = (f_dead / e_dead) if e_dead else float("inf")

    return dict(
        archer_maa_ratio=archer_maa_ratio,
        force_ratio=force_ratio,
        french_depth=french_depth,
        eng_total=english["total"],     # battle-reported (post-multiplier) totals:
        fr_total=french["total"],       # the authoritative army sizes, no constant assumed
        english_win=won(r, "English"),
        asymmetry=asymmetry,
    )


def _totals_match(m: dict, profile: str) -> bool:
    """The absolute-headcount assertion: battle-reported totals within ±5%."""
    te, tf = _ABSOLUTE_TOTALS[profile]
    return (abs(m["eng_total"] - te) / te <= _ABS_TOL
            and abs(m["fr_total"] - tf) / tf <= _ABS_TOL)


def run_agincourt_numbers(seed: int) -> dict:
    """Run both headcount profiles for one seed; return a comparison dict."""
    curry = _profile_metrics("curry", seed)
    barker = _profile_metrics("barker", seed)

    # Per-profile coherence: English win + tactical dominance + the intended
    # composition actually instantiated + the hypothesis's ABSOLUTE army sizes.
    curry_coherent = (
        curry["english_win"]
        and curry["asymmetry"] >= 2.0
        and 2.3 <= curry["archer_maa_ratio"] <= 3.6   # ~3:1 as designed
        and _totals_match(curry, "curry")             # ~9,000 vs ~12,000
    )
    barker_coherent = (
        barker["english_win"]
        and barker["asymmetry"] >= 2.0
        and 4.5 <= barker["archer_maa_ratio"] <= 5.5  # ~5:1 as designed
        and _totals_match(barker, "barker")           # ~6,000 vs ~24,000
    )

    # The headline: the engine represents the disagreement — both numberings
    # yield an English win, the believed ratios genuinely differ, and the French
    # line deepens with the headcount (Delbrück's space response).
    ratios_differ = abs(curry["force_ratio"] - barker["force_ratio"]) >= 0.30
    depth_monotone = barker["french_depth"] > curry["french_depth"]

    return dict(
        probe="agincourt_numbers",
        curry=curry,
        barker=barker,
        curry_coherent=curry_coherent,
        barker_coherent=barker_coherent,
        both_win=curry["english_win"] and barker["english_win"],
        ratios_differ=ratios_differ,
        depth_monotone=depth_monotone,
        represents_disagreement=(
            curry_coherent and barker_coherent and ratios_differ and depth_monotone
        ),
    )


NUMBERS_PROBES = {
    "agincourt_numbers": run_agincourt_numbers,
}
