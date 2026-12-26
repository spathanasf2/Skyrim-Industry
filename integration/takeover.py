"""Rehearse an update of the mod: a save made with one release goes on with the files of another. Starts no game.

    old = world_of(*release(folder with the older zips))
    old.game.play(50)
    game = take_over(old, old.game.save(), world_of(*release(folder with the newer zips))).load()

The rules were read in SkyrimSE.exe 1.7.104 and seen in the running game on 25 December 2026:

- The new files are read first, script properties included. What the save knows is laid over them, for a script by the
  name and type of each variable. So a new property has the plugin's value and a new variable that of the new script,
  but an old property keeps its old value, whatever the new plugin says.
- A quest that the save does not know starts, a known one never again. New aliases of a known quest stay empty.
- A thing that a script has named stays where it was, even if the new plugin puts it elsewhere.
- A function that was waiting goes on with its old instructions. Its calls reach the new script.
"""

from pathlib import Path
import zipfile

import branch_one
from integration import pex, rehearse
from integration.branch_plugin import HEAVY_COIN, NAME
from integration.fake_game import Actor, Alias, ObjectReference, Quest
from integration.vm import Array, Instance, Thing


# What a save keeps of a thing besides its scripts. All the rest comes from the new files
STATE = frozenset("""items disabled locked opened blocked gone running stopped done goals value reference public bounty
    deaths given waiting box values dead died gone_from_sight still follower ranks worn perks current way seat arrived
    told seen hour lived looks""".split())
PLACE = {"cell", "position", "heading"}  # A save keeps it for people and for whatever a script has named
CREATED = 0xFF  # The top of the number of a thing that a script has placed


def release(folder, heavy=True):
    """What the zips of a release hold, as ({plugin: bytes}, {script: bytes}). heavy adds the weight of coin."""
    plugins, scripts = {}, {}
    for name in (NAME, HEAVY_COIN)[:1 + heavy]:
        with zipfile.ZipFile(Path(folder, name).with_suffix(".zip")) as archive:
            for path in archive.namelist():
                if path.lower().endswith(".esp"):
                    plugins[path] = archive.read(path)
                elif path.lower().endswith(".pex"):
                    scripts[Path(path).stem] = archive.read(path)
    return plugins, scripts


def world_of(plugins, scripts, **options):
    """A simulated game with these files, as a rehearse.World."""
    return rehearse.World(plugins, {name: pex.read(data) for name, data in scripts.items()}, **options)


def branch_of(game):
    return next(thing for thing in game.things if "sibranch" in thing.scripts)


def books(game):
    """Every variable of the branch that is not an object, by its name in lower case."""
    values = branch_of(game).scripts["sibranch"].values
    return {name: list(value) if isinstance(value, Array) else value
            for (_, name), value in sorted(values.items()) if not isinstance(value, Thing)}


def first_release(game):
    """The town in a game of the first release, as a Branch of branch_one.py. branch.adopt() goes on with it."""
    found, town = books(game), branch_one.Branch()
    for key in (*branch_one.OPENING, "strike_first", "strike_short", "strike_lost", "rescue"):
        setattr(town, key, found[key.replace("_", "")])
    town.notice, town.short, town.notice_day = (found[key] for key in ("noticekind", "noticeshort", "noticeday"))
    town.hour = max(0, found["hour"])  # -1 on the evening before the branch opens
    town._row = {key: found[key.replace("_", "")] for key in (
        "shift_cash", "shift_claim", "delivered", "paid", "ordered", "made", "sold")}
    return town


def take_over(old, saved, new):
    """The game that goes on. Follow it with load(), which tells the scripts that a save has been loaded.

    old is the World that made the save, and saved the game in it. new is a World of the new files in which nothing
    has happened yet. It is used up.
    """
    game, fresh = saved.save(), new.game
    known = {key: game.names[thing.name] for key, thing in old.forms.items() if thing.name in game.names}
    keys, twins = {id(thing): key for key, thing in new.forms.items()}, {}
    for name, thing in fresh.names.items():  # By its number, or by its name if it has none in a file
        there = known.get(keys[id(thing)]) if id(thing) in keys else game.names.get(name)
        twins[id(thing)] = there if type(there) is type(thing) else thing  # What was of another kind is lost
    pinned = _named_by_scripts(old)
    pinned = {id(thing) for key, thing in known.items() if old.forms[key].name in pinned}
    added, begun = [], []  # Things that the save does not know, and known ones with a script that is new
    for thing in fresh.names.values():
        there = twins[id(thing)]
        if there is thing:
            added.append(thing)
        elif _bring_up_to_date(there, thing, game, fresh, twins, id(there) in pinned):
            begun.append(there)
    for thing in added:
        _bring_up_to_date(thing, thing, game, fresh, twins)
    for thing in added:
        if isinstance(thing, Alias) and thing.quest not in added:
            thing.reference = None
    _settle_in(game, fresh, twins, {id(thing) for key, thing in known.items() if key[0] != "skyrim.esm"})
    for thing in game.names.values():
        if getattr(thing, "follows", None):
            thing.disabled = thing.follows.disabled != thing.against
    game.journal += [_here(move, twins) for move in fresh.journal if move.target in added]  # What they brought along
    for quest in (thing for thing in added if isinstance(thing, Quest) and thing.running):
        for thing in game.things:
            if game.quest_of(thing) is quest:
                for _ in range(1 if quest.run_once else 2):
                    game.send(thing, "OnInit")
    for thing in begun:
        game.send(thing, "OnInit")
    return game


