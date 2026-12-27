"""Pay in person at two farms before Whiterun: the bag from the bank, the line at the desk, and who was not paid.

The books of the land decide on which day a master pays, how much, and whom. SIPayBag.psc lets people do it, at six
o'clock in the evening before the books close at twelve past seven. Whoever pays walks to the bank in the morning and
comes back with the coin. The hands are guests of the Bannered Mare. They stand in a line, and SIPayline.psc moves real
coin from pocket to pocket. Whoever gets too little stays around the desk. The coin can be stolen from the pocket of
whoever pays, taken as the bag beside the desk, or lie with their body, and the books hear of all of it. If nobody is
there to see it, nobody walks, and the books pay as they do everywhere else. They also pay if whoever pays does not come
to the desk within a minute, or if the coin is gone from their pocket although nobody has taken it.

Whoever has something to do with the pay walks past a fight. On 27 December 2026 Severio stopped on the way to his desk
and watched the Companions and the giant near his farm until the line had given him up. The save of that session shows
it.

payday.json has the farms. Its keys:

lines   what the unpaid say when somebody speaks to them: recorded lines that every voice among the guests has. None of
        them names a cause
farms   name is part of the names of all records, farm the number of the place in the land. payer is a stock person who
        works there. desk is where they stand, barrel what the bag lies on, places those of the line, the first one
        nearest the desk, and fields where the hands come from. Of these two the one is taken where the player is not.
        All are places in the open land, with a heading at the end. Within hidden units of the desk nobody sees the
        first field

A place is good if the whole line stands on level ground and free, and nobody sees the first field from the desk. That
was measured on the collision shapes of the installed game. The yard has to stay open for the people of the farm. So the
barrel stands at the edge of the walk map and is cut out of it, and the tests look for the ways around it and the line.

    payday = Payday(builder, plan, inns)  # Learns the names. inns is the plan of guests.py
    builder.build()
    payday.add()                          # After the people, the law, the land and the guests

SIStreet calls Before() and News() of SIPaydayQuest.
"""

from math import radians

from integration import branch_plugin as mod, guests
from integration.esp import ANYHOW, Alias, Form, bounds, model, numbers, text
from integration.people import package_fields
from integration.talk import FLAGS, answer_fields, topic_fields


# What branch_plugin.stock() has to read. The game knows Wilmuth only while the player is in the farmhouse. In our
# plugin they are there for scripts at any time
WANTED = {"Wilmuth": (0x09CCDA, b"ACHR"), "WilmuthsHouse": (0x016204, b"CELL")}
SCRIPTS = ("SIPart", "SIPayday", "SIPayBag", "SIPayline", "SIPayer", "SICoinBag")

# 1E00 to 1EFF belong to the paydays. Each farm has a block of its own, and there is room for a third
IDS = {"SIPaydayQuest": 0x1E00, "PaydayTill": 0x1E01, "SICoinBagSmall": 0x1E02, "SICoinBagMed": 0x1E03,
       "SICoinBagLarge": 0x1E04, "SIPackFetch": 0x1E05, "SIPaydayTalk": 0x1E06, "SIPaydayHello": 0x1E07}
LINE = 0x1E08  # The first of what the unpaid say
FIRST, BLOCK, PLACES = 0x1E20, 0x40, 12
IN_BLOCK = {"SIPayday": 0x00, "SIPayline": 0x01, "SIPackBring": 0x02, "SIPackPays": 0x03, "SIPackGrumbles": 0x04,
            "PayDesk": 0x05, "PayBarrel": 0x06, "PayCut": 0x07, "PayBagSmall": 0x08, "PayBagMed": 0x09,
            "PayBagLarge": 0x0A, "PayField1": 0x0B, "PayField2": 0x0C,
            **{f"SIPackLine{i + 1:02}": 0x10 + i for i in range(PLACES)},
            **{f"PayPlace{i + 1:02}": 0x20 + i for i in range(PLACES)}}
