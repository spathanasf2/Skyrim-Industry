"""The law around the bank: whose everything is, two keys, a watchman in reserve, and the quest with the watch.

    law = Law(builder)  # Now every plan can use these names
    builder.build()
    law.add()  # After the mine and the people, because it needs their box and their persons

In Skyrim a theft is a crime only if it is somebody's loss. The game looks for a member of the owning faction who is
there, or who exists only once. Then it looks for a witness who tells crimes to the same hold. add() refuses plans
under which it would find nobody, because the game would not say so.

Doors, gate and boxes are in house.json, site.json and mine.json, with their locks and their owner. SIWatch.psc tells
what the law does.
"""

from math import radians
import struct

from integration.branch_plugin import NO_RESPAWN, STARTS_DISABLED
from integration.esp import (PLAYER, Alias, Attachment, Form, Script, bounds, model, numbers, owner, text,
                             write_scripts)
from integration.people import UNIQUE, package_fields


WANTED = {}  # What it borrows has only a number here. The check of the finished plugin looks up each one
SCRIPTS = ("SIWatch", "SIOwned", "SIPurse")
IDS = {"SIWatchQuest": 0xD00, "SIBranchKey": 0xD01, "SIStrongroomKey": 0xD02, "SIBranchToken": 0xD03,
       "SIBranchLocation": 0xD04, "SIWatchman": 0xD05,
       "SIWitnessed": 0xD06, "Token": 0xD10, "Deputy": 0xD13, "DeputyPost": 0xD14, "SIPackWatch": 0xD15}
BOXES = ("VaultBox", "MineBox", "ForgeBox", "PitBox")  # SIWatch counts what is missing from each in this order
HOLD, WHITERUN = "0267EA", "018A56"  # The hold's crime faction, and the city as a place
GUARDS = (HOLD, "02BE3B", "086EEE")  # Only a member of all three arrests a thief and has the words for it
GUARD = "0EA0A2"  # A guard of the city, after whom the watchman is made
# His traits, stats, spells, AI, model, name, scripts and attacks. Not his factions, some of which belong to the war,
# nor his things, among which there is no key
AS_GUARD = 0x0ADB
RESPAWNS = 0x08  # As every guard without a name
POST = (0, 330, 67), (0, 0, radians(215))  # At the second counter, out of everybody's way. He sees gate, hall and door


