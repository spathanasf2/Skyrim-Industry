"""Pay in person at both farms before Whiterun, in the finished mod with the real land, with nobody at the keyboard.

    python -B -m integration.live payday         about seventeen minutes
    python -B -m integration.rehearse payday     the same in the simulated game

SIPaydayLineTest gives both farms hands and coin, because the land may have few of both there. On the next evening they
count out what they owe. The next morning whoever pays at Chillfurrow sets out for the bank, has the coin at nine and
comes home. Only the first and the last part of the way and the one through the town are played, because the whole of it
takes nine minutes. At six the hands are paid there, a little later those of Pelagia. After half of them the test takes
the bag from beside the desk, the player dies and loads, and the others get nothing. That evening it looks who is at the
Bannered Mare. A week later it kills whoever pays at Chillfurrow with the bag in the pocket, takes twenty coins from the
body, and nobody comes to the desk.

The sums are those of the books on that day, so the judge compares what lies in pockets with what the script was told.

In a new game the Companions fight a giant near Pelagia Farm as soon as somebody comes there. The hands and whoever pays
have to come all the same.

The simulated game plays two faults that Skyrim showed on 27 December 2026. The first coin that a script puts into
Wilmuth's pocket in the bank is lost. And Severio passes that fight on his way to the desk.
"""

from math import dist
from statistics import median

from integration import branch_plugin, fake_payday, guests, journal, land, live, payday, session_days  # noqa: F401
from integration.assembly import plan
from integration.build_counter import installed_game
from integration.esp import Script, foreign
from integration.test_plugins import CLOCK
from records import headers


PLUGIN = LOG = "SIPaydayLineTest"
COURIER, INN, GATE, HOLD = 0x039FB7, 0x016072, 0x0E732C, 0x0267EA  # The inn: something that stands in the Bannered Mare
PICTURES = 9
FARMS = "Chillfurrow", "Pelagia"
PER_HEAD, TIME = 9, 90  # Seconds: for one hand-over, and until everybody stands in the line
WHY = "nobody broke it off", "nobody came to pay", "the coin was gone"  # SIPayline.Ended
OWN = {"09CCDA": 8, "02C927": 3}  # Coins of their own in the simulated game. Wilmuth had eight in Skyrim
GIANT, FIGHT, LAND = 0x0C97D2, (21321, -16648), 0x000D74  # Where he was in the save of that session, and in which cell
WORKS = 20260, -15910, -4505  # Severio's field


def as_seen(world):
    """What the simulated game does wrong on purpose, because Skyrim did."""
    wilmuth, severio = (world.forms["skyrim.esm", int(number, 16)] for number in OWN)
    for who, coins in zip((wilmuth, severio), OWN.values()):
        world.game.move(world.game.gold, coins, None, who)
    land_ = world.forms["skyrim.esm", LAND]
    severio.cell, severio.position = land_, WORKS
    wilmuth.loses, severio.fight = 1, (land_, FIGHT)


def files(scripts, pictures=True):
    """The finished mod and the plugin with the test."""
    whole, contents, shop, form = session_days.beside(
        f"{PLUGIN}.esp", "Plays the payday of two farms. Not part of the mod.", scripts, pictures, named=False)
    _, quiet = shop.room("SIPaydayTestRoom", 2)
    shop.quest(f"{PLUGIN}Quest", Script(PLUGIN, dict(
        Books=form("SIFabricBooks"), Farms=[form(f"SIPayday{name}") for name in FARMS],
        Lines=[form(f"SIPayline{name}") for name in FARMS], Gold=form(0xF),
        Hold=form(HOLD), Fetches=form("SIPackFetch"), Pays=[form(f"SIPackPays{name}") for name in FARMS], Gate=form(GATE), Inn=form(INN), Quiet=quiet,
        Courier=form(COURIER), Giant=form(GIANT), Mug=form("SIMug"), GameHour=form(CLOCK["GameHour"]), TimeScale=form(CLOCK["TimeScale"]))))
    known = headers(installed_game() / "Data" / branch_plugin.MASTER, foreign(shop.plugin.records.values()))
    return {**whole, **shop.finish(scripts, kinds={n: kind for n, (kind, _) in known.items()}, master=contents)}


