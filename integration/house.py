"""The bank's house above the market. It belonged to Severio Pelagia, and a stock room and a stock street change for it.

house.json says where everything stands, in the manner of site.json. Its other lists:

switches     unseen marks. Everything that has to make room is gone while MovedIn is on. Nobody ever turns it off
gone         the old furniture, and the door of the clerk's bedroom. Its wings open into her way to the bed, and in two
             of three nights she stood still behind them. left behind has the containers among it all, in which
             somebody may have put something
stands       the house and its door, which no battle for the city touches any more. ruin is what would replace them
farm         where Severio lives now, with whatever was left in his cupboard. Nobody gets a new bed there: twice the
             game ended half a second after somebody had come in while he lay in one

Nothing of the stock game is lost. What changes is replaced record by record, with every field that is not named here as
it was. A script can name something only if it is persistent, so the house, the ruin and the containers become that.

    home = House(builder, plan, walk)  # Learns the names, so that every other plan can use them
    builder.build()
    home.add()  # Before the people, because it opens the room in which they work
    home.move()  # Last of all. SIHouse.psc has to know what everybody wants to be fetched
"""

from integration.branch_plugin import NO_RESPAWN
from integration.esp import ANYHOW, Alias, numbers, owner, text


NAME = "Gildergate Bank"  # On the door, on the map and in every save
# What branch_plugin.stock() reads for it. house.json has the numbers of everything else that changes
WANTED = {"Room": (0x036ED5, b"CELL"), "Farm": (0x0161EE, b"CELL"), "InnerDoor": (0x036EEF, b"REFR"),
          "HouseBed": (0x036EF0, b"REFR"), "HousePlace": (0x08B5EB, b"LCTN"), "Severio": (0x02C927, b"ACHR"),
          "Shell": (0x028E18, b"REFR"), "Ruin": (0x0FC8A8, b"REFR")}
WALK_MAP = "0C8399"  # The room's own one, which has holes where the furniture stood
IDS = {"SIHouseQuest": 0x1600}
SETTINGS = 0x01, 0x20, 0x80  # A room, open to everybody, with the light of the sky, like the first rooms of the bank
# The clerk, the runner and the guard, the two who come to the counter, and where each of them goes if a save has
# caught him in the old rooms
STAFF = {"Solveig": "ClerkSpot", "Sigga": "BenchSpot", "Skarde": "GuardPost", "Brokk": "LandingSpot",
         "Ketil": "LandingSpot", "Deputy": "DeputyPost"}
# Severio works on his farm, drinks with the hunters and is at home. All three are the game's own
DAYS = "0FE2A9", "02C92D", "02C92A"
FARM_KEY = "0FE2B3"  # In the stock game only Nimriel has one, and the farmhouse is always locked
BOX, NOT_THROUGH = "000021", 49  # An invisible shape, and the layer of those that people walk around


def wanted(plan):
    """What branch_plugin.stock() has to read of the installed game."""
    named, lists = {form for form, _ in WANTED.values()}, ("gone", "left behind", "stands", "ruin")
    return WANTED | {number: (int(number, 16), b"REFR") for name in lists for number in plan[name]
                     if int(number, 16) not in named}


