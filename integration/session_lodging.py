"""A room at the inn with the price of the day, none left, and a lodger who sells the bed, with nobody at the keyboard.

    python -B -m integration.live lodging         about seven minutes
    python -B -m integration.rehearse lodging     the same in the simulated game

SILodgingTest writes what the land has reckoned for an evening and then goes to the inns. Hulda has one room left for
18. Two hours later the house is full: a lodger sleeps in the bed for rent, two people wait on their bedrolls. Hulda
has to say so and to take no coin. The lodger gets up once more, walks from the street door up to the bed, sells it for
36 and lies down in the hall. At noon every room is empty. A room rented by day has to outlast a full house and to end
a day later. Then the same at the Bee and Barb. Riverwood's inn has to be as in the stock game.

Its talks begin by themselves: a greeting of the test leads on to the topic of the stock game, so the keeper gives the
answer that a player would get. What a list looks like only the pictures show. The simulated game plays the stock
answers and RentRoomScript from fake_inns.py. It knows neither walls nor what stands in the way.
"""

import math

from integration import assembly, branch_plugin, fake_inns, guests, journal, land, live, lodging, session_days
from integration.build_counter import installed_game
from integration.esp import Form, Script, condition, foreign, numbers
from integration.talk import FLAGS, GOES_ON, answer_fields, branch_fields, topic_fields
from integration.test_plugins import CLOCK, MARKER
from records import headers


PLUGIN = LOG = "SILodgingTest"
NAMES = tuple(inn.name for inn in lodging.INNS)
KEEPERS = "Hulda", "Keerava"
ARRIVALS = (-128, -1060, 74), (-205, -590, 70)  # Just inside the street door of each inn
ELSEWHERE = 0x08AFC4  # Something that stands in the Sleeping Giant Inn
TALKERS = 0x020545, 0x03BE26  # Brynjolf and Maul
UNDERSTAND = 0x0DBA21  # A recorded line, "I understand." or the like
# Where the player stands, and what they look at: the bed for rent and the two bedrolls of each inn. The view of a
# player whom a script turns stays level, so what lies on the floor has to be 300 units away. The kitchen of the Bee is
# not that long
VIEWS = (
    ((115, 285, 324), (-80, 242)), ((-225, -800, 70), (75, -830)), ((-165, 330, 70), (118, 323)),
    ((480, -60, 322), (512, -256)), ((440, -130, 66), (420, -434)), ((545, -630, 66), (337, -694)))
PICTURES = 12
LEADS = 330  # Hulda goes to within 250 units of the bed (WIRentRoomWalkToInnkeeperPackage), and people stop up to 70 before
NEAR, BESIDE = 90, 130  # So far from the middle of a bed somebody may be who lies in it. SIUsher puts them beside it
JUMP = 300  # Units a second. Whoever began anew on the spot in Skyrim walked on with 158 at most


def files(scripts):
    """The finished mod, and the plugin that goes to the inns."""
    mod, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Rooms at two inns as a scarce good. Not part of the mod.", scripts, named=False)
    plugin, stock, number, ours = shop.plugin, shop.stock, shop.number, lodging.names()
    data = installed_game() / "Data"
    rooms = branch_plugin.stock(data, assembly.plan("site.json"), lodging.WANTED)
    arrivals = [Form(plugin.place(plugin.open(rooms[inn.room]), number(), stock(MARKER), at, persistent=True))
                for inn, at in zip(lodging.INNS, ARRIVALS)]
    _, quiet = shop.room("SILodgingTestRoom", 2)
    step = Form(plugin.add(b"GLOB", number(), "SILodgingStep", [(b"FNAM", b"s"), (b"FLTV", numbers("f", 0))]))

    # Two greetings: one that goes on to the topic of a keeper or of a lodger, and a short one before the player's list
    asks, row, first, hello = (Form(plugin.own(number())) for _ in range(4))
    plugin.quest(asks & 0xFFFFFF, "SILodgingAsks", start=True, once=True, priority=95)
    plugin.add(b"DLBR", row & 0xFFFFFF, "SILodgingAsksRoom", branch_fields(asks, first, "at once"))
    plugin.topic(first & 0xFFFFFF, "SILodgingFirst", topic_fields(asks, row))
    for kind, leads in ((1, stock(lodging.TOPIC)), (2, shop.ours(ours["SILodgingSells"]))):
        plugin.answer(first, number(), answer_fields(shares=stock(UNDERSTAND), then=[leads], conditions=[
            condition("GetGlobalValue", step, "==", kind)]), flags=GOES_ON)
    plugin.topic(hello & 0xFFFFFF, "SILodgingHello", topic_fields(asks, kind="greeting"))
    plugin.answer(hello, number(), answer_fields(shares=stock(UNDERSTAND), conditions=[
        condition("GetGlobalValue", step, "==", 3)]), flags=FLAGS["random"])

    stands, sees = zip(*VIEWS)
    shop.quest("SILodgingTestQuest", Script("SILodgingTest", dict(
        Lodging=form("SILodgingQuest"), Clock=form("SIFabricClock"), Porter=form("SIPorterQuest"), Step=step,
        Arrivals=arrivals, Elsewhere=form(ELSEWHERE), Hosts=[form(inn.placed) for inn in lodging.INNS],
        Talkers=[form(who) for who in TALKERS],
        Seats=[Form(shop.ours(ours[f"{'Seat' if i else 'Roll'}{i}{name}"])) for name in NAMES for i in range(3)],
        Quiet=quiet, **{key: [float(place[k]) for place in stands] for k, key in enumerate(("Xs", "Ys", "Zs"))},
        **{key: [float(place[k]) for place in sees] for k, key in enumerate(("Easts", "Norths"))},
        **{name: form(CLOCK[name]) for name in ("GameHour", "TimeScale")})))
    known = headers(data / branch_plugin.MASTER, foreign(plugin.records.values()))
    return {**mod, **shop.finish(scripts, kinds={form: kind for form, (kind, _) in known.items()}, master=contents)}


