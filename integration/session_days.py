"""A robbery in the finished mod, from the evening before to the day on which all is as before.

    python -m integration.live days        a quarter of an hour in the running game
    python -m integration.rehearse days    the same in the simulated game

SIDays moves the clock, goes where there is something to see and buys in the ordinary windows. It writes down what it
finds and asks for twenty pictures. judge() repeats the town's journal in branch.py up to each stop and compares

    pockets and boxes   with the coin and the goods that everybody should have at this hour,
    the books           with the state and the prices of the reference,
    people              with their days in people.json: what they do now, and whether they are where that leads,
    windows             with the price that today's shortage makes of what a thing is worth.

Nobody presses a key. A test copy of the barter window buys by itself, see robot.py. What a window lists and how people
look only the pictures show. Somebody has to compare them with PICTURES.
"""

import json
from pathlib import Path
import re

from branch import OPENING
from integration import branch_plugin as mod, esp, journal, live, market, price_ext, robot, shops
from integration.build_counter import installed_game
from integration.esp import Script, bounds, model, numbers, text
from integration.test_plugins import CLOCK, Workshop
from records import headers


HERE = Path(__file__).resolve().parent
TOWN = "Whiterun"  # Under this name the town writes its journal
CREW = ("Brokk", "Asgrim", "Flavian", "Hallbera")
PEOPLE = (*CREW, "Ketil", "Solveig", "Sigga", "Skarde")  # In the order of SIDays
STAFF = ("Solveig", "Skarde")  # These two never leave the bank. SICrew puts everybody else where he belongs
# While a bard sings, a quest of the stock game takes guests out of their chairs. They stand around him until he is done
AUDIENCE, AT_THE_INN = range(0x108EDC, 0x108EE1), ("SIPackSupper", "SIPackInn")
ULFBERTH, HIS_CHEST, STABLES = 0x0D15B0, 0x09CAFE, 0x108D8D  # The last is where the carriages to Whiterun stop
STREET_DOOR = "01A6F6"  # Of the bank, which is that of a house of the stock game
FOR_ALL = 0x0914EE  # VendorItemTool. Every merchant takes such things, so his window lists the errand
GOODS = ("Iron Sword", "Hallbera's Pickaxe")  # What an errand of one and of four pieces buys
SWORD, PICKAXE = 25, 5  # What the two are worth in the stock game

# Where the player stands: something near it, then place and heading
VIEWS = {
    "corner": ("10C076", -80, -720, 66, 140), "hall": ("VisitorSpot", -110, 70, 62, 300),
    "smithy": ("StrikeSpot", 20850, -7380, -3600, 175), "shop": ("01F891", 10, -540, 66, 350),
    "plain": ("HuntLook2", 10150, -8900, -4796, 262), "field": ("FieldSpot", 15650, -11650, -4672, 290),
    "door": ("HoursSheet", 23470, -7392, -3262, 20), "stairs": ("BegSeat", 25050, -7960, -3388, 55),
    "camp": ("BerthFlavian", 12980, -6500, -4772, 315), "walls": ("09CAFE", -60, -70, 66, 0),
    "riverwood": ("08AFC4", -700, -40, 4, 66), "village": ("013424", 23260, -44476, 0, 0)}
# Each stop in the order of the story: its day, its hour and what is to be seen there
STOPS = {
    "eve": (0, 19, "the evening before a payday"), "counter": (1, 9, "nobody has been paid"),
    "empty": (1, 19, "nobody can afford the inn"), "smithy": (4, 10, "nobody digs"),
    "shop": (5, 9, "Hallbera wants to sell her pickaxe"), "plain": (5, 12, "all look for food"),
    "asking": (6, 8, "Brokk asks at the bank"), "stairs": (6, 12, "Hallbera begs"),
    "gift": (7, 10, "she has her pickaxe back"), "dear": (10, 11, "five swords are left"),
    "riverwood": (13, 14, "three have left town"), "travel": (13, None, "the player comes to Whiterun"),
    "dearest": (16, 11, "all four dig again"), "again": (54, 19, "all is as before")}
