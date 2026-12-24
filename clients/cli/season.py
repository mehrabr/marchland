"""MARCHLAND CLI: interactive season loop (M3/M4/M7.A).

Usage:
    python -m clients.cli season [--culture harfleur_1415] [--seed N]

One full campaign season: arrival → operations → audit → winter court.
The player makes at least 4 meaningful decisions; the patron's winter court
assessment is drawn from patron_beliefs (dispatches only), not the trace.
The Table shows commander_beliefs: what the commander saw or was told.

M4 additions:
  - StationState tracks the commander's position (CAMP / HILL / KNOT / FRONT_RANK)
  - PendingOrder models dispatch latency for orders issued from CAMP
  - 'station <dest>' command moves the commander, paying travel time and lottery
  - 'wait [N]' command advances the season clock, processing matured orders
  - 'table' command prints the campaign Table at any time
  - After each completed operation the Table is shown automatically

M7.A additions (Addendum Y — scene-based event-driven turns):
  - Command begins by ARRIVAL at camp, not by muster summons. The opening scene
    stars a subordinate briefing from their (fallible, divergent) belief DB.
  - 'hold' command: advance to the NEXT DECISION-POINT EVENT at current station.
    Time compresses in the cut — no fixed-interval ticking surfaced to the player.
  - 'move <dest>' command: alias for station-change; transit time passes and the
    player arrives with a DIFFERENT vantage and belief DB.
  - Issuing an order and advancing time are now SEPARATE ACTS. An order pushes
    onto the in-flight queue; it does NOT advance the clock. The player then
    chooses hold (news arrives at this station) or move (ride to a new vantage).
  - Decision-point events: officer_requests_orders, contact_report,
    order_outcome_lands, deadline_approaching, sentiment_threshold.
    The loop runs until one of these fires, then renders the scene.
  - M7.A.4: every scene consequence traces to a sim event (not a script constant).

Inject 'auto_commands' for non-interactive/test use.  In auto mode, dispatch
latency is bypassed (instant_orders=True) so tests are not affected by time
mechanics.
"""
import copy
import sys
import importlib
import numpy as np
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.commission import (
    Commission, generate_commission, apply_quarter_policy,
    standing_for, army_men,
)
from core.belief_db import BeliefDB, trace_to_summary
from core.missions import evaluate_mission, patron_believes_success, objective_prose
from core.trace import Trace, compose_traces
from core.siege import run_siege
from core.march import run_march
from core.lattice import Battle
from core.chain import siege_to_march, march_to_battle, siege_scenario_for
from core.scenarios.sides import view_from
from core.stations import Station, STATIONS, StationState, observation_source
from clients.cli.inspect import (
    Inspector, captain_eye, muster_hint, dispatch as inspect_dispatch,
)
from core.scenarios.harfleur import harfleur
from core.scenarios.marches import agincourt_march
from core.scenarios.agincourt import agincourt, FRENCH_SCALE_CURRY
from clients.cli.table import render_table, claim_label, claim_value


# ------------------------------------------------------------------
# IO abstraction — injectable for tests

class _IO:
    def print(self, *args, **kw):
        print(*args, **kw)

    def input(self, prompt: str) -> str:
        return input(prompt)


class _MockIO(_IO):
    """Drives the season from a pre-supplied command list (for tests)."""

    def __init__(self, commands: List[str]):
        self._commands = iter(commands)
        self.lines: List[str] = []

    def print(self, *args, **kw):
        sep = kw.get('sep', ' ')
        self.lines.append(sep.join(str(a) for a in args))

    def input(self, prompt: str) -> str:
        val = next(self._commands, '')
        self.lines.append(f"{prompt}{val}")
        return val


# ------------------------------------------------------------------
# Pending order

def _choose(io: '_IO', prompt: str, options: tuple, default: str) -> str:
    """Ask until the answer is one of `options`; an empty answer takes `default`."""
    while True:
        answer = io.input(prompt).strip().lower()
        if not answer:
            return default
        if answer in options:
            return answer
        io.print(f"  (Not recognised — choose one of: {', '.join(options)}. "
                 f"Enter alone takes '{default}'.)")


def _siege_scn(state: 'SeasonState') -> Dict:
    """Harfleur besieged by the army this commission dealt."""
    return siege_scenario_for(state.commission.army_cohorts, harfleur())


def _battle_base() -> Dict:
    """Agincourt with the French at Curry's count, as the 1415 chain plays it."""
    scn = agincourt(french_scale=FRENCH_SCALE_CURRY)
    scn['marching_side'] = PLAYER_SIDE
    return scn


def playable_cultures() -> List[str]:
    """Cultures the season can play: those whose commission is the Harfleur siege.

    The season's operations are the siege of Harfleur, the march and Agincourt,
    so a culture that deals another mission cannot be played here.
    """
    import pkgutil
    import core.cultures as pkg
    names = []
    for mod in pkgutil.iter_modules(pkg.__path__):
        culture = importlib.import_module(f"core.cultures.{mod.name}").CULTURE
        if culture.get('missions_pool') == ['siege']:
            names.append(mod.name)
    return sorted(names)


# The commission's army is side 0 in every battle scenario the season plays.
PLAYER_SIDE = 0


@dataclass
class PendingOrder:
    """An order queued for dispatch-latency delivery."""
    command: str          # the raw command string that was deferred
    eta_day: int          # season day on which the order arrives at the cohort
    label: str            # human-readable description shown in the Table


# ------------------------------------------------------------------
# Decision-point event

@dataclass
class DecisionEvent:
    """A decision-point event; `shown` is set once a hold has printed it.

    Indexes like the tuple it replaced: (day, event_type, description).
    """
    day: int
    event_type: str
    description: str
    shown: bool = False

    def __getitem__(self, i):
        return (self.day, self.event_type, self.description)[i]


# ------------------------------------------------------------------
# Season state