class Law:
    """Adds the law to the plugin of a branch_plugin.Builder."""

    def __init__(self, builder):
        self.builder, self.plugin, self.raw = builder, builder.plugin, builder.raw
        builder.learn([{"name": name, "id": f"{number:X}"} for name, number in IDS.items()])

    def add(self):
        self.ownership()
        self.members()
        self.things()
        self.watchman()
        self.boxes()
        self.builder.figure("SIWitnessed", f"{IDS['SIWitnessed']:X}")
        self.plugin.quest(
            IDS["SIWatchQuest"], "SIWatchQuest", start=True, once=True,
            scripts=[self.builder.script(
                "SIWatch", Hold=HOLD, Owners="SIBankers", Token="Token", Boxes=list(BOXES), Gold="Gold",
                Bank="Room", BankDoor="HouseDoor", Guard="Skarde", Deputy="Deputy", DeputyPost="DeputyPost",
                Clerk="Solveig", RoomKey="SIStrongroomKey", Retired=["VaultDoor", "BankSign"], Gate="CageGate",
                Witnessed="SIWitnessed")],
            aliases=[Alias(0, "Player", self.plugin.ref(PLAYER), (self.builder.script("SIPurse", Gold="Gold"),))])

    def record(self, name):
        return self.plugin.records[self.raw(name)]

    def ownership(self):
        """The bank gets owners and a place in the city. It stays public in the file, and the watch closes it."""
        owners, cell = self.record("SIBankers"), self.record("SIWhiterunBranch")
        # Without any flag a friend of a member has no free hand. With the usual one he may take small things, and to
        # the game a box is worth nothing, however much is in it
        owners.fields = [(tag, bytes(4) if tag == b"DATA" else data) for tag, data in owners.fields]
        # In the order of the stock shops: the place follows the water, and the owner comes before the echo
        tags = [tag for tag, _ in cell.fields]
        late = next((i for i, tag in enumerate(tags) if tag in (b"XCAS", b"XEZN")), len(tags))
        early = 1 + max(i for i, tag in enumerate(tags)
                        if tag in (b"EDID", b"FULL", b"DATA", b"XCLL", b"LTMP", b"XCLW"))
        cell.fields.insert(late, self.builder.link(b"XOWN", "SIBankers"))
        cell.fields.insert(early, self.builder.link(b"XLCN", "SIBranchLocation"))

    def members(self):
        """Refuse people among whom a theft would be no crime, or nobody would arrest the thief."""
        def factions(row):
            return {int.from_bytes(data[:4], "little") for tag, data in row.fields if tag == b"SNAM"}

        owners, hold = self.raw("SIBankers"), self.raw(HOLD)
        if not any(owners in factions(row) and row.number(b"CRIF") == hold
                   and struct.unpack_from("<I", row.first(b"ACBS"))[0] & UNIQUE
                   for row in self.plugin.records.values() if row.kind == b"NPC_"):
            raise ValueError("nobody misses what is stolen. One of SIBankers has to exist only once and tell the hold")
        guard = self.plugin.records[self.record("Skarde").number(b"NAME")]
        if owners in factions(guard) or {self.raw(name) for name in GUARDS} - factions(guard):
            raise ValueError(f"{guard} arrests nobody. A guard is in {', '.join(GUARDS)}, but not in SIBankers. He"
                             " would only warn whoever robs himself")
        aggression, courage, _, _, _, helps = guard.first(b"AIDT")[:6]
        if aggression < 1 or courage < 3 or helps < 1:
            raise ValueError(f"{guard} is a coward. A guard attacks enemies (1), holds out (3) and helps allies (1)")

    def things(self):
        """Two keys, and something with a price for whose sake the game looks for witnesses. No box has one."""
        link = self.builder.link
        for name, title, mesh in (("SIBranchKey", "Gildergate Key", r"Clutter\Key01.nif"),
                                  ("SIStrongroomKey", "Strongroom Key", r"Clutter\Key02.nif")):
            self.plugin.add(b"KEYM", IDS[name], name, [  # With the sounds and the keyword of every key in the game
                bounds((0, -12, -2), (0, 12, 2)), (b"FULL", text(title)), model(mesh), link(b"YNAM", "03ED75"),
                link(b"ZNAM", "03ED78"), (b"KSIZ", numbers("I", 1)), link(b"KWDA", "0914EF"),
                (b"DATA", numbers("If", 0, 0))])
        self.plugin.add(b"MISC", IDS["SIBranchToken"], "SIBranchToken", [
            bounds((-2, -2, 0), (2, 2, 1)), (b"FULL", text("Branch Seal")), model(r"Clutter\Coin01.nif"),
            (b"DATA", numbers("If", 2, 0))])
        self.plugin.place(self.raw("SIBackOffice"), IDS["Token"], self.raw("SIBranchToken"), (0, 40, 0),
                          persistent=True, extra=[owner(self.raw("SIBankers"))], flags=NO_RESPAWN)
        self.plugin.add(b"LCTN", IDS["SIBranchLocation"], "SIBranchLocation", [
            (b"FULL", text("Gildergate Bank")), link(b"PNAM", WHITERUN)])

    def watchman(self):
        """Somebody without a name who stands in for the dead guard. The watch lets him in, so he starts disabled.

        The stock package that leads to a linked mark is made for a cart horse, and whoever follows it neither greets
        nor looks at anybody."""
        link, items = self.builder.link, ("SIStrongroomKey", "013989")  # And a steel sword
        self.plugin.add(b"PACK", IDS["SIPackWatch"], "SIPackWatch", package_fields("Travel", {
            "place": ["near_link", 5]}))
        self.plugin.add(b"NPC_", IDS["SIWatchman"], "SIWatchman", [
            (b"OBND", bytes(12)), (b"ACBS", numbers("IhhHHHHhHhH", RESPAWNS, 0, 0, 1, 0, 0, 100, 35, AS_GUARD, 0, 0)),
            *((b"SNAM", numbers("I4x", self.raw(name))) for name in GUARDS), link(b"TPLT", GUARD),
            link(b"RNAM", "000019"), (b"COCT", numbers("I", len(items))),
            *((b"CNTO", numbers("Ii", self.raw(item), 1)) for item in items), (b"AIDT", numbers("4B16x", 0, 2, 50, 3)),
            link(b"PKID", "SIPackWatch"), link(b"CNAM", "013176"), (b"DATA", b""),
            (b"DNAM", numbers("18B18x3H10x", *[5] * 18, 51, 39, 25)), (b"NAM5", b"\xff\0"), (b"NAM6", numbers("f", 1)),
            (b"NAM7", numbers("f", 50)), (b"NAM8", numbers("I", 1)), link(b"DOFT", "0D33C6"), link(b"DPLT", "021E81"),
            link(b"CRIF", HOLD), (b"QNAM", bytes(12))])
        bank = self.raw("Room")
        post = self.plugin.place(bank, IDS["DeputyPost"], self.raw("000034"), *POST, persistent=True)
        self.plugin.place(bank, IDS["Deputy"], self.raw("SIWatchman"), *POST, kind=b"ACHR", persistent=True,
                          extra=[(b"XLKR", numbers("II", 0, post))], flags=STARTS_DISABLED)

    def boxes(self):
        """Every box of the town tells the watch what the player takes out of it or puts back. The one in the strongroom
        opens only for somebody who is in there with it."""
        for slot, name in enumerate(BOXES):
            box = self.record(name)
            if box.number(b"XOWN") != self.raw("SIBankers"):
                raise ValueError(f"{name} does not belong to SIBankers, so robbing it would be no crime")
            if box.first(b"VMAD"):
                raise ValueError(f"{name} has a script already")
            gate = {"Gate": Form(self.raw("CageGate"))} if name == "VaultBox" else {}
            box.fields.insert(0, (b"VMAD", write_scripts(b"REFR", Attachment([
                Script("SIOwned", {"Watch": Form(self.raw("SIWatchQuest")), "Slot": slot, **gate})]))))