CAUGHT_UP = 10, 60  # Seconds that the bank may need after a week away or less, and after the 38 days before the end
WALKING = ("asking", "travel")  # No hours have just been skipped here, so somebody may still be on his way
WINDOWS = {"eve": 0, "pickaxe": 5, "scarce": 5, "dear": 10, "dearest": 16, "again": 54}  # The day of each purchase
# The pictures in their order, and what has to be seen on each
PICTURES = {
    "window eve": "Iron Sword (10) for 76", "the corner of the crew": "all four sit there",
    "Brokk at the counter": "he stands before Solveig", "the empty corner": "nobody of the crew",
    "crossed arms before the smithy": "three people wait there", "Hallbera at Belethor's": "a pickaxe at her belt",
    "window pickaxe": "one Hallbera's Pickaxe for 15", "Asgrim on the plain": "a bow in his hand",
    "Flavian in the field": "he works among the plants", "window scarce": "Iron Sword (10) for 100",
    "Brokk before the closed door": "he waits in the street", "Brokk has come in": "he is on his way to the counter",
    "Ketil goes home": "he walks down the street", "Hallbera has her pickaxe back": "she sits there and wears it",
    "three bedrolls": "Flavian's is gone", "window dear": "Iron Sword (5) for 228",
    "bare walls": "the racks behind the counter are empty", "the crew in Riverwood": "three of the four",
    "window dearest": "Iron Sword (2) for 380", "window again": "Iron Sword (10) for 76"}


# --- The plugin

def plans():
    """The numbers of everything that the plans place somewhere, by name."""
    found = {}
    for name in ("site.json", "house.json", "mine.json", "people.json"):
        for rows in json.loads((HERE / name).read_text(encoding="utf-8")).values():
            for row in rows if isinstance(rows, list) else ():
                things = (row, row.get("placed", {})) if isinstance(row, dict) else ()
                found.update((thing["name"], int(thing["id"], 16)) for thing in things if "id" in thing)
    return found


def with_journal(data):
    """The mod's plugin, but the town has a name and so writes down what happens to it. In play it has none."""
    found = esp.load(data)
    quest = next(row for row in found.records if row.id & 0xFFFFFF == mod.IDS["SIBranchQuest"])
    attached = esp.read_scripts(quest.kind, quest.first(b"VMAD"))
    next(row for row in attached.scripts if row.name == "SIBranch").properties["Tag"] = TOWN
    script = esp.write_scripts(quest.kind, attached)
    quest.fields = [(tag, script if tag == b"VMAD" else value) for tag, value in quest.fields]
    return esp.dump(found)


def beside(name, description, scripts, pictures=True, named=True):
    """For a session with a plugin of its own beside the mod: the finished mod, its contents, a Workshop for the
    plugin, and a function that gives a form by its name in the mod or by its number in the stock game. The town keeps a
    journal, unless named is False."""
    from integration import assembly  # Imports rehearse.py, which imports live.py

    whole = assembly.build(installed_game() / "Data", scripts, pictures)
    if named:
        whole[mod.NAME] = with_journal(whole[mod.NAME])
    contents = esp.load(whole[mod.NAME])
    rows = {row.id & 0xFFFFFF: row for row in contents.records}
    names = {**{row.name: number for number, row in rows.items() if row.name}, **plans()}
    shop = Workshop(name, description, (mod.MASTER, mod.NAME))

    def form(what):
        if what not in names:
            return shop.stock(int(what, 16) if isinstance(what, str) else what)
        row = rows[names[what]]
        if row.kind in esp.PLACED and not row.flags & esp.PERSISTENT_FLAG:
            raise ValueError(f"{what} is not persistent, so no script can name it")
        return shop.ours(names[what])

    return whole, contents, shop, form


