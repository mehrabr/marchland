"""Side identity for battle scenarios and battle results.

A battle scenario names its two sides once: ``sides={0: 'English', 1: 'French'}``.
``Battle.run()`` copies those names into its result (``sides``) and adds
``winner`` (the winning side's name, or None when neither side broke). The
helpers here let a reader ask about a side by name instead of remembering which
army is index 0.

Names are labels for a scenario's two forces. They carry no numbers and feed
nothing in the resolver (Law 1: no essences).
"""

DEFAULT_SIDES = {0: 'side 0', 1: 'side 1'}


def side_names(scn_or_result) -> dict:
    """Return {0: name, 1: name} for a scenario dict or a battle result dict."""
    names = dict(DEFAULT_SIDES)
    names.update(scn_or_result.get('sides') or {})
    return names


def side_index(scn_or_result, name: str) -> int:
    """Return the side index (0 or 1) that carries `name`.

    Raises KeyError for a name the scenario does not declare, so a misspelt
    side fails loudly instead of counting as "never won".
    """
    names = side_names(scn_or_result)
    for idx, side_name in names.items():
        if side_name == name:
            return idx
    raise KeyError(f"no side named {name!r}; sides are {names}")


def other_side(scn_or_result, name: str) -> str:
    """Return the name of the side opposing `name`."""
    return side_names(scn_or_result)[1 - side_index(scn_or_result, name)]


def side_stats(result, name: str) -> dict:
    """Return the per-side stats dict (total, dead, pre, post, cap, ...) for `name`."""
    return result['s'][side_index(result, name)]


def winner_name(result):
    """Return the winning side's name, or None when the battle had no winner."""
    if 'winner' in result:
        return result['winner']
    win = result.get('win', -1)
    return side_names(result)[win] if win in (0, 1) else None


def won(result, name: str) -> bool:
    """True when the side called `name` won this battle."""
    side_index(result, name)          # validates the name
    return winner_name(result) == name


def wins(results, name: str) -> int:
    """Count the results won by the side called `name`."""
    return sum(won(r, name) for r in results)


def view_from(result, side: int) -> dict:
    """Read a battle result from one side's seat.

    Returns own and enemy stats and names, and whether that side won or lost
    (both False when the battle had no winner or was never joined).
    """
    names = side_names(result)
    stats = result.get('s') or [{}, {}]
    win = result.get('win', -1)
    return dict(
        own=stats[side], enemy=stats[1 - side],
        own_name=names[side], enemy_name=names[1 - side],
        won=(win == side), lost=(win == 1 - side),
    )
