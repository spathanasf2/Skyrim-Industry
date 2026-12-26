"""A day and a night in the bank's house, in a new game and with nobody at the keyboard.

    python -B -m integration.live house         about nine minutes
    python -B -m integration.rehearse house     the same in the simulated game

Everybody follows his own day, and SIHouseTest only watches. At six Ketil comes from the smithy to the counter, at seven
Sigga leaves for the inn, and Skarde goes his round. At midnight Solveig walks to her bed. At five Severio is at home on
his farm, after a day in the fields and an evening in town. Somebody empties the strongbox. Two days later Brokk waits
before the closed door, and at eight he, Sigga and Solveig come to work. The rest is the house itself: doors and locks,
compass, signs, light, and the way down to the strongroom.

No script knows what the crosshair holds. crosshair.py reads it from the pictures. It goes through bars, so the
strongbox stands further behind them than a hand reaches.

What is not asked here: tour shows every object, heist the law, days the whole story of a robbery, moved and siege the
games that began with an earlier release.
"""

from math import dist

from integration import assembly, crosshair, esp, fake_people, journal, live, session_days, session_heist
from integration.branch_plugin import NAME, SCRIPTS
from integration.test_plugins import CLOCK, KINDS
from integration.vm import native


PLUGIN = "SIHouseTest.esp"
PEOPLE = "Solveig", "Sigga", "Brokk", "Ketil", "Skarde"  # In the order of the script
# What the script needs, by its name in the mod or by its number in the stock game
OURS = {"Branch": "SIBranchQuest", "Mover": "SIHouseQuest", "Owners": "SIBankers", "MapMark": "BankPlace",
        "StreetDoor": session_days.STREET_DOOR, "WayDown": "WayDown", "WayUp": "WayUp"}
STOCK = {"Post": (0x01DB52, b"REFR"), "Gold": (0x00000F, b"MISC"), "GameHour": (CLOCK["GameHour"], b"GLOB"),
         "TimeScale": (CLOCK["TimeScale"], b"GLOB"), "Nimriel": (0x02C928, b"ACHR")}
PLAN = assembly.plan("house.json")
ROWS = {row["name"]: row for row in (*PLAN["inside"], *PLAN["farm"], *assembly.plan("people.json")["markers"])}
AT_THE_DOOR, HALL = (23470, -7392, -3262, 20), (8, 60, 60, 300)
# In first person the eyes are this high above the feet, measured in live pictures. The strongbox reaches from 57 to 85
# above the floor, and the gate has a bar across at 75. So somebody of this size looks over that bar right at the box
EYES, SIZE, BOX = 120.5, 0.66, (76, 84)
CELLAR, REACH = ROWS["WayUp"]["at"][2], 180  # Its floor, and how far a hand reaches (fActivatePickLength of the game)
GATE, CLOSE, OPENED = (f"crosshair {where}" for where in (
    "on the gate", "between the bars of the gate", "on the strongbox"))
# Where the player stands and which way he looks, in the order of the story, and what has to be seen from there
STOPS = {
    "the house from the road": ((21900, -7584, -3550, 68), "gable, banners, and a sign beside the street"),
    "the house from the market": ((25097, -7875, -3387, 305), "a sign on a post, with a lantern"),
    "the door by day": (AT_THE_DOOR, "the sign in the gable, two lanterns, the opening hours right of the door"),
    "inside from the door": ((-186, -354, 66, 0), "both counters, a room behind them, and no trace of the coin"),
    "the counter": ((-300, 60, 60, 350), "Solveig behind the open account book"),
    "the back room": ((-120, 262, 69, 345), "a shelf, a chair, banners, and no trace of the cage"),
    "the office": ((110, 556, 69, 145), "a trapdoor in the floor, before a table and a rug"),
    "the cellar": ((272, 372, CELLAR + 2, 222), "a dark room, a gate in bars, and behind it the strongbox"),
    GATE: ((124, 283, CELLAR + 2, 180), "the lock of the gate"),
    CLOSE: ((126, 283, CELLAR + 2, 180), "the strongbox far behind the bars"),
    OPENED: ((126, 10, CELLAR + 2, 180), "the strongbox under the crosshair, and red words"),
    "the hall in the evening": (HALL, "Skarde on his round, Sigga on her bench"),
    "Severio at the farm": ((-60, 0, 68, 90), "the room in which he lives with Nimriel, and nothing new but a chest"),
    "the door at night": (AT_THE_DOOR, "sign, door and steps can be seen in the light of the lanterns"),
    "the hall at night": (HALL, "nobody but Skarde and Solveig"),
    "Solveig in her bed": ((-500, 470, 69, 205), "a candle burns beside her"),
    "the door before eight": (AT_THE_DOOR, "Brokk waits there"),
    "the hall in the morning": (HALL, "nobody at the counter yet")}
