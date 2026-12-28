# The Skyrim side

- [The finished mod](#the-finished-mod): what it is made of, its numbers, and what an older save needs. [The guide](../docs/BRANCH.md) explains what a player can do and how the town works.
- [People and conversations](#people-and-conversations): how a plan is written.
- [Rehearse without Skyrim](#rehearse-without-skyrim) plays the compiled scripts in a simulated game.
- [Let Skyrim test itself](#let-skyrim-test-itself) replaces most manual trials with one command.
- [Install the mod without a mod manager](#install-the-mod-without-a-mod-manager).
- [One account at the test counter](#m0--one-account-at-the-test-counter) is the older M0 prototype. The battery now covers its round trip.
- [The Riverwood chest](RIVERWOOD.md) compares merchant stock with and without the respawn flag.

Everything here needs Skyrim Special Edition and its Creation Kit, with `Data\Scripts.zip` unpacked into the Data folder. Only the live tests open a window. Never start the stock compiler yourself, because it makes Windows offer an old .NET.

## The finished mod

```powershell
python -B -m integration.assembly
python -B -m integration.branch_plugin
```

The first command compiles, builds and checks the whole mod and packs nothing. The second one also packs it into `build/branch/SkyrimIndustry.zip` for a mod manager. Neither installs anything.

[assembly.py](assembly.py) is the only place where the finished plugin is made. Package, installer, live sessions and tests take it from there. Each part first learns its names and adds its records afterwards, so any plan can use any name. Every record has one owner:

| Part | Python | Plan | Scripts |
| --- | --- | --- | --- |
| Town, boxes, books, sheets, and the rooms in which the bank began | [branch_plugin.py](branch_plugin.py) | [site.json](site.json), [texts.py](texts.py), [bank_map.json](bank_map.json) | [SIBranch](scripts/SIBranch.psc), SIPlayer, SITeller, SIForgeBook, SINotice, SIShelf, SIGate, SISheet |
| The bank's house, the way there, and the move | [house.py](house.py) | [house.json](house.json), [house_map.json](house_map.json) | [SIHouse](scripts/SIHouse.psc), [SIKept](scripts/SIKept.psc), SIOldOwner |
| The mine | [mine.py](mine.py) | [mine.json](mine.json) | |
| People and their days | [people.py](people.py) | [people.json](people.json) | |
| The crew | [crew.py](crew.py) | people.json | [SICrew](scripts/SICrew.psc), SIPlace |
| Letter, errand, journal | [story.py](story.py) | texts.py | [SIStory](scripts/SIStory.psc), SILetter |
| The law | [law.py](law.py) | | [SIWatch](scripts/SIWatch.psc), SIOwned, SIPurse |
| The ordinary shops | [shops.py](shops.py), [price_ext.py](price_ext.py) | | [SIShops](scripts/SIShops.psc), SIShopkeeper |
| Conversations | [talk.py](talk.py) | [talk.json](talk.json) | [SITalk](scripts/SITalk.psc), SIAnswer, SISpeaker |
| The land behind it all, its clock, and who hears of new numbers | [land.py](land.py) | [fabric/](../fabric/core.py) | SIFabric, [SIFabricClock](scripts/SIFabricClock.psc), SIFabricPlayer, [SIStreet](scripts/SIStreet.psc) |
| Bread, ale, mead and ingots at the prices of the land | [wares.py](wares.py) | | [SIWares](scripts/SIWares.psc), SIWaresKeeper |
| Rooms over the shops, lived in or boarded up | [rooms.py](rooms.py) | [rooms.json](rooms.json) | [SIRooms](scripts/SIRooms.psc) |
| Guests of the two inns, and what they have in their pockets | [guests.py](guests.py) | [inns.json](inns.json) | [SIUsher](scripts/SIUsher.psc), [SIPockets](scripts/SIPockets.psc), SIGuest |
| Pay in person at two farms: the bag from the bank, the line, and who was not paid | [payday.py](payday.py) | [payday.json](payday.json) | [SIPayBag](scripts/SIPayBag.psc), [SIPayline](scripts/SIPayline.psc), SIPayer, SICoinBag, SIPayday |
| Rooms at the two inns, their price, and who sleeps there | [lodging.py](lodging.py) | | [SILodging](scripts/SILodging.psc), SILodgingPlayer, SILodgingAnswer, and an SIUsher of its own |
| Gold on the ground, and who carries too much of it | [heap.py](heap.py) | | [SIHeap](scripts/SIHeap.psc), [SIHeapPlayer](scripts/SIHeapPlayer.psc), SIHeapMark, SIGold |

**The clock and the street.** Before an evening [the clock](scripts/SIFabricClock.psc) asks SIStreet.Before(), after it SIStreet.News(). A part extends [SIPart](scripts/SIPart.psc) and answers both. Each is asked on a thread of its own, in this order: gold on the ground, payday, pockets, wares, rooms. All together have two seconds, and who is late is asked again the next evening. So whatever happened in the street is in the books before people decide what to do. SIPockets.psc says for which homes each of the nineteen faces of the Mare stands, and puts the coin into their pockets that the books say they leave there tonight. The package asks only for that coin. SIGuest.psc, on an alias for each of them, hears what goes to the player and back. Before the next evening that becomes `Loot` and `Gift`.

Below them lie [esp.py](esp.py) for plugins, [navmesh.py](navmesh.py) for walk maps, [signpaint.py](signpaint.py) for the painted signs, [pex.py](pex.py) for compiled scripts and [compile.py](compile.py) for compiling. The project holds nothing of the game. Rooms, faces and voices are borrowed by number while building.

**What can be left out**, if Skyrim does not like it: the dear prices ([shops.py](shops.py) says what changes with them), the places on the compass in house.json and mine.json, and the guards' sentence, the second quest of talk.json. Of the land one can leave out the wares, the rooms (in a running game SIRoomsBoards set to 0 takes the boards away) and the guests, the paydays (then the books alone pay), the rooms for rent (then both inns are as in the stock game) and the gold on the ground, each before a release and by its line in assembly.py. The paydays need the guests. The land itself has to stay while one of them is in. The rest goes on without them, and so do the live sessions.

### Numbers

Saves refer to a form by its number. A number never moves and is never used twice, also not for something that is gone. [released.json](../tests/fixtures/released.json) holds those of every release, and a test guards them.

| Numbers | Used for |
| --- | --- |
| 800 to 833 | The town: quest, owners, boxes, books, pages, the bank's rooms and their walk map |
| 840 to 848, F20 to F56 | Models, signs, lights and marks on the way to the bank. F2D is kept for a loading screen. |
| 860 to 89E | Letter and errand, pages, the sheets at the bank's door and the shaft. 862, 863 and 89F are free. |
| 900 to 9C7 | Places in the bank's first rooms and at the smithy. Strongbox 908 and account book 909 stand in the house now. 906 and 985, gate and sign of the first release, are hidden. |
| B00 to BAA | Conversations, and Solveig |
| C01 to C87 | People, clothes, packages, marks |
| D00 to D20 | The law |
| E00 to E51 | The mine |
| 1101 to 116B | The crew |
| 1300 to 133C | The shops. 1303 is free |
| 1600 to 1677 | The bank's house: the quest that moves in, marks, furniture, signs, the cellar with the strongroom, Severio's things at his farm. 1628 to 162A, 1671 and 1680 belonged to trial versions and stay unused. 1609 to 160F, 1619 to 161F, 1678 to 167F and 1681 to 16FF are free |
| 1700 to 1702, 1800 to 1863, 1940 | The land: books, clock, street, and the globals that the street sees. 1800 + 20 t + i is number i of town t, 1900 + 16 a + b the carts between a and b, so 1703 to 1AFF are kept for the other eight towns and all roads |
| 1B00 to 1B5F | Bread, ale, mead and ingots: quest, lists, desk, marks of the tables (1B10), copies (1B20 bread, 1B30 ale, 1B40 mead, 1B50 ingots). 1B0A to 1B0F, 1B16 to 1B1F, 1B2A to 1B2F, 1B3C to 1B3F, 1B4C to 1B4F and 1B60 to 1BFF are free |
| 1C00 to 1CDB | Rooms over the shops: quest, switch, boards, marks (1C10, 1C20) and what follows them (1C30, 1C90). 1C06 to 1C0F, 1C1C to 1C1F, 1C2C to 1C2F, 1C7A to 1C8F and 1CDC to 1CFF are free |
| 1D00 to 1DDE | Guests of the inns: quest, faction, closed room, packages (1D04), its floor (1D10), furniture (1D20, 1D28), what cuts its tables out of the walk map (1D30, 1D38), then twenty numbers each for people, faces, who stands there, and places (1D40 for the Mare, 1D90 for the Bee and Barb). 1D0E, 1D0F, 1D19 to 1D1F, 1D25 to 1D27, 1D2B to 1D2F, 1D31 to 1D37, 1D39 to 1D3F, the last number of each twenty, 1DDF and 1DE3 to 1DFF are free |
| 1DE0 to 1DE2 | Pockets of the guests of the Mare: the quest SIPocketsQuest, the price of a mug (SIMug) and the till |
| 1E00 to 1E8B | Paydays: quest, till, three bags (1E02), the way to the bank (1E05), what the unpaid say (1E06 to 1E0A). Then Chillfurrow (1E20) and Pelagia (1E60) with 64 numbers each: two quests, packages, desk, barrel and what cuts it out of the walk map, bags, fields, then the packages (+10) and marks (+20) of twelve places. 1EA0 to 1EDF is kept for a third farm. The rest up to 1EFF is free |
| 1F00 to 1F5B | Rooms at the inns: quest, faction, closed room, a second SIUsher (1F04), what a lodger says (1F05 to 1F09), the answer "none left" (1F0A), three globals, a sack (1F0E), the closed room's floor (1F14). Then the Mare (1F20) and the Bee (1F40): a mark, packages, bedrolls (+8), seats (+B), sacks (+D), people (+10), faces (+13), who stands there (+16), two globals (+1A). 1F0F to 1F13, 1F16 to 1F1F and 1F5C to 1FFF are free, and in each of the two rows +F, +19 and +1C to +1F |
| 2000 to 2014 | Gold on the ground: quest, pieces of road, the spell of whoever carries too much and its two effects, a box for weighing (2005), purses, sacks and pieces of a heap (2010). 2006 to 200F and 2015 to 20FF are free |
| A00000 and up | Pieces of the stock building, each at its own number moved up by A00000 |

Kept for later releases: 1200 to 12FF for the second market, 1400 to 14FF for makers and masterworks, 1500 to 15FF for hard times, 2100 to 21FF for the broker, E60 to E9F for the owned bank and F00 to F09 for a stash. Hard times also needs the value Variable08 of each person, and the market between x 24200 and 24630, y -7980 and -7550.

### What other scripts can ask the town

No script but SIBranch changes a figure of the town. It counts its boxes and pockets, runs every missed hour in order and then answers. Each action returns what really moved, or -1 if the books were in use.

| | Names in SIBranch |
| --- | --- |
| Prices | `SwordPrice`, `IronPrice` in percent. `Offer()`, `Reward()`, `Retail()` in coins |
| The crew | `CrewState` (0 paid, 1 late but digging, 2 out for food), `HungryDays`, `IdleDays`, `HandsLeft`, `DayOf(who)`, `HasSupper(who)`, `InnTakings` |
| Wages | `OwedWages`, `Pouched`, `WagesLacking`, `WagesOnTheRoad`, `Owing`, `DaysToPayroll`, `CaptainPaid` |
| Coin and iron | `VaultCoin`, `PlayerAccount`, `OwnMoney`, `TakenHome`, `IronStock`, `SwordStock`, `PitIron`, `LastLoad`, `OnTheShelf`, `Overdue` |
| What a count found missing | `MissingCoin`, `MissingTakings`, `MissingGoods`, `MissingPit`, `MissingLoad` |
| What people remember until a sword has its usual price again | `IdleDays`, `Recovering`, `Strayed`, `CaptainHelped`, `Bought` |
| To do | `Deposit`, `Withdraw`, `Entrust`, `HandOver`, `FirstVisit`, `SellIron`, `DeliverSwords`, `BuyOnAccount`, `SoldOver` |

- **Two values of a person say what he does.** Variable06 is `DayOf`: 0 works, 1 waits, 2 looks for food, 3 has left town, 4 begs and keeps the pickaxe that somebody gave her. Variable07 is 1 if he goes to the inn tonight. For a guest of the inns it is 1 while they stand aside because they found no way to a seat. Packages and greetings ask for nothing else.
- **The books give way.** Everything in a box or a pocket is counted before a rule runs. So move real things and let the town find out.
- **Coin and iron add up.** The general store's coin and the goods of the stock merchants are outside. They come and go as in the stock game.
- **Nothing that a player has made is lost.** Never use `RemoveItem` without a receiver on something that he may have improved. Never use `EquipItem` for something that somebody does not have, because the game would make one.

### What an older save needs

A save keeps every variable and property of a script by its name, and the place of everything that a script names. The plugin decides the rest: texts, looks, ordinary scenery. So

- never rename a script, a variable, a property or a state, and never change a type or the parameters of a function,
- let a new variable mean "nothing yet" with its first value, and bring old books up to date in `SIBranch.Migrate()`, which knows them by the number `version`,
- give a property a new name if old saves need another value, because an old one keeps what it had,
- put new things into quests of their own, which start by themselves in an old save, and give the town's old quest no new alias,
- give whatever has moved a mark at its new place, if a script has named it: the key `kept` in a plan, with a new number. `SIKept` fetches the thing. The game turns it only while somebody is near, so the mark looks again when he comes. A place on the compass needs one as well, because quests of the stock game borrow such places,
- never move anything that is fixed, such as furniture, after a script has named it. No script can fetch it. Hide it with the key `until`, and put a new one there,
- never change the buttons of a page in front of which a script waits. A save can have caught the old script there, and it goes on counting the old ones. Give the new page a number and a property of its own, like the order book,
- never load a save with an older release than the one that made it.

### Before a release goes out

```powershell
python -B -m integration.branch_plugin
python -B -m integration.releases
python -B -m integration.releases --record
```

1. All tests pass.
2. [releases.py](releases.py) compares the new package with every release that is kept in the ignored `.local/releases`. It refuses a package that is older than the sources. Nothing may be lost. For each step `Migrate()` has to follow. [takeover.py](takeover.py) plays old saves with the new files, and the tests do so with dozens.
3. The last command adds the new numbers to released.json. A test asks for it as soon as one is missing.
4. The live tests `battery` and `takeover` hold in Skyrim.
5. Keep the package in `.local/releases`, with a save that was made with it in the middle of business. Every later release has to take it over. The second release belongs into the folder `town-2`, where the tests look for it. Until then a package of it in `build/releases/town-2` does.

## People and conversations

The code knows how. [people.json](people.json) says who, where and when, and [talk.json](talk.json) who says what. [texts.py](texts.py) has the pages behind the answers. `python -B -m integration.texts` prints each of them as the game's box breaks its lines.

- **A row's keys are the arguments of the method that reads it.** The docstrings of `People` and `Talk` therefore describe the format. An unknown or missing key stops the build. The key `_` is a remark.
- **Names work across all plans.** Six digits stand for a form in `Skyrim.esm`, and `Player` for the player.
- **Never change an `id` or the `alias` of a speaker.** Saves refer to them.
- **A script property takes only values of its own type.** A `Float` needs 8.0. The game would drop an 8 without a word, so the build refuses it.

```json
{"globals": [{"name": "SIRain", "id": "2200"}],
 "markers": [{"name": "Oven", "id": "2210", "form": "000034", "cell": "SIWhiterunBranch", "at": [0, 0, 65], "persistent": true}],
 "packages": [
  {"name": "SIPackBake", "id": "2220", "template": "Sandbox", "values": {"place": ["near", "Oven", 200]},
   "start": 6, "hours": 12, "when": [["GetGlobalValue", "SIRain", "==", 0]]}]}
```

A condition is `[function, what it asks for, comparison, value, who is asked]`. Everything in a list has to hold. In a list inside that list, one is enough. `FUNCTIONS` in [esp.py](esp.py) names the functions that can be asked. The same conditions decide what people do, which answer they give and what a whole quest says.

A person borrows the face and voice of somebody in the stock game whom hardly anybody meets. An answer shares a line that this voice has recorded. What matters stands in the player's own sentence or on the page behind the answer, because subtitles are off by default.

The bank's staff belongs to marks in the bank. Never let a package of theirs say "near the start", or they stay behind when the bank moves, as it has done once.

The game never complains. People stand there with a black face, do nothing or say nothing. So the checks read the finished file again and compare it with the installed game. Among other things they refuse

- a face that its owner has borrowed too, and a crime faction that takes no notice of crimes,
- an hour without a package, a package that never has its turn, one that opens locked doors, and one with which somebody greets and notices nobody,
- somebody in the bank whose package leads back to where the plugin has put him, because the bank may move again,
- people among whom a theft would be no crime, because no owner of the bank exists only once and tells the hold, or because the guard is an owner himself or a coward,
- a line that the speaker's voice has not recorded or that the game reads too late,
- a sentence that is missing, a figure that no script renews, and an answer that another one always forestalls,
- a function that an answer or a package calls in vain.

## Rehearse without Skyrim

```powershell
python -B -m integration.rehearse probe
python -B -m integration.rehearse battery
python -B -m integration.rehearse tour
python -B -m integration.rehearse days
```

The plugins and the compiled scripts run in a small simulated game. The last word can be the name of any [live test](#let-skyrim-test-itself). [vm.py](vm.py) executes the compiled instructions and switches between scripts where Skyrim may do so. [fake_game.py](fake_game.py) supplies clocks, menus and saves, and [fake_forms.py](fake_forms.py) boxes, doors, quests and other things that scripts touch. [rehearse.py](rehearse.py) reads the world back from the plugin itself, so a wrong link shows up too. [fake_turns.py](fake_turns.py) adds the order in which Skyrim lets waiting callers into a script, one with each picture of the screen. Use it where many ask the same script. The tests let thieves, customers, saves and long waits interrupt every step. They need the Creation Kit's compiler and are skipped without it.

In Skyrim most calls to the engine wait for the next frame. Add `--frame 0.016` to charge what the live probe measured, or `--pace 1/60` to let time pass in every call. With `--frame`, a single script takes about as long as in Skyrim. Many at once do not: eight towns took one and a half times as long there, and customers who crowd one bank were turned away far more often. So never judge by a rehearsal how long somebody has to wait in a crowd.

The simulated game knows only what we have learned about the engine. It finds mistakes in the scripts. It cannot prove that Skyrim behaves as assumed.

### With people and conversations

[fake_people.py](fake_people.py) and [fake_talk.py](fake_talk.py) let the people of a plugin live and speak. Their days, belongings and words come from the finished files, so a rehearsal tests the plans too. [market.py](market.py) opens the ordinary shops, with their chests, prices and barter windows. [fake_ground.py](fake_ground.py), [fake_inns.py](fake_inns.py), [fake_payday.py](fake_payday.py) and [fake_pockets.py](fake_pockets.py) know what falls to the ground, beds for rent, people whom a quest calls away, and pockets that the game makes anew at the first load. rehearse.py brings them all along.

```python
from pathlib import Path

from integration import assembly, branch_plugin, rehearse
from integration.build_counter import installed_game
from integration.fake_people import DISTURBANCES
from integration.fake_talk import speak_to

data = Path(installed_game()) / "Data"
scripts = rehearse.compiled(branch_plugin.SCRIPTS)
game = rehearse.world(assembly.build(data, scripts), scripts, skyrim=data / "Skyrim.esm").game
porter = game.person("Ketil")
game.play_until(lambda: porter.way)              # Until he sets out
game.play(0.2)                                   # Now porter.cell and porter.position are somewhere on the road
DISTURBANCES["is robbed"](game, "Ketil")         # The others: he dies, or is left alone for a moment or a month
game = game.load()                               # Save and load in the middle of the way. Then ask for him again
game.play(24)
game.audit()                                     # Every coin and every thing came from somewhere

clerk = game.person("Solveig")
game.player.arrive(game, clerk.cell, clerk.position)
talk = speak_to(game, clerk)                     # talk.offers has the sentences that the player can pick
talk.say("I'd like to see my account.", 7)       # Her answer opens the account book, and he presses button 7, "Leave"
```

- **People** take the first package that fits the hour and the conditions, those of a quest before their own. They look again at every full hour, every fifteen seconds near the player and a moment after `EvaluatePackage`. Their ways take time and lead through doors.
- **Repeat a test with `unseen=0`, `1` and `math.inf`.** In Skyrim, people whom nobody saw walked on, stood still for a while or were at the goal at once.
- **A sentence shows the quest's own copy of a figure**, as in Skyrim. What an answer does when it begins shows in the next list, and what it does at its end only in the one after that. `offers(game, person)` tells what somebody would talk about now, without a conversation.
- **What nobody has seen yet is marked as assumed** at the top of both modules. What only a stock person does all day or carries is not looked up. He stays where he is unless a test moves him.

## Let Skyrim test itself

```powershell
python -B -m integration.live battery
python -B -m integration.live takeover
python -B -m integration.live days
python -B -m integration.live tour
python -B -m integration.live heist
python -B -m integration.live errand
python -B -m integration.live removed
python -B -m integration.live house
python -B -m integration.live before
python -B -m integration.live moved
python -B -m integration.live siege
python -B -m integration.live land
python -B -m integration.live eve
python -B -m integration.live renew
python -B -m integration.live wares
python -B -m integration.live guests
python -B -m integration.live payday
python -B -m integration.live lodging
python -B -m integration.live heap
python -B -m integration.live rooms
python -B -m integration.live weeks
python -B -m integration.live probe
```

Each is one start of the game, and nobody has to touch the keyboard. Many save on the way and then let the player die. Skyrim loads the save it made last by itself, and the waiting script goes on in there. This shows whether everything survives a save without a second start. Add `--build` to compile and build without starting the game, or `--judge` and the folder of an earlier session to judge its log once more. [STATUS.md](../docs/STATUS.md#next-action) says which one is next.

- **Battery** plays ten towns side by side on one clock. They have no people and differ only in what happens to them. Each writes a journal, which [journal.py](journal.py) repeats in the reference. It also compares boxes, purse and books, sends several customers at one bank at once, and withdraws 100 coins after loading a save.
- **Takeover** puts a kept save of the first release in the place of its own. That game goes on with the new version. **Removed** goes on from there without the mod.
- **Days** plays the whole robbery in the finished mod. At each stop it compares people, pockets, boxes, books and the ordinary shop windows with the reference, and takes pictures. It says what each of them should show, but somebody has to look.
- **Tour** begins like somebody who knows nothing, at the city gate and in the street, and asks what the compass shows. Then it goes from stop to stop by day, in the rain and at night, uses both doors of the bank, travels to bank and mine by map, checks that every object stands where the plan puts it, and takes a picture at each stop. [tour.py](tour.py) does the comparing. Somebody still has to look at the pictures. The last one shows an open page. Add `--read OrderBook`, for example, for another one. The game shows only one page until somebody answers it.
- **House** spends a day and a night in the bank's house, in a new game. Everybody follows his own day, and it watches: the porter and the runner come and go, the guard makes his round, the clerk goes to bed, the old owner is at home, and two days later everybody comes to work. It tries doors and locks, climbs down to the strongbox and up again, also after the bank has closed, asks the compass, measures the light, and reads from its pictures what the crosshair holds ([crosshair.py](crosshair.py)).
- **Before** is the only one that plays an earlier release, with the package in `.local/releases/town-2`. It gets that game into trouble three times and saves it each time. **Moved** and **siege** go on with these saves and refuse to start without them. They find the newest ones by themselves.
- **Moved** goes on in three older games, one after another in one start: a robbed bank of the first release, a thief with a price on his head, and somebody with the wages in his bag. It looks at where the move has brought everybody and everything, lets him pay or deliver, and follows the books for five more days.
- **Siege** lets the battle for the city come after the move, before the move, and in an older game after the move and after Severio's death. The bank has to stand and work each time, and nobody may find his body in it.
- **Heist** plays a thief before the law, and **errand** the letter, the wages and a hungry miner.
- **Land** lets the land join a save of the first release and lives there for ten days, with an open barter window, a talk, four days at once and a save, a death and a load in the middle of a day. After each step the rows of the land have to be those of the rules, and nobody may wait longer than without it.
- **Eve** plays the package of `town-4b` for a week and saves in the full Mare on the evening before Whiterun's payday. **Renew** goes on with that save and refuses to start without it. The rows of the land have to be brought up to date once, every coin has to be there still, the masters have to pay on the first evening although nobody had counted anything out, nobody may run away, and nine evenings later every master has paid.
- **Wares** buys bread, ale and ingots at every counter of both towns, first at the prices that the land asks by itself, then in a bad year, and sells an ale and an ingot. Everybody has a bottle in their own pocket, which the window must not offer. What was paid has to be in the books after the next evening, once, and the merchants' own gold stays what it is. Somebody has to look at the pictures: each good has one row.
- **Payday** follows the bag of Chillfurrow from the farm to the bank and home, sees the hands of both farms come, stand in line and be paid, takes the bag at Pelagia in the middle, dies and loads, looks who is at the Mare that evening, and a week later kills whoever pays. Every coin has to be in a pocket or in the books.
- **Lodging** says what the land has reckoned and goes to both inns: a room for the price of the day, none left, somebody asleep in the bed for rent who sells it, people on bedrolls in the hall until morning, a room that outlasts a full house and ends a day later. Its talks begin by themselves. Somebody has to look at the pictures: the figure in the player's list, and whether anybody lies in a wall or in the way.
- **Heap** drops purses, sacks and a heap of ten million on the market, by the road and in a room, takes some up, lets the land take its part, saves, dies and loads, stays away for twelve days, and carries more coin than anybody can bear. It leaves six million in the room for rent at the Bannered Mare: as long as the bed is the player's nobody takes a coin of it, and on the evening after that the town does. Every room for rent in the ten towns has its bed and its walls in [heap.py](heap.py). It runs with coin that weighs.
- **Guests** takes coin out of pockets and puts some in, and visits the Bannered Mare and the Bee and Barb with thirty-four, seventeen and four guests in the books. It counts who comes, who sits and who is stuck, lets the Bee close at midnight, waits at the Mare until people come in by the door, and gives the place of a dead guest to somebody else. Somebody has to look at the pictures: rows of faces, and which evening was the full one. While the street door of an inn is locked, as that of the Mare during the battle for Whiterun, SIUsher keeps its guests at home.
- **Rooms** shows Whiterun and Riften with all, half and few of the homes lived in, at noon and at ten in the evening, and lets boards outlive a save and a load. Before the player's eyes no room may change. Somebody has to look at the pictures: at night an empty town has to be darker, and no light may come through the boards.
- **Weeks** begins a new game and lives about three weeks in both towns with everything together. No number is set by the test. It sees a payday in person and robs the other farm in the middle of one, saves, dies and loads in the full Mare, visits both inns, both streets by night and two barter windows, travels twice, leaves 20,000 coins by the road, lets 60 coins rain on every home of Whiterun on a dull day, and buys beds until none is left. Until the first payday every number has to be the one that the rules in [fabric/](../fabric/core.py) make of the same days. After that street, guests, pockets, rooms, goods and prices have to follow the books. Coin weighs in it. With `--light` it weighs nothing, as without `install --heavy`. Somebody has to look at the pictures: which evenings were full and why, one row for each good, and boards without light.
- **Probe** asks the engine what its files could not settle: whether boxes in unvisited rooms can be counted, whether they keep their coin for thirty-five days, whether a jump in time reaches the timers, and whether a waiting script survives a save.

No key reaches the game while the PC is locked. So `days` and `errand` bring test copies of the game's own windows, which buy and choose by themselves. [robot.py](robot.py) makes that of the shops. They are made anew each time from the installed ones and never enter the package or the repository.

A new test is a module `session_<name>.py` with a `TEST` in it: the files it builds, its scripts and plugins, its log, the last line of that log, and a judge that returns the number of failed claims. If it needs the saves of another session, `missing` says so before anything starts. [live.py](live.py) and [rehearse.py](rehearse.py) find it by the name of its file.

[session.py](session.py) keeps the player's setup safe. Before its first change it writes the original bytes of every file to `.local/sessions`. It refuses to start while Skyrim or another Steam game is running. Saves go to a new folder, so ordinary saves are never opened. The [installed mod](#install-the-mod-without-a-mod-manager) is out of the game during a test and comes back afterwards, byte for byte. No test starts if one of its files is missing or changed, or while it is being installed or removed. A worktree shares the `.local` folder of its main checkout, so its tests find the installed mod as well. If the PC loses power, this command puts everything back:

```powershell
python -B -m integration.session recover
```

**Run it before anybody plays.** Until the mod is back, a temporary `SkyrimCustom.ini` lets every game begin in the test's room and keeps ordinary saves out of reach. A save that is opened and written without the mod loses all it holds of it. Leave that file alone. The command removes it once everything is back. If it cannot, because `.local/sessions` has been cleaned, it says what to put right by hand.

A session takes two to twenty-four minutes. Start it where nothing cuts long commands short. `python -B -m integration.session status` tells whether one may start now. `recover --stop` first closes a game that a session left open. If something else changed a file in the meantime, `recover --keep` accepts that and keeps the original in the session's folder. In the plugin list it keeps the changes of others, takes the test out and puts the mod back.

## Install the mod without a mod manager

```powershell
python -B -m integration.install
python -B -m integration.install --status
python -B -m integration.install --remove
```

[install.py](install.py) builds the whole mod, adds the plugin, its start list, the compiled scripts and the pictures of the signs to Skyrim's Data folder and switches the plugin on. [The guide](../docs/BRANCH.md#install-update-remove) says what a player has to know about it. A plugin that is on already keeps its place in the load order. It keeps a checksum of each file in `.local/installed.json`, so an update replaces only its own files and `--remove` deletes only those. If a file of the same name came from somewhere else, it stops before it changes anything. It also refuses a version that would take something out of the saves of the installed one. To go back to an older version on purpose, use `--remove` first. After an interruption, repeat the command or remove the mod before anybody plays. `--status` lists the files of an update that was cut short.

`--rare` adds [rare gear](../docs/RARE.md), an optional plugin of its own, and `--no-rare` takes it out again. Without either word an update leaves it as it is. [rare.py](rare.py) builds it out of the installed lists and the numbers in [rare.json](rare.json). `python -B -m integration.rare` packs it into `build/branch/SIRare.zip` and needs no Creation Kit. The mod itself is the same with and without it.

`--heavy` adds the weight of coin, 0.01 each, and `--no-heavy` takes it out again. Without either word an update leaves it as it is. It changes one stock record and no save. Skyrim weighs every purse anew with the next load.

# M0 · One account at the test counter

This local prototype tests whether a single account and two real inventories follow the selected Skyrim SE save. The counter opens from the developer console. The [offline counter](../counter.py) remains the reference for the economic rules. **The game session and deployment still need verification.**

## Operator trial

Use only a prepared, disposable profile with the test package active and its own `SI_M0` save directory. Keep the vanilla census slots and ordinary saves untouched. The example below assumes a starting purse of 251. Any purse of at least 100 works. Record your own starting count.

1. Run `startquest SICounter` once. Close the console briefly to let the quest start. Run `cqf SICounter OpenCounter` and close the console to use the menu. Choose **Cancel** to check the opening values. Make a fresh manual save A.
2. Reopen with `cqf SICounter OpenCounter`. **Deposit 100** and record the receipt, including the last transfer day. After dismissing it, make a new manual save B. Quit to desktop.
3. Relaunch the same profile and load B. Reopen the counter without restarting the quest. Check the balance, then cancel. Wait in game, ideally three 24-hour waits where safe. Reopen and **Withdraw 100**. After dismissing the receipt, make a fresh manual save C and quit to desktop.
4. Relaunch and load C. Try **Withdraw 100** again. The second request must be refused. Load B again, then A. Open and cancel each time. Confirm each save's holdings and last transfer day. The current day can advance slightly while playing. For an independent purse check, use `player.getitemcount 0000000F`.

| Expected example | Purse | Vault | Claim | Last transfer |
| --- | ---: | ---: | ---: | --- |
| Cancel, save A | 251 | 0 | 0 | None |
| Deposit, save B, quit and reload | 151 | 100 | 100 | Deposit day |
| Withdraw, save C, quit, reload and retry | 251 | 0 | 0 | Withdrawal day |
| Reload B | 151 | 100 | 100 | Deposit day |
| Reload A | 251 | 0 | 0 | None |

Stop on a missing menu, unexpected change or halted counter. Record the last visible values and return to a known good disposable save. Avoid saving mid-transfer. Do not reset the quest, use console gold adjustments or remove the plugin from a save to recover the account.

**Minimal report.** Keep the three manual slot numbers, say whether the visible vault and claim matched each row, and note any discrepancy or unexpected retry. After closing Skyrim, the [read-only comparison](SAVES.md) can check supported player gold adjustments and game times. It cannot observe the menu, the vault, or the reload itself.

## Local preparation

From the repository root, use Python 3.10+ on Windows with the Skyrim SE Creation Kit compiler, assembler, flags and vanilla Papyrus sources already available.

```powershell
python -B counter_plugin.py --package
if ($LASTEXITCODE) { throw 'Counter build failed' }
python -B counter_plugin.py --check-stock
if ($LASTEXITCODE) { throw 'Stock check failed' }
python -B -m unittest tests.test_counter_plugin tests.test_integration_build tests.test_integration_counter -v
```

The [package builder](../counter_plugin.py) writes `build/counter_game/SICounter-test.zip` containing only `SICounter.esp` and `Scripts/SICounterScript.pex`. It performs no installation, activation or launch. A separate isolated deployment is necessary for the operator trial. Keep the plugin name unchanged. Confirm the active test profile isolates plugin changes, loose scripts, manual saves and autosaves before loading a disposable character. A different save directory alone does not isolate the plugin.

The optional stock check uses the five core masters and the census manifest. It resolves the currency record, checks for editor ID collisions within the selected record types, checks for existing loose counter files and reads the staged ESP last. It does not inspect other profiles or confirm a live load order.

To build just the script, run `python -B integration/build_counter.py` or pass `--game <Skyrim-SE-directory>`. The builder reads the installed path by default. It uses the installed .NET 4 runtime for the compiler subprocess and replaces private compiler metadata in temporary assembly before running the stock assembler. The assembler can order symbols differently across builds. Verify the structure and contents of each build.

## What the checks cover

- The plugin adds a manually started quest, an empty non-respawning container and a three-button message. It has no cell edits, scheduled polling, SKSE dependency or commercial loans.
- [OpenCounter](SICounterScript.psc) creates one persistent, disabled vault at first use. Cancel can initialize this empty reference. It moves no coin. The quest stores the reference, independent claim and last transfer day in its own fields. Each valid choice calls `RemoveItem` once with an explicit destination. Both inventory changes must match before the claim changes. An unexplained mismatch halts the trial without minting a replacement.
- When the menu closes, the script checks that the quest is still running and the same disabled vault still has the expected base. A failed check halts the counter before any transfer. A change in either coin count while choosing cancels the transfer. A nested request sees a busy counter.
- The [xEdit TES5 field definitions](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.5/Core/wbDefinitionsTES5.pas) and local record layouts informed the plugin writer. The game supplies the stock strongbox model. No game asset is packaged.
- Shared tests exercise the plugin and build failures with synthetic inputs. Local build checks include the ZIP, damaged bytecode and compiled branches against simulated inventory and clock calls. Without the local outputs these checks skip. Rebuild after editing the script.
- Only an isolated live trial can establish that Skyrim loads these records, opens the menu, transfers actual septims, preserves the disabled vault and restores the correct quest fields after a full restart. The post-transfer checks can detect discrepancies. They cannot guarantee atomic recovery from a crash or a save taken during a transfer.