def files(scripts, pictures=True):
    """The finished mod, the plugin that plays the story beside it, and the window that buys by itself."""
    whole, contents, shop, form = beside(
        "SIDays.esp", "Plays the story of a robbery. Not part of the mod.", scripts, pictures)
    plugin = shop.plugin

    def forms(those, start=""):
        return [form(start + name) for name in those]

    room, quiet = shop.room("SIDaysRoom", 2)
    loot = shop.put(room, shop.crate("SIDaysBox"), (128, 128, 0))
    errand = plugin.add(b"MISC", shop.number(), "SIDaysErrand", [
        bounds((-1, -1, 0), (1, 1, 1)), (b"FULL", text(robot.ERRAND)), model(r"Clutter\Coin01.nif"),
        (b"KSIZ", numbers("I", 1)), (b"KWDA", numbers("I", form(FOR_ALL))), (b"DATA", numbers("If", 0, 0))])
    anchors, *columns = zip(*VIEWS.values())
    shop.quest("SIDaysQuest", Script("SIDays", dict(
        Branch=form("SIBranchQuest"), Shops=form("SIShopsQuest"), Talk=form("SITalk"), People=forms(PEOPLE),
        Berths=forms(CREW, "Berth"), Beds=forms(CREW, "Bed"), Smith=form(ULFBERTH), Chest=form(HIS_CHEST),
        StreetDoor=form(STREET_DOOR), ExitDoor=form("HouseDoor"), Stables=form(STABLES), Quiet=quiet, Loot=loot,
        Errand=errand, Views=list(VIEWS), Anchors=forms(anchors),
        **{key: [float(value) for value in row] for key, row in zip(("Xs", "Ys", "Zs", "Headings"), columns)},
        **{key: form(CLOCK[key]) for key in ("GameHour", "TimeScale")})))
    master = installed_game() / "Data" / mod.MASTER
    stock = headers(master, esp.foreign(plugin.records.values()))
    story = shop.finish(scripts, kinds={number: kind for number, (kind, _) in stock.items()}, master=contents)
    esp.check(story[plugin.name], master)
    return {**whole, **story, "Interface/bartermenu.swf": robot.window(names=GOODS)}


def prepare(made):
    """In the simulated game the ordinary shops open, and a customer without a keyboard buys in their windows. He has
    some coin before the session gives him any, as every new player in Skyrim."""
    market.open_shops(made, installed_game() / "Data" / mod.MASTER, GOODS)
    made.game.move(made.game.gold, 140, None, made.game.player)


# --- What the judge expects

def step(percent):
    """How dear the copy on the shelf is: the step that is nearest to the price of the day."""
    return min(shops.STEPS, key=lambda one: (abs(one - percent), -one))


def dear(worth, percent):
    """What a copy of something is worth on such a day."""
    return (worth * step(percent) + 50) // 100


def price(worth, percent, speech):
    """What a window asks for one piece."""
    return price_ext.shown(dear(worth, percent), price_ext.factors(speech)[0])


def pockets(town):
    return {**{f"{who}'s coin": coin for who, coin in zip(CREW, town.purses())},
            **{f"{who}'s pickaxe": tools for who, tools in zip(CREW[1:], town.tools[1:])},
            "Ketil's ingots": max(0, town.pack), "pickaxes at Belethor's": town.shelf,
            "what the innkeeper took": town.inn}


def boxes(town):
    return {**{box: max(0, getattr(town, box)) for box in journal.BOXES}, "coin on the desk": 0}


def books(town):
    return {"sword %": town.sword_at, "ingot %": town.iron_at, "swords": max(0, town.forge_sword),
            "ingots": max(0, town.forge_iron), "late swords": town.backlog, "notice": town.notice,
            "the crew's state": 2 if town.out else int(town.notice != 0), "hungry days": town.hungry,
            "hands": town.hands, "wages": town.owed, "pickaxes for sale": town.shelf}