ALSO = {"Ketil at the counter": "he stands before Solveig, and Skarde is on his round",
        "everybody at work": "Brokk before the counter, Solveig behind it, Sigga on her bench",
        "the open strongbox": "the window of the box"}
SLACK, STOREY = 40, 200  # Units. The player settles on the floor, but on the right one
PUSHED = 100  # But out in the street others come out behind him, and beside the trapdoor its lid is in his way
LOOKS = 5  # At Severio, by somebody who has come to the farm at night
PACE = 30  # How much faster than real time the clock runs while SIHouseTest watches people
DARK = 25  # The light at the door of the first bank was 30, and nobody could complain about that
AT = {"VisitorSpot": 170, "BenchSpot": 200, "ClerkSpot": 200, "BedSpot": 150, "BankDoorMark": 320}  # How near is there
COUNTER = ROWS["CounterW1"]["at"][1]  # Whoever is north of it stands behind the counters


def files(scripts):
    """The finished mod, and the plugin that watches its people."""
    mod, contents, shop, form = session_days.beside(
        PLUGIN, "Watches the people of the bank. Not part of the mod.", scripts)
    room, away = shop.room("SIHouseTestRoom", 2)
    loot = shop.put(room, shop.crate("SIHouseTestBox"), (128, 128, 0))
    columns = zip(*(at for at, _ in STOPS.values()))
    shop.quest("SIHouseTestQuest", esp.Script("SIHouseTest", {
        **{name: form(what) for name, what in OURS.items()},
        **{name: form(number) for name, (number, _) in STOCK.items()}, "Away": away, "Loot": loot,
        "People": list(map(form, PEOPLE)), "Titles": list(STOPS),
        **{name: list(map(float, column)) for name, column in zip(("Xs", "Ys", "Zs", "Headings"), columns)}}))
    return {**mod, **shop.finish(scripts, kinds={**KINDS, **dict(STOCK.values())}, master=contents)}


def sees(folder):
    """What the crosshair held on the pictures with that title."""
    for path in sorted(folder.glob("*crosshair*.png")):
        try:
            yield f"house,crosshair,{path.stem.split('-', 1)[1].replace('-', ' ')},{crosshair.held(path)}"
        except ValueError as error:
            print(error)


