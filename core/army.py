"""MARCHLAND core: the army as one force that passes through every phase.

An army is a list of cohort receipts. Each cohort carries its strength in `n`,
counted in lattice agents; one agent stands for about ten men. The same list is
what the patron deals at muster, what sits before the town, what takes the road
and what deploys on the field. The phase models differ in what they need from
it (a headcount for the siege and the march, placed cohorts for the battle),
and the functions here are the only conversions between those forms.

Losses in the siege and on the march are not tracked per cohort, so a loss is
spread across cohorts in proportion to their strength.
"""
import copy
from typing import Dict, List

# One lattice agent stands for about ten men (BIBLE, BP-Lattice tier).
MEN_PER_AGENT = 10


def army_men(cohorts: List[Dict]) -> int:
    """Total men in a list of cohort receipts (agents x MEN_PER_AGENT)."""
    return sum(c.get('n', 0) for c in cohorts if isinstance(c, dict)) * MEN_PER_AGENT


def with_strength(cohorts: List[Dict], men: int) -> List[Dict]:
    """Return a copy of `cohorts` resized so the army totals about `men`.

    Each cohort keeps its share of the whole. Every cohort keeps at least one
    agent, so the total can exceed `men` by a few agents for a very small force.
    """
    resized = copy.deepcopy(cohorts)
    before = army_men(cohorts)
    if before <= 0:
        return resized
    ratio = max(0, men) / before
    for c in resized:
        c['n'] = max(1, int(round(c['n'] * ratio)))
    return resized