class House:
    """Adds the house to the plugin of a branch_plugin.Builder."""

    def __init__(self, builder, plan, walk):
        """walk is the walk map, as corners and triangles."""
        self.builder, self.plugin, self.raw, self.plan, self.walk = builder, builder.plugin, builder.raw, plan, walk
        self.door = plan["street door"]
        lists = "models", "switches", "inside", "street", "cuts", "farm"
        builder.learn([row for name in lists for row in plan[name]])
        builder.learn([self.door, *({"name": name, "id": f"{number:X}"} for name, number in IDS.items())])

    def add(self):
        for row in self.plan["models"]:
            self.builder.made(row)
        self.open()
        for row in self.plan["switches"]:
            row = {key: value for key, value in row.items() if key != "cell"} | {"persistent": True, "turn": (0, 0, 0)}
            self.builder.put(self.raw(self.builder.plan[row["name"]]["cell"]), row)
        self.room()
        self.street()
        self.farm()

    def stock(self, name):
        """What branch_plugin.stock() has read of something that WANTED or the plan names."""
        return self.builder.stock[{f"{form:06X}": known for known, (form, _) in WANTED.items()}.get(name, name)]

    def open(self):
        """The room gets a name and an owner, and everybody may come in. The farm stays as it is."""
        self.plugin.take_over(self.stock("Room"), {
            b"FULL": text(NAME), b"DATA": numbers("H", sum(SETTINGS)), b"XOWN": numbers("I", self.raw("SIBankers")),
            b"XEZN": numbers("I", self.raw("NeverResets"))}, drop=(b"XILL",))  # The list of those who may come in
        self.plugin.open(self.stock("Farm"))
        place = self.stock("HousePlace")  # Without its keywords no random errand chooses it as somebody's home
        self.plugin.override(place, fields=[
            (tag, text(NAME) if tag == b"FULL" else payload) for tag, payloads in place.fields.items()
            for payload in payloads if tag not in (b"KSIZ", b"KWDA")])

    def hide(self, cell, name, persistent=False):
        self.plugin.change(cell, self.stock(name), dict([self.builder.follows("MovedIn", against=True)]),
                           persistent=persistent)

    def room(self):
        """The old furniture out of sight, a door with a lock of our own, the clerk's bed and counters, and below the
        house, in the same room of the game, a cellar with the strongroom.

        The old door goes too. A save remembers its lock, with a key that nobody of the bank has.
        """
        cell, door = self.raw("Room"), next(row for row in self.plan["inside"] if row["name"] == "HouseDoor")
        for name in (*self.plan["gone"], "InnerDoor"):
            self.hide(cell, name)
        for name in self.plan["left behind"]:
            self.hide(cell, name, persistent=True)
        self.plugin.change(cell, self.stock("HouseBed"), dict([owner(self.raw("SIBankers"))]))
        number = self.raw(WALK_MAP)
        walk = self.builder.walk_map(self.walk, cell, [door], number)
        for row in self.plan["inside"]:
            self.builder.put(cell, row)
        self.builder.join(cell, number, walk)

    def street(self):
        """The front of the house, two posts that lead there, and a house that no battle burns down."""
        streets, stands = self.raw("Streets"), self.builder.follows("Stands")
        way = self.builder.leading("FrontDoor")
        for name in self.plan["stands"]:
            changes = dict([stands, *(way if name == self.door["cell"] else ())])
            self.plugin.change(streets, self.stock(name), changes, persistent=True)
        for name in self.plan["ruin"]:
            self.plugin.change(streets, self.stock(name), dict([self.builder.follows("Stands", against=True)]),
                               persistent=True)
        for row in self.plan["street"]:
            self.builder.put(streets, dict(row, persistent=True))
        self.builder.each(self.plan["cuts"], self.cut)

    def cut(self, name, id, at, half, turn):
        """A box around a post in the street, so that people walk around it. Nobody notices it."""
        shape = (b"XPRM", numbers("3f3ffI", *half, 1, 1, 0, 0.15, 1)), (b"XTRI", numbers("I", NOT_THROUGH))
        self.plugin.place(self.raw("Streets"), int(id, 16), self.raw(BOX), at, (0, 0, turn), persistent=True,
                          extra=shape)

    def farm(self):
        """Severio lives with Nimriel now. In a new game he begins there."""
        cell, spot = self.raw("Farm"), next(row for row in self.plan["farm"] if row["name"] == "FarmSpot")
        self.plugin.change(cell, self.stock("Severio"), {b"DATA": numbers("6f", *spot["at"], *spot["turn"])})
        for row in self.plan["farm"]:
            self.builder.put(cell, dict(row, persistent=True))

    def move(self):
        """The quest that brings an older game up to date, once, and that keeps Severio on his farm."""
        script, raw = self.builder.script, self.raw
        self.plugin.quest(
            IDS["SIHouseQuest"], "SIHouseQuest", start=True, once=True, priority=60,
            scripts=[script(
                "SIHouse", Watch="SIWatchQuest", Talk="SITalk", Strongbox="VaultBox", OldBank="SIWhiterunBranch",
                OldExit="ExitDoor", House="Room", InnerDoor="HouseDoor", Bars="CageGate", Kept=list(self.builder.kept),
                Staff=list(STAFF), Posts=list(STAFF.values()), Before="BankMark", Counter="VisitorSpot",
                Notice="MovedSheet", Stands="Stands", Shell="Shell", Ruin="Ruin",
                LeftBehind=list(self.plan["left behind"]), FarmChest="FarmChest", OldOwner="Severio",
                FarmSpot="FarmSpot", FarmKey=FARM_KEY, Grave="Desk")],
            aliases=[Alias(0, "Severio", raw("Severio"), (
                script("SIOldOwner", House="Room", Farm="Farm", Grave="Desk"),), ANYHOW,
                tuple(raw(name) for name in DAYS))])
