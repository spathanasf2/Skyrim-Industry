"""The strongbox, robbed in the running game with nobody at the keyboard.

    python -B -m integration.live heist         about seven minutes
    python -B -m integration.rehearse heist     the same in the simulated game

A customer stays until the bank closes and watches Skarde's round. At night Solveig sleeps in her room, and in the
cellar, where nobody sees or hears it, 700 are taken. In the morning the door opens. The rest is taken before witnesses,
and a fine makes good for both thefts. The next one ends in jail. Then Skarde dies, a watchman takes his place, and a
day later the body is gone. The watchman dies too, and another one comes. SIHeist does all that.

No claim expects a fixed sum. What was taken stands in the journal of the town, and half of it is the bounty. If Skarde
does not walk, two guards who stand still can take turns instead. That has worked in the game.
"""

from fractions import Fraction
from itertools import groupby
import math
from operator import itemgetter

from integration import branch_plugin, esp, fake_forms, fake_game, fake_people, fake_talk, journal, live, session_days
from integration.test_plugins import CLOCK, KINDS
from integration.vm import native


NAME = "SIHeistTest.esp"
# What the script needs, by its name in the mod or by its number in the stock game. One name stands in no plan
OURS = {"Branch": "SIBranchQuest", "Law": "SIWatchQuest", "RoomKey": "SIStrongroomKey", "Solveig": "Solveig",
        "Skarde": "Skarde", "StreetDoor": session_days.STREET_DOOR, "ExitDoor": "HouseDoor", "Gate": "CageGate",
        "WayUp": "WayUp", "Counter": "VisitorSpot", "Bed": "BedSpot"}
WATCHMAN = 0xD13
STOPS = "GuardPost", "GuardCounter", "GuardDoor"  # Of the guard's round: the office, the counter, the street door
STOCK = {"Hold": (0x0267EA, b"FACT"), "Gold": (0x00000F, b"MISC"), "Errands": (0x039FBB, b"GLOB")}
# When the script looks at the door: the hours between which that has to be, and whether it is locked then
DOOR = {"evening": (19.4, 19.8, 0), "closing time": (20.19, 20.35, 1), "before eight": (7.6, 7.9, 1),
        "opening time": (7.88, 8.02, 0)}
DEPTH = -1000  # Whoever is further down in the house is in the cellar
BEDROOM = -415  # Whoever is west of this in the house is in Solveig's room. The wall fills the next 65 units
STAYS = 5  # Seconds. On his way from the street door back to the office the guard passes the counter in two
POST = 100  # Units. The watchman's own place is the first stop of the guard
PICTURES = {
    "closing time": "Skarde somewhere on his round",
    "somebody has stayed": "he stands before the customer and warns him",
    "Solveig at night": "she lies in her bed",
    "from inside the strongroom": "the strongbox on its table, and nobody else",
    "before eight": "Brokk waits at the door of the bank",
    "the guard stops the thief": "Skarde talks to him",
    "the watchman before the office": "a stranger in a guard's armour, and no body"}


def files(scripts):
    """The finished mod and the plugin that robs its bank."""
    mod, contents, shop, form = session_days.beside(NAME, "Robs the bank by itself. Not part of the mod.", scripts)
    _, away = shop.room("SIHeistRoom", 2)
    shop.quest("SIHeistTest", esp.Script("SIHeist", {
        **{name: form(what) for name, what in OURS.items()}, "Stops": list(map(form, STOPS)), "Away": away,
        "Watchman": shop.ours(WATCHMAN), **{name: form(number) for name, (number, _) in STOCK.items()},
        "GameHour": form(CLOCK["GameHour"])}))
    return {**mod, **shop.finish(scripts, kinds={**KINDS, **dict(STOCK.values())}, master=contents)}


