"""The mine below the gate: its rock and its camp, the crate with the day's iron, and the door that stays shut.

mine.json says where everything stands, in the manner of site.json. The people and their marks are in people.json.

    mine = Mine(builder, plan, data)  # Learns the names, so that every other plan can use them
    builder.build()
    mine.add()
"""

from integration.branch_plugin import CRATE, SOUNDS, looks
from integration.esp import numbers, text
from records import iter_records


# What branch_plugin.stock() reads for it. The land has no name here but its number
WANTED = {"PickaxeWallOfTheGame": (0x0E2BC7, b"FURN"), "ShaftDoorOfTheGame": (0x037CFE, b"DOOR"),
          "00003C": (0x00003C, b"WRLD"), "000D74": (0x000D74, b"CELL")}
SCRIPTS = ("SISheet",)
IDS = {"SIPickaxeWall": "E50", "SIPitStore": "E51", "SIShaftDoor": "892"}
BOX, NOT_THROUGH = "000021", 49  # An invisible shape, and the layer of those that people walk around


class Mine:
    def __init__(self, builder, plan, data):
        """data is the Data folder of the installed game."""
        self.builder, self.plugin, self.plan, self.data = builder, builder.plugin, plan, data
        builder.learn([*plan["cells"], *plan["scenery"], *plan["cuts"],
                       *({"name": name, "id": number} for name, number in IDS.items())])

    def add(self):
        self.objects()
        self.builder.each(self.plan["cells"], self.open)
        for row in self.plan["scenery"]:
            self.builder.put(self.builder.raw("wilds"), dict(row, persistent=True))
        self.builder.each(self.plan["cuts"], self.cut)

    def objects(self):
        """A place to dig, the crate and the door, each around a mesh of the stock game."""
        def make(kind, name, fields, scripts=()):
            self.plugin.add(kind, int(IDS[name], 16), name, fields, scripts)

        # The stock one has a name, by which the player can use it, and a script that hands him ore out of nothing
        dig = self.builder.stock["PickaxeWallOfTheGame"].fields
        make(b"FURN", "SIPickaxeWall", [(tag, payload) for tag, payloads in dig.items() for payload in payloads
                                        if tag not in (b"EDID", b"VMAD", b"FULL")])
        # SIBranch counts what is in here. Without a list of contents nothing ever refills it
        make(b"CONT", "SIPitStore", [
            *looks("Stillhammer's Iron", *CRATE), (b"DATA", numbers("Bf", SOUNDS, 0)),
            self.builder.link(b"SNAM", "BoxOpens"), self.builder.link(b"QNAM", "BoxCloses")])
        # Leads nowhere. Whoever tries it can read what is scratched into the wood
        door = self.builder.stock["ShaftDoorOfTheGame"].fields
        make(b"ACTI", "SIShaftDoor", [
            (b"OBND", door[b"OBND"][0]), (b"FULL", text("Barred Door")), (b"MODL", door[b"MODL"][0]),
            (b"PNAM", bytes(4)), (b"RNAM", text("Look at")), (b"FNAM", bytes(2))],
            [self.builder.script("SISheet", Page="SIShaftText")])

    def open(self, name, cell, world, called):
        """Open the cell that keeps the lasting things of a world, together with that world.

        These are whole copies, as in every session that has shown the mine. Nobody has tried a partial one, like those
        of the city, on open land yet. So they have to hold what later official files have added.
        """
        land = self.builder.stock[world]
        if b"MHDT" not in land.fields:  # The greatest height of each square, which came with Update.esm
            files = [self.data / file for file in ("Skyrim.esm", "Update.esm")]
            later = next(record for record in iter_records(files, {b"WRLD"})
                         if record.key.endswith(world) and record.source.lower() == "update.esm")
            editor_id, *rest = land.fields.items()
            land.fields = dict([editor_id, (b"MHDT", later.fields[b"MHDT"]), *rest])
        self.plugin.override(land, {b"FULL": [text(called)]})
        self.plugin.override(self.builder.stock[cell])

    def cut(self, name, id, at, half, turn):
        """A box around what stands in the way. half is from its middle to its sides. The player does not notice it."""
        shape = (b"XPRM", numbers("3f3ffI", *half, 1, 1, 0, 0.15, 1)), (b"XTRI", numbers("I", NOT_THROUGH))
        self.plugin.place(self.builder.raw("wilds"), int(id, 16), self.builder.raw(BOX), at, (0, 0, turn),
                          persistent=True, extra=shape)
