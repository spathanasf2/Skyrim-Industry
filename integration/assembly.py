"""The finished mod: every plan and every module in one plugin, and the checks that need all of it.

    python -B -m integration.assembly            compile, build and check. Writes nothing
    python -B -m integration.assembly <folder>   the same, and write the files there. Installs nothing

branch_plugin.py builds the smithy and the town's boxes and books. The bank's house, the mine, the people, their crew,
the story, the law, the shops, the talk, the land and what is seen of it are modules of their own. Each first makes its names known, and adds its
records once the building stands. So any plan can name anything, whoever makes it.
"""

import json
from pathlib import Path
import re
import sys

from integration import (
    branch_plugin, crew, esp, guests, heap, house, land, law, lodging, mine, payday, people, rooms, shops, story, talk,
    wares)
from integration.branch_plugin import MASTER, NAME, SCRIPTS, VALUES, check_scripts, stock, textures
from integration.build_counter import installed_game
from integration.rehearse import compiled
from records import archived, headers


HERE = Path(__file__).resolve().parent
# What SIBranch knows about the rest of the mod. branch_plugin.py cannot give it that, because it builds the town alone
TOWN = {
    "PitBox": "PitBox", "People": ["Brokk", "Asgrim", "Flavian", "Hallbera"], "Meals": "SICrewFood",
    "Tools": "SICrewTools", "Pickaxe": "0E3C16", "HerPickaxe": "SIHallberasPickaxe", "Porter": "Ketil",
    "Innkeeper": "01A66E", "Merchant": "01A672", "Store": "09CAF9"}


def plan(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def assemble(data):
    """The Builder with every record in its plugin. data is the installed Data folder."""
    site, pit, folk, words = plan("site.json"), plan("mine.json"), plan("people.json"), plan("talk.json")
    home, inns = plan("house.json"), plan("inns.json")
    wanted = {**mine.WANTED, **crew.WANTED, **story.WANTED, **law.WANTED, **house.wanted(home), **rooms.WANTED,
              **guests.wanted(inns), **payday.WANTED, **lodging.WANTED}
    builder = branch_plugin.Builder(site, stock(data, site, {**people.wanted(folk), **talk.wanted(words), **wanted}))
    builder.learn([{"name": name, "cell": f"{number:06X}"} for name, (number, _) in wanted.items()
                   if not re.fullmatch("[0-9A-F]{6}", name)])
    parts = [house.House(builder, home, plan(home["walk"])), mine.Mine(builder, pit, data),
             people.People(builder, folk), crew.Crew(builder, folk), story.Story(builder), law.Law(builder),
             shops.Shops(builder, data), talk.Talk(builder, words), land.Land(builder, land.start_land()),
             wares.Wares(builder, data), rooms.Rooms(builder, plan("rooms.json")), guests.Guests(builder, inns),
             payday.Payday(builder, plan("payday.json"), inns), lodging.Lodging(builder), heap.Heap(builder, data)]
    builder.build()
    for part in parts:
        part.add()
    parts[0].move()
    builder.extend("SIBranchQuest", "SIBranch", **TOWN)
    return builder


def build(data, scripts, pictures=False):
    """The files of the mod without its scripts, {path below Data: bytes}, after every check.

    scripts are the compiled ones by name. pictures adds those on our signs, which take some seconds.
    """
    files, master = assemble(data).plugin.files(), data / MASTER
    files |= textures() if pictures else {}
    for check in (esp.check, people.check, talk.check):
        found = check(files[NAME], master)
    kinds = {form: kind for form, (kind, _) in headers(master, esp.foreign(found.records)).items()}
    check_scripts(files[NAME], scripts, kinds)
    check_town(found, scripts["SIBranch"])
    check_looks(found, files, data)
    return files


def check_town(found, script):
    """Refuse a town that does not know one of its boxes, lists or people.

    These properties of SIBranch are Hidden, because the test battery plays towns of mere figures. So check_scripts()
    says nothing about a forgotten one, and the town would quietly go on without it.
    """
    quest = next(row for row in found.records if row.name == "SIBranchQuest")
    given = {name.lower() for item in esp.read_scripts(quest.kind, quest.first(b"VMAD")).scripts
             for name in item.properties}
    forgotten = [row.name for key, row in script.properties.items() if row.variable and key not in given
                 and row.type.lower().removesuffix("[]") not in VALUES]
    if forgotten:
        raise ValueError(f"nobody tells SIBranch about {', '.join(forgotten)}")


def check_looks(found, files, data):
    """Refuse a mesh or a picture that neither the game nor the mod has. Skyrim would show nothing there, or purple.

    If the pictures on our signs are not among the files, nothing is said about them.
    """
    known = {path for archive in data.glob("Skyrim - *.bsa") for path in archived(archive)}
    known |= {path.lower().replace("/", "\\") for path in files}
    painted = any(path.startswith("Textures/") for path in files)
    for row in found.records:
        for tag, payload in row.fields:
            if tag == b"MODL" or row.kind == b"TXST" and tag.startswith(b"TX"):
                folder = "meshes" if tag == b"MODL" else "textures"
                name = f"{folder}\\{payload[:-1].decode('cp1252')}".lower()
                if name not in known and (painted or not name.startswith("textures\\skyrimindustry\\")):
                    raise ValueError(f"{row} shows {name}, which neither the game nor the mod has")


def main():
    files = build(installed_game() / "Data", compiled(SCRIPTS), pictures=len(sys.argv) > 1)
    print(f"{len(esp.load(files[NAME]).records)} records, {len(SCRIPTS)} scripts. Every check holds.")
    for name, content in files.items() if len(sys.argv) > 1 else ():
        path = Path(sys.argv[1]) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()
