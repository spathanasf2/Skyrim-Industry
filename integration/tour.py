"""Compare what SITour met in the running game with the plan in site.json.

The pictures still need a person to look at them. This part finds what is missing, hidden or
misplaced, and stops where the player could not stand.
"""

import math
from math import dist

from integration.branch_plugin import COIN_WEIGHT
from integration.journal import rows


SLACK = 40  # Units. The player settles on the floor, and loose objects can sag a little
NEAR_DOOR = 300  # Units between a door and somebody who stands in front of it


def met(site, log):
    """Yields (what was checked, whether it held, detail) for each stop and each object."""
    found = {}
    for row in rows(log):
        if row[0] == "tour":
            found.setdefault(row[1], []).append([float(value) for value in row[2:]])
    plan = {row["name"].lower(): row for row in (*site["inside"], *site["outside"])}
    order = [plan[name.lower()] for stop in site["stops"] for name in (
        row["name"] for row in (*site["inside"], *site["outside"]) if row["name"] in stop["sees"])]
    ready, vault, iron, swords = (found.get("branch") or [[0, 0, 0, 0]])[0]
    yield ("The branch opened with its strongbox and stock", bool(ready and vault and iron and swords),
           f"{vault:g} {iron:g} {swords:g}")
    coin = (found.get("coin") or [[0]])[0][0]
    yield ("The optional plugin gives coin its weight", abs(coin - 1000 * COIN_WEIGHT) < 1,
           f"a thousand weigh {coin:g}")
    # Two people whom the mod does not have yet. Whatever they do, it decides nothing here
    loaded, *at = (found.get("clerk") or [[0, 0, 0, 0]])[0]
    stands = loaded and dist(at, site["clerk"]["at"]) < SLACK
    yield (f"For later: a clerk {'stands still' if stands else 'does NOT stay'} behind the counter", True,
           " ".join(f"{value:.0f}" for value in at))
    seconds, left = (found.get("walk") or [[0, math.inf]])[-1]
    arrives = "reaches" if left < NEAR_DOOR else "does NOT reach"
    yield (f"For later: somebody walking from the smithy {arrives} the bank", True,
           f"{left:.0f} units away after {seconds:.0f} seconds")
    # A door sends its user to the place that belongs to the other door
    for way, door, inside in (("in", "exitdoor", 1), ("out", "streetdoor", 0)):
        *at, there = (found.get(way) or [[0, 0, 0, -1]])[0]
        yield (f"The door leads {way}", there == inside and dist(at, plan[door]["arrive"][0]) < SLACK,
               " ".join(f"{value:.0f}" for value in at))
    locked, state = (found.get("gate") or [[0, 0]])[0]
    yield ("The strongroom shuts and locks itself after a visit", bool(locked) and state not in (1, 2),
           f"locked {locked:g}, open state {state:g}")
    stops = {int(row[0]): row[1:] for row in found.get("stop", [])}
    for i, stop in enumerate(site["stops"]):
        at = stops.get(i)
        yield (f"The player can stand at stop {i}, {stop['title']}", bool(at) and dist(at, stop["at"]) < SLACK,
               " ".join(f"{value:.0f}" for value in at) if at else "not reached")
    things = {int(row[0]): row[1:] for row in found.get("thing", [])}
    for i, row in enumerate(order):
        loaded, hidden, *at = things.get(i, (0, 0, 0, 0, 0))
        # The shelf script lays out the stock, so those pieces may be hidden or not
        held = (hidden or loaded) if row.get("disabled") else loaded and not hidden
        yield (f"{row['name']} is in its place", bool(i in things and held and dist(at, row["at"]) < SLACK),
               f"loaded {loaded:g}, hidden {hidden:g}, at " + " ".join(f"{value:.0f}" for value in at))
    yield "The tour reached its end", found.get("done") == [[len(site["stops"])]], ""