# --- What has come of it

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    found = journal.told(log, "house")

    def numbers(name, title=None):
        """The figures of the first such line, or of the first one with that title."""
        for row in found.get(name, []):
            if title is None or row[0] == title.lower():
                return [float(value) for value in row[title is not None:]]
        return [-1.0] * 9

    def words(values):
        return " ".join(f"{value:g}" for value in values)

    yield from session_days.town_books(log)
    repairs, done = numbers("mover")[:2]
    yield "The bank is in its house from the start", done == 1 and repairs in (0, 32), f"{repairs:g}"
    yield "The house stands, without a ruin and without a sheet in the arch", numbers("stands") == [0, 1, 1, 1], ""
    yield "Nobody knows the bank before he comes near", numbers("compass", "before") == [0, 0], ""
    yield "Then it is on the map, and one can travel to it", numbers("compass", "after") == [1, 1], ""
    for title, shut, times in (("day", 0, (10.9, 11.2)), ("night", 1, (23.8, 24)), ("before eight", 1, (7.74, 7.9)),
                               ("opening time", 0, (7.88, 8.02))):
        hour, *locks = numbers("door", title)[:3]
        yield (f"{title}: the street door is {'locked' if shut else 'open'} from both sides",
               locks == [shut] * 2 and times[0] <= hour <= times[1], f"{words(locks)} at {hour:.2f}")
    yield "How strong the lock of the door is, outside and inside", None, words(numbers("door", "night")[3:5])
    for way, inside, there in (("in", 1, ROWS["HouseDoor"]), ("out", 0, PLAN["street door"]),
                               ("in the morning", 1, ROWS["HouseDoor"])):
        room, x, y, z, tries, trespasses = numbers("use", way)[:6]
        yield (f"The door leads {way}, to the right place, and he is welcome",
               (room, trespasses) == (inside, 0)
               and dist((x, y, z), there["arrive"][0]) < (SLACK if inside else PUSHED),
               f"{words((x, y, z))} after {tries:g} tries")
    stood = {row[0]: list(map(float, row[1:])) for row in found.get("stop", [])}
    lost = [f"{title}: {words(stood.get(title.lower(), []))}" for title, (at, _) in STOPS.items()
            if title.lower() not in stood or dist(stood[title.lower()][:2], at[:2]) > SLACK
            or abs(stood[title.lower()][2] - at[2]) > STOREY]
    yield f"The player can stand at all {len(STOPS)} places", not lost, "; ".join(lost)
    headings = {title: stood[title.lower()][4] for title in STOPS if len(stood.get(title.lower(), [])) > 4}
    turned = [f"{title}: {heading:.0f}" for title, heading in headings.items()
              if abs((heading - STOPS[title][0][3] + 180) % 360 - 180) > 5]
    yield "And he looks the way he should", bool(headings) and not turned, "; ".join(turned)
    light = {title: stood.get(title.lower(), [0] * 4)[3] for title in STOPS}
    customers = "inside from the door", "the counter"
    yield ("Where customers go it is not dark", all(light[title] >= DARK for title in customers),
           ", ".join(f"{title} {light[title]:.0f}" for title in customers))
    yield "Light elsewhere", None, ", ".join(f"{title} {light[title]:.0f}" for title in (
        "the back room", "the office", "the cellar", GATE, OPENED, "Solveig in her bed", "the door at night"))
    paid, drawn, account, books, box = numbers("business")[:5]
    yield ("300 go in, 100 come back, and books and strongbox agree", (paid, drawn, account) == (300, 100, 200)
           and books == box > 0, words((paid, drawn, account, books, box)))
    yield "The strongroom is locked for adepts", numbers("gate", "at first")[:3] == [1, 3, 50], ""
    yield "Unlocked, it opens", numbers("gate", "left open")[0] == 0 and numbers("gate", "left open")[1] in (1, 2), ""
    yield "Left open, it shuts and locks itself after the visitor", numbers("gate", "later")[:2] == [1, 3], ""
    yield "The trapdoor is locked for adepts, and so is the ladder", numbers("hatch", "at first")[:3] == [1, 1, 50], ""
    for way, there in (("down", "WayUp"), ("up", "WayDown"), ("down again", "WayUp"), ("up again", "WayDown")):
        room, x, y, z, tries = numbers("climb", way)[:5]
        yield (f"{way}: the {'trapdoor' if there == 'WayUp' else 'ladder'} leads to the right place",
               room == 1 and dist((x, y, z), ROWS[there]["arrive"][0]) < (SLACK if there == "WayUp" else PUSHED),
               f"{words((x, y, z))} after {tries:g} tries")
    yield "Unlocked from above, the way is open from below", numbers("hatch", "left open")[:2] == [0, 0], ""
    yield "After the visit both are locked again", numbers("hatch", "later")[:2] == [1, 1], ""
    hour, *locks = numbers("door", "closed above him")[:3]
    yield ("The bank had closed when he came up", locks == [1, 1] and 20.2 <= hour <= 20.9,
           f"{words(locks)} at {hour:.2f}")
    yield from bars({row[0]: row[1] for row in found.get("crosshair", [])})
    yield "Whoever stands before the strongbox opens it", numbers("opens")[0] == 1, ""
    yield from ways(found.get("walk", []))
    state, beside, *spot = numbers("sleeps")[:4]
    yield ("Solveig, once somebody stands beside her bed", None,
           "sleeps on" if beside == 3 else f"gets up, her state is {beside:g}")
    looks = [(row[0], *map(float, row[1:])) for row in found.get("owner", [])]
    day, alone, seen = ([look for look in looks if look[0] == when] for when in ("by day", "alone", "seen"))
    yield ("By day Severio is out, so he has to come home through his locked door",
           any(home == 0 for _, _, _, home, *_ in day), "; ".join(words(look[3:7]) for look in day))
    yield "And he has the key to it", bool(looks) and all(keys == 1 for _, _, keys, *_ in looks), ""
    yield ("At five in the morning he is at home", bool(alone) and alone[0][3] == 1,
           "; ".join(words(look[3:7]) for look in alone))
    # Twice the game ended after the first of these looks, while he lay in a new bed of his own
    yield ("Whoever visits him then finds him, and the game goes on", len(seen) == LOOKS and all(
        home == 1 for _, _, _, home, *_ in seen), f"{len(seen)} looks" + "".join(
        f", he is in state {look[1]:g} at {words(look[4:6])}, Nimriel in {words(look[7:10])}" for look in seen[:1]))
    yield "The session reached its end", found.get("done") == [["2"]], ""
    for title, shows in {**{title: shows for title, (_, shows) in STOPS.items() if shows}, **ALSO}.items():
        yield f"LOOK at {title}: {shows}", None, ""


