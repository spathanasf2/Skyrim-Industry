"""A game that already has a land, with the rules of the release before, goes on with those of today.

    python -B -m integration.live renew       about four minutes, after a session "eve"
    python -B -m integration.rehearse renew   the same with a save that the simulated game makes

SIRenewed begins in a new game and lets it save. swap() of session_takeover.py puts the save of session_eve.py in that place,
the player dies, and Skyrim loads the older game with the new files. The save does not know the new rows and takes them from
the plugin, for a land that is not its own. So SIFabricClock has SIFabric.Renew() fill them for the people who live there.

The first evening after the load is Whiterun's payday. The books pay only what a master has counted out the evening before,
and in this save nobody has. So Renew() has to do that as well, or a quarter of the town leaves. Then come eight more
evenings, with a payday of every master among them. What the rows have to be was compared with the rules number by number in
tests/test_integration_land.py. Here it is about Skyrim: whether the rows arrive, and whether it happens once.
"""

from fractions import Fraction
from math import inf

from integration import branch_plugin, guests, journal, land, live, rehearse, session_days, session_eve, session_guests, takeover
from integration.branch_plugin import MASTER, NAME
from integration.build_counter import installed_game
from integration.esp import Script, foreign
from integration.session_eve import MARE, PLUGIN, SPOT
from integration.session_takeover import instead, swap
from integration.test_plugins import CLOCK
from records import headers


EVENINGS = 10  # Looks at the books: as the save has them, and after each of nine evenings
ROWS = [224, 512, 512]  # How long the rows of paydays, of guests and of coin are
GUESTS = 8  # At the inn of each town on its best evening. Less would mean that a payday has gone by unpaid
FULL, SPARE = 5, 2  # So many guests are in the Mare that evening at least, and so many may still be on their way
# By the rules, in twelve lands of town-4b that were a week old: 13 to 17 places paid on that evening, 67 to 85 percent of them
# in coin (the others are one-man places without any), and 86 to 100 percent of 33 to 38 hands stayed. With nothing counted
# out nobody was paid, and 35 to 42 percent stayed
POOR, LEAVE = 0.5, 0.3


def files(scripts):
    """The finished mod, and the plugin that looks at what it makes of the older land."""
    whole, contents, shop, form = session_days.beside(
        PLUGIN, "Goes on with a land of an earlier release. Not part of the mod.", scripts, named=False)
    _, quiet = shop.room("SIRenewedRoom", 2)
    shop.quest("SIRenewedQuest", Script("SIRenewed", dict(
        Books=form("SIFabricBooks"), Clock=form("SIFabricClock"), Crier=form("SIStreetQuest"), Usher=form("SIUsherQuest"),
        Mug=form("SIMug"), Gold=form(0xF), Quiet=quiet, Inn=form(MARE), Spot=SPOT,
        Many=session_guests.EACH,
        **{name: form(CLOCK[name]) for name in ("GameHour", "TimeScale")})))
    if shop.next > session_eve.FIRST:
        raise ValueError(f"{PLUGIN} gives a number to something that the save knows as something else")
    known = headers(installed_game() / "Data" / MASTER, foreign(shop.plugin.records.values()))
    return {**whole, **shop.finish(scripts, kinds={form: kind for form, (kind, _) in known.items()}, master=contents)}


def during(saves, over):
    swap(saves, over, session_eve.save().read_bytes())


def simulated():
    """The game that the player's death loads in the simulated game. It is asked about the load order as Skyrim is. Whoever is
    called to an inn is there at once, as in Skyrim. On payday the game puts every guest back whom it has never loaded, and
    they come in by a door while the player looks around. In three sessions "weeks" the last was inside after 5.5 seconds."""
    old, scripts = session_eve.pretended()[0], rehearse.compiled(TEST.scripts)
    new = rehearse.world(files(scripts), scripts, installed_game() / "Data" / "Skyrim.esm", clamp=True)
    if session_eve.asks(old.files, new.files):
        raise ValueError("Skyrim asks about the load order, and nobody answers")
    game = takeover.take_over(old, old.game.saves[0], new)
    game.frame, game.unseen = TEST.simulated["frame"], inf
    return game