class SeasonState:
    """Holds all mutable season state; passed between phases."""

    def __init__(self, commission: Commission, seed: int,
                 instant_orders: bool = False):
        self.commission = commission
        self.seed = seed
        # Two stores of knowledge. The patron knows only what riders carried
        # to him; the commander knows what they saw and what the army reported.
        self.patron_beliefs = BeliefDB(observer='patron')
        self.commander_beliefs = BeliefDB(observer='commander')
        self.inspector = Inspector()
        self.trace_phases: List[Trace] = []
        self.composed_trace: Optional[Dict] = None

        # Results of each operation (set as operations run)
        self.siege_result: Optional[Dict] = None
        self.march_result: Optional[Dict] = None
        self.battle_result: Optional[Dict] = None

        # Player decisions
        self.quarter_policy: str = 'liberal'    # decision 1
        self.siege_tactic: Optional[str] = None # decision 2 — 'wait' | 'storm'
        self.march_pace: Optional[str] = None   # decision 3 — 'normal' | 'push' | 'rest'
        self.battle_choice: Optional[str] = None# decision 4 — 'engage' | 'withdraw'

        # Patron favor accumulator
        self.patron_favor: float = commission.patron_favor

        self.day: int = 0           # elapsed season days
        self.done: bool = False     # player ended operations early

        # M4 additions
        self.station_state: StationState = StationState()
        self.pending_orders: List[PendingOrder] = []
        # instant_orders=True bypasses dispatch latency (auto_commands / test mode)
        self.instant_orders: bool = instant_orders

        # M7.A: decision-point event queue and scene log
        # Each entry: DecisionEvent(day, event_type, description)
        # event_types: officer_requests_orders, contact_report, order_outcome_lands,
        #              deadline_approaching, sentiment_threshold, dawn_before_battle
        self.decision_events: List[DecisionEvent] = []
        self.scene_log: List[str] = []   # M7.A.4: all scene outcomes (for VN discipline test)

    def elapsed(self, days: int):
        self.day += days
        # M7.A.1: check deadline decision-point
        deadline = self.commission.strings['deadline_days']
        if self.day >= deadline - 3 and not any(
            e[1] == 'deadline_approaching' for e in self.decision_events
        ):
            self.decision_events.append(DecisionEvent(
                self.day, 'deadline_approaching',
                f"Day {self.day}: deadline is {deadline - self.day} days away."))

    def record_decision_event(self, event_type: str, description: str) -> None:
        """M7.A.1: register a decision-point event in the queue."""
        self.decision_events.append(DecisionEvent(self.day, event_type, description))

    def record_scene_outcome(self, outcome: str) -> None:
        """M7.A.4: log a scene outcome. Used to verify VN discipline (no scripted outcomes)."""
        self.scene_log.append(f"day={self.day} station={self.station.value}: {outcome}")

    @property
    def belief_db(self) -> BeliefDB:
        """The patron's view (read-only alias of patron_beliefs)."""
        return self.patron_beliefs

    @property
    def station(self) -> Station:
        return self.station_state.station

    def _queue_or_run(self, command: str, label: str, run_fn) -> bool:
        """Either run immediately or queue as a PendingOrder.

        Returns True if the command ran immediately, False if queued.
        """
        latency = 0 if self.instant_orders else self.station_state.latency_days
        if latency == 0:
            run_fn()
            return True
        eta = self.day + latency
        self.pending_orders.append(PendingOrder(command=command, eta_day=eta, label=label))
        return False

    def _flush_matured_orders(self, io: '_IO') -> None:
        """Execute any pending orders whose ETA has arrived."""
        matured = [po for po in self.pending_orders if self.day >= po.eta_day]
        # Drop them from the queue first, so the Table an operation prints
        # does not still show its own order as in transit.
        self.pending_orders = [po for po in self.pending_orders if self.day < po.eta_day]
        for po in matured:
            io.print(f"  [Order delivered] {po.label}")
            self._dispatch_command(po.command, io)

    def _dispatch_command(self, cmd: str, io: '_IO') -> None:
        """Run a deferred command that has just been delivered."""
        if cmd == 'siege':
            _run_siege_op(self, io)
        elif cmd == 'march':
            _run_march_op(self, io)
        elif cmd == 'battle':
            _run_battle_op(self, io)


# ------------------------------------------------------------------
# Quarter policy prompt helpers (extracted for testability)

def _print_quarter_options(io: _IO) -> None:
    """The three quarter policies, stated as worldly consequences (no figures)."""
    io.print("  strict     The men will grumble at the tight rein — but your patron")
    io.print("             will hear you kept good order, and think the better of you.")
    io.print("  liberal    The custom of the age. Contribution taken, not plundered.")
    io.print("  free_rein  The men will love you for it. Your patron will not.")


def _ask_quarter_policy(commission: 'Commission', culture: Dict, io: _IO) -> str:
    """Prompt for quarter policy, redisplaying options on invalid input.

    Returns the chosen policy string.
    """
    io.print("  Quarter policy options:")
    _print_quarter_options(io)
    io.print()
    while True:
        raw = io.input("Choose quarter policy [strict/liberal/free_rein]: ").strip().lower()
        if raw in ('strict', 'liberal', 'free_rein'):
            apply_quarter_policy(commission, raw)
            return raw
        if not raw:
            return commission.strings['quarter_policy']
        io.print("  (Not recognised — choose from:)")
        _print_quarter_options(io)
        io.print()


# ------------------------------------------------------------------
# Dispatch helpers

_DISPATCH_PROMPT = (
    "Send dispatch to patron? [accurate/partial/none]: "
)

_DISPATCH_EXPLANATION = """\
  Dispatch options:
    accurate → all claims sent, 90% confidence (casualties included)
    partial  → non-casualty claims only; battle partial omits outcome (70% confidence)
    none     → patron learns nothing of this phase"""


# Confidence of the army's own report to its commander.
_FIELD_REPORT_CONFIDENCE = 0.90


def _phase_days(result: Dict) -> int:
    """Days an operation took: siege results say 'day', march results 'days'."""
    return result['day'] if 'day' in result else result['days']