# --- What has come of it

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found = journal.told(log, "heist")

    def numbers(count, name, *title):
        """Those of the first line that begins like this. Without such a line nothing is equal to any of them."""
        rows = [row[len(title):] for row in found.get(name, ()) if tuple(row[:len(title)]) == title]
        return list(map(float, rows[0])) if rows and len(rows[0]) == count else [math.nan] * count

    yield from session_days.town_books(log)
    letters, = numbers(1, "courier")
    yield "The stock courier has nothing left to bring", letters == 0, f"{letters:g}"
    for title, (start, end, shut) in DOOR.items():
        hour, inside, outside, trespasser = numbers(4, "door", title)
        yield (f"{title}: the door is {'locked' if shut else 'open'} from both sides",
               start <= hour <= end and inside == outside == shut, f"at {hour:.2f}")
        if start > 12:
            yield f"{title}: whoever is inside is a {'trespasser' if shut else 'customer'}", trespasser == shut, ""
    bounty, talks, far = numbers(3, "warned")
    yield ("What comes of staying for 25 seconds more", None,
           f"a bounty of {bounty:g}, and the guard is {far:.0f} units away{', talking' * (talks == 1)}")
    yield "The locked door lets him out and stays locked", numbers(2, "leaves") == [0, 1], ""
    yield goes_round([(None if row[0] == "-1" else int(row[0]), float(row[1])) for row in found.get("round", ())])
    before, state, seconds, *spot = numbers(6, "sleeps")
    yield "Solveig is in her room at night", spot[0] < BEDROOM, f"{spot[0]:.0f} {spot[1]:.0f}"
    yield ("She sleeps, or she has noticed that somebody is there", None,  # house looks at somebody who may be there
           f"state {before:g} while nobody was there, then {state:g} at most in {seconds:.0f} seconds")
    taken = [-int(row[3]) for row in session_days.town_rows(log) if row[2] == "vault" and int(row[3]) < 0]
    for i, title in enumerate(("night", "day", "again")):
        count, bounty, missing, waited, stop, far = numbers(6, "theft", title)
        booked = taken[i] if i < len(taken) else 0
        yield (f"{title}: the watch and the journal know what was taken", count == missing == booked > 0,
               f"{count:g} after {waited:.0f} seconds, with the guard at stop {stop:g}, {far:.0f} units away")
        if title == "night":
            yield "night: in the cellar nobody notices him, though he does not sneak", waited >= 0, ""
            yield "night: so it costs nothing", bounty == 0, f"{bounty:g}"
        else:
            yield f"{title}: a witness makes it half of that", waited >= 0 and bounty == booked // 2, f"{bounty:g}"
    yield ("Who sees the thief when he has just taken it, Skarde and Solveig", None,
           " ".join(f"{sees:g}" for sees in numbers(2, "knows")))
    talks, seconds, far = numbers(3, "caught")
    yield "Skarde stops the thief", talks == 1, f"after {seconds:.0f} seconds, {far:.0f} units away"
    paid, left, asked = numbers(3, "fine")
    yield ("The fine is the bounty, and that is at least what the theft has cost",
           paid == asked >= numbers(6, "theft", "day")[1] and left == 0, f"{paid:g} of {asked:g}")
    purse, missing = numbers(2, "jailed")
    yield "In jail he has no purse", purse == 0 and missing > 0, f"{purse:g}"
    days, = numbers(1, "served")
    yield "He is there for days", 0.9 < days < 8, f"{days:.2f}"
    for title in ("fine", "jail"):
        stolen, purse, missing, bounty, gone, vault = numbers(6, "back", title)
        yield (f"{title}: all that was taken is back in the strongbox, and no more than that",
               stolen > 0 and purse == missing == bounty == gone == 0, f"{stolen:g} taken, {vault:g} in the box")
    yield "The gate has shut itself behind him", numbers(1, "gate") == [1], ""
    yield "Skarde dies and lies there", numbers(8, "guards", "dead")[:2] == [1, 0], ""
    yield "The watchman dies too", numbers(8, "guards", "both dead")[2:4] == [1, 0], ""
    post = session_days.Days().marks[STOPS[0]]["at"]
    for title in ("evening", "next day", "another one"):
        dead, gone, keys, *at = numbers(8, "guards", title)[2:]
        yield (f"{title}: a watchman stands before the office and has the key",
               dead == gone == 0 and keys == 1 and math.dist(at, post) < POST, f"{math.dist(at, post):.0f} units off")
    yield "A day later the body is gone", numbers(8, "guards", "next day")[:2] == [1, 1], ""
    yield "The session reached its end", bool(found.get("done")), ""
    for title, shows in PICTURES.items():
        yield f"LOOK at {title}: {shows}", None, ""