class Days:
    """What people.json says about somebody at some hour."""

    BANK = 0x036ED5
    # The rooms of those marks that belong to the stock game
    ROOMS = {"10C076": 0x01605E, "0DDDC9": 0x01605E, "01F891": 0x0165B3, "08AFC4": 0x0133C6}

    def __init__(self):
        plan = json.loads((HERE / "people.json").read_text(encoding="utf-8"))
        self.packages = {row["name"]: row for row in plan["packages"]}
        self.names = {int(row["id"], 16): name for name, row in self.packages.items()}
        self.marks = {row["name"]: row for row in plan["markers"]}
        self.people = {row["placed"]["name"]: row for row in plan["people"]}
        self.where = plan["where"]

    def package(self, who, hour, does=0, supper=0, tools=0):
        """What he does: the first package whose hours and conditions fit. One of the stock game runs all day."""
        state = {73: does, 74: supper, "SICrewTools": tools}
        for name in self.people[who]["packages"]:
            row = self.packages.get(name, {})
            if (hour - row.get("start", hour)) % 24 < row.get("hours", 24) and all(
                    esp.COMPARE[compare](state[what], value) for _, what, compare, value in row.get("when", ())):
                return name

    def there(self, who, package, room, *at):
        """Whether he is where a package leads, by the same measure as SIPlace.Near."""
        name, reach = self.where[package]
        if name in self.ROOMS:
            return room == self.ROOMS[name]
        own = {"berth": f"Berth{who}", "link": next((row[0] for row in self.people[who]["placed"]["links"]), None)}
        mark = self.marks[own.get(name, name)]
        if mark["cell"] == "Room":
            return room == self.BANK
        return not room and all(abs(a - b) < reach for a, b in zip(at, mark["at"]))


# --- The judge

class Log:
    """What was written down. all() and one() find what SIDays said about something."""

    def __init__(self, content):
        self.rows = journal.rows(content)
        self.town = [row for row in self.rows if row[0] == TOWN.lower()]
        self.pictures = re.findall(r"\|picture\|(.*\S)", content.lower())

    def all(self, *names):
        """The figures in each line that begins with these names."""
        size = len(names) + 1
        return [[float(value) if "." in value else int(value) for value in row[size:]] for row in self.rows
                if row[:size] == ["days", *names]]

    def one(self, *names):
        return next(iter(self.all(*names)), None)

    def reference(self, *names, hour):
        """The town of branch.py after everything that had happened when this line was written."""
        end = next(i for i, row in enumerate(self.rows) if row[:len(names) + 1] == ["days", *names])
        town = journal.repeat([row for row in self.rows[:end] if row[0] == TOWN.lower()])[0][TOWN.lower()]
        town.advance_to(max(0, hour))
        town.hour = min(town.hour, hour)  # The reference opens at midnight. Before that nothing is due yet
        return town


def differences(expected, found):
    return [f"{name} {have} instead of {want}" for (name, want), have in zip(expected.items(), found) if have != want]


def town_rows(content):
    """The rows of the journal that the town keeps for itself."""
    return [row for row in journal.rows(content) if row[0] == TOWN.lower()]


def town_books(content):
    """Claims about that journal, for every session in which the town keeps one."""
    rows = town_rows(content)
    problems = "; ".join(line for found in journal.replay(rows).values() for line in found[:4])
    days = sum(row[2:3] == ["books"] for row in rows)
    yield f"The books of {days} days agree with branch.py", bool(days) and not problems, problems
    late = [f"day {row[1]}" for row in journal.rows(content) if row[0] == "late"]
    yield "No hour came late", not late, " ".join(late)