def _ask_dispatch(state: SeasonState, phase: str, io: _IO,
                  full_claims: Dict[str, Any],
                  partial_claims: Optional[Dict[str, Any]] = None) -> None:
    """Ask the player how to report this phase to the patron.

    The commander has the army's full report whatever is sent on, so the
    full claims go into commander_beliefs first; only the chosen dispatch
    goes into patron_beliefs.
    """
    state.commander_beliefs.receive_dispatch(phase, full_claims,
                                             _FIELD_REPORT_CONFIDENCE,
                                             source='subordinate_report')
    io.print(_DISPATCH_EXPLANATION)
    choice = _choose(io, _DISPATCH_PROMPT, ('accurate', 'partial', 'none'), 'accurate')
    if choice == 'none':
        io.print("  (No dispatch sent — patron learns nothing of this phase.)")
        return
    if choice == 'partial':
        claims = partial_claims if partial_claims is not None else {
            k: v for k, v in full_claims.items() if k != 'casualties'
        }
        conf = 0.70
    else:
        claims = full_claims
        conf = 0.90

    state.patron_beliefs.receive_dispatch(phase, claims, conf)
    io.print(f"  Rider dispatched ({choice}, confidence {conf:.0%}).")


# ------------------------------------------------------------------
# Core operation runners (no IO prompts — called after latency resolves)

def _run_siege_op(state: SeasonState, io: _IO) -> None:
    """Execute the siege operation. Called immediately or after latency."""
    if state.siege_result is not None:
        return   # already done

    left = _days_left(state)
    if left <= 0:
        io.print("  The order comes as the season closes; no siege can be laid now.")
        return

    tactic = state.siege_tactic or 'wait'
    scn = _siege_scn(state)
    if tactic == 'storm':
        scn = dict(scn, storm_threshold=0.15)
    # The siege cannot outlast the season: its own clock stops at the deadline.
    scn = dict(scn, max_days=min(scn.get('max_days', 80), left))

    tr = Trace(phase='siege', scenario='harfleur', seed=state.seed)
    result = run_siege(scn, state.seed, trace=tr)
    state.siege_result = result
    state.trace_phases.append(tr)
    days = _phase_days(result)
    _risk_days(state, io, days)
    state.elapsed(days)

    vocab = state.commission.culture['doctrine_vocab']['victory_terms']
    outcome_label = vocab.get(result['outcome'], result['outcome'])
    if result['outcome'] == 'ONGOING':
        io.print(f"  After {days} days before the walls, Harfleur still holds out.")
    else:
        io.print(f"  Harfleur {outcome_label} after {days} days.")
    # The cost, spoken in the world; the figures go behind 'explain'/'ledger'.
    if result['unfit_frac'] >= 0.25:
        io.print("  The siege came dear without a blow struck: the camp sickness")
        io.print("  thinned the host, and many will not be fit to march.")
    elif result['dead'] or result['sick']:
        io.print("  Some were lost to the flux in the wet camps, but the host holds together.")
    state.inspector.set_explain("the siege", [
        f"outcome {result['outcome']} on day {days} (siege clock: disease, supply, honour)",
        f"besieger dead {result['dead']:,}; sick {result['sick']:,}; unfit fraction {result['unfit_frac']:.1%}",
        "the unfit fraction carries forward as starting fatigue for the march",
    ])
    if state.inspector.ledger:
        state.inspector.render_explain(io)

    # Station-aware observation: HILL/KNOT can see results directly
    partial_claims = {
        'outcome': result['outcome'],
        'day': days,
    }
    if state.station in (Station.HILL, Station.KNOT):
        state.commander_beliefs.observe(
            'siege', partial_claims, source=observation_source(state.station))

    full_claims = dict(partial_claims, casualties=result['dead'])
    _ask_dispatch(state, 'siege', io, full_claims, partial_claims)
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _run_march_op(state: SeasonState, io: _IO) -> None:
    """Execute the march operation. Called immediately or after latency."""
    if state.march_result is not None:
        return

    pace = state.march_pace or 'normal'

    if state.siege_result is not None:
        march_scn = siege_to_march(state.siege_result, _siege_scn(state), agincourt_march())
    else:
        # No siege was fought: the whole dealt army takes the road.
        march_scn = dict(agincourt_march(), start=army_men(state.commission.army_cohorts))

    if pace == 'push':
        march_scn = dict(march_scn, pace=march_scn.get('pace', 15.5) * 1.20,
                         fat0=min(1.0, march_scn.get('fat0', 0.20) + 0.05))
    elif pace == 'rest':
        march_scn = dict(march_scn,
                         rest_every=max(1, march_scn.get('rest_every', 0) or 4),
                         fat0=max(0.0, march_scn.get('fat0', 0.20) - 0.05))

    left = _days_left(state)
    if left <= 0:
        io.print("  The order comes as the season closes; the host cannot take the road now.")
        return
    # The march cannot outlast the season: its own clock stops at the deadline.
    march_scn = dict(march_scn, max_days=min(march_scn.get('max_days', 60), left))

    tr = Trace(phase='march', scenario='agincourt_march', seed=state.seed)
    result = run_march(march_scn, state.seed, trace=tr)
    state.march_result = result
    state.trace_phases.append(tr)
    days = _phase_days(result)
    _risk_days(state, io, days)
    state.elapsed(days)

    if result['arrived']:
        io.print(f"  The host came through to Agincourt in {days} days.")
    else:
        io.print(f"  After {days} days the host had not made Agincourt — the road beat it.")
    weary = result['fatigue'] > 0.30
    io.print("  They came to the field footsore"
             + (" and hard-used — they will not be at their best." if weary else ", but in order."))
    state.inspector.set_explain("the march", [
        f"arrived={result['arrived']} in {days} days; {result['effective']:,} effectives came through",
        f"fatigue on arrival {result['fatigue']:.1%}; it amplifies the opening hazard of the battle (fat_amp=2.0)",
        f"supply remaining {result['stock_days']:.1f} days",
    ])
    if state.inspector.ledger:
        state.inspector.render_explain(io)

    partial_claims = {
        'arrived': result['arrived'],
        'day': days,
    }
    if state.station in (Station.HILL, Station.KNOT):
        state.commander_beliefs.observe(
            'march', partial_claims, source=observation_source(state.station))

    # Casualties are the dead, as for siege and battle. Stragglers are men
    # fallen out who may yet rejoin; they are not reported as losses.
    full_claims = dict(partial_claims,
                       fatigue=round(result['fatigue'], 2),
                       casualties=result['dead'])
    _ask_dispatch(state, 'march', io, full_claims, partial_claims)
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _run_battle_op(state: SeasonState, io: _IO) -> None:
    """Execute the battle operation. Called immediately or after latency."""
    if state.battle_result is not None:
        return

    if _days_left(state) <= 0:
        io.print("  The order comes as the season closes; no battle can be offered now.")
        return

    choice = state.battle_choice or 'engage'
    if choice == 'withdraw':
        io.print("  The army turns aside; no battle is joined.")
        state.battle_result = {'win': -1, 'withdrew': True, 's': [{}, {}]}
        _ask_dispatch(state, 'battle', io,
                      full_claims={'withdrew': True},
                      partial_claims={'withdrew': True})
        render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)
        return

    if state.march_result is not None:
        battle_scn = march_to_battle(state.march_result, _battle_base(), rest_nights=1,
                                     army=state.commission.army_cohorts)
    else:
        # No march was made: the dealt army deploys at full strength.
        battle_scn = _battle_base()
        own = copy.deepcopy(state.commission.army_cohorts)
        battle_scn['cohorts'] = own + [c for c in battle_scn['cohorts']
                                       if c.get('side') != PLAYER_SIDE]
    battle_scn['marching_side'] = PLAYER_SIDE

    tr = Trace(phase='battle', scenario='agincourt', seed=state.seed)
    result = Battle(battle_scn, state.seed, trace=tr).run()
    state.battle_result = result
    state.trace_phases.append(tr)
    state.elapsed(1)   # the battle is a day's work

    v = view_from(result, PLAYER_SIDE)
    if v['won']:
        io.print(f"  The day is yours. The {v['enemy_name']} array broke and was ridden down;")
        io.print("  the dead lay thick, and far more of theirs than of ours.")
    elif v['lost']:
        io.print("  The day is lost. Your line gave way, and the field is theirs.")
    else:
        io.print("  The fight was broken off undecided.")
    state.inspector.set_explain("the battle", [
        f"winner: {result.get('winner') or 'none'}",
        f"{v['own_name']} dead {v['own']['dead']:,}; {v['enemy_name']} dead {v['enemy']['dead']:,}",
        "casualties concentrate in the pursuit of the broken side (casualties live in the pursuit)",
    ])
    if state.inspector.ledger:
        state.inspector.render_explain(io)

    source = observation_source(state.station)
    if source is not None:
        state.commander_beliefs.observe('battle', {
            'won': v['won'],
        }, source=source)

    won = v['won']
    full_claims = {
        'won': won,
        'casualties': v['own']['dead'],
        'enemy_dead': v['enemy']['dead'],
    }
    partial_claims = {'won': won}
    _ask_dispatch(state, 'battle', io, full_claims, partial_claims)
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


