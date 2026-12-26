# Rare gear

An optional add-on. The chests of a dungeon hold one enchanted piece or a little more on average, and a smith's chest half a dozen or more. With SIRare.esp most chests and shops hold about a tenth of that, so a flaming axe on a counter is worth a second look. What people wear stays as it is, so a whole dungeon keeps about a third. The bank, the mine and the smithy of [Skyrim Industry](BRANCH.md) do not need it, and it does not need them.

**Status** · Its lists and dials have run in Skyrim, in a test room. Nobody has played with it yet. [The evidence](#evidence) is below.

## What it changes

Skyrim fills chests, shops and pockets from lists. This plugin puts a gate before the enchanted weapons, armour and jewellery on 36 of them. A gate stays shut in 90 of 100 cases, in the pockets of ordinary people in 95.

| Enchanted weapons, armour and jewellery on average, without → with rare gear | Level 1 | Level 20 | Level 50 |
| --- | ---: | ---: | ---: |
| In the chests of a dungeon | 1.12 → 0.12 | 1.24 → 0.13 | 1.32 → 0.14 |
| In a whole dungeon, with what people wear and what lies about | 1.45 → 0.44 | 1.71 → 0.60 | 1.83 → 0.64 |
| In the chests of a dungeon on Solstheim or from another official extra | 2.07 → 0.82 | 2.25 → 0.86 | 2.39 → 0.94 |
| In Ulfberth's chest at Warmaiden's | 5.6 → 0.6 | 8.8 → 0.9 | 9.3 → 0.9 |
| In the chests of all 146 shops together | 182 → 39 | 275 → 63 | 292 → 68 |

The first two rows are the means of the 202 dungeons of Skyrim itself, the third that of 39 others. **Robes, staffs, amulets of the gods and pieces with a name are not counted,** because they stay about as frequent as they were. With them a dungeon of Skyrim holds two more.

Where a gate stays shut, nothing comes instead. So a chest can hold one thing less, and shops have less to sell. Whoever learns enchantments by taking pieces apart meets fewer of them. Nothing else gets rarer, dearer or weaker.

## What it leaves alone

- **What people wear and carry in a fight.** Bandits, their chiefs, draugr and vampires have the gear they always had, so fights stay as hard. Only the chief's chest is poorer. Whoever wants his enchanted axe has to take it from him. The cultists and temple guards of two official extras carry what ordinary people have in their pockets, so a ring is seldom among it now.
- **What somebody hands you for a quest**, pieces with a name, and whatever has been put on a table or a rack. But a chest at the end of a quest or of a treasure map is a chest like any other.
- **Plain gear of glass, ebony, daedric or dragon make.** It is as frequent as before.
- **Robes of mages, amulets of the gods, and staffs.** Only the best chests of Falmer, draugr and warlocks hold fewer staffs.
- **Some shops.** The fences of the thieves and the fletcher in Solitude draw from lists that quests or people use too. Most lists of Solstheim are its own, for shops as well as for chests. There much or all of it stays.
- **What is there already.** A chest that has been filled keeps its things until the game fills it again: a shop at the first trade after two days, a cave ten days after your last visit, or thirty if you have cleared it. The same is true when you turn a dial. So an older save changes little by little.

## Turn it down or off

There are three dials. Each says in how many percent of all cases nothing comes. Open the console with the key above Tab and enter what you want to change:

```text
set SIRareBoxes to 90
set SIRareShops to 90
set SIRarePockets to 95
```

These are the values at the start. **At 0 every chance is that of the stock game.** At 50 half of the pieces come through, at 100 none. The save keeps what you have set. It holds for everything that is filled from then on.

To be rid of the plugin, take it out: `python -B -m integration.install --no-rare` builds Skyrim Industry again without it, or switch it off in your mod manager. When you load your save, Skyrim says that something is missing. Go on without it and save again. The plugin has no scripts and puts nothing of its own into the world. What was found stays with whoever has it.

## Install

You need Skyrim Special Edition 1.7.104 and Python 3.10 or later, because the plugin is built from your own copy of the game. Skyrim Industry [needs the Creation Kit as well](BRANCH.md#install-update-remove). Close Skyrim first.

| | |
| --- | --- |
| Together with Skyrim Industry | `python -B -m integration.install --rare`. Later updates keep it until you say `--no-rare`. |
| With a mod manager, or alone | `python -B -m integration.rare` writes `build/branch/SIRare.zip` and installs nothing. |

It can join a game in progress. Skyrim may ask about the load order when you load a save. Choose the current one, because the saved one would switch the plugin off.

## With other mods

- **Two mods that change the same list do not mix.** Skyrim takes the whole list from the plugin that comes last in the load order. If that is the other mod, this list gives as much as the other mod says, and all others stay rare. If it is SIRare.esp, whatever the other mod has added to this list is missing. Nothing breaks either way. Put the one last whose word should count. The 36 numbers are in [rare.json](../integration/rare.json), and xEdit shows who else changes them.
- **Things that a mod brings in lists or chests of its own** come as often as that mod wants.
- **Things that a script adds to one of the 36 lists** while the game runs, as some official extras do, do not pass a gate. They come as before.
- The builder looks only at Skyrim's own 80 files. It stops if one of them changes a list, for example after an update of the game. With `--no-rare` Skyrim Industry can still be updated then.

## At the smithy of Skyrim Industry

The two do not disturb each other. They change no record in common, and prices, wages, iron and orders are the same with and without rare gear. The four shops of Whiterun that have such pieces hold fewer: together 0.8 instead of 8.5 at level 1, and 1.4 instead of 13.9 at level 20. This is what Ulfberth's window holds, by exact calculation. He has more in his chest, because a smith does not sell jewellery.

| In Ulfberth's window, on average, without → with rare gear | Level 1 | Level 20 |
| --- | ---: | ---: |
| Enchanted pieces on a quiet day | 3.6 → 0.4 | 6.7 → 0.7 |
| The same while swords are dear | 3.4 → 0.3 | 6.4 → 0.6 |
| Swords of his own on a quiet day | 1.50 → 1.35 | 1.62 → 1.36 |
| Swords of his own while swords are dear | 0 | 0 |

The difference in his own swords is the enchanted ones. In bad times all of them are gone either way. With rare gear an enchanted axe is then seldom there as a way round the dear ones.

The finished mod was also played in the simulated game with its real scripts, 120 visits for each case. Our own rack showed 10 swords in every visit, at 78 on a quiet day and at 466 at the very worst, with and without rare gear. The enchanted pieces in the window came as calculated, and the books had no fault.

## Evidence

- **Seen in the running game**, on 26 December 2026, session `rare-lists`. In 12 chests of smiths lay 3 and, in a second round, 11 enchanted pieces with the dials as built, 62 with the dials at 0 and none at 100. The same four counts were 2, 2, 17 and none in 40 chests of bandit chiefs, 1, 3, 25 and none in 25 Dwemer chests, and 11, 15, 115 and none in 8 chests of jewellers. A dial that was turned stayed so through a save. The player was of level 1. That plugin also changed 56 lists of plain gear, which this one leaves alone. All 90 records of this one were in it, the same but for the names of our own lists.
- **Read in the installed files.** Behind the 51 gates lie 3,762 different pieces, and every one is enchanted. Only chests, shops, pockets and one machine in a puzzle draw from the lists. No outfit does, no quest gives anything out of them, and nothing out of them lies about. With the dials at 0 each list has the rows of the stock one, byte for byte.
- **Calculated** from the finished plugin and the installed lists, without dice: both tables. The tools for that are not part of this repository.
- **Not seen yet:** this very plugin without those 56 lists, the plugin in an older save, its removal from one, a character of a higher level, the three console commands, and a real evening with it.

[The tests](../tests/test_integration_rare.py) repeat what was read in the files, but not the tables: `python -B -m unittest tests.test_integration_rare`.