def stop(log, days, name, own):
    """The claims about one stop. own is the coin that the innkeeper has of her own."""
    day, clock, about = STOPS[name]
    when, held, stored, booked = (log.one(kind, name) for kind in ("stop", "pockets", "boxes", "books"))
    people = log.all("person", name)
    if None in (when, held, stored, booked) or len(people) != len(PEOPLE):
        yield f"Day {day}, {about}", False, "the log does not tell all about it"
        return
    hour, exact = when
    title = f"Day {day} at {int(exact)}:{int(exact % 1 * 60):02}, {about}: "
    if hour // 24 + 1 != day or clock not in (None, hour % 24):
        yield f"{title}the right day and hour", False, f"it is day {hour // 24 + 1}, {hour % 24} o'clock"
        return
    town = log.reference("stop", name, hour=hour)
    wrong = differences({**pockets(town), **boxes(town)}, [*held[:-1], held[-1] - own, *stored])
    yield f"{title}pockets and boxes", not wrong, "; ".join(wrong)
    wrong = differences(books(town), booked)
    yield f"{title}the books", not wrong, "; ".join(wrong)
    wrong, notes = [], []
    for i, room, x, y, package, *told in people:
        who, state = PEOPLE[i], ()
        if i < len(CREW):
            state, (mark, bed) = (town.day_of(i), int(town.supper(i))), told[4:]
            if told[:4] != [*state, *state]:
                wrong.append(f"{who} was told {told[:2]}, the books say {told[2:4]} and the reference {[*state]}")
            if (mark, bed) != (state[0] == 3,) * 2:
                wrong.append(f"{who}'s bedroll is {'away' if bed else 'there'}, its mark {'away' if mark else 'there'}")
            notes += [f"{who}'s bedroll is away"] * mark
        plan = days.package(who, exact, *state, tools=town.tools[i] if state else 0)
        now = days.names.get(package, f"{package:06X}")
        if package in AUDIENCE and plan in AT_THE_INN and days.there(who, plan, room):
            notes.append(f"{who} listens to the bard")
        elif now != plan:
            wrong.append(f"{who} follows {now} instead of {plan}")
        elif who in STAFF and room != days.BANK:
            wrong.append(f"{who} is not in the bank, but in {room:06X}")
        elif who not in STAFF and not days.there(who, plan, room, x, y):
            begun = (exact - days.packages[plan].get("start", exact - 9)) % 24
            if name not in WALKING or begun > 1.1:
                wrong.append(f"{who} is not where {plan} leads, but at {x:.0f} {y:.0f} in {room:06X}")
    yield f"{title}everybody does what he should, where he should", not wrong, "; ".join(wrong or notes)


def window(log, name):
    """The claims about one purchase."""
    day, row, ours = WINDOWS[name], log.one("window", name), name != "pickaxe"
    if not row:
        yield f"Day {day}, purchase {name}", False, "nobody has bought anything"
        return
    speech, rack, before, opened, value, offered, worn, closed, paid, got, left, copies, coin, hidden = row
    town = log.reference("window", name, hour=24 * day - 15)  # Nine in the morning. The town may be further already
    percent, sold = town.sword_at if ours else 100, rack - left
    worth, there = (SWORD, max(0, town.forge_sword) + sold) if ours else (PICKAXE, 1)
    asks = price(worth, percent, speech)
    title = f"Day {day}, {GOODS[not ours]} at {percent}%: "
    yield (f"{title}one costs {asks}", (paid, got, value) == (asks, 1, dear(worth, percent)),
           f"{got} for {paid}, worth {value}")
    yield (f"{title}{there} for sale, and he wears none", (opened, closed, offered, worn) == (1, 1, there, 0),
           f"opened {opened}, closed {closed}, {offered} there, worn {before} before the talk and {worn} in it")
    yield (f"{title}nothing of ours is left in bag, chest or crate", (copies, coin) == (0, 0),
           f"{copies} copies, {coin} coins")
    if ours:  # In quiet times the window can also list a sword of the merchant's own
        yield (f"{title}it came from our smith's rack", sold == 1 or sold == 0 and percent < shops.STEPS[1],
               f"{rack}, {left}")
        bare = sum(percent >= 130 + 20 * i for i in range(len(shops.RACKS)))
        yield f"{title}{bare} of {len(shops.RACKS)} weapons are gone from his walls", hidden == bare, f"{hidden}"