# ------------------------------------------------------------------
# Operations: player-facing command handlers (with prompts)

def _risk_days(state: SeasonState, io: _IO, days: int) -> None:
    """Each day spent at a station carries its danger to the commander's person."""
    rate = state.station_state.spec.lottery_per_day
    if rate <= 0 or days <= 0:
        return
    rng = np.random.default_rng([state.seed, state.day, 7])
    if (rng.random(days) < rate).any():
        state.station_state.lottery_injuries += 1
        state.patron_favor = max(0.0, state.patron_favor - 0.05)
        io.print(f"  ! You are struck at the {state.station_state.spec.label.lower()} — "
                 "a wound, and word of it will reach your patron.")
        io.print(f"    (Wounds this season: {state.station_state.lottery_injuries})")


def _days_left(state: SeasonState) -> int:
    return state.commission.strings['deadline_days'] - state.day


def _in_transit(state: SeasonState, command: str) -> bool:
    return any(po.command == command for po in state.pending_orders)


def _can_order(state: SeasonState, io: _IO, command: str) -> bool:
    """An order can only be sent from a station whose levers include it."""
    spec = state.station_state.spec
    if command in spec.lever_set:
        _mark_first_order_given(state)
        return True
    io.print(f"  From the {spec.label.lower()} you fight with the men about you; "
             "you cannot direct the army from here.")
    io.print("  Ride to the knot, the hill or the camp to send that order ('move knot').")
    return False


def _mark_first_order_given(state: SeasonState) -> None:
    """The sergeant stops waiting for a first order once one is given."""
    for ev in state.decision_events:
        if ev.event_type == 'officer_requests_orders':
            ev.shown = True


