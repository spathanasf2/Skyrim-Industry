"""Rooms over the shops, in attics and back rooms of Whiterun and Riften. Some are lived in, and some are boarded up.

Nearly every house of both towns has a named person of the stock game in it, so no house can die out. But somebody could
live upstairs. The fewer homes of a town the land counts, the more of twelve rooms there stand empty. By night one sees
it from the street: boards before the windows, and none of the light that the others give. By day the sign is weak.

rooms.json has the rooms of each town in the order in which they empty. Its lists for each room:

boards   nailed before its windows while nobody lives there. Pale walls get dark ones and dark walls pale ones
glow     around its windows while somebody does. The stock game does the same at Ysolda's
lamp     lights the wall below. Lamp and glow follow the light of the stock windows, from dusk to dawn
bedding  hangs out below a window, where there is a wall and no roof

Everything follows one unseen mark, at. SIRooms.psc switches only these marks. The stock houses stay as they are, so
nothing is missing in the street if somebody removes the mod.

Until the land has sent its first news, all rooms are lived in. The bank and the houses of the player have no such
rooms, and neither do temples, keeps and manors of stock quests. Ground floors have none either, because pale boards
under a street lamp can look like lit windows.

    set SIRoomsBoards to 0    in the console takes all boards away by the next evening. For those who have another mod
                              that moves these houses, because the boards would hang in the air
"""

from integration import land
from integration.esp import Form, Script


SCRIPTS = ("SIRooms",)
# 1C00 to 1CFF belong to the rooms. The marks begin at 1C10 and 1C20, all things at 1C30 and 1C90
IDS = {"SIRoomsQuest": 0x1C00, "SIRoomsBoards": 0x1C01}
# What branch_plugin.stock() reads for them. The streets of Whiterun are open already
WANTED = {"Riften": (0x016BB4, b"WRLD"), "RiftenStreets": (0x016BE0, b"CELL")}
STREETS = {"Whiterun": "Streets", "Riften": "RiftenStreets"}  # In the order of the script
UPRIGHT, UNSEEN = (0, 0, 0), "00003B"
DUSK = {"turn": UPRIGHT, "daylight": "08277B"}  # The region whose weather lets the windows of both towns glow
LOOKS = {  # What all things in one of the lists have in common
    "boards": {}, "bedding": {}, "glow": {"form": "02EB0E", **DUSK},
    "lamp": {"form": "0B735D", "radius": -212, "fade": -1.4, **DUSK}}


class Rooms:
    """Adds the rooms to the plugin of a branch_plugin.Builder. The land has to be part of the same plugin."""

    def __init__(self, builder, plan):
        self.builder, self.towns = builder, {town: list(map(self.room, plan[town])) for town in STREETS}
        self.models, self.full = plan["models"], [plan["full"][town] for town in STREETS]
        builder.learn([*self.models, *(row for rooms in self.towns.values() for _, rows in rooms for row in rows),
                       *({"name": name, "id": f"{number:X}"} for name, number in IDS.items())])

    @staticmethod
    def room(row):
        """How few homes empty it, and its rows for Builder.put(), the mark first."""
        lists, name = {key: rows for key, rows in row.items() if key in LOOKS}, row["name"]
        if row.keys() - lists.keys() - {"_"} != {"name", "id", "few", "at"} or not {"boards", "lamp"} <= lists.keys():
            raise ValueError(f"{name} needs an id, a place, boards, a lamp, and how few homes empty it")
        mark = {"name": f"{name}Mark", "id": row["id"], "form": UNSEEN, "at": row["at"], "turn": UPRIGHT}
        return row["few"], [mark, *(
            {"name": f"{name}{kind.title()}{i}", **LOOKS[kind], **thing, (
                "until" if kind == "boards" else "follows"): mark["name"]}
            for kind, things in lists.items() for i, thing in enumerate(things, 1))]

    def add(self):
        builder, plugin = self.builder, self.builder.plugin
        for row in self.models:
            builder.made(row)
        plugin.open(builder.stock["RiftenStreets"], builder.stock["Riften"])
        marks, few, first = [], [], [0]
        for town, rooms in self.towns.items():
            for limit, rows in rooms:
                for row in rows:
                    builder.put(builder.raw(STREETS[town]), dict(row, persistent=True))
                marks.append(rows[0]["name"])
                few.append(limit)
            first.append(len(marks))
        builder.figure("SIRoomsBoards", f"{IDS['SIRoomsBoards']:X}", 1)
        homes = [Form(plugin.own(land.SIGN(land.TOWNS[town], land.HOMES))) for town in STREETS]
        plugin.quest(IDS["SIRoomsQuest"], "SIRoomsQuest", start=True, once=True, scripts=[Script("SIRooms", dict(
            Homes=homes, First=first, Marks=[Form(builder.raw(mark)) for mark in marks], Few=few, Full=self.full,
            Boards=Form(builder.raw("SIRoomsBoards"))))])
