# Current work | The second release: somebody took the wages

**The second release is whole. It builds, passes every check and plays its story offline. Skyrim has run most of its parts, each by itself, but never all of them together.** [The guide](BRANCH.md) says what a player can do and how the town works.

This page keeps three kinds of evidence apart: what was [simulated](#simulated), what was [read in the installed files](#read-in-the-installed-files) and what was [seen in the running game](#seen-in-the-running-game). What the game has not shown yet has [its own list](#not-seen-in-the-game-yet).

## Next action

The next step needs Skyrim, but nobody at the keyboard. Run one session at a time, in this order.

| Session | Minutes | What it shows | If it fails |
| --- | ---: | --- | --- |
| `battery` | 4 | Ten towns of figures live twelve days, through a death and a loaded save. No figure differs from branch.py. | No release without it. Start with the first line that differs. |
| `takeover` | 4 | A save of the first release goes on in the middle of a strike: account, coin, nine days and a second save. The new people and the letter appear, the old gate and sign are gone. | No release without it. |
| `days` | 15 | [The calendar](BRANCH.md#after-a-full-robbery) in the finished mod: who is where, what the pockets hold and what the real shop windows ask, with 20 pictures. | A wrong price: [shops.py](../integration/shops.py) says how to leave the prices alone. A wrong place: correct the plan. |
| `tour` | 6 | Every object is in its place, both doors work, and the compass shows bank and mine. One can travel to both. 30 pictures by day, in rain and at night. | Move it. Without marks on the compass the letter and the signs still lead to the bank. |
| `heist` | 7 | Doors at eight, the guard's round, a theft seen and unseen, fine, jail, the coin that comes back, a dead guard, and the death of the man who takes his place. | The guard stands at two posts instead, as the game has already shown. |
| `errand` | 8 | Courier, letter and journal. The wages in full, in half and not at all, chosen in a real conversation. A hungry miner who is fed. | The same pages can open without a conversation. |
| `removed` | 2 | The game goes on without the mod after a dear week. It begins with the last save of `takeover`. | The guide has to say so. |

The first two take less than ten minutes and protect every save. After them somebody can [install the update](BRANCH.md#update) and play. The other five can follow at any time.

```powershell
python -B -m integration.live battery
python -B -m integration.live takeover
python -B -m integration.live days
python -B -m integration.live tour
python -B -m integration.live heist
python -B -m integration.live errand
python -B -m integration.live removed
```

The PC has to be free, and Steam signed in to the account that owns Skyrim. Ask before the first run of a day, because the game window opens and takes the keyboard for a moment. The commands refuse to start if another game is running or the account is a different one. An installed copy of the mod may stay. After each run, `python -B -m integration.install --status` has to find it whole. `takeover` needs the package and the save of the first release that lie in the ignored `.local/releases/town-1`.

Then the question is a person's. The first player did not find the bank, because its door was almost black. Does he find it now? Does he notice anything a week later, and does he wonder?

## Simulated

No game was running for any of this. The rules run in Python, the compiled scripts in [the simulated game](../integration/README.md#rehearse-without-skyrim). That one knows only what we have learned about the engine.

**The rules**

| Claim | Evidence |
| --- | --- |
| The figures in the guide are right | All rows of [its three tables](BRANCH.md#after-a-full-robbery) come out of [branch.py](../branch.py), and [the tests](../tests/test_branch.py) repeat them. |
| Every town comes back | 2,400 years with random robbers, murderers, helpers and traders, each followed by 200 days alone. The poorest town still had 629 of its 10,200 coins. 1,536 more towns lived through every pattern of honest trade in iron and arms after a robbery. |
| Coin and iron add up | Checked after every act and every hour of all these years. |

**The compiled scripts**

| Claim | Evidence |
| --- | --- |
| They follow the rules | 170 random visitors and 45 careless ones, hour by hour. The careless ones alone made 3,386 days. The journals of 80 more, 1,495 pages of 57 figures, repeated by [journal.py](../integration/journal.py). No figure differed. |
| Saves of the first release go on | 448 saves with the people of the mine and 49 with the whole mod, from quiet days and from strikes. No figure differed later. |
| Nothing is lost when scripts interrupt each other | A disturbance or a save at every switching point of every kind of business. Coin and iron always add up. |
| The whole story can be played | A full robbery, hour by hour, with the finished plugin: people where they belong, shops, pockets and books as in the rules. |
| Whoever asks around finds the cause | A visitor asked everybody at noon of every day. On each day on which a sword cost at least 115 percent somebody named the cause: 46 days after a robbery, 14 after kept wages, 18 after a visit that did no harm, and 135 after a robbed cash box, pit, porter, pocket or crate. By the rules alone, 3,888 more towns were robbed of a box or of the porter's load, at every hour between two paydays and on one to six days. As long as a sword was dear, the books still knew what was missing. |
| No conversation gets stuck | About 50 visitors who say everything to everybody, some 900 sentences. |
| The shops keep honest books | 420 customers in two simulated barter windows, 12,243 trades and nine special scenes. No copy stayed behind, and no coin was lost. 23 deliberate mistakes in the script are each noticed by [a test](../tests/test_integration_shops.py). |
| A thief neither loses nor makes a coin | 500 random robbers in the finished mod, 25 deeds each: thefts seen and unseen, coin put back, fines, jail, pardons, killings, loaded saves and waits. Purse, bounty and boxes were right after every deed, and in the end the books equaled the rules. [The tests](../tests/test_integration_law.py) notice seven broken forms of the law. |
| The bank keeps its hours | Two days minute by minute: the doors open at 7:54 and close at 20:12, Brokk comes in, Ketil goes out, and nobody without a key stands before a locked door. A save of the first release lost its old gate and sign and got the new hours. |
| A game goes on without the mod | It was taken out in a week in which a sword cost 449 percent. Six stock weapons stayed hidden, and the console commands of [the guide](BRANCH.md#remove) brought all of them back. |
| An update and a removal touch nothing else | The new package was put over the first release in a pretended game and taken out again. Every other byte stayed, and going back to the first release was refused. |
| The live tests leave the PC as they found it | Rehearsed with a stand-in program. The runner was killed at every step of its journal and at hundreds of random moments. Every byte came back. |
| Tests and an installed copy of the mod can share one Skyrim | Rehearsed with a stand-in program. On 188 invented PCs, sessions, installations and removals were killed 1,100 times at random and more than 1,400 times at chosen steps. Every byte came back, and ordinary saves stayed out of reach while the mod was away. |
| The simulated game resembles Skyrim | Eight experiments that had run in Skyrim were repeated with their own plugins. 175 of 183 verdicts are the same, provided that people whom nobody sees stand still or arrive at once where they did so in Skyrim. Four others come from plans that have changed since. The last four are a script's order to walk, which nobody ever carried out in Skyrim (twice), a box that the simulated player closes after a second, and one way that takes longer here. |

The large runs were made once, on 25 December 2026, with tools outside this repository. The tests repeat each of them in a smaller form.

## Read in the installed files

| Claim | Evidence |
| --- | --- |
| The plugin is well formed | [assembly.py](../integration/assembly.py) reads the finished file again and refuses a missing or wrong link, an hour in which somebody has nothing to do, a line that a voice has not recorded, and a mesh or a picture that nobody has. The same writer reads 79 of the 80 official files back unchanged. |
| Nothing of the first release is lost | [releases.py](../integration/releases.py) finds every number, script and variable that a save knows, but for one variable that is thrown away on purpose. |
| People, places and conversations are written as in the stock game | Of 3,793 stock packages with the first five templates 3,775 come out the same, and so do 41,123 stock answers, topics and branches. Of the 984 packages in Skyrim.esm for a meal, a bed or a seat, 809 use only what people.py has, and all of these come out the same. All 20,224 walk maps come back byte for byte. |
| Everything stands on something and can be reached | Measured and drawn offline from the installed models. The opening hours at the bank's door, the third sheet, the barred door and the crate at the mine were drawn by day, in a storm and at night, and [the tests](../tests/test_integration_places.py) measure them. The pictures show game assets, so they stay in the ignored `.local` folder. |

## Seen in the running game

All of this is from 25 December 2026 and version 1.7.104. Nobody was at the keyboard, except where a player is named. Logs and pictures lie in the ignored `.local/sessions`, in folders that end in the names below.

**The first release has run as a whole.** Its rules were simpler. The runner and the plugin writer are the same.

| What Skyrim showed | Session |
| --- | --- |
| Boxes in rooms that nobody has visited can be counted and filled. They kept their coin for 35 days away, through a save and through a death. All 49 checks held. | probe |
| Eight towns lived twelve days each, before and after a death and a loaded save. No figure differed from the rules. | battery |
| Both doors of the bank worked, and all 23 checked objects stood in their places. One of 28 stops failed, because the test's own townsman stood on it. | tour |
| The mod joined a game in progress, also a copy of a level 20 save. The branch opened with its full stock, and no hour of the next five days came late. | joined, visit |
| A player did not find the bank within a few minutes of a rainy evening. In a copy of his save the door was in its place, visible and unlocked, but almost black. | visit |

**Of the second release only parts have run, each by itself.** Most were prototypes, and their scripts have been corrected since.

| Part | What Skyrim showed | Session |
| --- | --- | --- |
| The miners' days | Paid, they dig at the new mine and pay for their supper at the Bannered Mare with real coin. Unpaid, they wait before the smithy, hunt, work in the field, sell a pickaxe, beg and leave. Paid again, all are back. Pockets and states equaled the reference at every stop. | miners, miners-2, people-inn |
| Prices in the ordinary window | A copy with four times the value costs 547 instead of 137, as computed, and turns into the ordinary sword 0.08 seconds after the purchase. | prices |
| Whole shops in a shortage | An earlier form of the rules lived 52 days at four real merchants. An iron sword cost 76, then 268 with two left, then 76 again. 2,601 figures equaled their reference. | shops-auto |
| Conversations | Recorded lines, a figure in the player's sentence, and a page that opens over the conversation. | talk |
| First contact | The courier ran up after 4 seconds and had handed over the letter after 11. Reading it put a line into the journal and a mark on the compass. | first-contact |
| The law | A theft of 770 cost 385 if the guard saw it, and nothing if not. After a fine or jail the coin was back. Doors, staff and a dead watchman's successor came and went on time. | crime |
| The bank's walk map | One person walked in from the street, through every room and out again. | navmesh |
| The mine and the road | The new mine looks right, all three digging places were in use, and a porter walked from the smithy through the city gate with his load. | walk |
| The way to the bank | Signs, torch and lantern can be read by day, in a storm and at night. | look |
| A new version over an old save | A changed script goes on with the old figures. New quests start by themselves, and new objects appear. | update-rules-1, update-rules-2 |
| Whiterun keeps its name and settings | A copy of the city that is marked as partial adds only our objects. | city-partial |
| Removal | A game that was saved inside the bank goes on without the mod. The player wakes in Riverwood's inn with his purse untouched. | update-removed |

**What failed there.** A customer who stayed after closing time was a trespasser to the engine, but nobody warned him. The bank had no walk map then. People whom nobody saw were still on the road when the clock had jumped, so a script now puts them where they belong. One miner said a supper line at work. One claim about the last visit to the shops failed, because its judge was too strict.

## Not seen in the game yet

The release stays good with every remedy in this list.

| New | If it does not work |
| --- | --- |
| All parts in one build, and the rules in their final form | [Some parts can be left out](../integration/README.md#the-finished-mod): the dear prices, the marks on the compass, the guards' sentence. The guard can stand instead of walking. |
| The guard's round, Solveig's way to bed, Brokk and Ketil on their own through the bank's door | They stand, or are put there while nobody looks. |
| A menu for giving food that opens from an answer | Leave that subject out. Bread money does the same, and food can be put into a pocket. |
| A merchant does not sell what he wears, and takes Hallbera's pickaxe off when a talk begins | He also sells it by word of mouth. |
| The corrected shop script, also for a player with the perk Merchant | The first form ran. Its faults concern that perk and people who sell a great deal. |
| Other iron goods leave a shop by way of the clerk's desk, and a wall weapon that the player has bought never vanishes | Empty `HARDWARE` and `ARROWS` in [shops.py](../integration/shops.py), or take the call of `Hang()` out of `NewDay()` in SIShops.psc. |
| Ketil carries the ingots in his bag | The load becomes a figure again. |
| The newest form of the test runner, which also switches help boxes and questions off | An earlier form has taken an installed mod out and put it back whole. `python -B -m integration.session recover` repairs the PC. |
| The guards complain while swords are late | Leave that quest out. |
| A list as a new property in an old save | The script reads the four people from the file. |
| Opening hours at the door, the third sheet and the shaft door at the mine, the crate at the pit | Move them. |
| People sit down on the bench at the mine, although they walk around the box that surrounds it | Delete the row MineCutBench in mine.json. |
| Marks on the compass, and travel to the bank and the mine | Leave them out. |
| The two console commands of [the guide](BRANCH.md#remove), and the question about the load order | Correct the guide. |
| Somebody who chooses a sentence with a key | One minute with a person. |

## Repeat the checks

None of these starts the game. All but the first and the last need the installed game and its Creation Kit. The tests skip what they need it for.

```powershell
python -B -m unittest discover -s tests -q
if ($LASTEXITCODE) { throw 'Tests failed' }
python -B -m integration.assembly
if ($LASTEXITCODE) { throw 'The mod does not build' }
python -B -m integration.rehearse battery
if ($LASTEXITCODE) { throw 'The compiled scripts differ from the reference' }
python -B -m integration.rehearse tour
if ($LASTEXITCODE) { throw 'Something is missing in the finished mod' }
python -B branch.py 1370 --days 30
```

<!-- For the integrator: put the number of tests, and of skipped ones, into the next sentence. -->
On a PC with the game, the Creation Kit and the package of the first release all tests pass. Those of the older test counter are skipped until [its package is built](../integration/README.md#local-preparation).

Every live session can be rehearsed in the same way, for example with `python -B -m integration.rehearse days`. `python -B -m integration.live days --build` compiles and builds it without starting the game.

## Rare gear, an optional add-on

[RARE.md](RARE.md) says what SIRare.esp changes and what it leaves alone. The mod does not need it and is the same with and without it.

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, 26 December 2026, session `rare-lists` | The dials work at every roll, in both directions and through a save, for a player of level 1. That plugin also changed 56 lists of plain gear. All 90 records of this one were in it, the same but for the names of our own lists. |
| Read in the installed files | Behind the gates lies nothing but enchanted gear without a story of its own. Only chests, shops, pockets and one machine in a puzzle draw from the lists. With the dials at 0 every list has the rows of the stock one, byte for byte. |
| Calculated from the finished plugin | A tenth is left in the chests of Skyrim's own 202 dungeons and at its smiths, about a fifth in all shops together, and four tenths in the chests of the 39 dungeons that Solstheim and the other official extras bring. **What bandits and their chiefs wear does not change,** so a whole dungeon keeps about a third. Robes, staffs, amulets of the gods and pieces with a name are not counted and stay. |
| Simulated | 120 visits to Ulfberth on a quiet day and at the highest price, at levels 1 and 20, with and without it: the same prices, the same rack, no fault in the books, and as many enchanted pieces as calculated. |

```powershell
python -B -m unittest tests.test_integration_rare tests.test_integration_install
if ($LASTEXITCODE) { throw 'Tests failed' }
python -B -m integration.rare
```

The second command writes `build/branch/SIRare.zip` and installs nothing. Not seen in the game yet: this very plugin without those 56 lists, the plugin in an older save, its removal from one, a character of a higher level, and the console commands that turn the dials. **Open:** whether plain gear of glass, ebony, daedric and dragon make should become rare as well. The tested plugin did that with one piece in ten, but no dial can switch it off, and it changes 56 more lists that other mods may want to change.

## What Skyrim itself has shown

What the sessions taught about the engine. Later work should not have to find it out again.

**Tests**

- **Skyrim froze when a test session began from a save.** The setting `bActivateFromSave` left one of the game's own threads waiting for ever. A test now saves, lets the player die, and Skyrim loads that save by itself. This needs one start instead of two.
- **Each call that waits for the engine costs one frame**, about 16 milliseconds, just as the rehearsals assume. A script that sleeps goes on one frame late, so a wait of 0.1 seconds takes 0.13. Only then do 195 moments in two logs agree with the rehearsals. The five seconds for which a visitor waits at a busy bank are therefore more than six.
- **No key reaches the game while the PC is locked.** Unattended sessions therefore open windows, talk and trade by script.
- **The view swings around the player after two quiet minutes.** Test sessions switch that off. No script can tilt the view up or down.
- **Skyrim keeps one spelling for each word.** Compare its logs without regard to capitals.

**People**

- **Travel packages take people anywhere, a script's order does not.** `PathToReference` stopped after a few hundred units and never came back, also toward a mark on the walk map.
- **A room needs a walk map.** Without one nobody enters it by himself or takes a step in it. With one a person finds every room, also up a ladder.
- **People whom nobody sees walk in game time and can be late.** After a night's sleep of the player they are still on the road.
- **The body of somebody in a quest alias stays and keeps its coin**, for a month in one session. So a script has to put it away.
- **An answer needs a recorded line.** Words without one stay for nine seconds, and with subtitles off nobody sees them.

**Shops and saves**

- **The ordinary window asks `floor(value x max(3.3 - 1.3 x speech / 100, 1.05) + 0.5)`** and never pays more than the value. Every amount in the sessions came out like this. A perk makes everything in a shop dear, so a dear sword has to be a thing of its own.
- **After a refill a count by record or list goes on saying 1 for a kind that a script has taken out**, until it is taken once more. By what SkyrimSE.exe does, an improved sword that the player then sells would turn plain. So the shops take swords out twice.
- **A new quest starts by itself in an old save.** A script that is new on an old object hears `OnInit`. Old variables keep their values, and a fixed object can never be moved again.
- **A copy of a world or a cell that is marked as partial adds only our objects.** So the mod does not rename Whiterun in other languages or undo what other mods change there. That it keeps the name was read in SkyrimSE.exe.

## What reading the game's own files changed

- **Riverwood is explained without another wait.** Opening the barter menu runs the engine's restock of the merchant chest. [The mechanism](../integration/RIVERWOOD.md#what-the-game-does-when-barter-opens) fits all recorded saves, so the remaining replays are optional.
- **Game-time timers count in thousandths of a day.** A timer set for noon can ring almost three minutes early. The bank now sets it a little later. The probe checks this in the game.
- **Message boxes put all buttons in one row and shrink long texts.** Eight long labels would have run off the screen. A test keeps every page within the limits.
- **Only one message box is on the screen at a time.** The next one appears when somebody answers. The tour therefore photographs a single open page.
- **Survival Mode asks a question as soon as a new player stands outdoors.** An unattended test would have waited for an answer for ever. The test plugins mark the question as asked.
- **`RemoveItem` with a list takes that many of every kind on it**, not that many in all. A script that wants one meal out of a pocket has to pick one kind of food first. The simulated game does the same. It was seen in Skyrim with the chest of a merchant, but not yet with a person's pocket.
- **A theft from a box costs one septim of bounty, however much was in it**, and stolen coin is never marked as stolen. The engine looks for a witness only if the owner is a faction with somebody unique in it. So the law adds the rest of the bounty and brings the coin back itself.
- **The stock compiler can spoil an assignment to an array** when there is a calculation between the brackets on its left side. It stores the index in place of the value and says nothing. Work the index out in a line of its own. The build refuses a script with this fault.

## Older parts

The [test counter](../integration/README.md#m0--one-account-at-the-test-counter) still brings its own compiler call and its own small interpreter. `compile.py` and `fake_game.py` could replace both.

A review found that outside code could move the clock of the month-long trials and silently lose a day's work. The clock now belongs to the running simulation, a failed action stops the month, and a cash receipt can no longer come out of the bank's own vault. All published figures are unchanged. Two questions stay open: whether a bank may buy goods with vault coin in `trade.py`, and whether outside events may use names that begin with `payday:`.

# Earlier work | Riverwood, the test counter and regional trade

**Lucan kept the 31 septims with Respawns off in one paired replay.** Merchandise still changed in both runs. Preserve the vanilla C2 slots separately. Save 8 is the replay endpoint, Saves 6 and 7 cover the 24-hour visit, Save 5 the purchase, Save 4 the sale, Save 3 the untouched shop, Save 2 the outdoor root and Save 1 the Helgen exit.

## Reverse Riverwood test

**Stock revisit verified.** In [the original sale](#iron-dagger-sale), Lucan paid the player three coins. Does the control chest refill to 750 while the experimental chest stays at 747? The [operator guide](../integration/RIVERWOOD.md#reverse-test-after-lucan-pays-the-player) uses one stock wait and two replays. The older 48-hour entry belongs to the purchase.

**Local evidence.** The stock Save 4 matched the shop, level, active stock groups, 747 chest gold, one added dagger, unchanged loose dagger and the expected player and purse adjustments. The private copy and sole save staged in `SI_RiverwoodSaleEntry` matched the original byte for byte. Staging left display settings and the plugin list unchanged. All three isolated profile rehearsals restored their temporary settings using copies of Save 4 in scratch folders.

**In game and extracted.** The player waited 48 hours outside, reentered and quit after the autosave. Only Autosave 2 was inside the shop, 48.104 game hours after Save 4. All 43 chest, seven purse and 29 player rows matched Save 4. The chest still showed 747 gold and one added Iron Dagger. The loose dagger remained present. No new barter display was measured. The entry passed two checks and was copied privately for both replays.

**Verification.** All 25 focused tests and all 314 local tests passed twice. Both test packages verified against 80 installed stock inputs. Two more reads of the [purchase trial](#live-riverwood-comparison) matched its prior outcome. Synthetic reverse cases distinguish a three-coin refill from no refill, the wrong change, a second refill in Hold and incomplete evidence.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_riverwood_plugin tests.test_riverwood_results -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -q
    if ($LASTEXITCODE) { throw 'Test suite failed' }
}
python -B riverwood_plugin.py --verify-only
if ($LASTEXITCODE) { throw 'Package check failed' }
$game=(Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir=Join-Path $game 'Data'
$root=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition'
$c2dir=Join-Path $root 'SI_C2'
$saleBase=Join-Path $PWD '.local/RiverwoodSale'
$seedDir=Join-Path $saleBase 'SI_RiverwoodSaleEntry'
$waitDir=Join-Path $root 'SI_RiverwoodSaleEntry'
$saleControl=Join-Path $root 'SI_RiverwoodSaleControl'
$saleHold=Join-Path $root 'SI_RiverwoodSaleHold'
1..2 | ForEach-Object {
    python -B riverwood_sale.py $c2dir $dataDir
    if ($LASTEXITCODE) { throw 'Check the isolated sale baseline' }
}
```

The commands above write only the private copy for the trial. This host's ignored helper rehearses against scratch folders and stages a separate starting copy with the game closed. Run the last line only before the visit.

```powershell
$ErrorActionPreference='Stop'
foreach ($arm in 'Entry','Control','Hold') {
    & .\.local\RiverwoodSale\Start-Sale.ps1 -Arm $arm -Rehearse
    if ((Get-Content -LiteralPath ".local/RiverwoodSale/rehearsal-$arm.log" -Raw) -ne "restored $arm") {throw 'Profile rehearsal failed'}
}
& .\.local\RiverwoodSale\Start-Sale.ps1 -Arm Entry -StageOnly
```

After the first exit, `& .\.local\RiverwoodSale\Confirm-Visit.ps1 -Slot Autosave2` ran the [entry check](../integration/RIVERWOOD.md#reverse-test-after-lucan-pays-the-player) twice and pinned the file hash for both launches. It refuses another slot once the entry has been chosen.

## Live Riverwood comparison

**In game.** Both [disposable profiles](../integration/RIVERWOOD.md) loaded byte-identical copies of the preserved Autosave 2 from 48.173 game hours after the purchase. The player opened barter once per run and saw one plain Iron Dagger in both. Lucan displayed **790 gold in Control** and **821 in Hold**. Each profile has its own manual Save 1. Preserve both alongside the private entry copies. After exit, both temporary ESPs were absent and the original plugin list and display preferences matched their backups byte for byte.

**Extracted from the saves.** Each endpoint listed its expected test ESP. At 0.061 game hours after entry, Control had lost all 31 from the chest (781 → 750). At 0.049 hours, Hold still had 781. All 29 player entries and eight personal purse entries matched the entry in both runs. The loose shop dagger remained deleted. The displayed budget and saved chest balance measure different things.

Chest inventory changed from 43 saved rows including gold to 47 in Control and 46 in Hold. Six rows matched exactly in Control and eight in Hold, including Hold's gold row. Clearing Respawns preserved the receipt on this visit while most merchandise changed. The source of the goods and the effect on subsequent visits remain unknown.

**Verification.** The 18 focused tests passed twice and both local packages verified against 80 stock inputs. Two reads of the live saves matched with empty issue lists, `gold_result = control_lost_gold_hold_stable` and `result = both_changed`. Run from the checkout with the private trial files present.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_riverwood_plugin tests.test_riverwood_results -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B riverwood_plugin.py --verify-only
if ($LASTEXITCODE) { throw 'Package check failed' }
$game=(Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir=Join-Path $game 'Data'
$root=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition'
$entryDir = Join-Path $PWD '.local/Riverwood/SI_C2'
$controlDir = Join-Path $root 'SI_RiverwoodControl'
$holdDir = Join-Path $root 'SI_RiverwoodHold'
$first = python -B riverwood_results.py $dataDir $entryDir Autosave2 $controlDir Save1 $holdDir Save1 --since Save5
if ($LASTEXITCODE) { $first; throw 'Incomplete trial' }
$second = python -B riverwood_results.py $dataDir $entryDir Autosave2 $controlDir Save1 $holdDir Save1 --since Save5
if ($LASTEXITCODE -or ($first -join "`n") -cne ($second -join "`n")) {throw 'Unstable trial'}
$first
```

## Riverwood respawn test

**Local build.** The [paired trial](../integration/RIVERWOOD.md) produced two verified archives under `build/riverwood_test`. Each contains one ESP that overrides only Riverwood Trader's shared merchant chest. One keeps the stock setting, the other clears the Respawns flag. The ESP payloads differ by one bit. Both keep the two-day vendor setting and all 26 Update.esm inventory entries. Each uses the same plain label for the chest because the original name is localized.

**Installed inputs and private evidence.** On Skyrim SE 1.7.104.0 the 80-file selection resolved one placement and two vendor faction links. Both packages rebuilt byte for byte, then passed a separate readback. The entry helper matched the original watch capture and preserved Save 5 and Autosave 2 in `.local/Riverwood/SI_C2` before slot rotation. A second run verified both private copies against their originals. Keep the private directory out of builds and version control. Use the last command only with the original input slots and private capture still available.

```powershell
python -B riverwood_plugin.py
if ($LASTEXITCODE) { throw 'Initial trial build failed' }
$first = Get-FileHash build/riverwood_test/*.zip
python -B riverwood_plugin.py
if ($LASTEXITCODE) { throw 'Trial package build failed' }
$second = Get-FileHash build/riverwood_test/*.zip
if ($first.Count -ne 2 -or (Compare-Object $first $second -Property Path,Hash)) { throw 'Package changed' }
python -B riverwood_plugin.py --verify-only
if ($LASTEXITCODE) { throw 'Package check failed' }
$ErrorActionPreference = 'Stop'
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_C2'
$session = (Get-Content .local/C2/visit48.json -Raw | ConvertFrom-Json).Session
$entry = "logs/visit-$session.jsonl"
python -B riverwood_seed.py $testDir $dataDir $entry
if ($LASTEXITCODE) { throw 'Private copy failed' }
```

**Synthetic evidence.** All 36 targeted tests passed twice. The result checker tests chest gold and all decoded stock separately. It rejects a changed purchase baseline, missing gold, ambiguous slots, mismatched plugin groups and invalid timings. One profile can retain the money while other inventory entries change.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_riverwood_plugin tests.test_riverwood_results tests.test_counter_plugin tests.test_merchants tests.test_merchant_trade -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
```

## Wider gold comparison

**Locally extracted.** The [wider comparison](CURRENCY_AUDIT.md#looking-for-the-other-side-of-the-31) used the same isolated level 1 Riverwood checkpoints on stock 1.7.104.0. Two audits matched. Of 616 comparable fixed inventories (452 actors and 164 object references), only the shop chest changed its saved gold adjustment, by −31. No matching increase appeared. Coverage excludes ten generated pairs, 28 pairs with incomplete decoding and 10,030 without inventory fields. No conclusion about destruction follows from this sample. The direct interval is 0.077 game hours. Subtracting the rounded times from Save 5 gives 0.078.

**Synthetic.** All 63 focused checks passed twice. In the shop example 31 coins remain in the till as revenue through a 30-day wait and reload. A supplier then receives 19, a buyback spends the final 19, and another order fails. Total physical supply stays at 69 coins and three daggers.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_c2_gold tests.test_c2_save tests.test_c2_watch tests.test_c2_pair tests.test_counter_saves tests.test_merchant_trade -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B merchant_trade.py
$ErrorActionPreference = 'Stop'
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_C2'
function Read-GoldScope([string]$BeforeSlot, [string]$AfterSlot) {
    $report = python -B c2_gold.py $testDir $AfterSlot $dataDir --since $BeforeSlot
    if ($LASTEXITCODE) { throw 'Gold audit failed' }
    $report -join "`n"
}
$dayOne = Read-GoldScope Save6 Save7
$toEntry = Read-GoldScope Save5 Autosave2
$replay = Read-GoldScope Autosave2 Save8
if ($replay -cne (Read-GoldScope Autosave2 Save8)) { throw 'Replay changed' }
$dayOne, $toEntry, $replay | ForEach-Object { $_ | ConvertFrom-Json } |
    Select-Object elapsed_game_hours,compared,increases,decreases,known_net
$replay
```

## Purchase replay at 48 hours

**In game.** The player saw 790 gold and one Iron Dagger, made a new manual save and quit to desktop. Those two readings match the original visit. The replay started from the existing Riverwood Trader entry autosave. It is a second observation of that branch, not an independent wait. The original six of 86 scheduled observations are unchanged. The replay has its own private log. No new player balance or console count was reported.

**Locally extracted.** On stock 1.7.104.0, level 1, Autosave 2 still matched the original entry observations at 48.173 game hours after Save 5. The observer recorded Save 8 at 48.251 hours, and the reviewed row matched the recording. Within those 0.078 hours the linked chest's saved gold entry fell from 781 to 750. The player and Lucan's personal gold adjustments did not change. The 31 drop matches the earlier purchase price and the decline in displayed budget from 821 to 790. None of the tracked dagger adjustments changed. The loose shop dagger remained marked deleted.

The chest went from 43 decoded inventory entries to 40. Of the original 43 IDs, 24 disappeared from the saved list, 12 had changed fields and seven matched. There were 21 new IDs. All 29 player and eight purse entries matched. By contrast, the chest's 43 entries were identical between Saves 6 and 7 and between Save 5 and the 48-hour entry. A broader stock refresh is consistent with the replay. The data cannot isolate the trigger or establish where the 31 coins went. These are saved adjustments, not complete counts of spendable coin.

**Session cleanup.** The helper logged removal of the override and restoration of the fullscreen flag. Direct checks confirmed the override was absent and the original fullscreen setting and 2560 × 1440 resolution were in place. The five checkpoint sizes and modification times stayed unchanged during inspection.

**Reproduce before Autosave 2 rotates.** Use the original single-entry capture for the entry check. The first visit still lacks its own post-barter save. All 69 focused synthetic checks passed twice. The direct Save 8 comparison repeated identically.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_c2_save tests.test_c2_watch tests.test_c2_pair tests.test_c2_report tests.test_c2_log tests.test_counter_saves -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B c2_log.py check logs/c2.csv
python -B c2_log.py check logs/c2-replay48.csv
$ErrorActionPreference = 'Stop'
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_C2'
$session = (Get-Content .local/C2/visit48.json -Raw | ConvertFrom-Json).Session
$entry = "logs/visit-$session.jsonl"
$pair = Join-Path logs ("replay-" + [guid]::NewGuid() + ".jsonl")
python -B c2_watch.py $testDir Save5 $dataDir --review Autosave2 Save8 | Set-Content -LiteralPath $pair -Encoding UTF8
if ($LASTEXITCODE) { throw 'Review failed' }
python -B c2_pair.py $pair --branch Save5 --hours 48 --captured $entry
if ($LASTEXITCODE) { throw 'Pair failed' }
function Read-ShopComparison([string]$BeforeSlot, [string]$AfterSlot) {
    $raw = python -B c2_save.py $testDir $AfterSlot $dataDir --since $BeforeSlot --item 0001397E --placed-ref 0005ABE7
    if ($LASTEXITCODE) { throw 'Cannot compare inventory entries' }
    $raw | ConvertFrom-Json
}
$dayOne = Read-ShopComparison Save6 Save7
$entryCheck = Read-ShopComparison Save5 Autosave2
$after = Read-ShopComparison Autosave2 Save8
$again = Read-ShopComparison Autosave2 Save8
if (($after | ConvertTo-Json -Depth 24) -cne ($again | ConvertTo-Json -Depth 24)) { throw 'Review changed' }
$dayOne.entry_comparison.chest
$entryCheck.entry_comparison.chest
$after.entry_comparison | ConvertTo-Json
$after.adjustment_differences | ConvertTo-Json
$after.placed_item.state.deleted
```

## Latest verification

The [reverse test](#reverse-riverwood-test) brings the local suite to 314 tests, all passing twice. At the earlier 307-test checkpoint, a clean source copy passed twice with 12 optional checks skipped (compiled counter, package and LZ4). All three standalone reports regenerated identically there. Use the discovery and report commands below. Browser layout and live M0 counter behavior remain unverified.

### Earlier standalone report verification

**Local and synthetic checks.** The full suite passed twice with 273 tests and zero skips. A clean copy of the source passed twice with 12 optional checks skipped (compiled script, local package and LZ4). All three offline HTML reports from the clean copy were byte-identical to the local builds. Node.js exercised their scripts with simulated documents. Visual layout, live counter behavior and the full economy in Skyrim remain unverified.

Run from the repository root with Python 3.10+ and Node.js. To reproduce the clean check use a fresh source checkout without local artifacts. The [counter build](#counter-menu-checks) and the optional [save dependency](C2_PLAYTEST.md#verify-an-isolated-checkpoint) enable the other tests locally.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -q
    if ($LASTEXITCODE) { throw 'Tests failed' }
}
python -B town_trial.py
python -B workshop.py
python -B pilot.py --html build/Payday.html
```

## Roadside references

**Locally extracted, static only.** Two identical scans on Skyrim SE 1.7.104.0 used the 80 inputs in the [C1 selection](#reproduce-c1). The [distance screen](CURRENCY_AUDIT.md#proximity-to-roads-in-tamriel) found nine ruin urn references within 2,048 units of a road piece, all with conditional gold. Seven shared the nearest named marker at Labyrinthian. This cannot establish ordinary roadside loot, access, a live roll or the safety of changing any urn. The earlier totals for 1,323 ruin urns and 135 worldspace placements were unchanged. All 57 related synthetic tests passed twice.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_roadside tests.test_map_sources tests.test_loot tests.test_merchants tests.test_c2_save -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$one = python -B roadside.py $dataDir --json
if ($LASTEXITCODE) { throw 'First placement scan failed' }
$two = python -B roadside.py $dataDir --json
if ($LASTEXITCODE -or ($one -join "`n") -cne ($two -join "`n")) { throw 'Placement scan changed' }
$report = $two | ConvertFrom-Json
$report.bands | Format-Table
$report.counts
$report | Select-Object templates,placements,road_templates,road_pieces,named_markers
$report.candidates | Group-Object { $_.nearest_named_marker.editor_id } | Select-Object Name,Count
```

Keep individual references and local output private. Check a candidate's context in a later vanilla session before considering any loot edits. The [Riverwood replay](#riverwood-respawn-test) was the next live step then.

## Counter menu checks

**Compiled script with simulated game calls.** The previous counter accepted a deposit if the quest stopped, the vault became enabled or its type changed during the menu. The revised script rechecks the quest, vault identity, base and disabled state before posting. All 17 package, build and compiled checks passed twice, including ten tests of the compiled script. Nested requests, balance changes, missing or replaced references, integer overflow and one-sided transfers are covered. A partial transfer halts the counter and still needs a good earlier save.

The local package was rebuilt with three new forms and no overrides. The read-only check passed against 80 installed inputs. The assembler needed permission outside the sandbox. No installation, activation, game launch or test save change. Live persistence and the real UI remain open.

```powershell
python -B counter_plugin.py --package
python -B counter_plugin.py --check-stock
1..2 | ForEach-Object {
    python -B -m unittest tests.test_counter_plugin tests.test_integration_build tests.test_integration_counter -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
```

## Compare two months

**Offline only.** The new [Town comparison](TOWN.md) has 56 synthetic forecasts. The 19 focused tests passed twice. A Node.js simulated document checked all 840 paired daily views. The standalone HTML regenerated byte for byte. Browser layout and in-game behavior remain unverified.

The earlier 7,012-case sweep and 432 new joined months each produced identical totals twice. The joined set included 48 replay comparisons, 24 cargo attacks, 136 remittances and 16 player advances. Four advances remained unpaid and 262 months ended with late orders. These are targeted test cases.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_town tests.test_town_sweep tests.test_town_trial -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B town_trial.py
if ($LASTEXITCODE) { throw 'Report generation failed' }
$before = (Get-FileHash build/Town.html).Hash
python -B town_trial.py
if ($LASTEXITCODE -or (Get-FileHash build/Town.html).Hash -cne $before) { throw 'Report changed' }
$one = python -B town_sweep.py
if ($LASTEXITCODE) { throw 'First sweep failed' }
$two = python -B town_sweep.py
if ($LASTEXITCODE -or ($one -join "`n") -cne ($two -join "`n")) { throw 'Sweep failed or changed' }
$two
$one = python -B stress.py
if ($LASTEXITCODE) { throw 'First sweep failed' }
$two = python -B stress.py
if ($LASTEXITCODE -or ($one -join "`n") -cne ($two -join "`n")) { throw 'Sweep failed or changed' }
$two
```

## Joint month

**Synthetic evidence.** The [owner's bank and regional supply chain](TOWN.md) now share one physical ledger. All 79 related tests passed twice. All 15 report cases completed. After a recall at hour 57 the first wage payment funds just one day. The next block stalls with only 200 in receipts. An advance of 200 from the player raises deliveries from 15 to 145. The mine repays it at noon on day five. Stopping those sales keeps the full 200 outstanding. A separate courier test shows that a single lost coin can move day-two reserves from 400 to 399. In a total loss the bandit keeps 195 and Citadel retains its fee of five. No game or test profile access was needed.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_banking tests.test_markets tests.test_speculation tests.test_payday tests.test_month tests.test_corridor tests.test_town -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B town.py
```

## Counter save comparison

The [read-only comparison](../integration/SAVES.md) checks three explicit manual slots in a disposable `SI_M0` directory. It compares signed changes for the player only. Record the visible claim and vault separately. **Synthetic only.** All 36 focused tests passed twice, including compressed and uncompressed input, incorrect legs with a matching net, unknown fields, changed files and mismatched profiles. No operator trial or real save was used in this pass.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_counter_saves tests.test_c2_save -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
```

## Earlier standalone comparisons

The local [M0 package](#m0-test-build) is ready for a separate disposable-profile test. It has never been activated here. The live [Riverwood replay](#riverwood-respawn-test) came first. The other milestones have offline experiments through 0.6. Their results are model behavior, with no claim of in-game coverage.

**For feedback**, open the generated `build/Industry.html`. Try a 110-coin loan, then a 111-coin loan. In Timber & war, switch mine construction on with eight logs, then add military demand. Look for a clear explanation of who could still buy supplies and who went without. Each tab uses an independent comparison.

All 224 tests passed twice locally with the compiled outputs present. A second run in a clean source copy passed twice with the five compiled-output checks skipped. The same standalone report was produced there and on repeat in this checkout. The optional Node.js tests use a simulated document. They exercised 2,620 control combinations in the new report and 810 daily views in Payday. No browser layout or live game behavior was inspected in this pass.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -q
    if ($LASTEXITCODE) { throw 'Tests failed' }
}
python -B workshop.py
if ($LASTEXITCODE) { throw 'Report generation failed' }
$before = (Get-FileHash build/Industry.html).Hash
python -B workshop.py
if ($LASTEXITCODE -or (Get-FileHash build/Industry.html).Hash -cne $before) { throw 'Report changed' }
python -B pilot.py --html build/Payday.html
if ($LASTEXITCODE) { throw 'Payday generation failed' }
```

For the clean check run the same commands in a fresh checkout with Python 3.10 or later and Node.js available. No game or compiled artifacts are needed for those checks. Run the separate local build below to include the optional engine artifact tests.

## Freight, timber and the scenario sweep

**Synthetic evidence for 0.5–0.6.** The [combined regional model](CORRIDOR.md) runs independently of Skyrim. All 32 related tests passed twice. The two stress runs produced identical results for 7,012 targeted cases. The selection deliberately emphasizes failures.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_corridor tests.test_stress tests.test_ledger tests.test_markets -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B corridor.py
$one = python -B stress.py
if ($LASTEXITCODE) { throw 'First sweep failed' }
$two = python -B stress.py
if ($LASTEXITCODE -or ($one -join "`n") -cne ($two -join "`n")) { throw 'Sweep failed or changed' }
$two
```

- Removing 0 through 1,200 coins by theft or withdrawal gave 1,201 pairs of identical production timelines. The last day-one draw that allowed payroll was 600. The balance sheet reflected the different causes.
- All 394 remittance outcomes and 4,088 lending decisions reconciled. The first withdrawal failed in 3,588 deliberately stressed ownership cases. In 1,537 of those, a later intervention funded it.
- All 128 regional months produced the same journal across a wait and irregular steps with a reload. The runs included 81 attacks, 62 months with backlogs and nine with unpaid insurance claims. A 130 loss left 100 unpaid with a starting reserve of ten and 20 in premiums. Compensation never restored stolen iron.
- In one five-day closure the buyer received 135 of 150 swords. Building mine supports and repairing the wagon with timber raised that to 150. A military buyer took 20 of the available iron and reduced delivery to 140.

## Two markets, rival banks and ownership

**Synthetic evidence for 0.2–0.4.** [Iron trade](MARKETS.md) and [banking](BANKING.md) are independent test economies. No save or game adapter uses these rules yet. All 47 related tests passed twice.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_payday tests.test_month tests.test_markets tests.test_speculation tests.test_banking -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
python -B markets.py
python -B speculation.py
python -B banking.py
```

An 800 theft left five orders overdue without assistance. A rival supplied the five. A hired wagon imported 30 iron, returned 150 more coins than the player started with and brought the bid from 20 to 15. Losing its first shipment left the player down 50. The settlement order matters. An early prototype let imports displace the local mine's receipts and stall the next payroll. The noon market now buys local output before delivering previously funded imports. The separate spot trade gained 45 if the shortage lasted or lost five when a competing courier arrived first.

In a separate 1,440-coin trial, a 200 transfer left 198 at the destination after the Bridge fee. Losing four en route prevented a 195 purchase. The player's bank earned ten yet held only 210 against a 400 withdrawal after lending 300. Loan recall or 190 in fresh capital paid the mine. A full write-off instead left equity at −190. Customer books and the emergency withdrawal assumption are documented in the banking trial.

## M0 test build

**Compiled locally, untested in Skyrim.** The [operator guide](../integration/README.md) covers the manually started counter. The installed Creation Kit tools assembled the Papyrus script with zero errors or warnings. The separate ESP adds three new forms and no overrides. The local ZIP contains the ESP and one PEX. Nothing was installed, activated or launched. Local outputs stay under the ignored `build/counter_game` directory. On this host the assembler required running the build outside the restricted sandbox.

```powershell
python -B counter_plugin.py --package
if ($LASTEXITCODE) { throw 'Counter build failed' }
python -B counter_plugin.py --check-stock
if ($LASTEXITCODE) { throw 'Stock check failed' }
1..2 | ForEach-Object {
    python -B -m unittest tests.test_counter_plugin tests.test_integration_build tests.test_integration_counter -q
    if ($LASTEXITCODE) { throw 'Focused tests failed' }
}
```

All 11 focused tests passed twice with the local artifacts present. Five optional checks depend on locally compiled output. A simulated inventory and clock exercised the assembled method with a 251 → 151 → 251 purse, cancel, an earlier state, a refused duplicate and failed transfers. The build rejects damaged bytecode and checks archive contents. PEX symbol order can vary. The local census order of 80 inputs passed the currency and selected editor ID checks. Active load order, an actual transaction, a post-withdrawal restart and earlier reload are still required to establish persistence. Keep any live trial on a separate disposable profile after the vanilla checks.

## Open merchant trials

None of these is needed for the branch.

The Town comparison needs a clearer explanation before another feedback session. The player could not tell what 40/150 measured, what the choices meant or which transactions changed the vault balance. Label the delivered swords and orders explicitly and explain each movement in coins before requesting another review.

The next vanilla control can use the preserved entry. Remain inside for about five game minutes without speaking to Lucan, opening barter or handling goods. Make a fresh manual save. Compare it with entry and Save 8, keeping the two paths separate. A change without barter would show that opening the menu was unnecessary on that path. A stable control would still leave dialogue and timing as possible causes. The independent 72-hour visit starts from Save 5. Other controls, sale revisits and the 30-day baseline remain open.

For the [reverse test](../integration/RIVERWOOD.md#reverse-test-after-lucan-pays-the-player), use separate copies of the verified sale Autosave 2 for Control and Hold. Record Lucan's budget and plain dagger count, then make a manual save without trading in each run. Keep the original purchase trial intact.

## Earlier Payday checkpoint

**Synthetic evidence.** All 167 tests passed twice. The report includes 27 choices of opening event and response over 30 days. A command-line JavaScript test exercised all 810 daily views, scenario switching and reset using a simulated document. The optional check runs when Node.js is present. The HTML regenerated byte for byte. No browser layout or in-game behavior was tested in this pass. The shared template and generator contain only synthetic values. The generated file stays local.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -q
    if ($LASTEXITCODE) { throw 'Tests failed' }
}
python -B pilot.py
python -B pilot.py --html build/Payday.html
if ($LASTEXITCODE) { throw 'Report generation failed' }
$before = (Get-FileHash build/Payday.html).Hash
python -B pilot.py --html build/Payday.html
if ($LASTEXITCODE -or (Get-FileHash build/Payday.html).Hash -cne $before) { throw 'Report changed' }
```

The model proves C3 in isolation and exercises the economic rules for M0–M5. The first engine check will verify that game time and a single account follow the selected save across a quit and reload. Keep the commercial loan book separate.

## Check a replay before repeating the wait

**Earlier preflight.** The observer's recorded slot, elapsed time, signed gold and dagger changes and comparable placement counts matched a fresh read of the 48-hour entry. This does not establish byte identity. Separately, comparing Save 6 at 24.164 hours with Save 7 at 24.218 hours returned zero for the six tracked changes and zero change in the loose dagger. No game input was used in that check. The [completed replay](#purchase-replay-at-48-hours) is recorded separately.

All 15 focused synthetic tests passed twice. The local commands below require the existing test profile, optional reader dependency and private capture. They apply only while the listed slots still correspond to the visits. Stop on a mismatch.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_c2_pair tests.test_c2_watch tests.test_c2_report -q
    if ($LASTEXITCODE) { throw 'Observer test failed' }
}
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_C2'
$session = (Get-Content .local/C2/visit48.json -Raw | ConvertFrom-Json).Session
$entry = "logs/visit-$session.jsonl"
$review = Join-Path logs ("review-" + [guid]::NewGuid() + ".jsonl")
$pair = Join-Path logs ("pair-" + [guid]::NewGuid() + ".jsonl")
python -B c2_watch.py $testDir Save5 $dataDir --review Autosave2 | Set-Content -LiteralPath $review -Encoding UTF8
if ($LASTEXITCODE) { throw 'Cannot review entry' }
python -B c2_pair.py $review --branch Save5 --hours 48 --captured $entry --check-entry
if ($LASTEXITCODE) { throw 'Cannot confirm recorded entry' }
python -B c2_watch.py $testDir Save5 $dataDir --review Save6 Save7 | Set-Content -LiteralPath $pair -Encoding UTF8
if ($LASTEXITCODE) { throw 'Cannot review 24h saves' }
python -B c2_pair.py $pair --branch Save5 --hours 24
if ($LASTEXITCODE) { throw 'Cannot compare 24h saves' }
```

## Payroll, freight and the trading month

**Synthetic evidence.** The [offline pilot](PILOT.md) exercises the M2–M5 economic rules. The loan book is separate from the custody trial. Neither the live census nor an in-game pilot is complete. All 25 focused tests passed twice. The [counter walkthrough](PILOT.md#try-separate-saves-at-the-counter) also succeeded across separate processes.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_payday tests.test_heist tests.test_month tests.test_stash -q
    if ($LASTEXITCODE) { throw 'Trial failed' }
}
python -B heist.py --loads 1
python -B heist.py --wagon --intercept 200
python -B stash.py
```

- A normal month delivers 150 swords. Removing 400 leaves day-one payroll intact. Taking 800 leaves 400 in the vault against a 600 payroll. Output runs 5, 5, 0, 5 over four days. A 600 loan repayment reopens the mine on day four. The buyer receives 145 in a month. A legitimate 800 withdrawal has the same effect on production with different claims and equity.
- A 200 deposit before payroll saves the first shift. A recovery of 200 by 08:00 on day three saves that day's shift. Losing one in transit or arriving at 09:00 misses the deadline. Selling 20 iron on day three can save the order independently. Waiting until day five restores the buffer and bid but leaves five swords overdue.
- The hired wagon paid a driver 10 and lost 200 to a bandit from an 800 load. The remaining 590 arrived once after reload. A month with a separate recovery shipment gave identical journals across a long wait, day steps and irregular advances with four reloads. Physical supply stayed at 10,400 coins and 360 iron units including swords.
- The roadside trial recovered 18 of 20 from one clue, versus 20 in thirteen searches. No unearned restock occurred after a 720-hour wait and reload. Timings, placements and economy inputs are invented.

## C3 and the custody counter

**Synthetic evidence.** C3 passes in isolation. A player with 20 sells a gem for 200 to a shop holding 750. The player ends with 220, the merchant with 550 and the gem. A 72-hour wait, reload and repeated decision leave both unchanged. An explicit resale restores the opening balances once. Refusing a low till, declining, cancelling and loading the earlier save preserve their respective starting inventories. A separately accepted offer can include goods. Selling above a purse limit can route the excess into a specified stash in the same posting.

The separate fully backed counter starts with 500 physical coins across the player and employer. Fresh processes deposited 100, waited 72 hours, withdrew 100, retried the withdrawal and reopened the earlier slot. The earlier balance survived. A direct purchase from the account also succeeded with a purse limit of 30. A 60-coin theft left the original 100 claim outstanding and blocked full withdrawal until recovery. Cargo could neither serve as vault cash nor fund a purchase before arrival. Invalid saved sale legs and missing deposit claims fail on load.

All 32 focused tests passed twice. The commands run from the repository root with Python 3.10 or later. The CLI test uses disposable synthetic JSON slots. No game save is involved.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_ledger tests.test_trade tests.test_counter tests.test_logistics -q
    if ($LASTEXITCODE) { throw 'Tests failed' }
}
python -B trade.py
```

These M0 and M1 mechanisms still need an in-game clock, counter and save adapter. Keep the loan stress test on its own ledger.

## Purchase revisit at 48 hours

**Observed in game.** From Save 5 the operator waited outside twice for 24 hours and opened barter once without trading. Lucan displayed 790, down 31 from 821 after purchase and at 24 hours. The player had 251. One plain Iron Dagger was offered at 31. The character was famished and weary and briefly walked behind the counter. The display stayed stable. Sensitive controls prevented the post-barter save. The session logs later reported removal of the temporary override and restoration of the fullscreen flag.

**Saved evidence.** The observer captured one shop entry at 48.173 hours, Autosave 2, before opening barter. Repeating the direct read matched the capture. Across the matching level 1 stock checkpoints on 1.7.104.0, the player, purse and chest had 29, 8 and 43 decoded entries respectively, all unchanged. The chest's gold entry was 781 and Lucan's was 15. The loose dagger remained marked deleted. The menu change and the saved comparison end at different moments. Neither the trigger for a refresh nor any physical loss of 31 is established.

**Reproduce from private observations.** The report has 6 of 86 live rows. All 21 relevant synthetic tests passed twice. Repeated JSON reports matched. The optional entry must be the single verified shop entry for that trial, supplied by the operator. No saves or game installation are needed for this report.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest tests.test_c2_log tests.test_c2_report -q
    if ($LASTEXITCODE) { throw 'C2 report tests failed' }
}
$session = (Get-Content .local/C2/visit48.json -Raw | ConvertFrom-Json).Session
$entry = "logs/visit-$session.jsonl"
$first = python -B c2_report.py logs/c2.csv --entry purchase 48 $entry --json
if ($LASTEXITCODE) { throw 'Initial report failed' }
$second = python -B c2_report.py logs/c2.csv --entry purchase 48 $entry --json
if ($LASTEXITCODE -or ($first -join "\n") -cne ($second -join "\n")) { throw 'Report changed' }
python -B c2_report.py logs/c2.csv --entry purchase 48 $entry
```

## Offline preparation for the 48-hour revisit

Before the visit, the previous temporary save override was removed, the ten isolated slots remained and the ordinary save count, total bytes and latest write time matched the baseline. A one-session [borderless window](https://stepmodifications.org/wiki/Guide%3ASkyrim_SE_Display_Settings) was selected because the picture deteriorated when switching applications. A private rehearsal changed only the fullscreen flag on a copy and restored the original bytes. The cause of the distortion remains unverified.

The [read-only observer](C2_PLAYTEST.md#capture-entry-before-the-slot-rotates) can preserve a numerical comparison before the entry slot rotates. Offline review of the existing 24-hour files twice gave identical results. The three elapsed intervals from Save 5 were 24.135, 24.164 and 24.218 hours. All three had zero net changes for both tracked IDs and the loose dagger remained marked deleted. File sizes and write times were stable. All 97 synthetic tests passed twice with the [two-run command](#reproduce-c1), including a simulated partial write, slot reuse and session change.

With the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint), repeat this only while Autosave 1 is the original 24-hour entry between Save 5 and Save 6. After rotation omit that slot from both commands.

```powershell
$review = @(python -B c2_watch.py $testDir Save5 $dataDir --review Autosave1 Save6 Save7)
if ($LASTEXITCODE) { throw 'Review failed' }
$again = @(python -B c2_watch.py $testDir Save5 $dataDir --review Autosave1 Save6 Save7)
if ($LASTEXITCODE -or (Compare-Object $review $again -SyncWindow 0)) { throw 'Review changed' }
$review
```

## Purchase revisit at 24 hours

**In game.** The player saw 821 septims and one plain Iron Dagger in barter. The displayed budget matched the purchase endpoint. Its earlier offer quantity is unknown. The one dagger previously counted on Lucan was a personal inventory reading. Five of 86 live rows are now populated.

**Saved evidence.** On stock 1.7.104.0, level 1, the reentry autosave followed Save 5 by 24.135 game hours. Manual Save 6 before barter followed Save 5 by 24.164 hours. Save 7 followed Save 6 by 0.054 hours. These intervals include movement and interaction. All four checkpoints were in Riverwood Trader. The player estimate stayed at 251 gold and three daggers, Lucan's saved gold entry at 15 and the chest's at 781. No tracked inventory adjustment changed. The loose dagger remained marked deleted throughout. The menu alone cannot identify the source of the offered dagger.

**Reproduce.** All 91 synthetic tests passed twice with the [two-run command](#reproduce-c1). The pre-barter comparison repeated identically. Save sizes and write times stayed unchanged. Set the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint) and run the following from the project root. The last two lines apply only to the 24-hour entry Autosave 1 between Saves 5 and 6. All first-visit autosave slots had already rotated by this revisit.

```powershell
python -B c2_log.py check logs/c2.csv
function Read-TraderDagger([string]$Slot, [string]$Entry) {
    $pair = python -B c2_save.py $testDir $Slot $dataDir --since $Entry --item 0001397E --placed-ref 0005ABE7
    if ($LASTEXITCODE) { throw 'Placed item check failed' }
    $pair
}
$pre = Read-TraderDagger Save6 Save5
$post = Read-TraderDagger Save7 Save6
if ((Read-TraderDagger Save6 Save5) -cne $pre) { throw '24 hour comparison changed' }
$pre
$post
Read-TraderDagger Autosave1 Save5
Read-TraderDagger Save6 Autosave1
```

## Iron Dagger purchase

**In game, stock 1.7.104.0, level 1.** The player bought one Iron Dagger for **31 septims**, reporting 282 → 251 gold and Lucan's display 790 → 821. Afterward the player counted one dagger on Lucan and zero in the chest. The purchase's purse and chest gold counts, earlier dagger counts, exact time, Speech and perks remain unmeasured.

**Saved evidence.** Autosave 1 on this visit followed Save 4 and preceded Save 5. Both purchase checkpoints match the stock plugin groups and shop interior `000133C9`. The chest's saved gold entry rose from 750 to 781, Lucan's stayed at 15 and the player estimate fell from 282 to 251. Lucan's 25 base coins plus 15 in the save suggest a purse of 40, consistent with both displays. That estimate stays out of the live log.

| Holding | Septim change | Iron Dagger change |
| --- | ---: | ---: |
| Player | −31 | +1 |
| Lucan | 0 | 0 |
| Vendor chest | +31 | 0 |
| Loose shop dagger | — | −1 |
| **Net** | **0** | **0** |

**Why the fourth holding matters.** The player estimate rose from two to three daggers. Neither merchant inventory showed a dagger adjustment. The winning placed reference `0005ABE7` points to Iron Dagger `0001397E` and is owned by vendor faction `0005A665`. Its saved [deletion flag](C2_PLAYTEST.md#check-the-loose-shop-dagger) was clear on entry and set in Save 5 (`0x2B`). It stayed clear through both the control and sale. This accounts for the extra dagger across the interval. The saves alone cannot show the precise sequence of events.

**Reproduce.** All 88 synthetic tests passed twice with the [two-run command](#reproduce-c1). Repeating the purchase gave identical output. Test file sizes and write times stayed unchanged. Use the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint) and only the original entry autosaves. Verify their order before running this comparison because the slots rotate. The logs and saves stay private.

```powershell
python -B c2_log.py check logs/c2.csv
function Read-TraderDagger([string]$Slot, [string]$Entry) {
    $pair = python -B c2_save.py $testDir $Slot $dataDir --since $Entry --item 0001397E --placed-ref 0005ABE7
    if ($LASTEXITCODE) { throw 'Placed item check failed' }
    $pair
}
$purchase = Read-TraderDagger Save5 Autosave1
$control = Read-TraderDagger Save3 Autosave2
$sale = Read-TraderDagger Save4 Autosave3
if ((Read-TraderDagger Save5 Autosave1) -cne $purchase) { throw 'Purchase result changed' }
foreach ($pair in @($control, $sale, $purchase)) {
    $pair | ConvertFrom-Json | Select-Object number, adjustment_net, placed_item | ConvertTo-Json -Depth 5 -Compress
}
```

## Iron Dagger sale

**In game, stock 1.7.104.0, level 1.** The player reported 282 → 285 gold and Lucan's barter display 789 → 786. After closing barter, the player ran the [two merchant counts](C2_PLAYTEST.md#keep-the-merchant-experiment-independent) and reported **39 on Lucan and 747 in the chest**. The display check gives `786 − (39 + 747) = 0`. The initial split, live dagger counts, exact time, Speech and perks remain unrecorded. The CSV therefore leaves the physical net and item price from live counts unknown.

**Saved evidence.** Autosave 3 on shop entry and manual Save 4 after the trade match the stock plugin groups and Riverwood Trader interior `000133C9`. These are changes in saved adjustments across that interval.

| Holding | Septims | Iron Daggers (`0001397E`) |
| --- | ---: | ---: |
| Player | +3 | −1 |
| Lucan (`00013487`) | 0 | 0 |
| Linked chest (`00078C0B`) | −3 | +1 |
| **Net** | **0** | **0** |

The player estimates went from two daggers to one, with one war axe throughout. The chest's leveled gold entry fell from 750 to 747. Lucan's leveled gold entry stayed at 14, compared with 7 on the untouched visit. Subtracting the control would introduce a spurious seven-coin change.

**Installed records.** Lucan's NPC base has 25 direct coins and `LootCitizenPocketsCommon`. The 25 plus the saved 14 match his observed 39. The entry display is consistent with 39 plus 750. This single match does not establish a general rule for leveled stacks or a live count before the sale.

**Reproduce.** All 85 synthetic tests passed twice with the [two-run command](#reproduce-c1). The sale comparison repeated identically and isolated save sizes and write times stayed unchanged. Use the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint). Only run this comparison while Autosave 3 still belongs to the sale. The ignored log and saves stay local.

```powershell
python -B c2_log.py check logs/c2.csv
$first = python -B c2_save.py $testDir Save4 $dataDir --since Autosave3 --item 0001397E
if ($LASTEXITCODE) { throw 'Sale checkpoint failed' }
$entry = python -B c2_save.py $testDir Autosave3 $dataDir --item 0001397E
if ($LASTEXITCODE) { throw 'Sale entry failed' }
$again = python -B c2_save.py $testDir Save4 $dataDir --since Autosave3 --item 0001397E
if ($LASTEXITCODE -or $again -cne $first) { throw 'Sale checkpoint changed' }
$entry
$first
@'
from pathlib import Path
import sys, loot
from records import profile, winning_records
records = winning_records(profile(Path(sys.argv[1])), loot.ITEMS | {b"NPC_", b"LVLI", b"CONT"})
for key in ("Skyrim.esm:0001347A", "Skyrim.esm:00078C0C"):
    record = records[key]
    print(record.edid, record.source)
    for item, count in loot._entries(record)[1]:
        if item == loot.GOLD or records[item].kind == b"LVLI":
            print(records[item].edid, count)
'@ | python -B - $dataDir
```

## Untouched shop control

The player reported saving after the opening conversation without opening barter. The shop-entry Autosave 2 and manual Save 3 both report Riverwood Trader interior `000133C9`, level 1 and matching plugin groups. Both contain the following entries.

| Holding | Saved gold evidence | Iron Dagger evidence |
| --- | --- | --- |
| Player | Estimate of 282 | Estimate of 2 |
| Lucan (`00013487`) | Leveled entry of 7 | No dagger adjustment |
| Vendor chest (`00078C0B`) | Leveled entry of 750 | No dagger adjustment |

The two indoor saves show zero difference in both tracked adjustments for all three holdings. Save 2 outside lacks comparable merchant inventories. The first appearance of those entries cannot establish a transfer or a creation of currency. Missing dagger adjustments do not establish absolute counts. The barter display remains unknown. No save-derived figure was entered into the live CSV.

The reader now handles promoted references, scene and cached scale data, and flags leveled stacks. It uses the [leveled item flag](https://github.com/CharmedBaryon/CommonLibSSE-NG/blob/main/src/RE/I/InventoryEntryData.cpp#L200-L203) when deciding whether [the base count applies](https://github.com/CharmedBaryon/CommonLibSSE-NG/blob/main/src/RE/T/TESObjectREFR.cpp#L326-L352). The static chest amount and saved stack are two views of that holding.

All 82 synthetic tests passed twice with the [two-run command](#reproduce-c1). Repeating the Save 3 versus Save 2 comparison returned identical results. File sizes and write times stayed unchanged. Use the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint) below. The last command applies only while Autosave 2 is the original entry immediately preceding Save 3. Autosave slots rotate.

```powershell
$first = python -B c2_save.py $testDir Save3 $dataDir --since Save2 --item 0001397E
if ($LASTEXITCODE) { throw 'Control checkpoint failed' }
python -B c2_save.py $testDir Save2 $dataDir --item 0001397E
if ($LASTEXITCODE) { throw 'Outdoor checkpoint failed' }
$again = python -B c2_save.py $testDir Save3 $dataDir --since Save2 --item 0001397E
if ($LASTEXITCODE -or $again -cne $first) { throw 'Control checkpoint changed' }
$first
python -B c2_save.py $testDir Save3 $dataDir --since Autosave2 --item 0001397E
```

## Riverwood checkpoint

Save 2 is level 1 in Tamriel, 1,350.13 game units from the Trader's exterior door. Its plugin groups match the selected stock profile. The player reported being outside the shop. Position alone cannot confirm visit history. The reader projects two daggers, 282 septims and one war axe. Relative to Save 1, the saved adjustments increased by one dagger and 142 coins before the trial. Neither change is a measured sale. Lucan's inventory field and the chest change record remain absent.

The first read encountered [hotkey and equipment display metadata](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormExtraDataData.java#L255-L258) and an item from HearthFires. The reader now skips [display labels](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormExtraDataData.java#L545-L554) and checks core master slots before combining counts. All 79 tests passed twice with the [two-run command](#reproduce-c1). With the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint), the following comparison repeated identically. File sizes and write times were unchanged.

```powershell
$first = python -B c2_save.py $testDir Save2 $dataDir --since Save1 --item 0001397E
if ($LASTEXITCODE) { throw 'Riverwood checkpoint failed' }
python -B c2_save.py $testDir Save1 $dataDir --item 0001397E
if ($LASTEXITCODE) { throw 'Helgen checkpoint failed' }
$again = python -B c2_save.py $testDir Save2 $dataDir --since Save1 --item 0001397E
if ($LASTEXITCODE -or $again -cne $first) { throw 'Riverwood checkpoint changed' }
$first
```

## C2 sale item

The player could not locate the ruby. Its static placement does not establish availability. The sale tracked one unit of an item already carried. Both vendor factions use the same [exclusion flag](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.6/Core/wbDefinitionsTES5.pas#L4913-L4922) and list. The plain Iron Dagger, Iron War Axe, Iron Sword and Iron Ore have none of the excluded keywords.

The [two-run command](#reproduce-c1) passed all 76 synthetic tests twice at item selection. Earlier `gem_sale` rows map to `sale`. Save 1 projects one Iron War Axe and zero Iron Ore. Use the [checkpoint paths](C2_PLAYTEST.md#verify-an-isolated-checkpoint) and run the following in PowerShell.

```powershell
python -B c2_log.py check logs/c2.csv
python -B c2_save.py $testDir Save1 $dataDir --item 0001397E
python -B c2_save.py $testDir Save1 $dataDir --item 00013790
python -B c2_save.py $testDir Save1 $dataDir --item 00071CF3
@'
from pathlib import Path
import struct, sys
from records import profile, winning_records
p = profile(Path(sys.argv[1]))
r = winning_records(p, {b"FACT", b"FLST", b"KYWD", b"WEAP", b"MISC"})
for fid in (0x5A665, 0xAB87A, 0xB9C1F, 0x1397E, 0x13790, 0x12EB7, 0x71CF3):
    obj = r[f"Skyrim.esm:{fid:08X}"]
    print(obj.edid, obj.key, obj.fields.get(b"VENV", [b""])[0].hex())
    for tag in (b"VEND", b"LNAM", b"KWDA"):
        for block in obj.fields.get(tag, []):
            print([r[k].edid if k in r else k for (v,) in struct.iter_unpack("<I", block)
                   for k in [obj.ref(v)]])
'@ | python -B - $dataDir
```

## C2 starting inventory

| Evidence | Finding |
| --- | --- |
| Installed records | The player base contains 16 direct item types including 140 septims. The ordinary ruby `000D1EF8` in Embershard points to `00063B42`. Its reference has no explicit owner or enable parent. The player did not find it. |
| Two isolated saves | Both show the same eight player adjustments. Three prisoner items and four iron armor pieces have +1 each. The worn iron war axe has adjustment 0 and appears once in the base. Neither file shows a coin or ruby adjustment. |
| Projection | Combining the direct base and saved adjustments yields 23 positive item types, 140 septims and zero ordinary rubies. No live inventory reading has confirmed those estimates. |
| Merchant | Lucan's actor record has no inventory field. The linked chest has no change record. Both balances and the displayed budget remain unknown. |
| Repeatability | All 74 synthetic tests passed twice. The paired check was identical on repeat. The two saved player adjustments for coins and rubies each differ by zero. Both merchant comparisons are unknown. Test save sizes and write times stayed unchanged. |
| Regression check | `python -B map_sources.py $dataDir` still reported 80 files, 15 faction links and ten distinct chest placements containing 8,000 configured base septims. |

Use the [checkpoint setup](C2_PLAYTEST.md#verify-an-isolated-checkpoint) to define the paths. Run the [two-run test command](#reproduce-c1), then run the following. Only use `Autosave1` as the earlier file while it is still the original Helgen autosave. The token check cannot detect a rotated autosave from the same character.

```powershell
$first = python -B c2_save.py $testDir Save1 $dataDir --since Autosave1
if ($LASTEXITCODE) { throw 'Paired check failed' }
python -B c2_save.py $testDir Autosave1 $dataDir --inventory
if ($LASTEXITCODE) { throw 'Earlier inventory failed' }
$again = python -B c2_save.py $testDir Save1 $dataDir --since Autosave1
if ($LASTEXITCODE -or $first -cne $again) { throw 'Paired result changed' }
$first
python -B c2_log.py check logs/c2.csv
```

Reproduce the installed route checks with the same `$dataDir`.

```powershell
@'
import sys, struct
from pathlib import Path
from records import iter_records, profile, DELETED
order = profile(Path(sys.argv[1]))
keys = {f"Skyrim.esm:{fid:08X}" for fid in (0xD1EF8, 0x1341F, 0xB6F29, 0xB6F24)}
for ref in iter_records(order, {b"REFR"}):
    if ref.key in keys:
        dest = ref.fields.get(b"XTEL")
        print(ref.key, ref.edid, ref.ref(struct.unpack("<I", ref.fields[b"NAME"][0])[0]),
              "links to", ref.ref(struct.unpack_from("<I", dest[0])[0]) if dest else None,
              "deleted or disabled", bool(ref.flags & (DELETED | 0x800)),
              [tag for tag in (b"XOWN", b"XESP", b"XLOC") if tag in ref.fields])
'@ | python -B - $dataDir
```

## C2 outdoor checkpoint

- **Saved evidence.** The isolated directory received one autosave and one manual save. Both show level 1 in Tamriel, 5.04 game units from the exterior teleport target of the Helgen Keep door (`00091608` to `0005EB06`). The ordinary save count, total bytes and most recent write time still matched the pre-launch baseline.
- **Quest state.** In both files Unbound (`MQ101`) has stage 900 at 0, stage 1000 at 1 and flags `0x0100`, with the completion bit clear. Before the Storm (`MQ102`) progresses from flags `0x0101` to `0x2921` with the active bit set in Save 1. Stage 17 is marked there. Hadvar's `MQ102A` adds stage 20. There is no saved `MQ102B` change record. These are saved fields. Live journal text and console readings remain unobserved. Keep this baseline separate from a full escape.
- **Profile.** Both saves match all 80 C1 plugin names and the relative order of 15 full and 65 light plugins within their groups. The save does not establish interleaving across groups.
- **Repeatability.** All 63 synthetic tests passed twice with the [two-run command](#reproduce-c1). The [checkpoint reader](../c2_save.py) gave identical output for Save 1 before and after reading the earlier autosave. Neither test file changed size or write time. The reader does not measure live holdings, displayed buying power or transactions.

Follow [the checkpoint setup](C2_PLAYTEST.md#verify-an-isolated-checkpoint) for the local dependency and paths. Then run in PowerShell.

```powershell
$first = python -B c2_save.py $testDir Save1 $dataDir
if ($LASTEXITCODE) { throw 'Manual checkpoint failed' }
python -B c2_save.py $testDir Autosave1 $dataDir
if ($LASTEXITCODE) { throw 'Earlier checkpoint failed' }
$again = python -B c2_save.py $testDir Save1 $dataDir
if ($LASTEXITCODE -or $first -cne $again) { throw 'Manual checkpoint changed' }
$first
python -B c2_log.py check logs/c2.csv
```

## C2 startup check

With permission, the test session used a temporary `SkyrimCustom.ini` in a profile where that file was absent. Its `[General]` section set `SLocalSavePath=SI_C2\` for an empty sibling of `Saves`. After launching through Play, the main menu showed New, disabled Load and no Continue. The player handled the shortcut and manual save.

Run this read-only check before launch, after saving and after exit in the interactive account. At the menu the test count was zero. The ordinary count, combined size and latest write time matched the baseline.

~~~powershell
$profileDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition'
foreach ($folder in 'Saves', 'SI_C2') {
    $files = @(Get-ChildItem -LiteralPath (Join-Path $profileDir $folder) -File -Filter '*.ess')
    [pscustomobject]@{
        Folder = $folder
        Count = $files.Count
        Bytes = [long]($files | Measure-Object Length -Sum).Sum
        Latest = ($files | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).LastWriteTimeUtc
    }
}
Test-Path -LiteralPath (Join-Path $profileDir 'SkyrimCustom.ini')
~~~

The local helper waits for both the launcher and game to exit, then checks again after 12 seconds. It checks the session marker and file contents before removing its own override. After the first session, the override was absent, both test saves remained and ordinary save metadata matched the baseline. Recheck the active save path before resuming C2.

On the second launch, the [Save 1 check](C2_PLAYTEST.md#verify-an-isolated-checkpoint) again matched the level, plugin groups and Helgen exit. Starting the launcher directly closed it before Play. Starting Skyrim through Steam and selecting Play reached the main menu with Continue and Load enabled. The folder check above returned two test saves and unchanged ordinary metadata. The player still needs to select Save 1. No new game or trade was initiated.

## C2 preparation

- **Installed evidence.** In Skyrim SE 1.7.104.0, the `MQQuickstart` global (`0004679E`) has an end-of-escape branch at value 3 in the opening quest. The branch offers character creation and companion selection near the Helgen exit. Its initial marker is inside Helgen Keep. Use the exit door's destination for exterior comparisons.
- **Profile check.** The default SE plugin list was visible under the interactive account with zero starred entries. The earlier sandbox check could not see it. This does not establish runtime order. Existing saves make isolation important. No ordinary save contents were opened.
- **Riverwood Trader.** Lucan's reference `00013487` uses base `0001347A`. Two vendor factions point to the same placed chest `00078C0B`, based on `00078C0C`. Its configured 750 coins remain separate from his purse and the barter display.
- **Tests.** All 54 tests passed twice. Two blank schedules were byte-identical. The blank log reported zero observations and no deltas. All transaction tests at preparation used invented numbers.

Repeat the tests with the two-run command below. Use [the recording commands](C2_PLAYTEST.md#record-readings) to prepare and check the ignored CSV. To reproduce the installed placement check in PowerShell, use the same `$dataDir` as C1.

```powershell
@'
from pathlib import Path
from records import iter_records, placements, profile
import sys
paths = profile(Path(sys.argv[1]))
refs = iter_records(paths, {b'ACHR', b'REFR'})
targets = {'Skyrim.esm:0001347A', 'Skyrim.esm:00078C0C'}
for key, (base, ref) in placements(refs, targets).items():
    print(key, ref.edid, base, ref.source)
'@ | python -B - $dataDir
```

## Reproduce C1

Run in PowerShell at the project root with Python 3.10 or later. The tests need no game. The two scan commands require a local installation.

```powershell
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -q
    if ($LASTEXITCODE) { throw 'Census tests failed' }
}
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
python -B map_sources.py $dataDir
python -B map_sources.py $dataDir --json
```

All **46 tests passed twice**. Repeating the text and JSON scans produced byte-identical output in each format. File sizes and modification times were unchanged for all 80 plugins and the manifest. Keep the detailed JSON local. In particular, it includes the ordered plugin names and rows for individual records.

### Profile and resolution

The selected static order for Skyrim SE 1.7.104.0 was Skyrim.esm, Update.esm, Dawnguard.esm, HearthFires.esm and Dragonborn.esm, followed by all 75 entries of `Skyrim.ccc` in file order. This covers 80 of 80 installed plugins. See [the saved plugin groups](#c2-outdoor-checkpoint) for the runtime comparison. Supply `--order` with a complete ordered file list to reproduce another selection.

The reader verifies that dependencies occur earlier in the order. Each reference uses its own file's master table to recover the original plugin and object ID. Later versions replace earlier ones and deleted records are removed. Game settings are matched by editor ID. The vendor reset setting has an unusual high byte in Skyrim.esm, so its reported key preserves the raw ID `0123C00E`.

### Local evidence and limits

| Scope | Result | Remaining uncertainty |
| --- | --- | --- |
| [Merchant sample](CURRENCY_AUDIT.md#distinct-merchant-inventories) | Ten of ten base paths match. Fifteen faction links lead to ten placements with 8,000 configured base coins. | The report excludes conditional extras, NPC purses and live buying power from that subtotal. |
| Containers | 363 of 725 templates have a possible gold path. 361 lack one. | One additional chest has unsupported entry metadata. Inventory access and restocking are unobserved. |
| NPC inventories | 3,245 of 7,114 templates have a gold path. Inventory inheritance resolved for 2,239 templates. | 1,092 chains end at leveled NPC lists. Templates do not establish the number of spawned actors. |
| Loot | 208 of 4,196 item lists can lead to coins. The [ruin urn sample](CURRENCY_AUDIT.md#ruin-urns-and-loose-change) covers 1,323 references. | No roll, active perk, road location or refill was observed. |
| Goods | Base value and weight decoded for 1,223 miscellaneous items, 4,197 armor records and 3,823 weapons. | Reference values differ from negotiated prices. Other item classes remain outside this value survey. |
| Crafting and tempering | Of 2,485 recipes, 96 have verified inputs and outputs without conditions and 2,031 have unevaluated conditions. | 358 unresolved, including 294 missing or out-of-scope items, 53 input issues and 11 output references. |
| Economic settings | Selected 25 globals and five game settings covering work, rewards, costs, fines and resets. | Values alone establish no payment, recipient, coin destruction or reset event. |

The direct, fixed-list and conditional columns overlap. A single chest may contain all three. Gold paths count templates with a possible source. Only the merchant sample has a linked base subtotal. The JSON report retains the source and reason for unresolved entries.

**Two useful cross-checks.** Iron ore has base value 2 and weight 1. The iron work payment setting is 7. The smelter recipe uses one ore for one ingot, and the sword recipe takes two ingots and one leather strip. The resulting sword has base value 25 and weight 9. These are configuration values. The vendor timer is 2 days, while the ordinary and cleared cell timers are 240 and 720 hours. The C2 revisits will test what changes in practice.

For the NPC inventory inheritance check, see the [xEdit Skyrim record definitions](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.6/Core/wbDefinitionsTES5.pas#L8063-L8082) and [Mutagen's inventory flag](https://github.com/Mutagen-Modding/Mutagen/blob/dev/Mutagen.Bethesda.Skyrim/Records/Major%20Records/NpcConfiguration.cs#L37-L48).

## Reproduce C0

Run from the project root with Python 3.10 or later. These commands need only the standard library and synthetic data.

```powershell
python -B census.py tests/fixtures/census.json
python -B census.py tests/fixtures/census.json --json
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw 'Census tests failed' }
}
```

All **17 tests passed twice** on Python 3.10.8. Both command formats produced byte-identical output on repeat. The JSON summary matched every field of the [expected result](../tests/fixtures/census.expected.json). Only the tests use that file. The suite includes synthetic plugin records with invented amounts, a nonzero master slot, stock changes, conflicting overrides, a conditional list, missing records and truncated input.

### Synthetic evidence

Five merchants reference four distinct holdings in the [input](../tests/fixtures/census.json).

| Holding | Source | Configured coins | Result |
| --- | --- | ---: | --- |
| A | Direct | 750 | Two merchants share one holding. |
| B | Fixed list | 500 | One list reference resolves. |
| C | Direct | 750 | Same template as A, separate inventory. |
| D | Missing list | Unknown | `missing_list` keeps the complete total unknown. |

The known subtotal is **2,000**. The JSON report preserves a null complete total, null live coins and null displayed buying power. Once every reference resolves, a zero balance counts as known.

## Installed records

The original C0 comparison checked two entries against the [public sample](CURRENCY_AUDIT.md#ten-merchant-chest-records) on Skyrim SE 1.7.104.0. C1 expanded this to all ten.

| Template in Skyrim.esm | Selected path | Installed versions of the container | Base coins |
| --- | --- | --- | ---: |
| Arcadia’s Cauldron `0009CD45` | One `VendorGoldApothecary` (`00072AE8`) with one level-one `Gold001` entry and zero chance of no item | Skyrim.esm | 500 |
| Caravan B `0007434D` | Direct `Gold001` (`0000000F`) | Skyrim.esm, Dawnguard.esm, HearthFires.esm | 750 |

All three Caravan B versions agree on the selected cash entry. They are versions of one template. The reader checks editor IDs and follows the Skyrim.esm master index in each file. It stops on disagreement, missing targets or unsupported target layouts, including deleted or compressed records. See the [plugin format reference](https://github.com/BadDogSkyrim/BethesdaLibrary/blob/main/docs/file-formats/plugins.md) for record and group headers.

An independent local inspection also found Investor and Master Trader list references in both chests. The comparison command follows only the two base paths above. It does not evaluate perk conditions, other inventory entries, placed holdings, merchant purses or the barter display.

The Data directory contained 80 plugin files. All 75 entries in `Skyrim.ccc` were present alongside Skyrim, Update, Dawnguard, HearthFires and Dragonborn. The scan covers the installed directory, and the active profile and winning load order remain unverified.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
python -B compare_merchants.py $dataDir
python -B compare_merchants.py $dataDir
```

The comparison produced byte-identical output twice. The two fixture hashes were unchanged. Sizes and last-write times for the fixtures and 80 plugin files were unchanged. No raw records or local paths were exported.

## Setup notes

Creation Kit 1.7.99.0 and the Papyrus compiler are present. Git 2.49.0 and `python` 3.10.8 work. The `py -3.11` launcher failed here. No xEdit or SKSE loader was found on PATH, and no SKSE loader was found in the game root. The M0 prototype uses native Papyrus. A runtime for the broader economy remains undecided.

### Git connections

Local setup used `git init --initial-branch=main` and `git config --local remote.pushDefault gitea`. SSH URLs stay in local Git configuration. The [shared instructions](../AGENTS.md#commits-and-pushes) cover attribution and push frequency.

- Initial checkpoint `032142e` was verified on GitHub (`origin`) and Gitea (`gitea`) via existing SSH authentication. No project deploy keys were created.
- Gitea uses an existing local SSH host mapping. Bypassing SSH configuration caused timeouts. Normal Git commands worked on both remotes.
- All 12 sample paths below were ignored.

The initial push used `git push --set-upstream gitea main` followed by `git push origin main`. At a checkpoint both remote IDs should match local `main`. Between checkpoints GitHub can lag behind Gitea.

```powershell
git status --short --branch
git config --local --get remote.pushDefault
git rev-parse --abbrev-ref 'main@{upstream}'
git check-ignore -- Skyrim_Industry_HANDOFF.md .local/ssh/project local/settings.json .env .env.local exports/records.json saves/test.ess logs/example.log Data/Skyrim.esm build/test.dll project.key project.pem
git rev-parse main
git ls-remote --exit-code gitea refs/heads/main
git ls-remote --exit-code origin refs/heads/main
```

### Repeat the readiness checks

Run in PowerShell from the project root.

```powershell
git rev-parse --show-toplevel
git --version
python --version
python -B -m json.tool tests/fixtures/census.json > $null
python -B -m json.tool tests/fixtures/census.expected.json > $null
python -B -m unittest discover -s tests -v

$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
(Get-Item "$game\SkyrimSE.exe","$game\CreationKit.exe").VersionInfo.FileVersion
Test-Path "$game\Papyrus Compiler\PapyrusCompiler.exe"
$plugins = (Get-ChildItem "$game\Data\*" -File -Include *.esm,*.esl,*.esp).Name
$ccc = Get-Content "$game\Skyrim.ccc" | Where-Object { $_ -match '\.(esm|esp|esl)$' }
$plugins.Count
$ccc.Count
$ccc | Where-Object { $_ -notin $plugins }
$plugins | Where-Object { $_ -notin $ccc }
Test-Path "$env:LOCALAPPDATA\Skyrim Special Edition\plugins.txt"
Get-Command SSEEdit,TES5Edit,xEdit,skse64_loader -ErrorAction SilentlyContinue | Select-Object Name
Test-Path "$game\skse64_loader.exe"
```

Keep the census read-only. Bank gameplay comes after the census and the isolated gem test.