def _op_siege(state: SeasonState, io: _IO) -> None:
    """Handle the 'siege' command."""
    if state.siege_result is not None:
        io.print("  (Harfleur already reduced.)")
        return
    if any(po.command == 'siege' for po in state.pending_orders):
        io.print("  (Siege order already dispatched — rider en route.)")
        return
    if not _can_order(state, io, 'siege'):
        return
    if state.march_result is not None or _in_transit(state, 'march'):
        io.print("  The host has left Harfleur behind; it cannot besiege the town now.")
        return

    io.print()
    io.print("--- Siege of Harfleur ---")

    tactic = _choose(io, "Wait for terms or press for storm? [wait/storm]: ",
                     ('wait', 'storm'), 'wait')
    state.siege_tactic = tactic

    def _do_siege():
        _run_siege_op(state, io)

    ran = state._queue_or_run('siege', 'besiege Harfleur', _do_siege)
    if not ran:
        latency = state.station_state.latency_days
        io.print(f"  Order dispatched from {state.station_state.spec.label}. "
                 f"Rider arrives in {latency} days (ETA: day {state.day + latency}).")
        render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _op_march(state: SeasonState, io: _IO) -> None:
    """Handle the 'march' command."""
    if state.march_result is not None:
        io.print("  (March already completed.)")
        return
    if any(po.command == 'march' for po in state.pending_orders):
        io.print("  (March order already dispatched — rider en route.)")
        return
    if not _can_order(state, io, 'march'):
        return
    if _in_transit(state, 'siege'):
        io.print("  Your order to besiege Harfleur is still on the road. Let it be "
                 "carried out, and see how the siege ends, before you order the march.")
        return

    io.print()
    io.print("--- March to Agincourt ---")

    pace = _choose(io, "Set march pace [normal/push/rest]: ",
                   ('normal', 'push', 'rest'), 'normal')
    state.march_pace = pace

    def _do_march():
        _run_march_op(state, io)

    ran = state._queue_or_run('march', 'march to Agincourt', _do_march)
    if not ran:
        latency = state.station_state.latency_days
        io.print(f"  Order dispatched from {state.station_state.spec.label}. "
                 f"Rider arrives in {latency} days (ETA: day {state.day + latency}).")
        render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _op_battle(state: SeasonState, io: _IO) -> None:
    """Handle the 'battle' command."""
    if state.battle_result is not None:
        io.print("  (Battle already fought.)")
        return
    if any(po.command == 'battle' for po in state.pending_orders):
        io.print("  (Battle order already dispatched — rider en route.)")
        return
    if not _can_order(state, io, 'battle'):
        return
    if state.march_result is None:
        io.print("  The French are at Agincourt and the host is not. "
                 "It must march there before it can give battle.")
        return
    if not state.march_result['arrived']:
        io.print("  The march broke down short of Agincourt; there is no enemy before you to fight.")
        return

    io.print()
    io.print("--- Battle of Agincourt ---")

    choice = _choose(io, "Engage the French array or withdraw? [engage/withdraw]: ",
                     ('engage', 'withdraw'), 'engage')
    state.battle_choice = choice

    def _do_battle():
        _run_battle_op(state, io)

    ran = state._queue_or_run('battle', 'engage the French', _do_battle)
    if not ran:
        latency = state.station_state.latency_days
        io.print(f"  Order dispatched from {state.station_state.spec.label}. "
                 f"Rider arrives in {latency} days (ETA: day {state.day + latency}).")
        render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _op_station(state: SeasonState, io: _IO, dest_name: str) -> None:
    """Handle the 'station <dest>' command."""
    # Normalise destination
    dest_map = {
        'camp':       Station.CAMP,
        'hill':       Station.HILL,
        'knot':       Station.KNOT,
        'front':      Station.FRONT_RANK,
        'front_rank': Station.FRONT_RANK,
        'frontrank':  Station.FRONT_RANK,
    }
    dest = dest_map.get(dest_name.lower())
    if dest is None:
        valid = ', '.join(dest_map.keys())
        io.print(f"  Unknown station '{dest_name}'. Valid: {valid}")
        return

    current = state.station_state.station
    if dest == current:
        io.print(f"  Already at {STATIONS[current].label}.")
        return

    rng = np.random.default_rng(state.seed + state.day * 31)
    event = state.station_state.move_to(dest, rng, state.day)

    state.elapsed(event['cost_days'])
    spec = STATIONS[dest]
    io.print(f"  Moved from {event['from']} to {event['to']} "
             f"({event['cost_days']} day(s) travel).")

    if event['hit']:
        io.print("  ! You are struck on the way — a wound, and word of it will reach your patron.")
        io.print(f"    (Wounds this season: {state.station_state.lottery_injuries})")
        state.patron_favor = max(0.0, state.patron_favor - 0.05)

    io.print(f"  Now at {spec.label}: {spec.description}")
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _op_wait(state: SeasonState, io: _IO, days_str: str) -> None:
    """Handle the 'wait [N]' command — advance N days and flush matured orders."""
    try:
        days = int(days_str) if days_str.strip() else 1
    except ValueError:
        days = 0
    if days < 1:
        io.print(f"  '{days_str}' is not a number of days. Try 'wait' or 'wait 5'.")
        return
    left = state.commission.strings['deadline_days'] - state.day
    if days > left:
        io.print(f"  Only {left} day(s) remain before the season closes; waiting those.")
        days = max(1, left)

    io.print(f"  Waiting {days} day(s)...")
    _risk_days(state, io, days)
    state.elapsed(days)
    state.station_state.days_at_station += days
    state._flush_matured_orders(io)
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


# Decision-point event types, spoken in the world.
_EVENT_PROSE = {
    'officer_requests_orders': 'Your officers wait on you',
    'contact_report':          'A report from the field',
    'order_outcome_lands':     'Word of your order',
    'deadline_approaching':    'The season is running out',
    'sentiment_threshold':     'Talk in the camp',
    'dawn_before_battle':      'Dawn before battle',
}


def _op_hold(state: SeasonState, io: _IO) -> None:
    """M7.A.2: HOLD — advance to the next decision-point event at current station.

    Time compresses in the cut: the player waits at their current station
    while riders travel and the sim advances. The next scene renders when
    a decision-point event fires (order resolved, report arrives, etc.).
    """
    # Determine how far to advance: to the next matured order or 1 day
    if state.pending_orders:
        next_eta = min(po.eta_day for po in state.pending_orders)
        days_to_advance = max(1, next_eta - state.day)
        io.print(f"  Holding at {STATIONS[state.station].label} "
                 f"— advancing {days_to_advance} day(s) to next rider arrival...")
    else:
        days_to_advance = 1
        io.print(f"  Holding at {STATIONS[state.station].label} — advancing 1 day...")

    _risk_days(state, io, days_to_advance)
    state.elapsed(days_to_advance)
    state.station_state.days_at_station += days_to_advance
    state._flush_matured_orders(io)

    # Surface any pending decision-point events
    for ev in state.decision_events:
        if ev.shown:
            continue
        io.print(f"  [{_EVENT_PROSE.get(ev.event_type, 'Word reaches you')}] {ev.description}")
        ev.shown = True

    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)