BAGS = (("Small", 13), ("Med", 17), ("Large", 23))  # The stock models and how high they are
HEADING = "000034"  # A mark that nobody sees
BARREL, HIGH, WIDE = "10C0E3", 80, 36  # How high it is, and half of what it bars
GESTURES = {"Gives": "0B5E20", "Takes": "0B5E1F"}  # IdleGive and IdleTake
WILDS, CITY, MARE = "00003C", "01A26F", "01A6F4"  # Two worlds, and the door that the battle for the city locks
SIEGE = "0954E1"  # CWSiege, that battle
UNPAID = ["GetActorValue", 73, "==", 2]  # Variable06, see SIPayline.psc
# One of the bits that say what may interrupt a package: a fight. Whoever sees one stops, looks at it and hears nothing
# until it is over, however often a script reminds them (SkyrimSE.exe 1.7.104: 140739C10, 140674970, 14067F7B0)
WATCHES = 0x4
SHARED = ANYHOW | 0x8  # Whoever moves up is in two places of the line for a moment


def names(plan):
    """Everything that a plan or a script can name, with its number."""
    found = dict(IDS)
    for i, farm in enumerate(plan["farms"]):
        if len(farm["places"]) != PLACES or len(farm["fields"]) != 2:
            raise ValueError(f"{farm['name']} needs {PLACES} places in the line and two fields")
        found.update((f"{name}{farm['name']}", FIRST + BLOCK * i + n) for name, n in IN_BLOCK.items())
    return found


