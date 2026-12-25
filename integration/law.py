"""The law, written as sections 7 and 10 of the specification ask."""
from integration.esp import PLAYER, Alias, Attachment, Form, Script, bounds, model, numbers, owner, text, write_scripts
import struct
WANTED = {}
SCRIPTS = ("SIWatch", "SIOwned", "SIPurse")
IDS = {"SIWatchQuest": "D00", "SIBranchKey": "D01", "SIStrongroomKey": "D02", "SIBranchToken": "D03", "SIBranchLocation": "D04", "SIWatchman": "D05", "Token": "D10", "Deputy": "D13"}
HOLD, WHITERUN = "0267EA", "018A56"
BOXES = ("VaultBox", "MineBox", "ForgeBox", "PitBox")
class Law:
    def __init__(self, builder, plan=None):
        self.b = builder; builder.learn([{"name": n, "id": i} for n, i in IDS.items()])
    def add(self):
        b, p, raw = self.b, self.b.plugin, self.b.raw
        num = lambda n: int(IDS[n], 16); rec = lambda n: p.records[raw(n)]
        r = rec("SIBankers"); r.fields = [(t, numbers("I", 0) if t == b"DATA" else v) for t, v in r.fields]
        cell = rec("SIWhiterunBranch"); fields = []
        for t, v in cell.fields:  # The place after the water, the owner before the echo, as in stock shops
            if t in (b"XCAS", b"XEZN") and not any(k == b"XOWN" for k, _ in fields): fields.append(b.link(b"XOWN", "SIBankers"))
            fields.append((t, v))
            if t == b"XCLW": fields.append(b.link(b"XLCN", "SIBranchLocation"))
        cell.fields = fields
        for name, title, mesh in (("SIBranchKey", "Gildergate Key", r"Clutter\Key01.nif"), ("SIStrongroomKey", "Strongroom Key", r"Clutter\Key02.nif")):
            p.add(b"KEYM", num(name), name, [bounds((0, -12, -2), (0, 12, 2)), (b"FULL", text(title)), model(mesh), b.link(b"YNAM", "03ED75"), b.link(b"ZNAM", "03ED78"),
                  (b"KSIZ", numbers("I", 1)), b.link(b"KWDA", "0914EF"), (b"DATA", numbers("If", 0, 0))])
        p.add(b"MISC", num("SIBranchToken"), "SIBranchToken", [bounds((-2, -2, 0), (2, 2, 1)), (b"FULL", text("Branch Seal")), model(r"Clutter\Coin01.nif"), (b"DATA", numbers("If", 2, 0))])
        p.add(b"LCTN", num("SIBranchLocation"), "SIBranchLocation", [(b"FULL", text("Gildergate Bank")), b.link(b"PNAM", WHITERUN)])
        for i, name in enumerate(BOXES):
            r = rec(name)
            if any(t == b"VMAD" for t, _ in r.fields): raise ValueError(f"{name} has a script already")
            r.fields.insert(0, (b"VMAD", write_scripts(b"REFR", Attachment([Script("SIOwned", {"Watch": Form(raw("SIWatchQuest")), "Slot": i})]))))
        guard = [HOLD, "02BE3B", "086EEE"]; items = ["SIStrongroomKey", "013989"]
        p.add(b"NPC_", num("SIWatchman"), "SIWatchman", [(b"OBND", bytes(12)), (b"ACBS", numbers("IhhHHHHhHhH", 0x08, 0, 0, 1, 0, 0, 100, 35, 0x0ADB, 0, 0)),
              *((b"SNAM", numbers("I", raw(x)) + bytes(4)) for x in guard), b.link(b"TPLT", "0EA0A2"), b.link(b"RNAM", "000019"), (b"COCT", numbers("I", 2)),
              *((b"CNTO", numbers("Ii", raw(x), 1)) for x in items), (b"AIDT", bytes([0, 2, 50, 3]) + bytes(16)), b.link(b"PKID", "025BFC"), b.link(b"CNAM", "013176"),
              (b"DATA", b""), (b"DNAM", bytes([5] * 18) + bytes(18) + struct.pack("<3H", 51, 39, 25) + bytes(10)), (b"NAM5", b"\xff\0"), (b"NAM6", numbers("f", 1)), (b"NAM7", numbers("f", 50)),
              (b"NAM8", numbers("I", 1)), b.link(b"DOFT", "0D33C6"), b.link(b"DPLT", "021E81"), b.link(b"CRIF", HOLD), (b"QNAM", bytes(12))])
        p.place(raw("SIWhiterunBranch"), num("Deputy"), raw("SIWatchman"), (20, 42, 64), (0, 0, 4.3633), kind=b"ACHR", persistent=True, flags=0x800)
        p.place(raw("SIBackOffice"), num("Token"), raw("SIBranchToken"), (0, 40, 0), persistent=True, extra=[owner(raw("SIBankers"))], flags=0x40000000)
        p.quest(num("SIWatchQuest"), "SIWatchQuest", start=True, once=True, scripts=[b.script("SIWatch", Hold=HOLD, Owners="SIBankers", Token="Token", Boxes=list(BOXES), Gold="Gold", Bank="SIWhiterunBranch",
                BankDoor="ExitDoor", Guard="Skarde", Deputy="Deputy", Clerk="Solveig", RoomKey="SIStrongroomKey", Retired=["VaultDoor", "BankSign"])],
                aliases=[Alias(0, "Player", p.ref(PLAYER), (Script("SIPurse", {"Gold": Form(raw("Gold"))}),))])
