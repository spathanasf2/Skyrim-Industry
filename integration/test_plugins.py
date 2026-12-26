"""Build the plugins that let Skyrim test itself. None of them is part of the mod.

SIProbe.esp asks the engine what its files could not settle. probe.py reads the answers.
SIBattery.esp plays ten copies of the branch on one clock. journal.py checks the outcome.
All start by themselves, open no menu, write a log and quit.
"""

from integration.branch_plugin import BORROWED, MASTER, NAME, NO_RESPAWN, STARTS_DISABLED, borrowed, check_scripts
from integration.esp import PLAYER, Alias, Form, Plugin, Script, bounds, model, numbers, text


CLOCK = {"GameHour": 0x38, "GameDaysPassed": 0x39, "TimeScale": 0x3A}
TILE, MARKER = 0x061737, 0x34  # A stone floor 256 units wide, and an arrival marker
KINDS = {**{raw: kind for raw, kind in BORROWED.values()}, **dict.fromkeys(CLOCK.values(), b"GLOB")}
PROBE_SCRIPTS = ("SIProbe", "SIProbeStart", "SIProbeLoad", "SIAlone")
BATTERY_SCRIPTS = ("SIBattery", "SICaller", "SIBranch", "SIPlayer", "SIAlone")
# What happens to each branch of the battery, in the order that SIBattery expects
BRANCHES = ("quiet", "take400", "take800", "customer800", "rescue", "take1200", "trader", "crowd", "half", "runaway")
STRANGERS = 3  # Customers of the crowded branch who act at the same time


class Workshop:
    """A plugin with bare rooms and boxes. Numbers follow the order of the calls below."""

    def __init__(self, name, description, masters=(MASTER,)):
        self.plugin, self.next = Plugin(name, masters, "Skyrim Industry", description), 0x800

    def number(self):
        self.next += 1
        return self.next - 1

    def stock(self, form):
        return self.plugin.ref(f"{MASTER}:{form:08X}")

    def ours(self, form):
        """Something of the mod, if this plugin stands beside it."""
        return self.plugin.ref(f"{NAME}:{form:08X}")

    def crate(self, name):
        path = model(r"Clutter\Common\StrongBox01.nif")
        return self.plugin.add(b"CONT", self.number(), name, [
            bounds((-14, -9, 0), (14, 9, 20)), (b"FULL", text(name)), path, (b"DATA", numbers("Bf", 0, 0))])

    def room(self, name, size=4):
        """A floor of size by size tiles in grey light, with an arrival marker in the middle."""
        cell = self.plugin.interior(self.number(), name)
        for x in range(size):
            for y in range(size):
                at = 256 * (x - size / 2 + .5), 256 * (y - size / 2 + .5), 0
                self.plugin.place(cell, self.number(), self.stock(TILE), at)
        return cell, self.put(cell, self.stock(MARKER), (0, 0, 8))

    def put(self, cell, base, at, persistent=True, flags=NO_RESPAWN):
        return self.plugin.place(cell, self.number(), base, at, persistent=persistent, flags=flags)

    def quest(self, name, script, aliases=(), once=True):
        return self.plugin.quest(self.number(), name, start=True, once=once, scripts=[script], aliases=aliases)

    def player(self, *names):
        return [Alias(0, "Player", self.stock(int(PLAYER[-8:], 16)), tuple(Script(name) for name in names))]

    def finish(self, scripts, unlisted=(), kinds=KINDS, master=None):
        """Check every attachment, then return {path below Data: bytes}. The scripts are not included. master has the
        contents of the mod, if this plugin stands beside it."""
        files = self.plugin.files()
        check_scripts(files[self.plugin.name], scripts, kinds, master)
        files[f"SEQ/{self.plugin.name[:-4]}.seq"] = self.plugin.start_list(unlisted)
        return files


def probe(scripts):
    """Files of the engine probe. scripts are the compiled scripts by name."""
    shop = Workshop("SIProbe.esp", "Asks the engine questions by itself. Not part of the mod.")
    kind, loose = shop.crate("SIProbeBox"), shop.crate("SIProbeLooseBox")
    room, marker = shop.room("SIProbeRoom")
    far, _ = shop.room("SIProbeStore", 1)
    _, away = shop.room("SIProbeAway")
    near = shop.put(room, kind, (128, 128, 0))
    hidden = shop.put(room, kind, (-128, 128, 0), flags=NO_RESPAWN | STARTS_DISABLED)
    shop.put(room, loose, (128, -128, 0), persistent=False, flags=0)
    stores = [shop.put(far, kind, (x, 0, 0)) for x in (-64, 64)]
    unlisted, repeating = (shop.quest(name, Script("SIProbeStart"), once=once)
                           for name, once in (("SIProbeUnlisted", True), ("SIProbeRepeating", False)))
    forms = dict(Marker=marker, NearBox=near, HiddenBox=hidden, FarBox=stores[0], FarBoxTwo=stores[1], FarMarker=away,
                 TestRoom=room, BoxType=kind, LooseType=loose, Unlisted=unlisted, Repeating=repeating,
                 Gold=borrowed(shop.plugin, "Gold"), Iron=borrowed(shop.plugin, "Iron"),
                 **{name: shop.stock(form) for name, form in CLOCK.items()})
    shop.quest("SIProbeQuest", Script("SIProbe", {name: Form(form) for name, form in forms.items()}),
               shop.player("SIProbeLoad"))
    return shop.finish(scripts, (unlisted,))


def battery(scripts):
    """Files of the branch battery. The first four branches keep their boxes in the visited room."""
    shop = Workshop("SIBattery.esp", "Plays ten branches by itself. Not part of the mod.")
    kind = shop.crate("SIBatteryBox")
    rooms = [shop.room(name, 6) for name in ("SIBatteryRoom", "SIBatteryStore", "SIBatteryAttic")]
    gold, iron, sword = (Form(borrowed(shop.plugin, name)) for name in ("Gold", "Iron", "Sword"))
    branches = []
    for i, name in enumerate(BRANCHES):
        cell, _ = rooms[i // 4]
        vault, mine, forge, desk = (Form(shop.put(cell, kind, (128 * (i % 4) - 192, y, 0)))
                                    for y in (128, 256, 384, 512))
        script = Script("SIBranch", dict(VaultBox=vault, MineBox=mine, ForgeBox=forge, Desk=desk, Gold=gold,
                                         Iron=iron, Sword=sword, Tag=name))
        branches.append(Form(shop.quest(f"SIBattery{name.title()}", script, shop.player("SIPlayer"))))
    crowd = branches[BRANCHES.index("crowd")]
    callers = [Form(shop.quest(f"SIBatteryStranger{i}", Script("SICaller", dict(Branch=crowd))))
               for i in range(STRANGERS)]
    shop.quest("SIBatteryQuest", Script("SIBattery", dict(
        Branches=branches, Callers=callers, Marker=Form(rooms[0][1]), Gold=gold, Iron=iron, Sword=sword,
        GameHour=Form(shop.stock(CLOCK["GameHour"])), TimeScale=Form(shop.stock(CLOCK["TimeScale"])))))
    return shop.finish(scripts)