def _op_move(state: SeasonState, io: _IO, dest_name: str) -> None:
    """M7.A.2: MOVE — ride to a new station (station change as deliberate time-spend).

    Transit time passes; the player arrives at the new vantage with a different
    belief DB. Any in-flight orders continue resolving on their own clock.
    The rider carrying your last order may already have arrived by the time you
    do — or may arrive after.
    """
    # Delegate to the existing station handler (same mechanics, different framing)
    _op_station(state, io, dest_name)


# ------------------------------------------------------------------
# Status / help

_OPERATIONS_HELP = """
Available commands:
  siege          — besiege Harfleur (decision: wait for terms or storm?)
  march          — march to Agincourt (decision: normal / push / rest?)
  battle         — engage the French army (decision: engage or withdraw?)
  hold           — stay where you are until your next order is delivered (or one day)
  move <dest>    — ride to a new station (camp / hill / knot / front_rank); takes days
  wait [N]       — advance N days (default 1); delivers queued orders
  table          — show the campaign Table
  status         — show elapsed days and operation results
  inspect <thing>— open the door on a cohort's or favor's figures
  explain        — why the last outcome went as it did
  ledger [on|off]— show figures alongside the prose (default off)
  done           — conclude operations and proceed to audit
  help [topic]   — list topics (no arg) or explain one

Giving an order and letting time pass are separate acts. An order leaves with a
rider at once; time only moves when you hold, move or wait. The siege comes
first, then the march, then the battle: each needs the one before it settled.
"""


def _print_status(state: SeasonState, io: _IO) -> None:
    io.print(f"  Season day: {state.day} / {state.commission.strings['deadline_days']}")
    io.print(f"  Station: {STATIONS[state.station].label}")
    if state.siege_result:
        terms = state.commission.culture['doctrine_vocab']['victory_terms']
        outcome = state.siege_result['outcome']
        io.print(f"  Siege:  Harfleur {terms.get(outcome, outcome.replace('_', ' ').lower())} "
                 f"after {_phase_days(state.siege_result)} days")
    if state.march_result:
        io.print(f"  March:  {'reached Agincourt' if state.march_result['arrived'] else 'broke down on the road'} "
                 f"after {_phase_days(state.march_result)} days")
    if state.battle_result:
        v = view_from(state.battle_result, PLAYER_SIDE)
        if state.battle_result.get('withdrew'):
            io.print("  Battle: you turned aside; none was fought")
        else:
            io.print("  Battle: " + ('the day was yours' if v['won'] else
                                     'the day was lost' if v['lost'] else 'broken off undecided'))
    if state.pending_orders:
        io.print(f"  Pending: {len(state.pending_orders)} order(s) in transit")


def _operations_phase(state: SeasonState, io: _IO) -> None:
    io.print()
    io.print("=" * 55)
    io.print("  OPERATIONS")
    io.print("=" * 55)
    io.print("  Type a command ('help' for list).")
    io.print()

    # Show Table at the start of operations
    render_table(state.day, state.station_state, state.commander_beliefs, state.pending_orders, io=io)

    while not state.done:
        deadline = state.commission.strings['deadline_days']
        if state.day >= deadline:
            io.print(f"  Deadline reached ({state.day} days). Operations close.")
            break

        # Flush any matured pending orders before reading next command
        state._flush_matured_orders(io)

        raw = io.input("> ").strip().lower()
        parts = raw.split()
        cmd = parts[0] if parts else ''
        arg = parts[1] if len(parts) > 1 else ''

        if cmd == 'siege':
            _op_siege(state, io)
        elif cmd == 'march':
            _op_march(state, io)
        elif cmd == 'battle':
            _op_battle(state, io)
        elif cmd == 'hold':
            # M7.A.2: HOLD — advance to next decision-point event
            _op_hold(state, io)
        elif cmd == 'move':
            # M7.A.2: MOVE — ride to new station (time-spend choice)
            if not arg:
                arg = io.input("Destination [camp/hill/knot/front_rank]: ").strip().lower()
            _op_move(state, io, arg)
        elif cmd == 'station':
            # Accept 'station knot' (arg inline) OR 'station' then read dest
            if not arg:
                arg = io.input("Destination station [camp/hill/knot/front_rank]: ").strip().lower()
            _op_station(state, io, arg)
        elif cmd == 'wait':
            _op_wait(state, io, arg)
        elif cmd == 'table':
            render_table(state.day, state.station_state, state.commander_beliefs,
                         state.pending_orders, io=io)
        elif cmd == 'status':
            _print_status(state, io)
        elif cmd in ('inspect', 'explain', 'ledger'):
            inspect_dispatch(cmd, arg, state.commission, state.inspector, io)
        elif cmd in ('done', 'quit', 'q'):
            ops_incomplete = (
                state.siege_result is not None and state.march_result is None
            ) or (
                state.march_result is not None and state.battle_result is None
            )
            if state.pending_orders:
                n = len(state.pending_orders)
                io.print(f"  {n} order{'s are' if n != 1 else ' is'} still in transit and will "
                         "not be carried out ('wait' or 'hold' lets the rider arrive).")
                io.print("  Close operations? [yes/no]:")
                answer = io.input("> ").strip().lower()
                if answer not in ('yes', 'y'):
                    continue
            elif ops_incomplete:
                if state.march_result is None:
                    io.print("  You have not yet marched or engaged. Close operations? [yes/no]:")
                else:
                    io.print("  You have not yet engaged in battle. Close operations? [yes/no]:")
                answer = io.input("> ").strip().lower()
                if answer not in ('yes', 'y'):
                    continue
            io.print("  Operations concluded.")
            state.done = True
        elif cmd == 'help':
            if arg:
                from clients.cli.help import show_help
                show_help(arg, io)
            else:
                io.print(_OPERATIONS_HELP)
                io.print(
                    "  For mechanic details: help march | help battle | help siege\n"
                    "  | help stations | help receipts | help dispatch | help trace | help table"
                )
        elif cmd == '':
            pass
        else:
            io.print(f"  Unknown command '{raw}'. Type 'help' for list.")


