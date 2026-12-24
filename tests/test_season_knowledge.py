"""Season and tutorial: who knows what, and what the player is told.

Covers the split between the patron's and the commander's knowledge, march
casualties, decision events shown once, prisoners from the captured count,
standing bands, objective prose and men-versus-agents counts.
"""
import importlib

import numpy as np
import pytest

from clients.cli import season, tutorial
from clients.cli.season import (
    DecisionEvent, SeasonState, _MockIO, _op_hold, _phase_days,
    _print_ransoms, run_season,
)
from core.commission import (
    MEN_PER_AGENT, generate_commission, muster_summary, standing_for,
)
from core.missions import MISSIONS, objective_prose, patron_believes_success
from core.stations import Station

HARFLEUR = importlib.import_module('core.cultures.harfleur_1415').CULTURE
ESCORT = importlib.import_module('core.cultures.tutorial_escort').CULTURE


def _state(seed: int = 0) -> SeasonState:
    commission = generate_commission(HARFLEUR, np.random.default_rng(seed))
    return SeasonState(commission, seed, instant_orders=True)


# ------------------------------------------------------------------
# Patron's knowledge and commander's knowledge are separate stores

def test_knot_sighting_without_dispatch_is_not_patron_knowledge():
    state = run_season('harfleur_1415', seed=0, auto_commands=[
        'liberal', 'station knot', 'siege', 'wait', 'none', 'done', 'yes',
    ])
    assert state.station == Station.KNOT
    assert state.siege_result is not None
    assert state.patron_beliefs.phases_with_beliefs() == []
    assert not patron_believes_success('siege', state.patron_beliefs)
    assert state.commander_beliefs.believed('siege', 'outcome') == \
        state.siege_result['outcome']
    assert state.inspector.favor_breakdown['mission_credit'] is False


def test_partial_dispatch_keeps_casualties_from_patron_only():
    state = run_season('harfleur_1415', seed=0, auto_commands=[
        'liberal', 'siege', 'wait', 'partial', 'done', 'yes',
    ])
    assert state.commander_beliefs.believed('siege', 'casualties') == \
        state.siege_result['dead']
    assert state.patron_beliefs.believed('siege', 'casualties') is None
    assert state.patron_beliefs.believed('siege', 'outcome') == \
        state.siege_result['outcome']


def test_belief_db_is_the_patrons_view_and_read_only():
    state = _state()
    assert state.belief_db is state.patron_beliefs
    with pytest.raises(AttributeError):
        state.belief_db = None


def test_table_shows_the_commander_what_was_not_dispatched(monkeypatch):
    seen = []
    monkeypatch.setattr(season, 'render_table',
                        lambda day, ss, db, pending, io: seen.append(db))
    state = run_season('harfleur_1415', seed=0, auto_commands=[
        'liberal', 'siege', 'wait', 'none', 'done', 'yes',
    ])
    assert seen and all(db is state.commander_beliefs for db in seen)


# ------------------------------------------------------------------
# March casualties are the dead

def test_march_dispatch_casualties_are_the_dead_not_stragglers(monkeypatch):
    real = season.run_march

    def with_stragglers(scn, seed, trace=None):
        return dict(real(scn, seed, trace=trace), dead=7, stragglers=40)

    monkeypatch.setattr(season, 'run_march', with_stragglers)
    state = run_season('harfleur_1415', seed=0, auto_commands=[
        'liberal', 'siege', 'wait', 'none', 'march', 'normal', 'accurate',
        'done', 'yes',
    ])
    assert state.patron_beliefs.believed('march', 'casualties') == 7
    assert state.patron_beliefs.believed('march', 'day') == \
        state.march_result['days']


def test_phase_days_reads_either_key():
    assert _phase_days({'day': 29}) == 29
    assert _phase_days({'days': 17}) == 17
    assert tutorial._phase_days({'days': 5}) == 5


# ------------------------------------------------------------------
# Decision events are shown once

def test_two_holds_print_a_decision_event_once():
    state = _state()
    state.record_decision_event('contact_report', 'Enemy sighted.')
    io = _MockIO([])
    _op_hold(state, io)
    _op_hold(state, io)
    assert sum('Enemy sighted.' in line for line in io.lines) == 1
    assert state.decision_events[0].shown is True


def test_decision_event_indexes_like_a_tuple():
    ev = DecisionEvent(3, 'contact_report', 'Enemy sighted.')
    assert (ev[0], ev[1], ev[2]) == (3, 'contact_report', 'Enemy sighted.')
    assert ev.shown is False