class Payday:
    """The paydays as a part of the assembly. plan is payday.json."""

    def __init__(self, builder, plan, inns):
        self.builder, self.plugin, self.raw, self.plan, self.inns = builder, builder.plugin, builder.raw, plan, inns
        self.ids = names(plan)
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in self.ids.items()])

    def add(self):
        for (size, high) in BAGS:
            self.plugin.add(b"ACTI", IDS[f"SICoinBag{size}"], f"SICoinBag{size}", [
                bounds((-9, -9, 0), (9, 9, high)), (b"FULL", text("Bag of Coin")), model(rf"Plants\CoinBag{size}.nif"),
                (b"PNAM", bytes(4)), (b"RNAM", text("Steal")), (b"FNAM", bytes(2))])
        self.plugin.place(self.raw("SIBackOffice"), IDS["PaydayTill"], self.raw("SIDesk"), (512, 0, 0),
                          persistent=True, flags=mod.NO_RESPAWN)
        house = self.plugin.open(self.builder.stock["WilmuthsHouse"])
        self.plugin.change(house, self.builder.stock["Wilmuth"], persistent=True)
        self.package("SIPackFetch", "Travel", {"place": ["near", "VisitorSpot", 100]}, speed="fast walk")
        for farm in self.plan["farms"]:
            self.farm(**farm)
        self.talk()
        self.plugin.quest(IDS["SIPaydayQuest"], "SIPaydayQuest", start=True, once=True, scripts=[self.builder.script(
            "SIPayday", Farms=[f"SIPayday{farm['name']}" for farm in self.plan["farms"]])])

    def package(self, name, template, values, when=(), watches=0, **more):
        """A package of somebody who has no time for a fight, or WATCHES it."""
        values = {key: [value[0], *(Form(self.raw(item)) if isinstance(item, str) else item for item in value[1:])]
                  if isinstance(value, list) else value for key, value in values.items()}
        (tag, data), *rest = package_fields(template, values, conditions=self.builder.conditions(when), **more)
        stops = int.from_bytes(data[8:10], "little") & ~WATCHES | watches
        self.plugin.add(b"PACK", self.ids[name], name, [(tag, data[:8] + numbers("H", stops) + data[10:]), *rest])

    def farm(self, name, farm, payer, hidden, desk, barrel, places, fields):
        """The two quests of one farm, its packages and marks, and a barrel with three bags of which one shows."""
        wilds, script = self.raw("wilds"), self.builder.script

        def put(what, form, at, heading=0, **more):
            self.plugin.place(wilds, self.ids[f"{what}{name}"], self.raw(form), at, (0, 0, radians(heading)),
                              persistent=True, **more)

        place = [f"{i + 1:02}{name}" for i in range(PLACES)]
        put("PayDesk", HEADING, desk[:3], desk[3])
        put("PayBarrel", BARREL, barrel)
        put("PayCut", guests.BOX, (*barrel[:2], barrel[2] + guests.RAISED), extra=[  # Nobody plans a way through it
            (b"XPRM", numbers("3f3ffI", WIDE, WIDE, guests.TALL, 1, 1, 0, 0.15, 1)),
            (b"XTRI", numbers("I", guests.CUTS))])
        for size, _ in BAGS:
            put(f"PayBag{size}", f"SICoinBag{size}", (*barrel[:2], barrel[2] + HIGH), flags=mod.STARTS_DISABLED,
                scripts=[script("SICoinBag", Line=f"SIPayline{name}")])
        for what, spots in (("PayPlace{:02}", places), ("PayField{}", fields)):
            for i, spot in enumerate(spots, 1):
                put(what.format(i), HEADING, spot[:3], spot[3])
        self.package(f"SIPackBring{name}", "Travel", {"place": ["near", f"PayDesk{name}", 300]}, speed="fast walk")
        self.package(f"SIPackPays{name}", "Travel", {"place": ["near", f"PayDesk{name}", 15]}, speed="fast walk")
        for row in place:
            self.package(f"SIPackLine{row}", "Travel", {"place": ["near", f"PayPlace{row}", 15]}, speed="fast walk")
        # Whoever has got a mug's price from somebody goes where everybody goes who has one
        near = ["near", f"PayDesk{name}"]
        self.package(f"SIPackGrumbles{name}", "SandboxAndKeepEyeOn", {
            "place": [*near, 220], "watch": ["the", payer], "watched": [*near, 200], "pursuit": [*near, 200],
            "eat": 0, "sleep": 0, "sit": 0}, [UNPAID, ["GetItemCount", "Gold", "<", "SIMug"]], WATCHES)
        self.quests(name, farm, payer, hidden, place)

    def quests(self, name, farm, payer, hidden, place):
        script, raw = self.builder.script, self.raw
        line = script(
            "SIPayline", Desk=f"PayDesk{name}", Marks=[f"PayPlace{row}" for row in place],
            Bags=[f"PayBag{size}{name}" for size, _ in BAGS], Fields=[f"PayField1{name}", f"PayField2{name}"],
            Veiled=float(hidden), Gold="Gold", Watch="SIWatchQuest", Wilds=WILDS, **GESTURES)
        # The plugin has to put something into each alias. The script takes the marks out again
        aliases = [Alias(0, "Purse", raw(payer), (script("SIPayer", Gold="Gold", Till="PaydayTill"),), SHARED)]
        held = [("Fetches", "SIPackFetch"), ("Brings", f"SIPackBring{name}"), ("Pays", f"SIPackPays{name}"),
                *((f"Line{i + 1:02}", f"SIPackLine{row}") for i, row in enumerate(place)),
                *((f"Unpaid{i + 1:02}", f"SIPackGrumbles{name}") for i in range(PLACES))]
        aliases += [Alias(i, what, raw(f"PayDesk{name}"), (), SHARED, (raw(package),))
                    for i, (what, package) in enumerate(held, 1)]
        self.plugin.quest(self.ids[f"SIPayline{name}"], f"SIPayline{name}", start=True, once=True, priority=90,
                          scripts=[line], aliases=aliases)
        self.plugin.quest(self.ids[f"SIPayday{name}"], f"SIPayday{name}", start=True, once=True, scripts=[script(
            "SIPayBag", Books="SIFabricBooks", Clock="SIFabricClock", Faces="SIPocketsQuest", Line=f"SIPayline{name}",
            Payer=payer, Farm=farm, Counter="VisitorSpot", InnDoor=MARE, Siege=SIEGE, City=CITY)])

    def talk(self):
        """What the unpaid say when somebody speaks to them. Nobody else says it, because nobody else has that number
        and belongs to the guests."""
        stock, plugin, conditions = self.builder.stock, self.plugin, self.builder.conditions
        faces = [stock[face] for inn in self.inns["inns"] if inn["town"] == "Whiterun" for guest in inn["guests"]
                 for face in guest["faces"]]
        voices = sorted({plugin.ref(face.ref(int.from_bytes(face.fields[b"VTCK"][0], "little"))) for face in faces})
        quest = plugin.quest(
            IDS["SIPaydayTalk"], "SIPaydayTalk", start=True, once=True, priority=40, conditions=conditions([
                UNPAID, ["GetInFaction", "SIGuests", "==", 1],
                [["GetIsVoiceType", voice, "==", 1] for voice in voices]]))
        topic = plugin.topic(IDS["SIPaydayHello"], "SIPaydayHello", topic_fields(quest, kind="greeting"))
        for i, line in enumerate(self.plan["lines"], 1):  # One of them by chance
            last = FLAGS["last"] * (i == len(self.plan["lines"]))
            plugin.answer(topic, LINE + i - 1, answer_fields(shares=self.raw(line)), FLAGS["random"] | last)
