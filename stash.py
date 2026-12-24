"""A synthetic roadside search. Timings are assumed seconds, independent of ledger hours."""

import argparse
import json

from ledger import Ledger


POTS = tuple(f"pot-{i}" for i in range(1, 13))
PURSE = "wall-purse"
ROUTES = {"direct": (), "clue": (PURSE,), "all": (*POTS, PURSE)}
WALK, DETOUR, READ_NOTE, OPEN = 300, 30, 10, 5
SCATTERED = tuple((pot, 3) for pot in POTS[::2])
DISPATCH = sum(coins for _, coins in SCATTERED)
WAIT_HOURS = 720
NOTE = "Missed handoff at marker three. Follow the prints behind the fallen wall."


def start(layout):
    """Two dropped singles plus one mill dispatch, scattered or hidden by its courier."""
    holdings = {pot: {} for pot in POTS}
    holdings["pot-2"] = {"coin": 1}
    holdings["pot-10"] = {"coin": 1}
    book = Ledger({**holdings, "courier": {"coin": DISPATCH}, PURSE: {}, "player": {}})
    if layout == "scattered":
        drops = SCATTERED
    elif layout == "hidden":
        drops = [(PURSE, DISPATCH)]
    else:
        raise ValueError("unknown layout")
    book.post("dispatch", layout, [("courier", site, "coin", n) for site, n in drops],
              note="The mill owns the courier's dispatch.")
    return book


def walk(book, route):
    """One new traversal. Discovery requires no quest state. Search only existing balances."""
    if route not in ROUTES:
        raise ValueError("unknown route")
    sites = ROUTES[route]
    found = {site: coins for site in sites if (coins := book.balance(site))}
    if found:
        book.post(f"search:{len(book.events)}", "search",
                  [(site, "player", "coin", n) for site, n in found.items()], note=route)
    walking = WALK + (DETOUR if PURSE in sites else 0)
    reading = READ_NOTE if route == "clue" else 0
    searching = OPEN * len(sites)
    return dict(route=route, searches=len(sites), empty_searches=len(sites) - len(found),
                walk_seconds=walking, read_seconds=reading, search_seconds=searching,
                total_seconds=walking + reading + searching, recovered=sum(found.values()),
                by_site=found, physical_coin=book.total())


def report():
    trials = []
    for layout in ("scattered", "hidden"):
        initial = start(layout).to_json()
        for route in ROUTES:
            book = Ledger.from_json(initial)
            trial = walk(book, route)
            book.advance_to(WAIT_HOURS)
            again = walk(Ledger.from_json(book.to_json()), route)
            trials.append(dict(layout=layout, **trial, recovered_on_repeat=again["recovered"]))
    return dict(evidence_type="synthetic", owner="mill", source="courier", note=NOTE,
                dispatch_coins=DISPATCH, repeat_after_hours=WAIT_HOURS, trials=trials)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    data = report()
    if parser.parse_args().json:
        print(json.dumps(data, indent=2))
    else:
        print(f"Synthetic route   |   {len(POTS)} pots and one purse   |   "
              f"{data['trials'][0]['physical_coin']} coins")
        print(f"The courier scatters the mill's {DISPATCH} coins or hides them in the purse.")
        print(NOTE)
        print(f"Assumed seconds for walking, reading and searching. Repeat after {WAIT_HOURS}h and reload.")
        print("Layout     Route   Opens Empty   Walk Read Search Total    Pots Purse Found Repeat")
        for row in data["trials"]:
            purse = row["by_site"].get(PURSE, 0)
            print("{layout:10} {route:7} {searches:5} {empty_searches:5}   {walk_seconds:4} "
                  "{read_seconds:4} {search_seconds:6} {total_seconds:5}    {pots:4} {purse:5} "
                  "{recovered:5} {recovered_on_repeat:6}".format(
                      **row, pots=row["recovered"] - purse, purse=purse))