def bars(held):
    """The claims about what the crosshair holds. Without pictures they stay open, as in every rehearsal."""
    if not held:
        yield "What the crosshair holds", None, "only the pictures of the running game show it"
        return
    yield "The crosshair holds the locked gate", held.get(GATE) == "white", held.get(GATE)
    yield "Once the gate is open, it holds the strongbox", held.get(OPENED) == "red", held.get(OPENED)
    yield "From before the bars nobody reaches it", held.get(CLOSE) in ("white", "nothing"), held.get(CLOSE)


def ways(rows):
    """The claims about the ways that people went. Each row has a title, the hour, whether Solveig sleeps, and for each
    of PEOPLE whether he is in the house, and where."""
    seen = [(row[0], *map(float, row[1:])) for row in rows]

    def way(title, who):
        at = 3 + 3 * PEOPLE.index(who)
        return [(row[1], row[at], row[at + 1:at + 3]) for row in seen if row[0] == title]

    def there(step, mark, inside=1):
        return (step[1] == inside and dist(step[2], ROWS[mark]["at"][:2]) < AT[mark]
                and (mark == "BedSpot") == (step[2][0] < session_heist.BEDROOM))

    def goes(claim, title, who, start, goal, inside=1):
        """Begins at one mark, or else anywhere inside or outside of the house, and is at the other one later."""
        steps = way(title, who)
        begins = bool(steps) and (there(steps[0], start, inside) if start else steps[0][1] == inside)
        after = next((step[0] for step in steps if there(step, goal)), None)
        last = f"at {after:.2f}" if after else f"at the end he is {'in' if steps and steps[-1][1] else 'out'}side" + (
            f" at {steps[-1][2][0]:.0f} {steps[-1][2][1]:.0f}" if steps else "")
        return claim, begins and after is not None, last + ("" if begins else ", and he did not begin where he should")

    yield goes("At six Ketil comes from the smithy to the counter", "evening", "Ketil", None, "VisitorSpot",
               inside=0)
    steps = way("evening", "Sigga")
    left = next((hour for hour, inside, _ in steps if not inside), None)
    yield ("At seven Sigga gets up from her bench and leaves", bool(steps) and there(steps[0], "BenchSpot")
           and not steps[-1][1] and left > 18.98, f"at {left:.2f}" if left else "she stays")
    steps = way("evening", "Solveig")
    yield ("Solveig stays behind the counter", bool(steps) and all(
        inside and at[1] > COUNTER for _, inside, at in steps), f"{len(steps)} looks")
    yield session_heist.goes_round(
        [(next((i for i, mark in enumerate(session_heist.STOPS) if dist(at, ROWS[mark]["at"][:2]) < 100), None),
          3600 * hour / PACE) for hour, _, at in way("evening", "Skarde")])
    yield goes("At midnight Solveig walks to her bed", "night", "Solveig", None, "BedSpot")
    asleep = [row[1] for row in seen if row[0] == "night" and row[2] >= 3]  # 4 is somebody who wakes up
    yield "And there she sleeps", bool(asleep), f"at {asleep[0]:.2f}" if asleep else "she never slept"
    yield goes("Brokk waits before the closed door, and at eight he comes to the counter", "morning", "Brokk",
               "BankDoorMark", "VisitorSpot", inside=0)
    yield goes("Sigga comes from the inn to her bench", "morning", "Sigga", None, "BenchSpot", inside=0)
    yield goes("Solveig gets up and walks to the counter", "morning", "Solveig", "BedSpot", "ClerkSpot")


def judge(log):
    return journal.report(met(log))


# --- What the simulated game needs for this

class Visitor(fake_people.Actor):
    """The player."""

    scale = 1.0

    @native
    def GetLightLevel(self, game) -> "Float":
        """Nobody here knows where it is dark."""
        return 50.0

    @native
    def SetScale(self, game, scale: "Float"):
        self.scale = scale


def prepare(made):
    """Skarde's round, as in session_heist.py. His own package knows only the first stop here."""
    made.game.player.__class__ = Visitor
    made.game.living.append(session_heist.Round(made.game, made.game.names["stock 0267EA"]))


TEST = live.Test(files, ("SIHouseTest", "SIPaydayTest", "SIAlone", *SCRIPTS), (NAME, PLUGIN), "SkyrimIndustry",
                 "house,done", judge, 900, simulated=dict(clamp=True), prepare=prepare, sees=sees)