def _here(value, twins):
    """The same value with the things of the game that goes on."""
    if isinstance(value, Thing):
        return twins.get(id(value))
    if isinstance(value, Array):
        return Array(value.kind, (_here(item, twins) for item in value))
    if isinstance(value, dict):
        return {_here(key, twins): _here(item, twins) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        items = [_here(item, twins) for item in value]
        return value._make(items) if hasattr(value, "_make") else type(value)(items)
    return value


def _named_by_scripts(world):
    """The names of the things that some script of these plugins names."""
    return {item.name for thing in world.game.things for row in thing.scripts.values() for value in row.values.values()
            for item in (value if isinstance(value, Array) else [value]) if isinstance(item, ObjectReference)}


def _bring_up_to_date(there, thing, game, fresh, twins, pinned=False):
    """Give a thing of the game what the new files say about it, except for what the save knows better. there and
    thing are the same for one that the save does not know. Returns whether a script begins on a thing that was there
    before. Scripts of quests and aliases begin only with their quest."""
    keeps = {"name", "scripts"}
    if there is not thing:
        keeps |= STATE | (PLACE if pinned or isinstance(there, Actor) else set())
    if there is not game.player:  # Nothing of the player comes from a plugin
        figures = there.figures if isinstance(there, Quest) else {}
        vars(there).update({name: _here(value, twins) for name, value in vars(thing).items() if name not in keeps})
        if isinstance(there, Quest):  # The quest's own copies of the figures that it shows
            there.figures.update((figure, value) for figure, value in figures.items() if figure in there.figures)
    rows, begins = {}, False
    for script, row in thing.scripts.items():
        values = _here(row.values, twins)
        earlier = there.scripts.get(script) if there is not thing else None
        if earlier:
            values.update(_still_known(earlier.values, game.program, fresh.program))
            if earlier.state.lower() not in fresh.program.states(script):
                earlier.state = ""
        else:
            begins |= not isinstance(there, (Quest, Alias))
        rows[script] = row = earlier or row  # Functions that wait belong to the earlier one
        row.program, row.values, row.thing = fresh.program, values, there
    there.scripts = rows
    return begins


def _still_known(values, before, after):
    """The saved values whose variable the new script has too, under the same name and with the same type."""
    def kind(program, owner, name):
        script = program.scripts.get(owner)
        return script and name in script.variables and script.variables[name].type.lower()

    return {(owner, name): value for (owner, name), value in values.items()
            if kind(after, owner, name) == kind(before, owner, name)}


def _settle_in(game, fresh, twins, ours):
    """Names, numbers in the new load order, people, timers and waiting functions. ours are the ids of the mod's older
    things. Those that the new files no longer have are gone."""
    names, forms = {}, {}
    for name, thing in fresh.names.items():
        names[name] = there = twins[id(thing)]
        there.name = name
        if getattr(thing, "id", 0):
            there.id, forms[thing.id] = thing.id, there
    stay = {id(thing) for thing in names.values()}
    for name, thing in game.names.items():
        if name not in names and id(thing) not in ours | stay:
            names[name] = thing
            if getattr(thing, "id", 0):
                forms.setdefault(thing.id, thing)
    created = [thing for thing in names.values() if getattr(thing, "id", 0) >> 24 == CREATED and id(thing) not in stay]
    game.living = [twins[id(one)] for one in fresh.living] + [one for one in game.living if one in created]
    game.things = [twins[id(thing)] for thing in fresh.things] + [thing for thing in created if thing.scripts]
    game.names, game.forms, game.files = names, forms, list(fresh.files)
    game.program, game.kinds, game.doors = fresh.program, fresh.kinds, fresh.doors
    game.timers = {key: stop for key, stop in game.timers.items() if key[0] in game.things}
    for thread in list(game.threads):
        rows = [frame.instance for frame in thread.frames if frame.instance]
        rows += [thread.call.target] if thread.call and isinstance(thread.call.target, Instance) else []
        if any(row.key not in fresh.program.scripts or row.thing not in game.things for row in rows):
            game.end(thread)
