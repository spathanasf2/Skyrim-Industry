# Current work | Paydays, purses and weight

**The second release is whole, and on 26 December 2026 Skyrim ran all of its parts together.** Ten towns lived twelve days without a difference to the rules, a save of the first release went on, and the robbery ran its course for 54 days. Some claims failed. Their causes were repaired, and so was what six reviewers found. The repaired version has run there again the same morning, and it is installed and ready to play. [The guide](BRANCH.md) says what a player can do and how the town works.

**On top of it the bank has moved into a real house.** That is the next release. In the afternoon of 26 December Skyrim played all eleven sessions with it. Seven held completely, and four showed faults. Their causes are repaired and proven offline.

**After that the strongroom has moved out of sight**, into a [cellar below the office](#the-cellar). Skyrim has run that too. Since the evening of 26 December the bank's house is installed in the owner's game. Nobody has played it by hand yet.

**Behind all of it a whole land lives now.** That is [step 1 of the seven](ROADMAP.md#the-fabric-enters-the-game-in-seven-steps): 240 households in ten towns, described in [FABRIC.md](FABRIC.md). In Whiterun and Riften one can see it at the counters, in the inns and in the windows at night. It is built, joined and [played in Skyrim](#the-land-breathes).

**Now the land pays, sleeps, drops and weighs its coin before one's eyes.** That is the first half of step 2: paydays in person at two farms, guests with real coin, rooms with a price, gold on the ground, purchases that somebody earns from, and coin that weighs as an option. It is [built and joined](#paydays-purses-and-weight) since 27 December 2026. Skyrim has played all of it together [in several rounds](#seen-in-skyrim-all-parts-together) that afternoon and evening, and what failed there is repaired.

This page keeps three kinds of evidence apart: what was [simulated](#simulated), what was [read in the installed files](#read-in-the-installed-files) and what was [seen in the running game](#seen-in-the-running-game). What the game has not shown yet has [its own list](#not-seen-in-the-game-yet).

## Paydays, purses and weight

Seven parts were built side by side and are one mod now: [the new rules](FABRIC.md#what-has-changed-for-step-2), [the clock that asks the street before each evening](../integration/scripts/SIStreet.psc), [paydays](../integration/payday.py), [guests with pockets](../integration/guests.py), [rooms for rent](../integration/lodging.py), [gold on the ground and its weight](../integration/heap.py) and [counters whose coin counts](../integration/wares.py). The plugin has 1,656 records and 46 scripts. [The guide](BRANCH.md#the-land-around-it) says what a player sees of it.

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, morning of 27 December 2026, private trial `land-payday`, twice | People come from the fields within 7 seconds and stand in line, at least 63 units apart. The line moves up in 2 to 3 seconds a head, nobody is passed over, and the unpaid stay at the desk and grumble. 200 coins stayed 200 through a robbery, a death with a load, a day's wait, a payday that nobody saw and eleven days. Exactly those with coin in the pocket are at the inn. All 34 gestures were accepted. **Coin given to somebody before the game has loaded them for the first time is lost.** |
| The same morning, trial `land-lodging`, twice | The keepers' list shows the price of the day and "none left tonight", which takes no coin and lets nothing. A lodger climbs the stairs of the Mare, sleeps in the bed for rent, sells it for 70 and lies down on the floor. A rented bed is safe for a day. 22 claims held and 3 failed: Hulda stopped 304 units before the bed, probably because she waits for a player who follows, one picture came after the talk had ended, and somebody lay 37 units off. |
| The same morning, trial `land-heap` | Purses, sacks and a heap of ten million lie there, and nothing vanishes before the player's eyes, through a save and a month away. The models of the stock purses 09DA9C to 09DA9E are in no archive, so ours are plants' coin bags. **Skyrim froze when the test put 700 more things on one spot and saved.** The mod shows 128 at most. |
| Session `guests` with the new bench | All 41 claims held, before pockets had coin. |
| Simulated, all parts together | Every live session of this step holds in the rehearsal, `eve`, `renew`, `land`, `payday`, `guests`, `lodging`, `heap`, `wares`, `rooms` and `weeks`, also at the engine's speed limit for scripts. `weeks` holds with and without the weight of coin. In a [test of all parts at once](../tests/test_integration_together.py) one player drops, lifts, buys, rents, robs and slips coin for four busy days, with saves in between, and afterwards every coin is there once. |
| Simulated, old saves | Packages of `town-1`, `town-2`, `town-3`, `town-4` and `town-4b` get everything and lose nothing. A land that lives in a save already is taken to the new rules once, also from the middle of an evening. |
| Measured offline | [The rules](FABRIC.md#what-has-changed-for-step-2). Yardstick in the batches 0, 12, 7000 and 7006: 32, 33, 32 and 34 of 38 with the bank rules, a mean of 32.75. Without them 32, 31, 34 and 34. Hunting for a living gave 32, 34, 33 and 31 where the rules of that hour gave 33, 33, 33 and 34 without it, so it stays out. |
| What an evening costs now, simulated with the engine's speed limit at 60 frames | 11 seconds in the middle of the first 22 evenings, 5 on a dull one, 27 on a payday of both towns. The street is asked within half a second. Three seconds after the books all pockets are filled, one second after them the keepers know tonight's price, and 20 seconds after them everybody at the inns is where they want to be. Nothing has to wait for it, because guests set out at eight, more than two minutes after the evening has begun. In Skyrim an evening of step 1 took up to twice as long as foretold. |

### What only showed when all parts were together

| Fault | Cause and repair |
| --- | --- |
| A save of an older release stopped the heap with an error at its first news. | The land told the street before the heap had made its own rows. It waits for them now. |
| Five sessions, `land` among them, did not know what a gesture is. | They brought their own list of what the simulated game knows. Now it always gets the whole one. |
| `weeks` would have ended before its last stop, and would have called every payday too slow. | Evenings are longer than when it was written. It has 30 minutes now, and an evening may take 60 seconds. |

### Seen in Skyrim, all parts together

Everything in this table was seen in the running game on 27 December 2026. The first round ran from 13:45 to 15:14 with commit f6e3083, the second from 15:35 to 18:13 with commits 439f851 and 9c335a8. The last column names the last run of each session and its commit.

| Session | First round | Second round | Last run |
| --- | --- | --- | --- |
| `eve` | Did not exist yet | Every check held | Its save can be used again |
| `renew` | Nothing was played. Skyrim asked about the load order of the kept save of `town-4` | Every check held. 62,056 coins and 219 hands before and after the update, 12 of 15 masters counted out 854 coins, nobody left unpaid, and 14 of 14 guests with coin for a mug were in the Mare | 3da14b3: every check held, 14 of 14 in the Mare on the payday after the update |
| `land` | 39 held, 1 failed: the test's own customer bought a shield in place of an ingot | Every check held, then 2 failed with 9c335a8: after a week away the bank was four days behind | f840ac2: every check held. After three days away the counter answers three questions in 2.8 seconds |
| `heap` | 7 held, then the test itself was silent for two minutes and was closed | Every check held | 3ca6713: every check held. Six million in a rented room are left alone while the rent lasts, and on the next evening 2,220,000 of them are left |
| `payday` | 15 held, 6 failed. At Chillfurrow nobody got a coin, at Pelagia nobody came to pay | 9 failed, all at Pelagia and from one cause: Severio stood still 937 units before the desk. After a minute the line ended and the books paid, as planned. Chillfurrow held completely, 342 of 342 coins | 1b0308e: every check held, also the robbery at Pelagia. All five who were paid and had the price of a mug were at the Mare |
| `guests` | 47 held, then the last steps were not played, for the same reason as in `heap` | 2 failed. One guest rose from the bench and stood beside it to the end. Another was first seen 350.2 units from the door, where 350 are allowed. With 9c335a8 every check held | d4d4179: every check held |
| `lodging` | 24 held, 1 failed: Hulda stops 313 units before the bed. The claim was too strict | Every check held | d4d4179: every check held. In a trial a lodger walked sixteen times between bed and bedroll. Four times the way was lost, and each time they began anew and arrived |
| `wares` | 100 held, 15 failed, all with [one claim about the merchants' own gold](#which-gold-a-merchant-pays-with) | 113 held, 2 failed, with the same claim | 1b0308e: every check held, also the sale at a chest with a single coin |
| `rooms` | All 22 held | 1 failed: one room was still wrong after four turns of the player | Every check held, with the first form of c7c00dd |
| `weeks` | 92 held, 8 failed: guests who came late, had no seat or were still there from the evening before, a cache that found no free place, and a rain of gold that brought nobody that evening and 6 on the next, where the rules ask for 18 | 2 failed: three of twelve stood before free seats, and no bed was left for the test to buy | 3da14b3: all 119 checks held, as with c7c00dd before |
| `days` | Not played | 6 failed, one cause: the bank needed minutes for 38 days, and the runner closed the game | 3da14b3: all 84 checks held, 38 days in 10.9 seconds |
| `battery`, `before`, `siege`, `takeover`, `heist` | Not played | Not played | f840ac2: every check held |
| `moved` | Not played | Not played | f840ac2: 47 held, 1 failed, the same as on 26 December. In one save Sigga is not at her bench on the first morning. Every coin and every day equals the reference |

**60 coins for every home of Whiterun on a dull day** were played four times with 9c335a8 and later. The evening before nobody or one home was at an inn. That evening it was 37, 37, 35 and 40 homes and on the next 24, 22, 26 and 34, where the best payday before had brought 19, 22, 19 and 20.

**A copy of a real save** (level 20, day 43, 9,983,780 coins, made with the release before) has gone on with these rules twice, light and with coin that weighs. The land went on home by home, with 62,056 coins and 220 hands before and after. With weight the player moved at 5 percent until all but 78,738 coins lay on the floor, and normally from 13,938 on. After a save, a death and a load every coin was there. With 3da14b3 every check of the light one held once more.

| What these rounds have shown | Cause and repair |
| --- | --- |
| Severio stopped on the way to his desk, and no reminder reached him. | He watched the Companions fight the giant. A package decides whether somebody may stop for a fight, and whoever watches one hears nothing. The packages of payday no longer allow it. In a trial he walked from his field to the desk in 21 seconds while they fought. |
| Three of twelve guests stood before free benches for a whole evening. | On a second evening in the same inn they have to walk to their seats before the player's eyes. Skyrim asks for a way once and does not notice if it is lost. The usher sends them aside with a mug and lets them look again. Lodgers on their way to a bed begin anew on the spot. |
| The bank fell behind after days away, and a counter gave no answer for half a minute. | Skyrim lets one waiting caller into a script with each picture of the screen. Eight who asked ten times a second kept out the one who had the books. Now they ask later each time. 38 days took more than five minutes and take 14 seconds. |
| 4.4 million coins were gone from a room at the inn that the player had paid for. | It counted as the market. While the player has rented a room, nobody comes by what lies in it. |

**Still unexplained:** why the 342 coins of Chillfurrow never reached the pocket of the man who pays in the first round. It did not happen again. The script now compares pocket and note and puts back what is missing.

### Which gold a merchant pays with

The window shows the coin in the shop's chest and the coin that the merchant carries as one sum. What the player pays goes into the chest. When the player sells, **the coin comes out of the chest first, and out of the merchant's own purse only what the chest does not have.**

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, second round of `wares` | Hulda had 100 coins in the chest and 157 in the purse, Balimund 1,102 and 10. Each paid 2 for something of the player's. The script put 2 into the chest, as always, and afterwards the purses still held 157 and 10 and the chests what they had held. So the chests had paid. |
| Seen in the pictures of all four `wares` sessions of that day | With this rule the gold in all windows with a known chest adds up, 6 sales among 65 visits. If the purse paid first, Saadia, who shares Hulda's chest, would have carried 3 coins in one session, less than the game ever rolls, and in another 4 where the log says 6. |
| Read in the installed files | The chests of the inns bring 100 coins, those of the market 50, a pawnbroker's 750, a smith's 1,000 and a little more. Everybody carries 5 to 23 coins besides, rolled anew whenever they are shown again. In SkyrimSE.exe the window lists the purse, then the chest, then what lies about in the shop, each time at the front, and pays from the front. |
| Simulated, a fault of the mod | Whoever has already sold a lot there finds an empty chest, and then the purse pays. The script gave all of it back to the chest. So coin that the mine's crew had left with Hulda went into a chest that the stock game empties. Now the purse gets back what it has paid for our goods. The test failed before the repair and holds with it, and two planted faults are noticed. |
| Seen in the running game, evening of 27 December 2026, commit 1b0308e | A sale at a chest with a single coin. Hulda paid 2 for an ale of the player's. Afterwards the chest had 0 more and the purse 0 more, as it should be. |

The claim in the first round had counted chest and purse together, after the game had rolled the purse anew. In the second round it expected the purse to pay first. Both times the claim was wrong, and no coin of the player or of the land was missing: 215 paid and 4 got were in the books.

**Repaired beside it:** Hulda's purse is also a box of the bank's town. In all sessions it was 37 to 48 coins fuller as soon as she had been shown once more after the town had taken 36 out. Most likely the game brings back what a script takes out of a rolled purse. The town booked every rise as a gift, so coin came from nowhere. Now a rise is hers, but for what an earlier roll had cost the town. [Tested offline](../tests/test_integration_town.py), and `battery` holds in Skyrim with it.

## The bank's house

**The bank has left the arch and lives in Severio Pelagia's house above the market.** Everything that the second release does goes on in there: clerk, guard, runner and watchman, hours, locks, law, letter, errand and wages. [house.py](../integration/house.py) says what changes in the game for it, [house.json](../integration/house.json) where everything stands, and [SIHouse.psc](../integration/scripts/SIHouse.psc) how an older save moves in.

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, 26 December 2026, sessions `severio`, `severio-moved`, `severio-siege` | A trial of the house on top of the first release. Doors, light, counters and gate are right, and somebody walked from the street to the counter, through the locked gate and to the office. A strongbox can be carried from room to room, and saves of the first release kept every coin. The battle for the city left the house standing, before and after the move. |
| What went wrong there, and what has become of it | The strongbox looked the wrong way, because the game turns a thing only while somebody is near: now its mark looks again when he comes in. A visitor slid down the steps behind the door: he arrives on the landing now. The bedroom was dark: a candle stands beside the bed. |
| Seen in the running game, the same afternoon, with the builds of commits 610768f and 876f76d | `battery`, `before`, `siege`, `takeover`, `errand`, `days` and `removed` held completely. In `moved` a save of the first release moved in, with every coin, and its five days equaled the reference. [Four faults](#what-the-afternoon-has-shown) showed in the others. |
| Found by three reviewers afterwards, without the game, and repaired | Sigga's bench looked at a wall, and Severio's chest stood where Nimriel gets into her bed. The farmhouse is locked, and he had no key. Dead before the battle, he would have lain in the bank or at the farm for good. Saved together with the player in his house at night, he would have stayed in the locked bank. The sheet in the arch and the one in the hall were almost black. Nobody could say where Severio had gone. [The tests](../tests/test_integration_house.py) now ask for each of these. |
| Simulated | Saves of both earlier releases, from quiet days and after a robbery, by day and at night, from the counter, the vault, Severio's house and elsewhere. Every place, every heading and every property is that of a new game afterwards. 40 towns with business under way lived another six days with the old files and with the new ones, and no figure differed. The tests repeat that with five. A save at every switching point of a move ended the same as the move itself. Severio works, drinks and comes home by the clock. All live sessions hold in the rehearsal, with the house in place of the arch. |
| Measured and drawn offline | From the street everybody finds his way to counter, office, bench, bed and to every stop of the guard. The signs can be read from the street and from the market, by day and at night. The foreman's sheet in the hall is as bright as in the first bank. |

**Only the game can tell** whether a save of the second release moves in as the simulated one does, whether the strongbox opens for somebody who stands beside it, whether Solveig reaches her bed every night, and who comes to work in the morning. The sessions below ask all of this. Every one of them holds in the rehearsal, and their judges have been tried with broken builds and with wrong words in the log.

### What the afternoon has shown

| Fault | Cause and repair |
| --- | --- |
| From outside the bars one could open the strongbox (house). | The crosshair goes through bars. The first repair, a script on the box that opened it only for somebody in the strongroom, kept everybody out when Skyrim ran it: whoever stood before the box could not open it either. It is gone. The box is a plain one, and in [the cellar](#the-cellar) it stands further behind the bars than a hand reaches. |
| `moved` stood still in the save `robbed`. | The script of `before` was in the middle of asking whether Sigga is dead when Skyrim saved, and the new release does not have that script. Skyrim gives up at such a call. It forgets all others that were under way and every timer, and Sigga stayed locked for ever, so the move waited for her. Read out of the save and in SkyrimSE.exe. A player's own save has no such call, unless he takes out another mod in the same step, and the guide says not to. `before` now sleeps while the game saves. |
| Twice the game ended in Severio's farmhouse at five in the morning (house). | Both times less than a second after the first look at him, asleep in the bed that we had put there. **What exactly fails is not known.** Until somebody came in he stood 190 units away from that bed, and it was nearer to Nimriel's place than her own, so perhaps two people lay in it. The trial of the morning had no such trouble while he was awake. Bed and hours of sleep are gone, so he spends the night as the stock game's own package tells him to. |
| In one of two nights Solveig stood still behind the door of her room, as in the trial (house). | The two wings of that door open into her way to the bed. The door is gone. |
| Skarde's round had a stop out of order (house, heist). | No fault. On his way back from the street door he passes the counter in two seconds. The judges now count only stops of five seconds and more. |
| Skarde did not stop the thief within 40 seconds (heist). | Most likely no fault. He stood still beside the gate, from where he looks into the hall, so it was Solveig who had seen the theft. The session now writes down who sees the thief, and lets him come out, as every thief has to. |
| "The door leads out" ended 56 units further on (tour). | No fault. The player stood exactly in the direction in which he looks when he comes out, so most likely somebody came out behind him. In `house` he stood where he should, twice. |
| At night both signs on the way were nearly black (tour). | The light at the market shone past its board, and the sign beside the street had none. Drawn offline, both boards are now three times as bright as before. |

Writing them has found four mistakes offline. In `heist` the thief stood outside the walls of the house, because one place still belonged to the old vault. Now no session can put the player where the house has no floor without a test noticing. A strip of Solveig's bedroom counted as her place at the counter. A test about people who stay near their start still asked about the old rooms. And after one conversation that did not begin, `errand` never used its window again.

### The cellar

A trapdoor in the floor of the office leads down to a stone cellar. Bars with a gate go across it from wall to wall, and behind them stands the strongbox. Both have the lock and the key that the gate had before. From the hall one sees two counters, a shelf, a clerk, and a guard who waits longest before the door of the office. The sentence with which one asks him and the page in the account book no longer mention bars.

| Kind of evidence | What it says |
| --- | --- |
| Read in the installed files | A trapdoor may lead into its own room: 30 doors of Dragonborn.esm do so, all in Apocrypha. A hand reaches 180 units (fActivatePickLength in SkyrimSE.exe), and the box stands 305 behind the bars. People notice each other over 2,500 units at most (fSneakMaxDistance), and the cellar lies 3,000 further down. The pieces of the cellar and its trapdoor are those of the Nightgate Inn. |
| Simulated | Saves of both releases arrive as before, once and with every coin: from the old vault, the counter, Severio's house, inside a counter and where the trapdoor is now. Whoever is in the cellar when the bank closes or opens gets out, also after a loaded save. After the visit trapdoor, ladder and gate are locked again. |
| Measured and drawn offline | From no place before the counters can one see the trapdoor, even while the door of the office stands open. Lock and strongbox can be seen in the light of two lanterns, by day and at night. |

**Two things are different for a thief.** A theft down there has no witness, unless somebody has come along. And nobody follows him down: the cellar has no walk map, so the guard waits above.

**Seen in the running game, the same evening** (`house`, `moved`, `heist`, `tour`, `siege`, `takeover`, `battery` with commit 0fafe9d). The trapdoor leads down, the ladder leads up, both share one lock, and whoever is below after closing gets out. Five of the seven sessions held without exception. In `house` two distances and the wait for the opening box were judged too strictly, which is corrected: its last picture shows the open box, and a person at the keyboard has opened it and taken 1,120 septims without a witness. In `moved` Sigga was once late at her bench in the morning. The game did not crash again.

## The land breathes

Four parts join the finished mod: [the land and its clock](../integration/land.py), [bread, ale, mead and iron ingots at its prices](../integration/wares.py), [rooms that are lived in or boarded up](../integration/rooms.py) and [guests of two inns](../integration/guests.py). The plugin has 1,476 records and 31 scripts. What a player sees of it stands in [the guide](BRANCH.md#the-land-around-it).

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, night of 27 December 2026, private trial `land-joining` with a copy of a real save (level 20, day 43, made with the first release) | The bank moved house and the land joined on the last Sundas. Nine steps up to day 54 equaled the rules: evenings, a barter window and a talk during a day, four days at once, 24 hours in a real bed, a save with a death and a load in the middle of a day. The bank's books went on day by day, and the strongbox held what they say. The save did not grow in bytes. |
| Seen in the running game, the same night, session `land`, twice, the second time with the start land of now | A save of the first release takes the land over and lives eleven, then eighteen days with it. Every day, every number for the street and the bank beside it are as the rules say. A talk and a barter window are as quick as ever while a day is reckoned. |
| The finished build of commit 27a07ae with a copy of the owner's own newest save, the same morning | The bank has moved, its street door is open and leads inside, the books run, and the save holds the land: 39,455 numbers in rows instead of 8,336, in 5.4 MB instead of 5.5. |
| Session `wares`, commit 2be4609 | 92 claims, all held. Eleven counters ask the right price and hold the right number, in ordinary and in dear times, with one row for each good. Pockets lose nothing and gather nothing. |
| Session `guests`, commit 4a225f5 | 41 claims, all held. 34, 17 and 4 in the books bring 19, 11 and 4 guests. All who want a seat have one, nobody is stuck, Maramal preaches undisturbed, the Bee and Barb empties after midnight, people come in by the door, and somebody else follows a dead one. Nineteen guests cost no time from picture to picture. |
| Session `rooms`, commits de7cc3d and 4a225f5 | 22 claims, all held both times. People move in and out only behind the player's back, and boards outlive a save and a load. By night an empty town is clearly darker. The second time Skyrim crashed after the last line, while it was closing. It had done that once before, on 25 December, in a test without the town. |
| Session `weeks`, commit 4a225f5 | Two weeks with everything together, 18 stops in both towns, by the land's own numbers: paydays and thin evenings, windows, streets, journeys, a death in the middle of an evening, three days at once. 80 claims held and 6 failed, all because of three guests on one payday at the Mare: two of fifteen came late, and one stood beside a bench. They had lost their way to the seat, as [found later](#paydays-purses-and-weight). The session allows for one in seven now, and with that its log holds. |
| What went wrong there, and what has become of it | [The list below](#what-the-night-has-shown) |
| Found by reviewers without the game, and repaired | Steel ingots and ore left every smith of Whiterun as soon as iron was a little dearer. Guests set out for the Mare through the battle for the city. Nine of them stood behind a door after midnight. An hour that was set back over seven in the evening brought a second payday. The body of a merchant lost its bread while somebody searched it. |
| Simulated | About 300 random lives with saves at any moment, older saves after newer ones, waits, journeys, jail, calendars up to day 3,000 and turned back, time scales from 1 to 400: no day lost, doubled or frozen. Saves of all three earlier releases get everything, and the figures of the bank stay the same. A hundred talks with a merchant leave every bottle where it belongs. |
| Measured offline | The land of the first day was chosen among 3,786. Over 80 first years bread, ale and iron stand between 92 and 115 percent of the usual in the middle, in both towns. Bread in Whiterun is above 150 percent on 78 days of a year and below 67 on 62. The number of boarded rooms changes within 90 days in 13 of 20 games in Whiterun and in 19 of 20 in Riften. |

### What the night has shown

| Fault | Cause and repair |
| --- | --- |
| A stock ale at the old price lay in the window beside the dear one. | The game itself puts a bottle into the pocket of one merchant in four, and a window offers what its merchant carries. It is put away during a talk. |
| After some talks a merchant had a bottle more in the pocket than before. | The game fills pockets again from time to time and takes out only what still has its mark. Our own moving had removed the mark. Now what the game brings is told from what is theirs. |
| Somebody answered only after 2.3 seconds while a day was reckoned. | No fault. Whoever has just ended a talk waits five seconds before the next one, in Skyrim itself. The session had come back too early. |
| After several days away the smith's shelf came after 6.7 seconds. | Not the land. The bank works off every hour of those days, and his shelf asks it. The release before does the same. [Repaired on the evening of the same day](#seen-in-skyrim-all-parts-together). |
| The long table in the Bannered Mare stood six units before the first step of the stairs. Nobody could go up to the room for rent, neither Hulda with a guest nor the player without a jump. It was in the release that was installed on 27 December at 07:30, and a trial for the next one found it at 09:40. | A bench stands there instead, and a test asks for the way from the hall to every bed and door of both inns. In Skyrim somebody has climbed the stairs since and slept in that bed, and all 41 claims of `guests` hold. |
| On paydays some guests of the Bannered Mare never set out, and three had no seat. One climbed over the new table. | Some chose their evening too late, and nobody asked them again for an hour. Stock people and miners sat on the chairs near three places, and the table was wider than planned. Everybody who sits has a place on a bench of our own now, both tables are cut out of the walk map, and whoever chooses late is asked again a few seconds later. |

**Only the game can tell** how all of this runs on a weaker PC and at 30 pictures a second, whether other mods for the two towns get on with it, and whether a player notices anything without being told.

## The fabric

| Kind of evidence | What it says |
| --- | --- |
| Seen in the running game, night of 26 December 2026, private session `fabric-days`, played beside the bank's house of commit a8b0892 | A land that had lived five years went on for 42 days. The clock woke by itself every evening. After every step the checksums of six rows (coin, masters, homes, prices, shelves, signs for the street) equaled the model, and all 40 numbers for the street had arrived. In between came a theft of 250 coins from a till, a save with a death and a load in the middle of the reckoning, and 30 days at once. |
| The same again an hour later, with [the ships](FABRIC.md#a-visitor-with-ten-million-coins) in the rules and another land of five years | No difference either. 4.3 to 13.6 seconds for an evening, 225 for the month, a picture every 16.0 milliseconds. |
| Its cost in the first run | 6.2 to 13.9 seconds for an evening, 221 for the month. 16.0 milliseconds from picture to picture with and without it, 17 at most. The simulated game had foretold 6 to 8 seconds for a usual evening and 225 for the month. |
| Two earlier tries that night | The first stopped at the question about Survival Mode, because the test had left out SIAlone. The second lived eleven days without a difference. Then the runner ended it, because the month at once writes no line for two minutes. |
| Simulated | [FABRIC.md](FABRIC.md). Four of its tables were repeated in worlds that nobody had seen before: paydays at the inn, strongrooms with and without the weight of coin, hidden boxes, and where the peoples live. The figures were close, except that 47 instead of 59 of 100 workers buy ale on a full payday. |
| Found by a visitor with ten million coins, and repaired | Two sums did not fit into a script's whole numbers. |

What was open here has been answered [since](#the-land-breathes): nobody waits who trades or talks, and old saves take it over.

## Next action

1. **After a change let Skyrim play the sessions again**, one at a time and in the order below. The first three protect every save.
2. **Install it in the owner's game** after a yes, and switch the weight of coin on with `--heavy` after a yes of its own.
3. **The gold rush**, first the crowd and then the strangers, the camp and the second inn. [The roadmap](ROADMAP.md#the-fabric-enters-the-game-in-seven-steps) says what each has to prove.
4. **The hand-over, the other half of step 2.** Bank, mine, smithy and hall of Whiterun hand over to the fabric, so what a player does there reaches the land.
5. Somebody plays by hand what no session can: picking a pocket with one's own fingers, and the bank's house.

| Session | Minutes | What it shows | If it fails |
| --- | ---: | --- | --- |
| `eve` | 3 | Plays the release before this one from its package `town-4b` in `.local/releases` for a week and saves in the full Mare, on the evening before Whiterun's payday. Only `renew` needs that. | `renew` refuses to start. |
| `renew` | 5 | The save of `eve` goes on with the new rules. No coin and nobody is lost, the pay of the first evening is counted out, and ten evenings follow the calendar. | No release without it. |
| `land` | 12 | The land joins a save of the first release, with somebody in the street who does not answer in time. | No release without it. Start with the first row that differs. |
| `heap` | 10 | Purses, sacks and a heap, what the land takes of them, a month away, and somebody who carries far too much. 7 pictures. | Before `--heavy`: whether Skyrim slows the player at once. |
| `payday` | 17 | The bag from the bank, two lines, a robbery in the middle, a death with a load, who is at the Mare, a dead payer. 9 pictures. | Look for somebody in a bush, and for the bag on the barrel. |
| `guests` | 14 | Pockets that are filled, emptied and robbed, on top of what it asked before. 21 pictures. | Whether the coin is back before somebody gets up. |
| `lodging` | 7 | Rooms, prices, a lodger in the bed, bedrolls. 12 pictures. | Bedrolls and seats at their new places have never been seen. |
| `wares` | 9 | What is bought and sold at eleven counters is in the books after the evening. 17 pictures. | Visit 6 is the one with a single coin in the chest. If only that one fails, look at Square() in SIWares.psc. |
| `rooms` | 9 | As before, with the new land. 37 pictures. | |
| `weeks` | 24 | Three weeks with everything together. 21 pictures. | Last, because it needs all the others. |

The minutes come from the rehearsal at the engine's speed limit, with one more for the start of the game.

```powershell
python -B -m integration.live eve
python -B -m integration.live renew
python -B -m integration.live land
python -B -m integration.live heap
python -B -m integration.live payday
python -B -m integration.live guests
python -B -m integration.live lodging
python -B -m integration.live wares
python -B -m integration.live rooms
python -B -m integration.live weeks
```

The older ones follow below. They look at the bank, whose own rules have stayed as they were, so they can come at any time.

All of them need the game, but nobody at the keyboard. Of these older ones the first five protect the bank in every save. They take about twenty minutes.

| Session | Minutes | What it shows | If it fails |
| --- | ---: | --- | --- |
| `battery` | 4 | Ten towns of figures live twelve days, through a death and a loaded save. No figure differs from branch.py. | No release without it. Start with the first line that differs. |
| `before` | 2 | Plays the second release from its package in `.local/releases/town-2` and saves three games in the middle of trouble. `moved` and `siege` need them and find them by themselves. | Those two refuse to start. |
| `moved` | 5 | A robbed bank of the first release, a thief with loot and bounty in the old vault, and somebody with the wages in the closed bank at night. In each game people, strongbox, law, errand and every coin arrive in the house, and five more days equal the reference. | No release without it. |
| `siege` | 4 | The battle for the city after the move, before the move, and in an older game in which Severio is dead already. House, door and strongbox stand, no ruin, no body. | No release without it. |
| `takeover` | 4 | A save of the first release goes on in the middle of a strike: account, coin, nine days and a second save. The new people and the letter appear, the old gate and sign are gone. Now Sigga has to be at her bench in time as well. | No release without it. |
| `house` | 9 | A new game: door and locks from both sides, compass, signs, light, down into the cellar and up again, also after the bank has closed, who can open the strongbox, a visit to Severio at night, and the way of Ketil, Sigga, Brokk, Solveig and Skarde through their own days. 21 pictures. | A wrong place or hour: correct the plan. If the game ends at the farm again, its last line tells where Severio and Nimriel are. |
| `heist` | 7 | Doors at eight, the guard's round, a theft seen and unseen, fine, jail, the coin that comes back, a dead guard, and the death of the man who takes his place. | The guard stands at two posts instead, as the game has already shown. |
| `tour` | 6 | Every object is in its place, both doors work, and the compass shows bank and mine. One can travel to both. 30 pictures by day, in rain and at night. | Move it. Without marks on the compass the letter and the signs still lead to the bank. |
| `errand` | 8 | Courier, letter and journal. The wages in full, in half and not at all, chosen in a real conversation. A hungry miner who is fed. | The same pages can open without a conversation. A person has already seen that the answers do their work. |
| `days` | 15 | [The calendar](BRANCH.md#after-a-full-robbery) in the finished mod: who is where, what the pockets hold and what the real shop windows ask, with 20 pictures. | A wrong price: [shops.py](../integration/shops.py) says how to leave the prices alone. A wrong place: correct the plan. |
| `removed` | 2 | The game goes on without the mod after a dear week. It begins with the last save of `takeover`. | The guide has to say so. |

```powershell
python -B -m integration.live battery
python -B -m integration.live before
python -B -m integration.live moved
python -B -m integration.live siege
python -B -m integration.live takeover
```

Now somebody can [install the update](BRANCH.md#update) and play.

```powershell
python -B -m integration.live house
python -B -m integration.live heist
python -B -m integration.live tour
python -B -m integration.live errand
python -B -m integration.live days
python -B -m integration.live removed
```

After a change to a script, a plan or a place, let Skyrim repeat the sessions that look at it. On 26 December 2026 the repaired second release, still in the arch, held in `battery`, `takeover` and `days` without exception. `heist` kept one open claim of 33: Solveig is not in her bed within forty seconds after the clock has jumped to half past one. `errand` kept one of 57: the test copy of the dialogue window opened four conversations and lost the fifth. A person at the keyboard has carried wages, bought back a pickaxe, given food and traded in ordinary conversations. `tour` and `removed` held before the repairs, which did not touch what they look at.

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

The large runs were made once, on 25 December 2026, with tools outside this repository. The tests repeat each of them in a smaller form. After the repairs of 26 December another 100 strangers lived in the town for 25 days each, 90 visitors went through the whole mod and 100 robbers met the law. Nothing differed.

## Read in the installed files

| Claim | Evidence |
| --- | --- |
| The plugin is well formed | [assembly.py](../integration/assembly.py) reads the finished file again and refuses a missing or wrong link, an hour in which somebody has nothing to do, a line that a voice has not recorded, and a mesh or a picture that nobody has. The same writer reads 79 of the 80 official files back unchanged. |
| Nothing of the first release is lost | [releases.py](../integration/releases.py) finds every number, script and variable that a save knows, but for one variable that is thrown away on purpose. |
| People, places and conversations are written as in the stock game | Of 3,793 stock packages with the first five templates 3,775 come out the same, and so do 41,123 stock answers, topics and branches. Of the 984 packages in Skyrim.esm for a meal, a bed or a seat, 809 use only what people.py has, and all of these come out the same. All 20,224 walk maps come back byte for byte. |
| Everything stands on something and can be reached | Measured and drawn offline from the installed models. The opening hours at the bank's door, the third sheet, the barred door and the crate at the mine were drawn by day, in a storm and at night, and [the tests](../tests/test_integration_places.py) measure them. The pictures show game assets, so they stay in the ignored `.local` folder. |

## Seen in the running game

All of this is from version 1.7.104. Nobody was at the keyboard, except where a player or keys are named. Logs and pictures lie in the ignored `.local/sessions`, in folders that end in the names below.

**The second release has run as a whole**, on 26 December 2026, with the build of commit fae9824. Every number below comes from the logs of these sessions.

| What Skyrim showed | Session |
| --- | --- |
| Ten towns of figures lived twelve days each, before and after a death and a loaded save. 120 days, no difference. | battery |
| A save of the first release went on in the middle of a strike. Its account, strongbox and debts were untouched, all four people and the pit were known at once, and nine days equaled the reference. Everything new began by itself, and the old gate and sign were gone. | takeover |
| The robbery from the eve to day 54: the journal of 53 days, all pockets, boxes and books at 14 stops equaled the reference. Ulfberth asked 76, 100, 228, 380 and again 76 for an iron sword and had 10, 10, 5, 2 and 10. Hallbera's Pickaxe was for sale once for 15. Weapons were missing on his walls, bedrolls went with their owners, and the bank opened and closed by the clock. | days |
| All 55 things stood in their places at 33 stops. Both doors of the bank worked. The two hollow marks showed from the city gate and from the road, and the player travelled to both. | tour |
| Doors at eight, the guard's round, a theft unseen for nothing and two seen for half, fine, jail, all coin back in its box, a dead guard replaced, his body gone after a day, and a dead watchman replaced too. | heist |
| The courier brought the letter 11 seconds after the player stood outdoors. The wages in full, in half and not at all: books, purse and journal equaled the reference at 14 moments. Six pieces of food lay in Hallbera's pocket all night, and at eight the right ones were eaten. | errand |
| The game went on without the mod after a dear week. Six weapons were missing from the walls, and `enable` brought them back. | removed |
| With keys: real conversations with Solveig and Brokk, from the wages in the bag to the thirty septims on the account. Belethor's pickaxe, bought and given back. A loaf handed over in the game's own gift window. | by-hand |

**What failed there, and what has become of it**

| What went wrong | Cause and repair |
| --- | --- |
| Twice Sigga was not at her bench for a while after a jump of a day (takeover). | She walks from the inn, and no script knew her place. SICrew now puts her there like the others. |
| Solveig stood in the hall at half past one (heist). | The player came in the moment after the jump. The session now waits eight seconds, as somebody at the keyboard did when she was in bed at once. |
| All four miners had left their chairs on the last evening (days). | A bard was singing, and the stock game had made them his audience. That is welcome. The judge knows it now. |
| The door did not let the player in right after Brokk (days). | Skyrim ignored that one use, and nobody knows why. The session tries again, as a player would. |
| The purse did not fit, and the fine was 215 instead of 210 (days, heist). | A new player owns 140 coins of his own, and staying after closing time had cost 5. The judges now ask before they compare. |
| No conversation opened for the window that chooses by itself (errand). | Not explained. The script now faces the speaker, waits up to three seconds and asks three times. |

**The first release has run as a whole**, on 25 December 2026. Its rules were simpler. The runner and the plugin writer are the same.

| What Skyrim showed | Session |
| --- | --- |
| Boxes in rooms that nobody has visited can be counted and filled. They kept their coin for 35 days away, through a save and through a death. All 49 checks held. | probe |
| Eight towns lived twelve days each, before and after a death and a loaded save. No figure differed from the rules. | battery |
| Both doors of the bank worked, and all 23 checked objects stood in their places. One of 28 stops failed, because the test's own townsman stood on it. | tour |
| The mod joined a game in progress, also a copy of a level 20 save. The branch opened with its full stock, and no hour of the next five days came late. | joined, visit |
| A player did not find the bank within a few minutes of a rainy evening. In a copy of his save the door was in its place, visible and unlocked, but almost black. | visit |

**Before that, parts of the second release had run by themselves**, also on 25 December 2026. Most were prototypes.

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

The release stays good with every remedy in this list. [Some parts can be left out](../integration/README.md#the-finished-mod) altogether: the dear prices, the marks on the compass and the guards' sentence.

| New | If it does not work |
| --- | --- |
| What the reviewers' repairs have changed: Hulda's pocket stays empty until the next supper, the fee is paid once for the same coin, the other shops ask the town before they write down a price, and sentences wait until the player has heard of something | The reference and the tests say what has to happen. `days` and `errand` go through most of it. |
| Sigga is put at her bench after a jump of the clock, like the crew | `takeover` and `days` ask for it. |
| The nameless watchman has a package of our own, which lets him greet and look at people. The stock one was made for a cart horse | Give him the package of a guard who stands still, 025BFC. |
| Whoever saved behind the strongroom gate of the first release stands before the house | `moved` asks for it. |
| The way down to the strongroom | If the trapdoor leads nowhere: give the cellar a room of its own. Then SIWatch has to know both. |
| The order book has a page of its own, and the old page waits for old saves | `takeover` begins beside that book. |
| The shops for a player with the perk Merchant | Its trap is only known from the files. |
| A wall weapon that the player has bought never vanishes | Take the call of `Hang()` out of `NewDay()` in [SIShops.psc](../integration/scripts/SIShops.psc). |
| The guards complain while swords are late | Leave that quest out. The session `takeover` goes on without it. |
| Opening hours at the door, the third sheet and the shaft door at the mine, read by somebody | Move them. |
| People sit down on the bench at the mine, although they walk around the box that surrounds it | Delete the row MineCutBench in mine.json. |
| The question about the load order when somebody loads a save | Correct the guide. |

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

On 27 December 2026, with all parts of step 2 joined, 1,882 of 1,905 tests passed on a PC with the game, the Creation Kit and the packages of the earlier releases. 23 were skipped, and none failed. It took ten minutes with 13 at a time. 20 of the skipped ones wait until [the older test counter is built](../integration/README.md#local-preparation).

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
- **A script that a later release does not have has to be asleep when a test saves.** Otherwise Skyrim reads its call out of the save, does not find the script, and drops every other call that was under way, in every mod, with all timers. What such a call was made on stays locked. The log says "Failed to read function call/return message from save game".
- **As long as `OnInit` of a script has not ended, nobody can read its properties.** Whoever asks waits.
- **No key reaches the game while the PC is locked.** Unattended sessions therefore open windows, talk and trade by script.
- **The view swings around the player after two quiet minutes.** Test sessions switch that off. No script can tilt the view up or down.
- **Skyrim keeps one spelling for each word.** Compare its logs without regard to capitals.

**People**

- **Travel packages take people anywhere, a script's order does not.** `PathToReference` stopped after a few hundred units and never came back, also toward a mark on the walk map.
- **The crosshair goes through bars, and so does a hand.** Whatever nobody should reach has to stand more than 180 units behind them. A script that blocks a box and opens it itself did not work: then nobody could open it.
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

## Earlier work

[EARLIER.md](EARLIER.md) keeps the protocols of the Riverwood chest, the test counter and the trade between regions, with every command.