def goes_round(steps):
    """The claim about the round of the guard. steps are (stop or None, seconds) of each look at him, or of each change.
    What he only passes is no stop. How long he stays at the last one nobody has seen."""
    begun = [(stop, next(rows)[1]) for stop, rows in groupby(steps, key=itemgetter(0))]
    ended = [since for _, since in begun[1:]] + [seconds for _, seconds in steps[-1:]]
    stops = [stop for (stop, since), end in zip(begun, ended) if stop is not None and end - since >= STAYS]
    stops = [stop for stop, _ in groupby(stops)]
    return ("Skarde walks from the office to the counter, from there to the street door, and so on",
            set(stops) == set(range(len(STOPS))) and all(b == (a + 1) % len(STOPS) for a, b in zip(stops, stops[1:])),
            f"{stops} out of " + ", ".join(f"{'way' if stop is None else stop} {end - since:.0f} s"
                                           for (stop, since), end in zip(begun, ended)))


def judge(log):
    return journal.report(met(log))


# --- What the simulated game needs for this

class Hold(fake_people.Faction):
    """The law of Whiterun and what it does to a thief."""

    chest = ()

    @native
    def PlayerPayCrimeGold(self, game, goods: "Bool" = True, jail: "Bool" = True):
        """The fine leaves the purse and goes to nobody."""
        fine = min(sum(self.bounty.values()), game.player.items.get(game.gold, 0))
        if fine:
            game.move(game.gold, fine, game.player, None)
        self.bounty = dict.fromkeys(self.bounty, 0)

    @native
    def SendPlayerToJail(self, game, goods: "Bool" = True, real: "Bool" = True):
        self.chest = list(game.player.items.items())
        for item, count in self.chest:
            game.move(item, count, game.player, None)
        game.leave()


class Game(fake_game.Game):
    @native
    def ServeTime(game):
        """A day for each hundred of the bounty, seven at most. Then he has his things back."""
        hold = next(thing for thing in game.names.values() if isinstance(thing, Hold))
        game.jump(24 * max(1, min(7, sum(hold.bounty.values()) // 100)))
        hold.bounty = dict.fromkeys(hold.bounty, 0)
        for item, count in hold.chest:
            game.move(item, count, None, game.player)


class Errands(fake_forms.GlobalVariable):
    """In Skyrim the courier's script keeps this figure."""

    value = property(lambda self: self.courier.waiting)


class Thief(fake_people.Actor):
    """The player. Nobody there notices somebody who sneaks, or who is in the cellar."""

    sneaks = False

    @native
    def StartSneaking(self, game):
        """Whoever sneaks already gets up again."""
        self.sneaks = not self.sneaks
        self.shows(game)

    def arrive(self, game, cell, position):
        super().arrive(game, cell, position)
        self.shows(game)

    def shows(self, game):
        below = self.cell and self.cell.world is None and self.position[2] < DEPTH
        for one in game.living:
            one.watches = not self.sneaks and not below

    @native
    def IsDetectedBy(self, game, other: "Actor") -> "Bool":
        return other.watches and game.near(other) and not other.dead and not other.disabled


class Round:
    """Lets Skarde walk from stop to stop, and talk to somebody with a bounty."""

    name, WAITS, WAY = "Round", (60, 15, 20), 8  # Seconds at each stop, and to the next one

    def __init__(self, game, hold):
        self.guard, self.hold = game.person("Skarde"), hold
        numbers = session_days.plans()
        self.round = [game.names[f"REFR {numbers[name]:06X}"] for name in STOPS]
        self.next, self.at = 0, 0

    def stops(self, game):
        return [("play", game.clocks["play"] + Fraction(1, 2))]

    def live(self, game):
        now = game.clocks["play"]
        if self.guard.dead or game.talk:
            return
        if sum(self.hold.bounty.values()) and game.near(self.guard):
            fake_talk.Talk(game, self.guard)
        elif now >= self.at:
            stop, self.guard.still = self.round[self.next], True  # His own package knows only the first stop
            self.guard.arrive(game, stop.cell, stop.position)
            self.at, self.next = now + self.WAITS[self.next] + self.WAY, (self.next + 1) % len(STOPS)


def prepare(made):
    game = made.game
    hold, errands = (game.names[f"stock {STOCK[name][0]:06X}"] for name in ("Hold", "Errands"))
    game.player.__class__, hold.__class__, errands.__class__ = Thief, Hold, Errands
    errands.courier = next(thing for thing in game.names.values() if isinstance(thing, fake_forms.WICourierScript))
    game.living.append(Round(game, hold))


TEST = live.Test(files, ("SIHeist", "SIPaydayTest", "SIAlone", *branch_plugin.SCRIPTS), (branch_plugin.NAME, NAME),
                 "SkyrimIndustry", "heist,done", judge, 900,
                 simulated=dict(clamp=True, classes=(*fake_people.CLASSES, Game)), prepare=prepare)