# ------------------------------------------------------------------
# Audit

def _audit_phase(state: SeasonState, io: _IO) -> None:
    io.print()
    io.print("=" * 55)
    io.print("  AUDIT")
    io.print("=" * 55)
    io.print(f"  {state.commission.patron} reads the dispatches.")
    io.print()

    if state.trace_phases:
        state.composed_trace = compose_traces(state.trace_phases)
        ts = trace_to_summary(state.composed_trace)
    else:
        ts = {}

    mission_believed = patron_believes_success(state.commission.mission,
                                               state.patron_beliefs)
    mission_actual = evaluate_mission(state.commission.mission, ts)

    findings = state.patron_beliefs.audit(ts)
    if findings:
        io.print(f"  {'What he was told':<42} {'He believes':<20} {'What happened':<20}")
        io.print("  " + "-" * 92)
        for key, f in findings.items():
            phase, claim = key.split('.', 1)
            b = claim_value(phase, claim, f['believed'])
            a = (claim_value(phase, claim, f['actual']) if f['actual'] is not None
                 else '(no record) †')
            m = _match_glyph(f['match'])
            io.print(f"  {claim_label(phase, claim):<42} {b:<20} {a:<20} {m}")
        if any(f['actual'] is None for f in findings.values()):
            io.print("  † no record exists to check this against — your patron takes your word")
    else:
        io.print("  No dispatches received — patron has no account of operations.")
    io.print()

    obj_label = objective_prose(state.commission.mission)

    if mission_believed:
        io.print(f"  Patron believes: {obj_label} — ACHIEVED.")
    else:
        io.print(f"  Patron believes: {obj_label} — not achieved.")

    if mission_actual != mission_believed:
        io.print("  (What happened was otherwise — your patron does not know it.)")

    qp = state.quarter_policy
    qc = state.commission.culture['quarter_customs'].get(qp, {})
    quarter_delta = qc.get('patron_favor_mod', 0.0)
    mission_delta = 0.15 if mission_believed else -0.10

    base = state.patron_favor
    state.patron_favor = max(0.0, min(1.0, base + quarter_delta + mission_delta))
    # The arithmetic lives behind 'inspect favor' — not on the wall.
    state.inspector.set_favor(base, mission_delta, quarter_delta,
                              state.patron_favor, mission_believed)


def _match_glyph(match) -> str:
    if match is True:
        return 'match'
    if match is False:
        return 'DIFFER'
    return '—'


# ------------------------------------------------------------------
# Winter court

def _winter_court_phase(state: SeasonState, io: _IO) -> None:
    io.print()
    io.print("=" * 55)
    io.print("  WINTER COURT")
    io.print(f"  {state.commission.culture['career']['winter_court_venue']}")
    io.print("=" * 55)
    io.print()

    patron = state.commission.patron
    favor = state.patron_favor
    career = state.commission.culture['career']
    standing = standing_for(favor, state.commission.culture)

    io.print(f"  {patron} receives your account at court.")
    io.print()

    _print_court_scene(state, io, standing['key'], favor)
    _print_ransoms(state, io, career)

    io.print()
    if standing['key'] in ('acclaim', 'favor'):
        io.print(f"  You are offered a commission for the next season.")
    elif standing['key'] == 'neutral':
        io.print(f"  Your service is noted. A commission may come — in time.")
    else:
        io.print(f"  {patron} is silent on the matter of next season.")

    # Standing, spoken in the world; the reckoning is behind 'inspect favor'.
    io.print()
    io.print(f"  The season is closed. In {patron}'s regard "
             f"{standing['prose']}.")
    # The season is over and no prompt follows, so the reckoning is shown here.
    io.print()
    state.inspector.render_favor(io, closing=True)


def _print_court_scene(state: SeasonState, io: _IO,
                       standing_key: str, favor: float) -> None:
    patron = state.commission.patron
    mission = state.commission.mission
    obj_label = objective_prose(mission)

    believed_success = patron_believes_success(mission, state.patron_beliefs)
    qp = state.quarter_policy
    qc = state.commission.culture['quarter_customs'].get(qp, {})

    if standing_key in ('acclaim', 'favor'):
        io.print(f"  {patron} commends the {obj_label}.")
        if qp == 'strict':
            io.print(f"  The towns speak well of your quarter — this is noted.")
        elif qp == 'free_rein':
            io.print(f"  Some murmur of excess in the quarter, but the outcome speaks.")
    elif standing_key == 'neutral':
        io.print(f"  {patron} acknowledges the season's service.")
        if not believed_success:
            io.print("  The season falls short of the commission's terms.")
    else:
        io.print(f"  {patron} is displeased.")
        if not believed_success:
            io.print(f"  The {obj_label} was not achieved by the patron's account.")
        if qp == 'free_rein':
            io.print(f"  Complaints of excess quarter have reached the court.")

    # Siege tactic prose: storm vs wait differentiation
    if state.siege_result:
        siege_outcome = state.siege_result.get('outcome', '')
        if state.siege_tactic == 'storm' and siege_outcome == 'NEGOTIATED':
            io.print("  The storm was pressed but the garrison yielded on terms"
                     " — costly, but the place is taken.")
        elif state.siege_tactic == 'storm' and siege_outcome == 'STORMED_sack':
            io.print("  The place was taken by storm. The sack will trouble some at court.")

    if qc.get('note'):
        io.print(f"  [{qc['note']}]")


