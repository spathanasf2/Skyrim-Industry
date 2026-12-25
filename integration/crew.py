"""The crew, written as sections 3 and 10 of the specification ask."""
from integration.esp import Alias, numbers, text
WANTED = {"PickaxeOfTheGame": (0x0E3C16, b"WEAP")}
SCRIPTS = ("SICrew", "SIPlace")
IDS = {"SICrewFaction": "1101", "SICrewFood": "1102", "SIHallberasPickaxe": "1103", "SICrewQuest": "1104", "SICrewTools": "1106"}
# In the order of SICrew.People. The first four are told what to do, and the first five have places where they can be put
CREW = ("SIBrokk", "SIAsgrim", "SIFlavian", "SIHallbera", "SIKetil", "SIClerk", "SISigga", "SISkarde")
PLACED = 5
KEPT = 0x292
class Crew:
    def __init__(self, builder, plan):
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        builder.learn([{"name": n, "id": i} for n, i in IDS.items()])
    def add(self):
        p, raw = self.plugin, self.raw
        num = lambda n: int(IDS[n], 16)
        p.add(b"FACT", num("SICrewFaction"), "SICrewFaction", [(b"DATA", bytes(4)), (b"CRVA", b"\1\1" + bytes(18)), (b"VENV", bytes(12))])
        p.add(b"FLST", num("SICrewFood"), "SICrewFood", [(b"LNAM", numbers("I", raw(f))) for f in self.plan["food"]])
        stock = self.builder.stock["PickaxeOfTheGame"]
        fields = [(t, text("Hallbera's Pickaxe") if t == b"FULL" else b"\0" if t == b"DESC" else v) for t, vs in stock.fields.items() for v in vs if t != b"EDID"]
        p.add(b"WEAP", num("SIHallberasPickaxe"), "SIHallberasPickaxe", fields)
        p.add(b"FLST", num("SICrewTools"), "SICrewTools", [(b"LNAM", numbers("I", raw(f))) for f in ("0E3C16", "SIHallberasPickaxe")])
        people = {r["name"]: r for r in self.plan["people"]}
        who = [people[n]["placed"]["name"] for n in CREW]
        rows = []
        for i, n in enumerate(CREW[:PLACED]):
            row = people[n]; own = {"berth": f"Berth{row['placed']['name']}", "link": next((l[0] for l in row["placed"]["links"] if len(l) == 1), "")}
            for pack in row["packages"]:
                place, reach = self.plan["where"][pack]
                rows.append((i, pack, own.get(place, place), float(reach)))
        script = self.builder.script("SICrew", Branch="SIBranchQuest", People=who, Berths=[f"Berth{n}" for n in who[:4]], Bow="013985",
                                     Owners=[r[0] for r in rows], Plans=[r[1] for r in rows], Places=[r[2] for r in rows], Reaches=[r[3] for r in rows])
        p.quest(num("SICrewQuest"), "SICrewQuest", start=True, once=True, scripts=[script], aliases=[Alias(i, n, raw(n), (), KEPT) for i, n in enumerate(who[:PLACED])])  # SITalk holds the others