# ------------------------------------------------------------------
# Prisoners come from the enemy's captured count

def _ransom_lines(cap: int, told: bool = True):
    state = _state()
    state.battle_result = {'win': 0, 's': [{'dead': 900, 'cap': 0},
                                           {'dead': 5000, 'cap': cap}]}
    if told:
        state.patron_beliefs.receive_dispatch('battle', {'won': True}, 0.9)
    io = _MockIO([])
    _print_ransoms(state, io, HARFLEUR['career'])
    return '\n'.join(io.lines)


def test_season_prisoners_are_the_enemy_captured():
    out = _ransom_lines(cap=120)
    assert 'Prisoners: 120 men taken.' in out
    assert '500' not in out          # not a tenth of the enemy dead


def test_court_reckons_no_ransom_for_a_victory_it_never_heard_of():
    assert 'Prisoners' not in _ransom_lines(cap=120, told=False)


def test_season_no_captives_prints_no_prisoners_line():
    out = _ransom_lines(cap=0)
    assert 'Prisoners' not in out and 'ransom' not in out


def _tutorial_court(cap: int):
    commission = generate_commission(ESCORT, np.random.default_rng(0))
    state = tutorial.TutorialState(commission=commission, seed=0)
    state.battle_result = {'win': 0, 's': [{'dead': 400, 'cap': 0},
                                           {'dead': 300, 'cap': cap}]}
    io = tutorial._MockIO([])
    tutorial._print_winter_court(state, io)
    return '\n'.join(io.lines), '\n'.join(state.inspector.explain_lines)


def test_tutorial_prisoners_are_the_enemy_captured():
    out, explain = _tutorial_court(cap=30)
    assert 'Prisoners are taken' in out
    assert '30 men taken prisoner' in explain


def test_tutorial_no_captives_prints_no_prisoners_line():
    # The player's own 400 dead once produced 40 "prisoners" here.
    out, explain = _tutorial_court(cap=0)
    assert 'Prisoners' not in out
    assert 'prisoner' not in explain


# ------------------------------------------------------------------
# Standing bands: one structure per culture

@pytest.mark.parametrize('culture', [HARFLEUR, ESCORT])
def test_standing_bands(culture):
    bands = culture['career']['standing']
    assert [b['key'] for b in bands] == \
        ['acclaim', 'favor', 'neutral', 'cold', 'censure']
    assert [b['at'] for b in bands] == [0.80, 0.60, 0.40, 0.20, 0.00]
    assert standing_for(0.80, culture)['label'] == 'acclaim'
    assert standing_for(0.79, culture)['key'] == 'favor'
    assert standing_for(0.25, culture)['label'] == 'cold shoulder'
    assert standing_for(0.25, culture)['prose'] == 'you are given the cold shoulder'
    assert standing_for(-1.0, culture)['key'] == 'censure'
    assert 'favor_labels' not in culture['doctrine_vocab']
    assert 'credit_thresholds' not in culture['career']


def test_every_mission_has_objective_prose():
    for key, spec in MISSIONS.items():
        assert objective_prose(key) == spec['objective_prose']
        assert '_' not in spec['objective_prose']
    assert objective_prose('siege') == 'taking of the place'


# ------------------------------------------------------------------
# Men, not agents

def test_muster_summary_prints_men():
    commission = generate_commission(HARFLEUR, np.random.default_rng(0))
    out = muster_summary(commission)
    line = next(l for l in out.splitlines() if l.strip().startswith('Men-at-arms'))
    assert line.split()[1] == str(230 * MEN_PER_AGENT)


def test_commission_army_size_is_total_men_and_draws_are_unchanged():
    rng = np.random.default_rng(5)
    commission = generate_commission(HARFLEUR, rng)
    assert commission.strings['army_size'] == 11300

    ref = np.random.default_rng(5)
    ref.integers(0, len(HARFLEUR['armies']))
    ref.integers(0, len(HARFLEUR['missions_pool']))
    assert rng.bit_generator.state == ref.bit_generator.state


def test_arrival_briefing_states_army_size_in_men():
    commission = generate_commission(HARFLEUR, np.random.default_rng(0))
    io = _MockIO([])
    season._arrival_scene(commission, HARFLEUR, io)
    assert '11,300 effectives' in '\n'.join(io.lines)
