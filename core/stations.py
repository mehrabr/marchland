"""MARCHLAND core: command station model.

Four stations define the commander's information set, lever set, risk, and
order latency. Moving between stations costs travel time and runs the
leader-risk lottery.

§ Law 7: "No eye without a body" — the player sees what their station's
body can see, not what the trace knows.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, FrozenSet, Optional


class Station(str, Enum):
    """Commander station, ordered from safest/least-informed to most exposed."""
    CAMP       = 'CAMP'
    HILL       = 'HILL'
    KNOT       = 'KNOT'
    FRONT_RANK = 'FRONT_RANK'


@dataclass(frozen=True)
class StationSpec:
    label: str
    description: str
    information_set: FrozenSet[str]   # belief source tags visible here (see station_can_see)
    lever_set: FrozenSet[str]         # valid order types at this station
    anchor_radius_km: float           # movement radius of the station anchor point
    lottery_per_day: float            # P(leader casualty event) per day at station
    latency_days: int                 # days for orders to travel from station to cohorts
    travel_days_from_camp: int        # days to reach this station from CAMP
    observes_as: Optional[str] = None # source tag of the commander's own direct observation


STATIONS: Dict[Station, StationSpec] = {
    Station.CAMP: StationSpec(
        label='Camp',
        description='Your pavilion, behind the army. You learn of the field only by report, and you are safe.',
        information_set=frozenset({'dispatch', 'subordinate_report'}),
        lever_set=frozenset({'siege', 'march', 'battle', 'withdraw', 'dispatch', 'parley'}),
        anchor_radius_km=0.0,
        lottery_per_day=0.000,
        latency_days=2,
        travel_days_from_camp=0,
    ),
    Station.HILL: StationSpec(
        label='Hill',
        description='A vantage over the country. You see the lie of the land; there is a little danger.',
        information_set=frozenset({'dispatch', 'landscape', 'subordinate_report'}),
        lever_set=frozenset({'siege', 'march', 'battle', 'withdraw', 'dispatch', 'parley'}),
        anchor_radius_km=0.5,
        lottery_per_day=0.002,
        latency_days=1,
        travel_days_from_camp=1,
        observes_as='landscape',
    ),
    Station.KNOT: StationSpec(
        label='Command Knot',
        description='Mounted with your household, close behind the line. You see the field and your orders go at once; there is real danger.',
        information_set=frozenset({'dispatch', 'landscape', 'sightlines', 'nearby_units',
                                   'subordinate_report'}),
        lever_set=frozenset({'siege', 'march', 'battle', 'withdraw', 'dispatch', 'parley',
                             'reinforce', 'redirect'}),
        anchor_radius_km=1.5,
        lottery_per_day=0.010,
        latency_days=0,
        travel_days_from_camp=1,
        observes_as='sightlines',
    ),
    Station.FRONT_RANK: StationSpec(
        label='Front Rank',
        description='In the line with the men. You see only what is about you and can send no orders; the danger is grave.',
        information_set=frozenset({'nearby_units', 'subordinate_report'}),
        lever_set=frozenset({'melee', 'rally', 'hold'}),
        anchor_radius_km=3.0,
        lottery_per_day=0.050,
        latency_days=0,
        travel_days_from_camp=2,
        observes_as='nearby_units',
    ),
}

def station_can_see(station: Station, source: str) -> bool:
    """Return True if the given station can access claims from this source.

    StationSpec.information_set is the only visibility table. Riders reach
    CAMP, HILL and KNOT, so 'dispatch' is in those three sets and not in
    FRONT_RANK's.
    """
    return source in STATIONS[station].information_set


def observation_source(station: Station) -> Optional[str]:
    """Source tag the commander's own direct observation gets at this station.

    None at CAMP: the pavilion sees nothing for itself, only dispatches.
    """
    return STATIONS[station].observes_as


@dataclass
class StationState:
    """Tracks the commander's current station and accumulated lottery outcomes."""
    station: Station = Station.CAMP
    days_at_station: int = 0
    lottery_injuries: int = 0   # count of leader-risk events suffered this season

    def move_to(self, target: Station, rng, season_day: int) -> dict:
        """Move the commander to target station.

        Pays travel-time cost in days and rolls the leader-risk lottery for each
        day of travel. Returns an event dict describing what happened.
        """
        if target == self.station:
            return {'moved': False, 'cost_days': 0, 'hit': False, 'season_day': season_day}

        src_spec = STATIONS[self.station]
        tgt_spec = STATIONS[target]

        # Travel cost = distance in travel_days_from_camp (minimum 1 day)
        cost_days = max(1, abs(tgt_spec.travel_days_from_camp - src_spec.travel_days_from_camp))

        # Lottery: use whichever station is more dangerous
        lottery_rate = max(src_spec.lottery_per_day, tgt_spec.lottery_per_day)
        hit = False
        for _ in range(cost_days):
            if rng.random() < lottery_rate:
                self.lottery_injuries += 1
                hit = True
                break

        self.station = target
        self.days_at_station = 0
        return {
            'moved': True,
            'cost_days': cost_days,
            'hit': hit,
            'season_day': season_day,
            'from': src_spec.label,
            'to': tgt_spec.label,
        }

    @property
    def spec(self) -> StationSpec:
        return STATIONS[self.station]

    @property
    def latency_days(self) -> int:
        return STATIONS[self.station].latency_days