def met(log, before=None):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look. before is the log
    of the session that made the save. Whatever is missing counts as wrong and stops nobody."""
    found = {name: [_numbers(row) for row in rows] for name, rows in journal.told(log, "renew").items()}
    before = session_eve.kept(session_eve.log() if before is None else before)

    def line(name, length):
        """The first line of this name, or as many times -1."""
        return next((row for row in found.get(name, []) if len(row) == length), [-1.0] * length)

    begun = [row for row in found.get("begin", []) if len(row) == 4]
    yield ("A new game was loaded, and then one that has had a land for a week", len(begun) == 2 and begun[0][0] < 3 <= begun[1][0]
           and "not_replaced" not in found, "; ".join(f"day {row[0]:.1f}" for row in begun))
    times, version, joined, today, took, *lengths = line("renewed", 8)
    yield ("Its rows were brought up to date once, and the clock knows it",
           (times, version, joined) == (1, 2, before["joined"]), f"{times:g} times, version {version:g}, {took:.1f} s after the load")
    yield "Skyrim gave the save the rows that it did not know", lengths == ROWS, f"{lengths}"
    evenings = [row for row in found.get("evening", []) if len(row) == 6]
    first = evenings[0] if evenings else [-1.0] * 6
    yield ("Not one coin has got lost with the update, and nobody has left",
           bool(evenings) and first[:3] == [before["day"], before["coins"], before["hands"]],
           f"day {first[0]:g}, {first[1]:.0f} coins, {first[2]:g} hands. The save had {before['day']:g}, {before['coins']:.0f}, "
           f"{before['hands']:g}")
    _, places, here, ready, coins, _ = line("due", 6)
    yield "The first evening is Whiterun's payday", here >= session_eve.HERE, f"{here:g} of its places, {places:g} in the land"
    yield ("Their masters have counted out the pay, although the older rules never asked for it",
           ready >= (1 - POOR) * places > 0, f"{ready:g} of {places:g}, {coins:.0f} coins")
    _, full, short, nothing, team, stay = line("paid", 6)
    yield ("They pay it that evening", full + short >= (1 - POOR) * places > 0,
           f"{full:g} all, {short:g} too little, {nothing:g} nothing")
    yield "Nobody leaves unpaid", stay >= (1 - LEAVE) * team > 0, f"{stay:g} of {team:g} hands are still there"

    days = [row for row in found.get("day", []) if len(row) == 7]
    yield ("The books are on the day of the calendar after each evening", len(days) == EVENINGS
           and all(day == int(now + 0.2083) and phase == 4 for _, day, phase, now, *_ in days),
           ", ".join(f"{row[1]:g} after {row[4]:.0f} s" for row in days))
    yield ("The street has all of its numbers each time", len(days) == EVENINGS and all(
        row[5] == row[6] == 2 * len(land.WHAT) for row in days), "")
    total = {row[1] for row in evenings}
    yield "Not one coin was made or lost since", len(evenings) == EVENINGS and len(total) == 1, f"{sorted(total)}"
    yield ("Every master has a payday before them, none behind them", bool(evenings) and not any(row[5] for row in evenings),
           " ".join(f"{row[5]:g}" for row in evenings))
    inns = [[row[i] for row in evenings] for i in (3, 4)]
    yield ("Both inns have had a payday", bool(evenings) and min(map(max, inns)) >= GUESTS,
           "; ".join(" ".join(f"{n:g}" for n in row) for row in inns))
    street = [row for row in found.get("street", []) if len(row) == 2]
    yield ("The street was asked before each evening and has answered in time", len(street) == EVENINGS
           and all(b[0] - a[0] == 1 for a, b in zip(street, street[1:])) and not any(row[1] for row in street),
           " ".join(f"{row[0]:g}" for row in street))
    rich, there, others, inside = next((row[1:] for row in found.get("guests", [])[1:] if len(row) == 5), [-1.0] * 4)
    yield ("On that payday the Mare is full of those who have coin for a mug",
           inside == 1 and there >= max(FULL, rich - SPARE) and others <= SPARE, f"{there:g} of {rich:g}, and {others:g} without")
    yield "The session reached its end", bool(found.get("done")), ""
    yield "LOOK at the Mare, update: whoever sat there when the player saved is still there or gone, and nobody twice", None, ""
    yield "LOOK at the Mare, payday: a full room", None, ""


def _numbers(row):
    """The words of a line as numbers. A word that is none is no answer to any question here."""
    found = []
    for value in row:
        try:
            found.append(float(value))
        except ValueError:
            found.append(-1.0)
    return found


def judge(log):
    return journal.report(met(log))


TEST = live.Test(files, tuple(dict.fromkeys(("SIRenewed", "SIAlone", *land.SCRIPTS, *guests.SCRIPTS, *branch_plugin.SCRIPTS))),
                 (NAME, PLUGIN), "SIRenewed", "renew,done", judge, 600, during=during, missing=session_eve.missing,
                 simulated=dict(clamp=True, frame=Fraction(1, 60), classes=instead(simulated)))
