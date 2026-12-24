"""MARCHLAND core: chain protocol — field mappings between simulation phases.

Models compose by field mapping, never by assertion (Bible §III-D).
Each mapping is a pure function: input dict → modified scenario dict.

Chain for 1415:
  Harfleur siege → Agincourt march → Agincourt battle
"""
import copy
import numpy as np

from .siege import run_siege
from .march import run_march
from .lattice import Battle
from .trace import Trace, compose_traces
from .scenarios.harfleur import harfleur
from .scenarios.marches import agincourt_march
from .scenarios.agincourt import agincourt, FRENCH_SCALE_CURRY
from .army import army_men, with_strength
from .cultures.harfleur_1415 import CULTURE as HARFLEUR_1415


def siege_to_march(siege_result: dict, siege_scn: dict, base_march_scn: dict) -> dict:
    """Map SiegeResult → MarchStart. Bible §III-D.

    start = besieger - dead - sick - garrison_left
            (the men fit to march, less those left to hold the town)
    fat0  = unfit_frac * 0.4   — siege disease pressure bleeds into march fatigue

    A siege result without dead/sick counts falls back to besieger * (1 - unfit_frac).
    """
    march = copy.deepcopy(base_march_scn)
    besieger = siege_scn['besieger']
    if 'dead' in siege_result and 'sick' in siege_result:
        fit = besieger - siege_result['dead'] - siege_result['sick']
    else:
        fit = int(besieger * (1.0 - siege_result['unfit_frac']))
    fit -= siege_scn.get('garrison_left', 0)
    march['start'] = max(1, int(fit))
    march['fat0'] = float(np.clip(siege_result['unfit_frac'] * 0.4, 0.0, 0.5))
    return march


def march_to_battle(march_result: dict, base_battle_scn: dict, rest_nights: int = 1,
                    army: list = None) -> dict:
    """Map MarchResult → BattleStart. Bible §III-D.

    fat0   = arrival_fatigue - 0.3 * rest_nights (floor 0)
    belief += +0.10 if cornered (cohesion < 0.4) — "backs to wall" receipt
    belief -= 0.05 if starving (stock_days < 1.0)
    n      from the march: with `army` given, the marching side deploys that army
           resized to the men who came through (`effective`); without it, the base
           scenario's marching-side cohorts are scaled by effective / start.
    """
    battle = copy.deepcopy(base_battle_scn)
    arrival_fat = march_result['fatigue']
    battle_fat0 = max(0.0, arrival_fat - 0.3 * rest_nights)

    belief_mod = 0.0
    if march_result['stock_days'] < 1.0:
        belief_mod -= 0.05
    if march_result['cohesion'] < 0.4:
        belief_mod += 0.10   # cornered receipt: desperation raises resolve

    marching_side = base_battle_scn.get('marching_side', 0)
    if army is not None:
        arrived = with_strength(army, march_result['effective'])
        for c in arrived:
            c['side'] = marching_side
        others = [c for c in battle['cohorts'] if c.get('side') != marching_side]
        # Marching-side cohorts keep their place at the head of the list when
        # they are side 0, as in every scenario the chain plays.
        battle['cohorts'] = arrived + others if marching_side == 0 else others + arrived
    else:
        scale = (march_result['effective'] / march_result['start']
                 if march_result['start'] > 0 else 1.0)
        for c in battle['cohorts']:
            if c.get('side') == marching_side:
                c['n'] = max(1, int(round(c['n'] * scale)))

    for c in battle['cohorts']:
        if c.get('side') == marching_side:
            c['fat0'] = battle_fat0
            if 'belief' in c:
                c['belief'] = float(np.clip(c['belief'] + belief_mod, 0.0, 1.0))
    return battle


def landing_army_1415() -> list:
    """The host that lands before Harfleur, from the culture file that deals it."""
    return copy.deepcopy(HARFLEUR_1415['armies'][0]['cohorts'])


def siege_scenario_for(army: list, base_siege_scn: dict) -> dict:
    """A siege scenario whose besieger is this army."""
    return dict(base_siege_scn, besieger=army_men(army))


def run_chain_1415(seed: int) -> dict:
    """Full Harfleur siege → Agincourt march → Agincourt battle chain for one seed.

    One army goes through all three phases: the host dealt by the Harfleur
    culture file besieges the town, the fit men less the garrison march, and
    those who come through deploy at Agincourt. The French are set to Curry's
    count, the account the landing figures come from.

    Returns a dict with siege, march, and battle sub-results, plus composed trace.
    The battle win field is promoted to the top level for battery grading.
    """
    army = landing_army_1415()
    siege_scn = siege_scenario_for(army, harfleur())
    march_base = agincourt_march()
    battle_base = agincourt(french_scale=FRENCH_SCALE_CURRY)

    # Phase 1: Harfleur siege
    siege_tr = Trace(phase='siege', scenario='harfleur', seed=seed)
    siege_result = run_siege(siege_scn, seed, trace=siege_tr)

    # Phase 2: March — map from siege result
    march_scn = siege_to_march(siege_result, siege_scn, march_base)
    march_tr = Trace(phase='march', scenario='agincourt_march', seed=seed)
    march_result = run_march(march_scn, seed, trace=march_tr)

    # Phase 3: Battle — map from march result, 1 rest night before Agincourt
    battle_scn = march_to_battle(march_result, battle_base, rest_nights=1, army=army)
    battle_tr = Trace(phase='battle', scenario='agincourt', seed=seed)
    battle_result = Battle(battle_scn, seed, trace=battle_tr).run()

    composed = compose_traces([siege_tr, march_tr, battle_tr])

    return dict(
        win=battle_result['win'],
        siege=siege_result,
        march=march_result,
        battle=battle_result,
        trace=composed,
    )