# --- What has come of it

def met(log):
    """Yields (what was checked, whether it held, detail). None in place of an answer asks somebody to look."""
    told = journal.told(log, "lodging")

    def one(name, *key):
        """The words of the first line that begins like this, as numbers where they are some."""
        row = next((row[len(key):] for row in told.get(name, ()) if row[:len(key)] == list(key)), [])
        return [float(word) if word.replace(".", "").replace("-", "").isdecimal() else word for word in row]

    row = one("elsewhere")
    yield "The inn of Riverwood has a room for ten, as in the stock game", row == [10, 1], row
    wanted = [[18, 1], [10, 0], [22, 3], [10, 0]]
    rows = [[float(word) for word in row] for row in told.get("enter", [])]
    yield ("Within three seconds of coming in, price and rooms are those of this inn",
           [row[2:] for row in rows] == wanted and all(row[1] < 3 for row in rows), rows)
    rows = told.get("list", [])
    yield "The keeper talks to the player each time a list is photographed", len(rows) == 5 and all(
        row[1] == "1" for row in rows), rows
    yield ("LOOK: Hulda's list says (18 gold), then (none left tonight), then (22 gold). Keerava's says (none left "
           "tonight), then (12 gold)", None, "")
    # Tries, how often turned away, coin gone, coin that the speaker got, Variable09, whose bed
    for name, who in (("full", "Hulda"), ("bee", "Keerava")):
        row = one("ask", name)
        yield f"{who} says that none is left, takes no coin and lets nothing", row[1:] == [1, 0, 0, 0, 3], row
    for i, name in enumerate(NAMES):
        row = one("bed", str(i))
        yield (f"{name}: a lodger sleeps in the bed for rent when the player comes in",
               len(row) == 2 and row[0] < BESIDE and row[1] == 3, row)
        row = one("climb", str(i))
        yield (f"{name}: they walk from the street door up to the bed and lie down", len(row) == 4 and row[0] > 400
               and row[1] < NEAR and row[2] == 3, row)
        rows = [one("hall", str(i), "3", str(k)) for k in (1, 2)]
        yield (f"{name}: two people without a bed sit on their bedrolls in the hall",
               all(len(row) == 5 and row[1] < 40 and row[2] == 3 and row[4] == 0 for row in rows), rows)
    row = one("refused")
    yield "The bed is refused to the player, and the lodger sleeps on", row == [0, 3], row
    row = one("ask", "buy")
    yield "The lodger sells the bed for 36, which go into their pocket", row[1:] == [0, 36, 36, 0, 1], row
    row = one("down")
    yield "They get up and lie down on the bedroll in the hall", len(row) == 4 and row[0] < NEAR and row[1] == 3, row
    rows = [[float(word) for word in row] for row in told.get("goes", [])]
    steps = [math.dist(there[1:4], here[1:4]) / (there[0] - here[0]) for here, there in zip(rows, rows[1:])]
    yield "They go there on foot, also if they lose the way and have to begin anew", bool(rows) and max(
        steps, default=0) < JUMP, f"{max(steps, default=0):.0f} units a second at most, last seen {rows[-1:]}"
    yield "The books know at once that the player has the last bed", row[3:] == [510], row[3:]
    rows = [one("hall", "0", "0", str(k)) for k in (1, 2)]
    yield ("From eleven on those without a bed lie there", all(
        len(row) == 5 and row[1] < NEAR and row[3] == 3 for row in rows), rows)
    row = one("rest", "noon")
    yield ("At noon they are gone with bedrolls and coin, and the bed is the keeper's again", row == [0, 0, 0, 2], row)
    row = one("ask", "rent")
    yield "By day the stock answer comes, takes our 22 and gives the bed", row[1:] == [0, 22, 0, 1, 1], row
    row = one("leads")
    yield "Hulda goes ahead and stops where the stock game lets her stop", len(row) == 2 and row[1] <= LEADS, row
    row = one("booked")
    yield "The rent is in the books once tonight's beds have been counted", row == [22, 0], row
    # Whose bed, who has it, the lodger, Variable09
    for when, wanted, claim in (
            ("day", [2, 0, 0, 0], "By day with every room free it is the keeper's"),
            ("mine", [1, 2, 0, 1], "Rented, it is the player's"),
            ("kept", [1, 2, 0, 1], "A full house does not take it away, and no lodger comes for it"),
            ("next", [3, 1, 1, 0], "A day later the stock script has ended the rent, and a lodger has the bed")):
        row = one("owner", when)[1:]
        yield claim, row == wanted, row
    row = one("done")
    yield f"The session reached its end with {PICTURES} pictures", row == [PICTURES], row
    yield ("LOOK: somebody lies in the bed for rent of both inns. People sit on bedrolls with a sack beside them, and "
           "later they lie there. Nobody is in a wall, in the air or in somebody else, and one can pass", None, "")


def judge(log):
    return journal.report(met(log))


TEST = live.Test(
    files, tuple(dict.fromkeys((
        PLUGIN, "SIAlone", *lodging.SCRIPTS, *guests.SCRIPTS, *land.SCRIPTS, *branch_plugin.SCRIPTS))),
    (branch_plugin.NAME, f"{PLUGIN}.esp"), LOG, "lodging,done", judge, 900, simulated=dict(clamp=True),
    prepare=fake_inns.open_inns)