def _print_ransoms(state: SeasonState, io: _IO, career: Dict) -> None:
    if not state.battle_result:
        return
    v = view_from(state.battle_result, PLAYER_SIDE)
    if not v['won']:
        return
    # The court can only reckon ransoms for a victory it has heard of.
    if not state.patron_beliefs.believed('battle', 'won', False):
        return
    # The battle result counts the men captured on each side.
    prisoners = v['enemy'].get('cap', 0)
    if prisoners > 0:
        ransom_share = career.get('ransom_share', 0.33)
        io.print()
        io.print(f"  Prisoners: {prisoners:,} men taken.")
        io.print(f"  Crown's ransom claim ({ransom_share:.0%}) deducted from your quarter.")


# ------------------------------------------------------------------
# Credit label lookup

def _credit_label(favor: float, culture: Dict) -> str:
    """The culture's player-facing label for a favor value."""
    return standing_for(favor, culture)['label']


# ------------------------------------------------------------------
# M7.A.3: Arrival-to-take-command opening scene

def _arrival_scene(commission: Commission, culture: Dict, io: _IO) -> None:
    """M7.A.3: Command begins by arriving at camp, not by receiving a summons.

    A subordinate (the camp sergeant-at-arms) briefs from their OWN belief DB:
    partial, contested, possibly stale. The opening question is always
    'wait for reinforcements or commit what we have?' — the real decision.
    The muster summary follows as supporting detail, not the opening act.

    This is the officer-AI showcase: the briefing officer may downplay a siege
    difficulty or oversell a threat, because they reason from their belief DB,
    not the trace. The player's first task is reading their own staff.
    """
    patron = commission.patron
    era = culture.get('era', '1415')

    io.print()
    io.print("=" * 55)
    io.print(f"  ARRIVAL AT CAMP — {era.upper()}")
    io.print("=" * 55)
    io.print()
    io.print(f"  You ride in with your guard at dusk.")
    io.print(f"  The camp sergeant-at-arms meets you at the tent.")
    io.print()

    # Subordinate briefing (from their belief DB — fallible)
    # The sergeant knows the army's composition but may not know current enemy state
    mission = commission.mission
    army_n = army_men(commission.army_cohorts)

    io.print("  [SERGEANT'S BRIEFING — from camp dispatch, not ground truth]")
    io.print()
    io.print(f"  'The men are mustered, my lord. {army_n:,} effectives on roll'")
    io.print(f"  '— though the muster clerk's count runs a week old.'")
    io.print()

    if mission in ('siege',):
        io.print(f"  'Harfleur's garrison sent word they'll hold to the last.'")
        io.print(f"  'Our scouts say the walls are sound — but the scouts'")
        io.print(f"  'haven't been inside. I wouldn't stake my life on it.'")
    elif mission in ('escort', 'relief'):
        io.print(f"  'The road north is clear as of three days ago.'")
        io.print(f"  'Three days is a long time in enemy country.'")
    else:
        io.print(f"  'The enemy's dispositions are uncertain. Riders went out'")
        io.print(f"  'at dawn — we expect word tomorrow, God willing.'")

    io.print()
    io.print(f"  Deadline: {commission.strings['deadline_days']} days.")
    io.print(f"  Patron: {patron}")
    io.print()
    io.print(f"  The first decision is yours: commit now, or wait for clearer word.")
    io.print()


# ------------------------------------------------------------------
# Public entry point

def run_season(culture_name: str = 'harfleur_1415', seed: int = 0,
               auto_commands: Optional[List[str]] = None) -> 'SeasonState':
    """Run one interactive season and return the final SeasonState.

    If auto_commands is supplied, the season runs non-interactively (for tests)
    and dispatch latency is bypassed (instant_orders=True).
    """
    module = importlib.import_module(f"core.cultures.{culture_name}")
    culture = module.CULTURE

    rng = np.random.default_rng(seed)
    commission = generate_commission(culture, rng)

    instant = auto_commands is not None
    io: _IO = _MockIO(auto_commands) if auto_commands is not None else _IO()
    state = SeasonState(commission, seed, instant_orders=instant)

    # ------------------------------------------------------------------
    # M7.A.3: Arrival-to-take-command opening (replaces bare muster summary)
    _arrival_scene(commission, culture, io)

    # Muster details follow the arrival scene as supporting information —
    # a captain's eye on the men, not a spreadsheet. The figures live behind
    # 'inspect <cohort>' (and 'ledger on' for the grognard who wants them inline).
    io.print("=" * 55)
    io.print(f"  COMMISSION — you take the measure of your men")
    io.print("=" * 55)
    io.print(f"  From {commission.patron}. Mission: {commission.mission.upper()}.")
    io.print()
    for c in commission.army_cohorts:
        if not isinstance(c, dict):
            continue
        io.print(f"  {captain_eye(c)}")
        io.print(f"    {muster_hint(c)}")
    io.print()
    io.print("  (Every figure behind these men is a receipt — 'inspect <cohort>'")
    io.print("   opens the door, 'help receipts' states the doctrine, 'ledger on'")
    io.print("   keeps the figures alongside the prose.)")
    io.print()
    io.print(f"  Deadline: {commission.strings['deadline_days']} days.  "
             f"Quarter policy: {commission.strings['quarter_policy']} (negotiable).")
    io.print()

    # Decision 1: quarter policy
    _ask_quarter_policy(commission, culture, io)
    state.quarter_policy = commission.strings['quarter_policy']
    qc = culture['quarter_customs'][state.quarter_policy]
    io.print(f"  Quarter policy set to '{state.quarter_policy}': {qc['note']}")

    # M7.A.1: register first decision-point event
    state.record_decision_event('officer_requests_orders',
                                'Sergeant awaits your first operational order.')
    state.record_scene_outcome(f"arrival: commission={commission.mission}, "
                               f"army_size={commission.strings['army_size']}")

    # ------------------------------------------------------------------
    # Operations phase
    _operations_phase(state, io)

    # ------------------------------------------------------------------
    # Audit
    _audit_phase(state, io)

    # ------------------------------------------------------------------
    # Winter court
    _winter_court_phase(state, io)

    return state
