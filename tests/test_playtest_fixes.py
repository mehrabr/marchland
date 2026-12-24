"""Failures found by playing the game from the command line (December 2026)."""
import importlib
import subprocess
import sys

import numpy as np

from clients.cli.season import SeasonState, _MockIO, _operations_phase, playable_cultures
from clients.cli.table import claim_label, claim_value
from core.commission import generate_commission
from core.stations import Station


def _state(instant=False, seed=3):
    culture = importlib.import_module('core.cultures.harfleur_1415').CULTURE
    commission = generate_commission(culture, np.random.default_rng(seed))
    return SeasonState(commission, seed, instant_orders=instant)


def _play(state, commands):
    io = _MockIO(commands)
    _operations_phase(state, io)
    return '\n'.join(io.lines)


def test_battle_cannot_be_fought_before_the_march():
    state = _state(instant=True)
    out = _play(state, ['battle', 'done'])
    assert state.battle_result is None
    assert 'must march there' in out


def test_march_waits_for_a_siege_order_in_transit():
    state = _state(instant=False)
    out = _play(state, ['siege', 'wait', 'march', 'done', 'yes'])
    assert state.march_result is None and state.march_pace is None
    assert 'still on the road' in out


def test_siege_cannot_follow_the_march():
    state = _state(instant=True)
    out = _play(state, ['march', 'normal', '', 'siege', 'done', 'yes'])
    assert state.march_result is not None and state.siege_result is None
    assert 'left Harfleur behind' in out


def test_invalid_choices_are_asked_again():
    state = _state(instant=True)
    out = _play(state, ['siege', 'banana', 'storm', 'bogus', 'none', 'done', 'yes'])
    assert state.siege_tactic == 'storm'
    assert out.count('Not recognised') == 2
    assert not state.patron_beliefs.phases_with_beliefs()   # 'none' was honoured


def test_wait_rejects_nonsense_and_stops_at_the_deadline():
    state = _state()
    out = _play(state, ['wait -5', 'wait abc', 'wait 0', 'wait 1000'])
    deadline = state.commission.strings['deadline_days']
    assert out.count('is not a number of days') == 3
    assert state.day == deadline


def test_orders_cannot_be_sent_from_the_front_rank():
    state = _state(instant=True)
    out = _play(state, ['move front_rank', 'siege', 'done'])
    assert state.station == Station.FRONT_RANK
    assert state.siege_result is None
    assert 'cannot direct the army from here' in out


def test_delivered_order_is_not_still_listed_in_transit():
    state = _state(instant=False)
    out = _play(state, ['siege', 'wait', 'wait 3', 'none', 'done', 'yes'])
    delivered = out.index('[Order delivered]')
    assert 'ORDERS IN TRANSIT' not in out[delivered:]


def test_commander_reads_his_own_army_report_at_any_station():
    state = _state(instant=True)
    _play(state, ['siege', 'wait', 'none', 'done', 'yes'])
    for station in Station:
        assert 'siege' in state.commander_beliefs.beliefs_for_station(station)
    assert not state.patron_beliefs.phases_with_beliefs()


def test_claims_are_spoken_in_the_world():
    assert claim_label('siege', 'outcome') == 'Harfleur — how the siege ended'
    assert claim_value('siege', 'outcome', 'STORMED_sack') == 'taken by storm'
    assert claim_value('battle', 'won', True) == 'ours'
    assert claim_value('siege', 'casualties', 1234) == '1,234'
    assert '_' not in claim_label('battle', 'some_new_claim')


def test_only_siege_cultures_are_playable_in_the_season():
    assert playable_cultures() == ['harfleur_1415']


def _cli(args, stdin=''):
    return subprocess.run([sys.executable, '-m', 'clients.cli', *args],
                          input=stdin, capture_output=True, text=True, timeout=120)


def test_cli_leaves_quietly_when_input_ends():
    for args in (['season'], ['tutorial']):
        r = _cli(args, stdin='\n')
        assert r.returncode == 0, r.stderr[-300:]
        assert 'Traceback' not in r.stderr
        assert 'Input ended' in r.stdout


def test_cli_rejects_bad_arguments_without_a_traceback():
    for args in (['season', '--culture', 'nonsense'],
                 ['season', '--culture', 'tutorial_escort'],
                 ['1415', '--seeds', '0']):
        r = _cli(args)
        assert r.returncode != 0
        assert 'Traceback' not in r.stderr


def test_muster_speaks_in_men():
    from clients.cli.inspect import captain_eye
    culture = importlib.import_module('core.cultures.harfleur_1415').CULTURE
    line = captain_eye(culture['armies'][0]['cohorts'][0])
    assert line.startswith('Two thousand three hundred men-at-arms')


def test_days_at_a_dangerous_station_can_wound():
    wounded = 0
    for seed in range(40):
        state = _state(instant=True, seed=seed)
        _play(state, ['move front_rank', 'wait 40', 'done'])
        wounded += state.station_state.lottery_injuries > 0
    assert wounded >= 30          # 5% a day for 40 days is about 87%
    safe = _state(instant=True, seed=1)
    _play(safe, ['wait 60', 'done'])
    assert safe.station_state.lottery_injuries == 0   # the camp is safe


def test_operations_stop_at_the_season_deadline():
    state = _state(instant=True)
    out = _play(state, ['wait 80', 'siege', 'wait', '', 'done', 'yes'])
    assert state.siege_result['outcome'] == 'ONGOING'
    assert state.day <= state.commission.strings['deadline_days']
    assert 'still holds out' in out


def test_withdrawal_is_reported_as_a_withdrawal():
    state = _state(instant=True)
    _play(state, ['march', 'normal', '', 'battle', 'withdraw', '', 'done'])
    assert state.patron_beliefs.believed('battle', 'withdrew') is True
    assert state.patron_beliefs.believed('battle', 'won') is None
