"""The mine, written as section 10 of the specification asks: names in __init__, records in add()."""
import math
from records import iter_records
from integration.esp import bounds, model, numbers, text
WANTED = {"PickaxeWallOfTheGame": (0x0E2BC7, b"FURN"), "ShaftDoorOfTheGame": (0x037CFE, b"DOOR"), "00003C": (0x00003C, b"WRLD"), "000D74": (0x000D74, b"CELL")}
SCRIPTS = ("SISheet",)
CUT = 0x21
class Mine:
    def __init__(self, builder, plan, data):
        self.data = data
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        builder.learn([*plan["cells"], *plan["scenery"], *plan["cuts"], {"name": "SIPickaxeWall", "id": "E50"}, {"name": "SIPitStore", "id": "E51"},
                       {"name": "SIShaftDoor", "id": "892"}])
    def add(self):
        b, p = self.builder, self.plugin
        record = b.stock["PickaxeWallOfTheGame"]
        fields = [(tag, value) for tag, values in record.fields.items() for value in values if tag not in (b"EDID", b"VMAD", b"FULL")]
        p.add(b"FURN", 0xE50, "SIPickaxeWall", fields)
        p.add(b"CONT", 0xE51, "SIPitStore", [bounds((-26, -38, -25), (26, 40, 25)), (b"FULL", text("Stillhammer's Iron")),
              model(r"Clutter\Common\CrateSmall01.nif"), (b"DATA", numbers("Bf", 1, 0)), b.link(b"SNAM", "BoxOpens"), b.link(b"QNAM", "BoxCloses")])
        door = b.stock["ShaftDoorOfTheGame"].fields  # The same door, but whoever tries it can read what is scratched into it
        p.add(b"ACTI", 0x892, "SIShaftDoor", [(b"OBND", door[b"OBND"][0]), (b"FULL", text("Barred Door")), (b"MODL", door[b"MODL"][0]),
              (b"PNAM", bytes(4)), (b"RNAM", text("Look at")), (b"FNAM", bytes(2))], [b.script("SISheet", Page="SIShaftText")])
        world = b.stock["00003C"]
        if b"MHDT" not in world.fields:
            later = next(r for r in iter_records([self.data / "Skyrim.esm", self.data / "Update.esm"], {b"WRLD"}) if r.key == "Skyrim.esm:0000003C" and r.source.lower() == "update.esm")
            first, *rest = world.fields.items(); world.fields = dict([first, (b"MHDT", later.fields[b"MHDT"]), *rest])
        # Full copies, because these have run in Skyrim. Whiterun's own records carry the partial flag, which has run there
        p.override(world, {b"FULL": [text("Skyrim")]})
        p.override(b.stock["000D74"])
        ground = self.raw("wilds")
        for row in self.plan["scenery"]:
            b.put(ground, dict(row, turn=[a % math.tau for a in row["turn"]], persistent=True))
        for row in self.plan["cuts"]:
            shape = [(b"XPRM", numbers("3f3ffI", *row["half"], 1, 1, 0, 0.15, 1)), (b"XTRI", numbers("I", 49))]
            p.place(ground, int(row["id"], 16), p.ref(f"Skyrim.esm:{CUT:08X}"), row["at"], (0, 0, row["turn"]), persistent=True, extra=shape)
