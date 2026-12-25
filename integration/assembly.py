"""The whole mod out of all plans: build it, and refuse what would not work.

    python -B -m integration.assembly            compile, build and check. Writes and installs nothing
    python -B -m integration.assembly <folder>   the same, and write the files there

Every module learns its names first and adds its records afterwards, so any plan can use any name.
"""
import json
from pathlib import Path
import re
import sys

from integration import branch_plugin as mod, crew, esp, law, mine, people, shops, story, talk
from integration.build_counter import installed_game
from integration.rehearse import compiled
from records import headers

HERE = Path(__file__).resolve().parent
# What SIBranch gets only here, because its own small builder knows no other module. All of these are Hidden, so
# check_scripts() says nothing about a forgotten one, and the town would quietly run without people
BRANCH = dict(PitBox="PitBox", People=["Brokk", "Asgrim", "Flavian", "Hallbera"], Meals="SICrewFood", Tools="SICrewTools",
              Pickaxe="0E3C16", HerPickaxe="SIHallberasPickaxe", Porter="Ketil", Innkeeper="01A66E", Merchant="01A672", Store="09CAF9")


def assemble(data):
    """A builder with every record. data is the installed Data folder."""
    read = lambda name: json.loads((HERE / name).read_text(encoding="utf-8"))
    site, land, plan, words = read("site.json"), read("mine.json"), read("people.json"), read("talk.json")
    wanted = {**mine.WANTED, **crew.WANTED, **story.WANTED, **law.WANTED}
    builder = mod.Builder(site, mod.stock(data, site, {**people.wanted(plan), **talk.wanted(words), **wanted}))
    builder.learn([{"name": name, "cell": f"{number:06X}"} for name, (number, _) in wanted.items()
                   if not re.fullmatch("[0-9A-F]{6}", name)])
    parts = [mine.Mine(builder, land, data), people.People(builder, plan), crew.Crew(builder, plan), story.Story(builder),
             law.Law(builder), shops.Shops(builder, data), talk.Talk(builder, words)]
    builder.build()
    for part in parts:
        part.add()
    builder.extend("SIBranchQuest", "SIBranch", **BRANCH)
    return builder


def build(data, scripts, pictures=False):
    """{path below Data: bytes} without the scripts, after every check. pictures adds those on our signs, which take time."""
    files, master = assemble(data).plugin.files() | (mod.textures() if pictures else {}), data / mod.MASTER
    blob = files[mod.NAME]
    esp.check(blob, master)
    people.check(blob, master)
    talk.check(blob, master)
    found = esp.load(blob)
    kinds = {form: kind for form, (kind, _) in headers(master, esp.foreign(found.records)).items()}
    mod.check_scripts(blob, scripts, kinds)
    quest = next(row for row in found.records if row.id & 0xFFFFFF == mod.IDS["SIBranchQuest"])
    given = esp.read_scripts(quest.kind, quest.first(b"VMAD")).scripts[0].properties
    if BRANCH.keys() - given.keys():
        raise ValueError(f"SIBranch lacks {', '.join(sorted(BRANCH.keys() - given.keys()))}")
    return files


def main():
    data = Path(installed_game()) / "Data"
    files = build(data, compiled(mod.SCRIPTS), pictures=len(sys.argv) > 1)
    print(len(esp.load(files[mod.NAME]).records), "records,", len(mod.SCRIPTS), "scripts. Every check holds.")
    for name, content in files.items() if len(sys.argv) > 1 else ():
        path = Path(sys.argv[1]) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


if __name__ == "__main__":
    main()