def claims(log):
    """Yields (claim, whether it holds or None for a remark, detail)."""
    said = journal.told(log, "payday")

    def rows(word, first=None):
        found = [[float(value) for value in row] for row in said.get(word, ())]
        return found if first is None else [row[1:] for row in found if row[0] == first]

    def one(word, first=None):
        return next(iter(rows(word, first)), None)

    def say(row, *wanted):
        """Some figures of a row in words, or that it is missing."""
        return " ".join(f"{row[i]:.{digits}f}{unit}" for i, digits, unit in wanted) if row else "no such line"

    eve = one("eve") or [0, 0, 0]
    yield "The evening came on which both farms count out their coin", min(eve[1:]) > 0, str(eve)

    # The bag
    out, way, bank, fetched, leaves, home = map(one, ("out", "way", "bank", "fetched", "leaves", "home"))
    yield "At half past seven whoever pays at Chillfurrow sets out for the bank", bool(out) and out[0] == 1, str(out)
    yield "    and is on the way 20 seconds later", bool(way) and way[0] > 700, say(way, (0, 0, " units"))
    yield "From the gate they get to the counter in the bank", bool(bank) and bank[0] == 1, say(
        bank, (1, 0, " s, at"), (2, 2, ""))
    yield ("    with nothing but their own coin until nine", bool(bank and out) and bank[3] == out[3],
           say(bank, (3, 0, " coins")))
    # Their own coin lies in the same pocket. If the bag had to be put there again, it may be among those of the bag
    yield ("At nine they have exactly what the books have counted out", bool(fetched) and fetched[0] == 3 and
           fetched[2] >= 9 and fetched[3] >= fetched[4] == eve[1], str(fetched))
    yield "    at the counter", bool(fetched) and fetched[1] < 400, say(fetched, (1, 0, " units away"))
    yield ("NOTE: coins that were missing in the pocket and had to be put there again, in the bank and until they were home",
           None, f"{say(fetched, (5, 0, ''))}, {say(home, (4, 0, ''))}")
    yield ("NOTE: place, seconds, coin in the pocket, coin in the note, coin in the till, put there again, how often loaded",
           None, "; ".join(",".join(f"{value:g}" for value in row) for row in rows("pocket")))
    yield "Then they leave the bank", bool(leaves) and (leaves[0] > 300 or leaves[1] == 0), str(leaves)
    yield ("They come home with all of it and are at their own work before eleven", bool(home) and home[0] == 1 and
           home[2] < 11 and home[3] >= eve[1], str(home))

    # The lines
    grab, life = one("grab"), one("life")
    for farm, name in enumerate(FARMS):
        called, come, stands = one("called", farm), one("come", farm), rows("stands", farm)
        served, got = one("served", farm), rows("got", farm)
        many, where = int(called[0]) if called else 0, rows("payer", farm)
        yield f"{name}: the hands are called, and there are at least four", many >= 4, str(called)
        if not come or not stands:
            yield f"{name}: the payday was played", False, ""
            continue
        yield (f"{name}: all of them stand in their places within {TIME} s", come[0] == many and come[1] <= TIME or (
            None if farm else False), f"{come[0]:.0f} of {many} after {come[1]:.0f} s, at {come[3]:.2f}")
        # The distance to the desk, whether the game names our package, loaded, in a house, in a fight, dead, where, the
        # coin in the pocket and in the note, which way they look, whether they sit, and how often they had to be helped
        yield (f"{name}: whoever pays stands at the desk", come[2] == 1,
               "" if come[2] == 1 else "; ".join(",".join(f"{value:.0f}" for value in row) for row in where))
        fight = rows("fight", farm)
        yield (f"NOTE: {name}: helped on the spot, and by coming from the fields. Does the giant fight, is he dead, and how "
               "far is he from whoever pays", None, f"{where[-1][-1] % 100:.0f}, {where[-1][-1] // 100:.0f}; " + "; ".join(
                   ",".join(f"{value:.0f}" for value in row) for row in fight) if where and fight else "")
        why = int(served[4]) if served else -1
        yield (f"{name}: nothing breaks the line off", why == 0, WHY[why] if why >= 0 else "no such line")
        close = min((dist(a[1:3], b[1:3]) for i, a in enumerate(stands) for b in stands[:i]), default=0)
        yield f"{name}: nobody stands inside another", close > 30 or None if farm else close > 30, f"{close:.0f} apart"
        spots = plan("payday.json")["farms"][farm]["places"]
        off = [round(abs((row[3] - spot[3] + 180) % 360 - 180)) for row, spot in zip(stands, spots)]
        yield (f"{name}: most of them look towards the desk", sum(turn <= 50 for turn in off) * 4 >= 3 * len(off)
               if not farm else None, f"degrees off: {off}")
        turns = rows("turn", farm)
        gaps = [b[1] - a[1] for a, b in zip(turns, turns[1:])]
        yield (f"{name}: one after the other, in no more than {PER_HEAD} s each", median(gaps) <= PER_HEAD if gaps else
               None if farm else False, ", ".join(f"{gap:.1f}" for gap in gaps))
        yield (f"{name}: the game accepts the gestures for giving and taking",
               bool(served) and served[2] == served[3] > 0, say(served, (2, 0, " of"), (3, 0, "")))
        due = sorted(row[5] for row in stands)
        if farm == 0:
            yield (f"{name}: everybody has exactly what the books say, and it lies in the pocket",
                   bool(got) and sorted(row[2] for row in got) == due and all(
                       row[1] == 2 and row[3] == 0 and row[4] >= row[2] for row in got), str([row[2] for row in got]))
        else:
            paid, not_ = [row for row in got if row[1] == 2], [row for row in got if row[1] == 3]
            yield (f"{name}: some were paid before the theft, and nobody after it", bool(grab) and len(paid) == grab[0]
                   and len(not_) == many - len(paid) > 0 and not any(row[2] for row in not_),
                   str([row[1:4] for row in got]))
            yield (f"{name}: the unpaid stay around the desk", bool(not_) and all(
                row[5] == 2 and row[6] < 700 for row in not_), str([round(row[6]) for row in not_]))
    yield ("Whoever takes the bag has all that was in it, and it is gone from the barrel", bool(grab) and
           grab[2] == grab[1] > 0 and grab[4] == 111, str(grab))
    yield "    and a bounty of half of it", bool(grab) and grab[3] == grab[1] // 2, str(grab)
    yield ("A save, a death and a load in the middle change nothing", bool(life and grab) and life == [1, grab[2]],
           str(life))

    # The books
    books = {int(row[0]): row[1:] for row in rows("books")}
    if len(books) == 2 and grab:
        given = [sum(row[2] for row in rows("got", farm)) for farm in (0, 1)]
        yield ("The books have written down what went from hand to hand", [books[farm][0] for farm in (0, 1)] == given,
               f"{[books[farm][0] for farm in (0, 1)]}, {given}")
        yield "    and the theft", [books[farm][1] for farm in (0, 1)] == [0, grab[2]], str(books)
        yield "At Chillfurrow all are paid, at Pelagia not", books[0][2] == 2 and books[1][2] < 2, str(books)
        yield ("Nothing of the bag is left in a pocket", all(row[3] <= 30 and row[4] == -1 for row in books.values()),
               str(books))
    else:
        yield "The books were seen after the evening, and somebody took the bag before", False, f"{books}, {grab}"
    yield "The books have no coin of the player's", one("visitor") == [0], str(one("visitor"))
    later, price = rows("later"), (one("mug") or [0])[0]
    rich, poor = ([row for row in later if row[2] == told and (row[4] >= price) == has] for told, has in (
        (2, True), (3, False)))
    # Without the first of these two the second one says nothing: from the farms it is a long way
    for claim, part, there in (("Somebody who was paid and has a mug's price is at the Mare", rich, True),
                               ("Whoever got nothing and has less than that is not there", poor, False)):
        yield claim, bool(part) and any(row[3] for row in part) == there, (
            f"{sum(row[3] for row in part):.0f} of {len(part)}")

    # The body
    again, dead, body = one("again"), one("dead"), one("body")
    yield ("A week later the bag is in the pocket again", bool(again) and again[1] >= again[2] == again[0] > 0,
           str(again))
    yield ("It stays with the body, and nobody stands before it", bool(dead and again) and
           dead[0] == again[0] - 20 and dead[2:] == [0, 6], str(dead))
    yield ("The books know of the twenty coins, and in the evening somebody takes the rest", bool(body) and
           body[0] <= 30 and body[1:] == [20, 0, 1], str(body))
    yield ("LOOK: does it look like a payday, is dusk too dark, does the bag lie on the barrel, do they stand in the "
           "bushes?", None, f"{PICTURES} pictures")


def judge(log):
    return journal.report(claims(log))


TEST = live.Test(
    files, tuple(dict.fromkeys((PLUGIN, "SIAlone", *payday.SCRIPTS, *guests.SCRIPTS, *land.SCRIPTS,
                                *branch_plugin.SCRIPTS))),
    (branch_plugin.NAME, f"{PLUGIN}.esp"), LOG, "payday,done", judge, 1500, simulated=dict(clamp=True),
    prepare=as_seen)
