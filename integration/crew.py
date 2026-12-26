"""The crew of the mine: their food and tools, and the quest that tells and places people.

people.json has the eight persons, and people.py builds them with their packages. What is left for this module is the
script SICrew. It tells the four of the mine what the books know about them, and puts late people where they belong
while nobody can see it. A script cannot ask a package where it leads. So "where" in people.json names a mark for each
package, and how far from it is still there. berth is the mark beside somebody's own bedroll, and link what he is
linked to.

    parts = people.People(builder, plan), crew.Crew(builder, plan)  # Now every plan can use these names
    builder.build()
    for part in parts:
        part.add()
"""

from integration.esp import ANYHOW, Alias, numbers, text


PICKAXE, BOW = "0E3C16", "013985"
WANTED = {"PickaxeOfTheGame": (int(PICKAXE, 16), b"WEAP")}  # What branch_plugin.stock() has to read for this
IDS = {"SICrewFaction": "1101", "SICrewFood": "1102", "SIHallberasPickaxe": "1103", "SICrewQuest": "1104",
       "SICrewTools": "1106"}
# In the order of SICrew.People. The first four, in the order of SIBranch.People, are told what to do and have a
# bedroll. The first five carry coin or iron. Clerk and guard never leave the bank, so they find their places alone
CREW = ("SIBrokk", "SIAsgrim", "SIFlavian", "SIHallbera", "SIKetil", "SIClerk", "SISigga", "SISkarde")
TOLD, CARRIERS = 4, 5
PLACED = (*CREW[:CARRIERS], "SISigga")


class Crew:
    """Adds the crew's records to the plugin of a branch_plugin.Builder. The people themselves come from people.py."""

    def __init__(self, builder, plan):
        self.builder, self.plugin, self.raw, self.plan = builder, builder.plugin, builder.raw, plan
        builder.learn([{"name": name, "id": number} for name, number in IDS.items()])

    def add(self):
        self.new(b"FACT", "SICrewFaction", [  # So that a condition can ask who belongs to the crew
            (b"DATA", bytes(4)), (b"CRVA", b"\1\1" + bytes(18)), (b"VENV", bytes(12))])
        self.listed("SICrewFood", self.plan["food"])
        self.listed("SICrewTools", (PICKAXE, "SIHallberasPickaxe"))
        # Like the stock one in everything but the name. The stock texts are only numbers in a table of the game
        ours = {b"FULL": text("Hallbera's Pickaxe"), b"DESC": text("")}
        self.new(b"WEAP", "SIHallberasPickaxe", [
            (tag, ours.get(tag, data)) for tag, rows in self.builder.stock["PickaxeOfTheGame"].fields.items()
            for data in rows if tag != b"EDID"])
        self.quest()

    def new(self, kind, name, fields):
        self.plugin.add(kind, int(IDS[name], 16), name, fields)

    def listed(self, name, items):
        """A list that scripts count and conditions ask for. A thing that is on it twice would count twice."""
        if len(set(items)) != len(items):
            raise ValueError(f"{name} has something twice")
        self.new(b"FLST", name, [(b"LNAM", numbers("I", self.raw(item))) for item in items])

    def quest(self):
        people = {row["name"]: row for row in self.plan["people"]}
        if set(CREW) - people.keys():
            raise ValueError(f"nobody is called {', '.join(sorted(set(CREW) - people.keys()))}")
        rows = [(CREW.index(name), *lead) for name in PLACED for lead in self.leads(people[name])]
        owners, plans, places, reaches = map(list, zip(*rows))
        idle = self.plan["where"].keys() - set(plans)
        if idle:
            raise ValueError(f"where has {', '.join(sorted(idle))}, which nobody needs")
        names = [people[name]["placed"]["name"] for name in CREW]
        script = self.builder.script("SICrew", Branch="SIBranchQuest", People=names,
                                     Berths=[f"Berth{name}" for name in names[:TOLD]], Bow=BOW,
                                     Owners=owners, Plans=plans, Places=places, Reaches=reaches)
        # A body and what lies on it vanish after a day unless an alias holds it. SITalk's aliases hold the other three
        self.plugin.quest(int(IDS["SICrewQuest"], 16), "SICrewQuest", start=True, once=True, scripts=[script], aliases=[
            Alias(i, name, self.raw(name), (), ANYHOW) for i, name in enumerate(names[:CARRIERS])])

    def leads(self, person):
        """Where somebody belongs, as (package, mark, how far from it is still there) for each of his packages.

        Refuses a mark that is not where the package leads. The script would carry him off at every full hour.
        """
        packages = {row["name"]: row["values"] for row in self.plan["packages"]}
        links = {link[1] if len(link) > 1 else None: link[0] for link in person["placed"]["links"]}  # By keyword
        own = {"berth": f"Berth{person['placed']['name']}", "link": links.get(None)}
        for name in person["packages"]:
            if name not in self.plan["where"]:
                raise ValueError(f"where does not say where {person['name']} is with {name}")
            given, reach = self.plan["where"][name]
            mark = own.get(given, given)
            if not mark or not all(self.close(stop, mark, reach) for stop in self.stops(packages[name], person, links)):
                raise ValueError(f"{name} does not lead {person['name']} to {mark or given}")
            yield name, mark, float(reach)

    def stops(self, values, person, links):
        """The names of all places to which a package leads somebody: his start, one mark, or those of a round."""
        way, *rest = next(values[key] for key in ("place", "seat", "from") if key in values)
        if way == "near_start":
            return [person["placed"]["name"]]
        if not way.endswith("link"):
            return rest[:1]
        stops = [links.get(next((item for item in rest if isinstance(item, str)), None))]
        while self.builder.plan.get(stops[-1], {}).get("next") not in (None, *stops):
            stops.append(self.builder.plan[stops[-1]]["next"])
        return stops

    def close(self, one, other, reach):
        """Whether two places are the same or so close together. The place of a stock mark is not known here."""
        spots = [self.builder.plan.get(name, {}).get("at", ()) for name in (one, other)]
        return one == other or all(spots) and all(abs(a - b) < reach for a, b in zip(*spots))
