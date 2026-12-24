"""One army passes through siege, march and battle (core/army.py, core/chain.py)."""
import importlib

import numpy as np

from core.army import MEN_PER_AGENT, army_men, with_strength
from core.chain import (
    landing_army_1415, march_to_battle, run_chain_1415, siege_scenario_for, siege_to_march,
)
from core.scenarios.agincourt import agincourt
from core.scenarios.harfleur import harfleur
from core.scenarios.marches import agincourt_march
from core.scenarios.sides import view_from
from core.scenarios.tutorial_skirmish import tutorial_skirmish


def test_with_strength_keeps_shares_and_total():
    army = landing_army_1415()
    half = with_strength(army, army_men(army) // 2)
    assert abs(army_men(half) - army_men(army) // 2) <= 2 * MEN_PER_AGENT
    assert [c['label'] for c in half] == [c['label'] for c in army]
    assert army_men(with_strength(army, army_men(army))) == army_men(army)
    assert all(c['n'] >= 1 for c in with_strength(army, 0))


def test_landing_army_is_the_culture_army_and_the_siege_default():
    army = landing_army_1415()
    assert army_men(army) == 11300
    assert harfleur()['besieger'] == army_men(army)
    assert siege_scenario_for(army, harfleur())['besieger'] == 11300


def test_garrison_stays_behind():
    scn = harfleur()
    siege = dict(dead=100, sick=2900, unfit_frac=3000 / scn['besieger'])
    march = siege_to_march(siege, scn, agincourt_march())
    assert march['start'] == scn['besieger'] - 3000 - scn['garrison_left']


def test_field_army_is_the_marchers_who_arrived():
    march = dict(fatigue=0.4, start=7000, effective=6500, stock_days=3.0, cohesion=0.7)
    army = landing_army_1415()
    battle = march_to_battle(march, agincourt(), rest_nights=1, army=army)
    own = [c for c in battle['cohorts'] if c['side'] == 0]
    assert abs(army_men(own) - 6500) <= 2 * MEN_PER_AGENT
    assert [c['label'] for c in own] == [c['label'] for c in army]
    assert all(abs(c['fat0'] - 0.1) < 1e-9 for c in own)
    # the enemy is untouched
    assert [c['n'] for c in battle['cohorts'] if c['side'] == 1] == \
           [c['n'] for c in agincourt()['cohorts'] if c['side'] == 1]


def test_no_men_appear_or_vanish_between_phases():
    r = run_chain_1415(seed=0)
    siege, march, battle = r['siege'], r['march'], r['battle']
    assert march['start'] == 11300 - siege['dead'] - siege['sick'] - harfleur()['garrison_left']
    english = view_from(battle, 0)['own']['total']
    assert abs(english - march['effective']) <= 2 * MEN_PER_AGENT


def test_tutorial_musters_the_force_it_fights():
    culture = importlib.import_module('core.cultures.tutorial_escort').CULTURE
    dealt = culture['armies'][0]['cohorts']
    fought = [c for c in tutorial_skirmish()['cohorts'] if c['side'] == 0]
    assert army_men(dealt) == army_men(fought) == 2000
    for d, f in zip(dealt, fought):
        assert (d['n'], d['x'], d['y']) == (f['n'], f['x'], f['y'])


def test_season_battle_deploys_the_dealt_army():
    from clients.cli.season import run_season
    state = run_season('harfleur_1415', seed=1,
                       auto_commands=['', 'siege', 'wait', '', 'march', 'normal', '',
                                      'battle', 'engage', '', 'done'])
    assert state.battle_result is not None and state.march_result is not None
    english = view_from(state.battle_result, 0)['own']['total']
    assert abs(english - state.march_result['effective']) <= 2 * MEN_PER_AGENT