def door(log, days):
    """The claims about the sixth day, on which the clock ran by itself."""
    for name, who, column in (("morning", "Brokk", 2), ("evening", "Ketil", 5)):
        rows = log.all("glance", name)
        if len(rows) < 5:
            yield f"Day 6, {name}: somebody watched the bank's door", False, f"{len(rows)} lines"
            continue
        inside = [days.there(who, "SIPackAsk", *row[column:column + 3]) for row in rows]
        turns = [next((row[0] for before, now, row in zip(seen, seen[1:], rows[1:]) if now != before), 0)
                 for seen in ([row[1] for row in rows], inside)]
        (locked, last), told = (rows[0][1], rows[-1][1]), f"lock at {turns[0]:.2f}, {who} at {turns[1]:.2f}"
        if name == "morning":
            waits = days.there(who, "SIPackWait", *rows[0][column:column + 3])
            yield "Day 6: Brokk waits before the closed door", locked == 1 and waits, told
            yield "Day 6: the bank opens shortly before eight", last == 0 and 7.8 < turns[0] < 8, told
            yield "Day 6: then he goes in and stays", inside[-1] and 7.99 < turns[1] < 8.4, told
        else:
            yield "Day 6: in the evening Ketil is in the bank", locked == 0 and inside[0], told
            yield "Day 6: he goes home at eight", not inside[-1] and 19.99 < turns[1] < 20.4, told
            yield "Day 6: after him the bank closes", last == 1 and 20.1 < turns[0] < 20.4, told
    ways = [log.one("door", way) or [None] for way in ("in", "out")]
    yield ("Day 6: the door lets the player in and out again", [inside for inside, *_ in ways] == [1, 0],
           ", ".join(f"inside {row[0]} after {row[-1]} tries" for row in ways))


def caught_up(log):
    """The claim about how long the bank needs for the days on which nobody was there. The land lives them beside it."""
    rows = [(days, seconds) for days, seconds in log.all("caught_up") if days]
    slow = [f"{days} days in {seconds:.1f} s" for days, seconds in rows if seconds > CAUGHT_UP[days > 7]]
    longest = max(rows, default=(0, 0))
    yield (f"The bank works off a week in {CAUGHT_UP[0]} s and 38 days in a minute", longest[0] == 38 and not slow,
           "; ".join(slow) or f"{longest[0]} days in {longest[1]:.1f} s")


def claims(content):
    """Yields (claim, whether it holds or None for a remark, detail)."""
    log, days = Log(content), Days()
    if not log.town:
        yield "The town has written a journal", False, ""
        return
    problems, pages = journal.replay(log.town)[TOWN.lower()], sum(row[2] == "books" for row in log.town)
    yield (f"The town's journal of {pages} days equals the reference", not problems and pages == 53,
           "; ".join(problems[:3]))
    yield from caught_up(log)
    for name in STOPS:  # Before the first midnight nobody has counted what the innkeeper has of her own
        first = log.one("pockets", "eve" if name == "eve" else "counter")
        yield from stop(log, days, name, first[-1] if first else 0)
    for name in WINDOWS:
        yield from window(log, name)
    yield from door(log, days)
    yield "Day 6: Hallbera takes her pickaxe back", log.one("gift") == [1], f"{log.one('gift')}"
    hours, away = log.one("travel") or (0, 0)
    yield ("Day 13: the journey costs time and ends in Whiterun", 0.2 < hours < 8 and away < 1000,
           f"{hours:.2f} hours, {away:.0f} away")
    ended, titles = log.one("done"), [title.lower() for title in PICTURES]
    yield (f"The story has reached its end with {len(titles)} pictures", bool(ended) and log.pictures == titles,
           f"{len(log.pictures)}")
    (purse, loot), (began,) = ended or (0, 0), log.one("purse") or [0]
    spent = sum(row[8] for name in WINDOWS for row in log.all("window", name))
    yield ("The customer has paid what is missing from his purse, and no coin more", purse == began - spent,
           f"{began} - {spent}, {purse}")
    wears = {0: "she does not wear it", 1: "she wears it"}.get((log.one("wears") or [None])[0], "nobody has asked")
    yield "Day 7, for picture 14: Hallbera's pickaxe", None, wears
    yield "The strongbox was full when somebody emptied it", loot == OPENING["vault"], f"{loot}"
    for i, (title, look) in enumerate(PICTURES.items(), 1):
        yield f"Look at picture {i}, {title}: {look}", None, ""


def judge(content):
    return journal.report(claims(content))


TEST = live.Test(files, ("SIDays", "SIAlone", *mod.SCRIPTS), (mod.NAME, "SIDays.esp"), "SkyrimIndustry", "days,done",
                 judge, limit=1800, simulated=dict(clamp=True), prepare=prepare)
