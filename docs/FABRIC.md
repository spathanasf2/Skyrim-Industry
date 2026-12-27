# The fabric

27 December 2026. The third version. Two teams attacked the first one, then [ships from other lands](#a-visitor-with-ten-million-coins) came in, and now [paydays that people choose, evenings from the purse, beds, gold on the ground and other strongrooms](#what-has-changed-for-step-2). One set of rules for 240 households in ten towns. Nearly everything below is a model in Python, and the same rules as a compiled Papyrus script in the project's simulated game.

**Skyrim has run it twice, before and after the ships came in.** In the night to 27 December a land of five years lived there for another 42 days each time, beside the bank's house. Coin, work, homes, prices, shelves and what the street is told were compared after fourteen steps and never differed from the model: after eleven single evenings, a theft, a save with a death and a load in the middle of the reckoning, and a month at once. An evening took 4 to 14 seconds in the background and the month 221 and 225. The game drew a picture every 16 milliseconds all the while, as it does without the fabric. Since then Skyrim has shown it in the streets as well, see [STATUS.md](STATUS.md). The third version has not run there yet.

**The tables are older than the third version** unless they name it, and older than the ships where they do not say otherwise. Side by side, ordinary worlds hardly differ with and without them: 5.2 and 5.4 of 100 homes hungry, 34 and 33 people without a master, bread moving by 15 percent in four weeks in both, 2.8 and 2.6 strongrooms. The yardstick gives 34 and 34 of 38 checks instead of 33 and 34 in two new batches. **[measured]**

Marks: **[measured]** by the scripts in [`fabric/`](../fabric/core.py), **[read]** in the installed files by an earlier team, **[chosen]** by us, **[guess]**.

## Answer

- **It lives by itself, and it is calmer.** Bread in a large town moves by 15 percent in four weeks. It was 50. A deed can now be told from chance for about half a year. **[measured]**
- **It grows out of the weight of coin.** There is a strongroom somewhere in 96 of 100 weeks, it was about 75. Without weight there is none, 19 people are out of work instead of 32, and 18 carts travel instead of 12. **[measured]**
- **A payday is seen, and nobody writes it down.** Masters drift to a common day by themselves. That evening 20 homes of Whiterun sit at the inn. After a payday without pay it is 2, and 34 when 60 coins rain on every home in midweek. **[measured, third version, 32 worlds]**
- **The poor starve, not the rich.** 14 of 100 homes of the poorest tenth, 3 of the richest. It used to be 14 and 8. **[measured]**
- **The peoples stay who they are.** After ten years 70 of 100 homes in Stormcloak holds are for the Stormcloaks and 30 in the Empire's. It used to end at 44 and 48. **[measured]**
- **Script and model are the same** on all 800 days compared, this time with everything that the model does and 300 deeds of a visitor out of fourteen kinds. **[measured]**
- **The yardstick likes it a little less:** 32, 33, 32 and 34 of 38 checks with the third version, 33 in each of six batches with the second, 34 to 35 with the first. Calmer prices push people less, so demand 3 is the weakest now. **[measured]**
- **Not solved:** loot money that the player spends makes a town dear, a single pair of hands is not seen even in a village, a workshop or a strongroom that you only pay for loses your coin, and nobody can tell which thief moved a price. See [Weak points](#weak-points).

## What has changed for step 2

| | Before | Now | Measured |
| --- | --- | --- | --- |
| Payday | One day of the week for the whole town, written down | Each master has a day of his own. On the evening before, he counts out what his hands have earned. If it does not reach, he puts them off, three days at most. He moves his day towards the evening on which most sat at the inn lately | 96 of 100 coins of pay in Whiterun and Riften are paid on the town's commonest day. A year after all days were shuffled it is 91 and 90 |
| The evening | A line in the rules sent people out on payday | Every evening each home asks its purse. If there is more in it than it is used to, wherever it comes from, a part goes on ale | 60 coins for every home of Whiterun on a dull day fill 34 seats, a payday 20, a payday without pay 2 |
| A bed at the inn | None | Three in Whiterun, four in Riften, five in other cities, three in small towns. Carters, foreign crews and newcomers take them, each pays more than the one before, and the last guest sells theirs for twice that | With three beds 23 of 100 nights in Whiterun are full |
| Gold on the ground | None | It goes piece by piece to whoever comes by, as much as somebody can carry in three ways home | 2,640 coins on the market bring 5 homes to the inn on a dull day in the middle case, 10,000 bring 19 and 100,000 bring 36. Hardly anything is left after three days |
| Strongrooms | A keeper paid himself whatever the box held, and lent without asking what he could take back | He looks at the pledge, pays himself less when he owns less, and keeps coin in boxes of 8,000. A larger hoard costs less for each coin | In 12 worlds 81 closed in three years instead of 274. A bank like ours lived a year in 136 of 216 lives instead of 7 |
| Borrowers | Whoever got no pay begged | He asks for a loan first. A quarter of the homes are careless and pay only the interest, by the nature of a home and never of a people | The owner wants it harsh |
| Robbers | One alone, 250 coins | What the whole town talks about several of them plan together, 4,000 coins each. A master pays tribute, frightened homes and halls buy weapons | A fortune in sight is hunted |
| Whom people live from | Nobody knew | Everybody remembers one name and one number | A robbed place keeps its people for a week or two. A digger is known to one smith |

The gold on the market was measured with the start land, eight lives of four weeks. A rain on every home does more than the same coins in one place, because those who come first take most of it.

## What the attackers found, and what became of it

Seventeen of the twenty proofs were repeated in new worlds before anything was changed, and **all seventeen held**. The other three were read in the code and believed: Riverwood, the counter with one price, the untried numbers. Then the cause was changed, not the sign.

| Found | Before | Now | What was changed |
| --- | --- | --- | --- |
| The peoples melt into one mash | Stormcloak homes 44% in their own holds and 48% in the Empire's after ten years, Bretons in the Reach 8% | **70% and 30%, 34%** | Everybody has a home town. Who is away hears from there first. Who has work leaves only for twice the pay, in hunger or in fear |
| Trust moves nothing | Hunger and wages were the same without it | Of 100 hands **40** share their master's people, chance is 38. Without trust it was 29 where chance was 33. Without trust and war 50 homes instead of 31 have no master, and wages are a fifth higher | Trust counts more than twice as much, and more again when people lend or rob. Loans still hardly follow it |
| The tale knows nothing | An invented thief was named as often as the real one | If a robbed place has lost half its hands, it names its thief in **74%** of the cases. An invented thief is named in 6%, where some hands are missing. **For prices the claim is dropped** | The tale follows goods, hands and coin that really moved and names nobody else |
| Weight hangs beside the economy | Savings 3% of the coin, loans of strongrooms 1.5%, none at all in 21 to 29% of weeks | **8%, 5%, none in 4%** | Tills count as targets at night and may use a strongroom. A keeper wants to see his own days paid. Robbers are caught less easily |
| The rich starve as often as the poor | poorest tenth 14, richest 8 of 100 | **14 and 3** | Whoever has more keeps more bread. A farm keeps enough for the time until the next harvest |
| Deeds drown in noise | Bread moves 50% in four weeks | **15%**, and less than a fifth in 60% of the months | Barns, people who learn a little more slowly, and carters who know where a thing is dear |
| Heads on the street go wrong, even below nought | robbers hidden on 20 to 23% of days, one inn with 253 guests | **0%** | A closed place lets its people go. Yesterday's guests go home in the script as well |
| Hunger runs like clockwork | one number told it in 94% of the cases | **38%** (10% in other towns). Buying cheap and selling dear in one town loses coin in two cases of three | see barns |
| A year without harvest hardly matters | 13 instead of 9 of 100 hungry | **36 instead of 6 in the first half, 78 instead of 4 in the second** | The harvest reaches the field in full, from a third to more than double |
| Rain is a written line | one line sent people to the inn | The line is gone. In rain **18 of 100** homes sit there in an evening, in fair weather **16** | Whoever cannot work outdoors has time, and a cold room makes the inn worth more |
| The visitor has rules of his own | any amount, never blamed | one sack at a time, as frightening and as much blamed as a robber | |
| Only 17 of about 650 numbers were tried | | **all 756.** No land died, nothing tips over. Two thousand new worlds: none froze or died | see [The numbers](#the-numbers) |
| Riverwood does not exist | | a **tenth town** with eight homes, a mill, an inn, a smith and prices of its own, one day from Whiterun. Whiterun's wood comes from there | |
| The road is empty | 1.6 carts in the whole land | **12.** A cart that comes from or goes to one of two capitals is on the road on 91% of days | Smaller loads, carters who hear where a thing is dearest, colder holds that cannot feed themselves |
| Stolen pay is not seen | 0.1 seats fewer | **3.2 of 18 seats fewer**, fewer in 81% of the cases | One payday for the whole town. Whoever gets nothing saves what he has |
| Updates break old saves | tables stay old, rows are too short | An old save took over ten more homes and a changed table and lived on for 60 days with every coin | A table carries a mark of its contents in its name. Rows have their full length from the first day |
| The clock breaks with two callers and shows a film | another world in 3 of 3 tries | **the right world in 10 of 10**, also if the first caller dies. The street changes only when all days are done | One owner, woken by its own timer, days counted from the calendar |
| A visitor's stalls use up all numbers | none left after three years | one stall in a town, unsold goods go back after two weeks | All deeds of a visitor are now in the script |
| Loot money floods the land | 300 coins a week: bread x2.2 after half a year, 1,500: x4.7 | **x1.3 and x2.1. Not solved** | see [The stock game's coin](#the-stock-games-coin) |
| An inn's counter shows one price for two goods | | not in the model. The plan now gives bread, ale and iron their own price steps | |

## Three true stories

No rule mentions any of this. Names of people are missing because the model only numbers them.

**The keeper with two boxes** (world 37). Household 80 is a daring Nord from Eastmarch who works at the mill of Riverwood. On day 1334, back home, he puts his last 238 coins into a strongroom, in plain sight and without a cellar. Six days later five savers have trusted him with 627 coins. One day after that he is gone with 2,939. In the Reach he opens the next one on day 1356. Sixteen savers come. After seven days he runs with 4,509. He drinks three inns empty, is robbed, and owns 20 coins on day 1500. On day 2099 he owns a small smithy and 19 coins. **The same land, if you take his 228 coins first:** he never opens a strongroom and stays a poor hand at the mill. But the need remains. On day 1640 somebody else runs with 1,865 coins from Whiterun.

**The year without a summer** (world 40). It is cold and wet for ten months. In the north nothing grows. After four months a loaf costs seven times as much in Haafingar and the Reach as in a usual year, and 106 of 240 homes are hungry. In the eighth month it is 135. In the Rift a loaf stays below eight coins while it costs 35 in the Reach, but only one to three carts are on all roads together, and up to 23 homes live from robbing. A year after the worst month 51 homes are still hungry.

**The same theft at the same mine** (world 37, Stillhammer below Whiterun). Take the pay of its miners for three weeks. All of them are gone within two weeks, every time. What follows depends on the day:

| Begun on day | After 100 days: ore, tools | After 160 days |
| --- | --- | --- |
| 200 | a little dearer, **a sixth cheaper** | hardly anything |
| 600 | nearly three times as dear, a sixth dearer | **tools a third dearer** |
| 650 | nearly twice as dear, the same | **an eighth cheaper** |
| 1200 | two thirds dearer, a tenth dearer | a fifth dearer, a sixth dearer |
| 1250 | a third dearer, the same | twice as dear, a third dearer |

## The rules

Whoever can own something has one number: a hall, a place of work, a household, the visitor. **The same rules hold for all of them.** No rule names a town, a people, an event, a day or the player. A test checks that.

### What everybody shares

1. **Everything lies somewhere.** Coin is with a holder, in a poor box or in a ship. Every payment has two sides.
2. **Coin weighs.** Everybody can hide 20 coins on himself. What is more can be seen in homes, tills, strongrooms and carts. A thief gets away with at most 250.
3. **Luck is personal.** Everybody has his own dice for each day and purpose. So a deed changes the world only through what people own and do.
4. **People learn slowly.** Whatever they get used to (a price, a mark-up, a wage, a fee) moves by one twentieth at a time.
5. **People remember the weightiest thing** of the last sixty days, and who was in it. The same blow again weighs more.
6. **Trust.** People expect more of those who share their people, faith, side or home, and what their town has lately come to think of such people. It shifts the odds in hiring, lending, saving and robbing. It never forbids anything.

### A person's week

7. **Payday.** Each place has a day of its own, and its master moves it towards the evening on which most sit at the inn. The evening before, he counts out what his hands have earned, as far as till and strongroom reach. What is counted out is no longer his. Whoever got too little looks for something better.
8. **Without a master** people grow and gather 4 to 8 pieces of food a week. A home needs 7.
9. **Bread first,** for one to three weeks, more if the purse is full, and half as much again while it is cheap. A hungry home spends all it has, then takes from the poor box, then borrows. Whoever was not paid asks for a loan at almost any price before he begs.
10. **A fire,** more in the north and in winter.
11. **Wishes.** Every evening somebody who finds more in the purse than usual takes a part of it to the inn, and gets used to the rest. Once a week a third of what is new goes on pleasure once there is bread, and slowly what somebody owns beyond some weeks of safety. Whoever does not know what the next week brings keeps four times as much. The fuller the purse, the more is open: ale, clothes, wood for the house, household iron, fine things, weapons. He takes what is cheaper than people are wont to pay. Whoever has time on his hands thinks of company first.
12. **A safe place.** Coin that cannot be hidden goes to a strongroom if its fee is lower than what thieves are likely to take, and if the box looks full enough. The same for a till. If not, he pays for a guard.
13. **A better hiding place.** An owner may put his coin behind an inner door or into a cellar. That costs three weeks' wages once. The careful do it earlier.
14. **Temptation.** Whoever has other people's coin before him weighs what he would get against what he would lose, and against his peace of mind. One rule for the hand at the till, the guard at the box and the keeper.
15. **Home and away.** He looks at three notices in his town. Whoever is away hears from home first. Whoever has work at home leaves it only for twice the pay, in hunger or in fear. Whoever has none goes where there is work.
16. **An idea of his own.** He looks at one trade out of ten. It has to be dearer than usual, somebody has to be asking for it in vain, and it must bring a wage and more. What he lacks he borrows.
17. **Robbery.** The hungry and the daring look at what lies about, and deduct what they would lose if they were seized.

### A place of work

18. **Ground** has a richness and wears. Fields and forests recover, ore never does.
19. **Output** is hands times skill, gear, ground and sky. A field gives between a third and more than double, by the sky of the last weeks.
20. **Asking.** Cost times a mark-up that he learns from his own shelf. A farm counts what has to last until the next harvest.
21. **Hands.** A master takes another one when he sells what the present ones make. Nobody came: he offers more.
22. **Giving up.** After eight weeks without coin, without hands, or with less than half of what he put in, goods and gear counted in.
23. **The market.** A buyer asks two sellers and takes the cheaper one. "The price" is only what people there paid lately. A sixteenth goes to the hall.

### What grows out of danger

24. **Fear.** Each town remembers attempts on homes, tills and roads for about two months.
25. **Strongrooms.** The fee covers what thieves take, and the keeper's days as far as people would pay for that. Half of what debtors bring goes to the savers. The keeper lends what he dares, looks at what he could take from the debtor, and pays himself less when he owns less. A box holds 8,000, and further boxes stand beside the first.
26. **Loans.** The cheapest lender takes what the second cheapest would have asked. If there is no second one, he takes what the other can bear. The careful pay back as soon as they can, a quarter of the homes only the interest. Unpaid pledges go.
27. **Guards** sell weeks of watching like bread. The hall buys rounds while thieves take more than they cost.
28. **Carts** know from talk where a thing is dearest and cheapest, up to two weeks late. They mind the carts that stand there already.
29. **The way out of the land** leads from Solitude, Windhelm, Dawnstar, Riften, Markarth and Falkreath to a far harbour with prices of its own. One journey in twelve fails.
30. **Merchants of other lands** hear late and roughly what things cost in the towns with a way out. If everything that is dear and cheap there pays a crew for both ways in the coin of their own land, they come, at most eight ships together. They ask what the place pays and less if little sells. Before they sail they fill their holds with what is cheap here, with coin from home if need be, and take the rest of the coin along. One voyage in twelve is lost.
31. **Bands** strike where most can be had for the fewest eyes. From a master they first ask for coin to be left alone. If a town talks of somebody's fortune, several of them watch it for a week and then go there together.
32. **War.** A hall that hates the other side may pay five men to live in the enemy's land.
33. **News, hall, sky.** Travellers tell what things cost and what they think of others. The hall pays people who mend roads. Two slow numbers for the whole land, wet and warm, decide rain and crops together with the month.

34. **A bed.** The inn with most hands lets a few. The price rises by an eighth after a full night and falls by an eighth after a half empty one. Whoever comes later pays more.
35. **Coin on the ground** belongs to whoever comes by, first to those who have time, and nobody goes twice before all others have been there.
36. **Whom somebody lives from.** Everybody keeps one name and one number, of whoever has brought most lately.

**Said openly:** the ten kinds of business are a list, each with its own reckoning. Only place, time, owner and fate are free. "Whoever has had trouble goes to the temple" is a line as well.

## The numbers

Seventeen numbers stand in one table (`NUMBERS` in model.py). I halved and doubled each, or switched it off: 35 versions, three worlds of five years each. No land died. **[measured]**

| Number | Value | Why | What moves most if it is halved or doubled |
| --- | --- | --- | --- |
| weight | 100% | ten coins weigh as much as a loaf | at 0 no strongroom, no guard, no robber |
| pocket, sack | 20, 250 coins | what one hides, what a thief carries | little |
| load, trips | 30,000 coins, 3 | what somebody carries home from the ground in one way, and how many ways an evening has | not tried |
| haul, box | 4,000, 8,000 coins | what one of several robbers carries off when it is planned, and what a strongbox holds | not tried |
| croft | 4 | food that people without a master find | hunger 7% or 3% |
| slow | 20 | how fast people learn | at 10 lower wages, at 40 a third less hunger and calmer bread |
| spend, tax | 4, 16 | how fast wealth is spent, the hall's part | strongrooms |
| lasts | 16 weeks | a set of gear | at 8 a little more hunger |
| weeks, dare | 8, 2 | patience, what a founder wants on top | little |
| strikes | 4 | visits of a robber in a week | guards |
| kin | 15% | trust for each thing in common | at 0 more hunger, more people without a master, higher wages |
| hate, war | 8, on | when a hall thinks of war | little for the land |
| bold | 135% | how far anybody departs from the talk | little |
| season, rob | 40%, on | | at 0 less hunger |

**And all the others.** 756 numbers stand in the rules and in the tables of the land. Each was set to two thirds and to one and a half, two worlds of five years each. **[measured]**

- **No land died.** 12 versions could not run at all, because the number was the length of a row or part of the dice.
- In 8 of 1,514 versions more than a quarter of the homes was hungry. Four of these changed the dice of the sky, so that it was cold or dry for ever, and two the dice of everybody. The other two were a hand that makes much less, and shops that sell out for next to nothing.
- If a field gives a third less, 24 of 100 homes are hungry.

**Two thousand new worlds** of four years each **[measured]**: none stood still, none died, and the books were right at every check. In the middle 4 of 100 homes are hungry, in one world of a hundred 22. The worst week of all had 80 of 100 hungry, and even then 27 places were at work. No town's prices stood still for more than four weeks. Winterhold is the weakest town: in 24% of the weeks fewer than three homes live there.

On top come the tables of land.py: people, roads and the share of rain and snow are read from the installed files. What a hand makes, what a thing is made of, degrees, how rich the ground is, faiths and the far harbour's prices are chosen.

## What it does by itself

**The yardstick** (six batches of six worlds, ten years each. The last two were run once, after everything was finished) **[measured]**

| Demand | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | checks of 38 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first version | o | + | + | + | + | + | o | + | 34, 35, 35, 35 |
| second version | **+** in five of six | o | o | + in five of six | + | + | o | + | 33, 33, 33, 33, 33, 33 |
| now, batches 0, 12, 7000 and 7006 | | | | | | | | | 32, 33, 32, 34 |

- **Demand 2** fails one check: the tale has three links in only a third of the cases. It now stops where nothing is proven.
- **Demand 3** finds in four of six batches only one thing or none, instead of two, by which macro foretells the many (prices foretell hunger, work or people), and in all of them one or none the other way round. Calmer prices push people less. This is the price of deeds that can be seen.
- **Demand 7** fails by the yardstick's old limits of 3,000 instructions and 4,000 numbers.

**Alone for forty years** (six worlds) **[measured]**: 4 to 9 of 100 homes hungry, 5 to 9 robber homes, three strongrooms, 103 to 127 places at work. **It did drift slowly before the ships:** coin grows by a third and iron ware by three tenths, because more coin comes in from abroad than goes out and the veins wear out. In the first ten years that is hardly seen. A single dear winter can still make bread ten times as dear in one town.

**Does the weight of coin matter?** The same 15 worlds with and without weight, and in the second line of each 15 more that nobody had looked at before. **[measured]**

| | hungry | without a master | places at work | carts on the road | strongrooms | loans |
| --- | --- | --- | --- | --- | --- | --- |
| coin weighs | 5.1% | 31 | 116 | 12.3 | 3.0 | 9.9% of the coin |
| | 4.5% | 28 | 120 | 12.8 | 2.8 | 9.9% |
| it does not | 4.8% | 19 | 129 | 17.6 | 0 | 6.2% |
| | 4.2% | 16 | 134 | 18.3 | 0 | 6.3% |

The length and size of price waves are the same in both. So weight decides who can trade and who has work, not how prices swing.

**The box in the cellar.** Nobody told keepers to hide it. In 71% of the days a box stands in sight and is robbed 2.3 times in a hundred weeks. Behind a door it is 0.6 times, in a cellar 0.4. Hidden ones live longer (108 and 140 days in the middle, not 80), but whoever lives longer also has more time to build. **[measured]**

**One day in a town.** **[measured]**

| That evening | buys himself ale | leaves his place |
| --- | --- | --- |
| paid in full (108,000 paydays) | 59% | 14% |
| paid too little (2,300) | 44% | 52% |
| paid nothing (900) | 8% | all |

**People move by trends.** Of 100 homes 2 leave a calm town in a week, 10 where fear is high, 7 where a fifth is hungry, 4 where an enemy band lives (2.5 elsewhere). Three of four homes live where they were born. **[measured]**

**Many first causes.** Before 83 hungry spells the harvest, cold weeks, more mouths and called-in loans were unusual most often, each in about one case of eight. Counted fairly there are 10 different first causes of 14. The three signs of one glut now count as one, and it comes first in 4% only. **[measured]**

**The same deed ends differently.** 1,500 coins stolen from the homes of a town, 48 times: three to six months later bread is dearer in 29% and cheaper in 54% of the cases. In those months the situation still decides 73% of the outcome, and a single coin in another purse turns the sign in 12% of the cases. After half a year two such worlds disagree about the sign in a third of the cases. A pure coin toss would be a half. **[measured]**

**Rich and poor.** The richest tenth owns three quarters of everything. 45 of 100 of them are still rich five years later, chance would be 10. **[measured]**

**It is not luck.** When every throw comes out evenly, the waves stay (30 against 25 in ten years). With four times as many people bread swings as much (59 against 56 percent), but twice as many are hungry. **[measured]**

**Your first example, stolen pay.** 45 mines lost the pay of four weeks. After three weeks 45% of the crew are left instead of 69. After a hundred days ore is 5% dearer in the middle case and 20 in the ninth of ten, iron ware 0 and 8. A single case can be far larger, see the third story. **[measured]**

**Five lives and the sixth.** A year each, 22 worlds. Signs that hold in the last half-year against the twin: **[measured]**

| Life | City | Village | What he leaves behind |
| --- | ---: | ---: | --- |
| Honest digger | 1 | 0 | hardly anything |
| Robber | 6 | 2 | half of the coin gone, a tenth of the people too, ale and iron a quarter to a third cheaper because nobody can pay. In the village a guard costs a quarter more |
| Owner of a smithy | 0 | 0 | nothing that holds |
| Hoarder who sells loot | 0 | 0 | nothing |
| Hoarder of bread | 7 | 1 | bread half as dear again for three months, later wages a third higher and fewer firms. Nobody starves, his coin feeds the farms |
| Miser who owns the town | 8 | 3 | coin, wages and prices collapse, a fifth of the people leaves, idle people, an emptier inn |
| Giver | 7 | 3 | wages a third higher, bread and ale dear, a fuller inn, fewer rags. The village grows by a fifth |
| One coin | 0 | 0 | nothing |

**Business.** What a stake has gained or lost after half a year, middle case. It is a quarter more than the sign of the need says, mostly 300 to 500 coins: **[measured]**

| | only paid for | worked in every day |
| --- | --- | --- |
| a farm or a mill that somebody sells | +89%, +41% | |
| an inn where one is needed | -62% | **+157%** |
| a smithy | -57% | **+89%** |
| a tailor's | -60% | **+91%** |
| a strongroom | -70% | -46% |
| a troop of guards | -83% | -36% |
| a mine that somebody sells | -25% | |

Hauling by signs with 400 coins loses in 55% of the cases. In the best tenth it gains 1,500.

## What it costs in the game

| | |
| --- | --- |
| Instructions a game day | 90,000 to 110,000, on a payday of both towns 250,000. The second version had 77,000 to 91,000 and 162,000 |
| Time with the whole mod, 60 frames, the first 22 evenings of a new game | 11 seconds in the middle, 5 on a dull evening, 27 on a payday of both towns. The street is asked within half a second before, and all pockets are full three seconds after. 36 seconds are the most that was ever seen, in an old save |
| Thirty days in jail at once | 318 seconds in the background with the third version before the bank rules, 225 with the second |
| A theft in the middle of a day's reckoning | waits 0.05 seconds in the middle, 0.23 at most. Books right in 24 of 24 tries, 8 with a save and a load at that moment |
| In a save | about 30,000 whole numbers, 150 KB. The longest row has 512 places, which is what the live test has proven |

All **[measured]** on the compiled script in the simulated game with the engine's speed limit. The first version needed 60,000. The engine team calls 99,000 a day safe, and a payday is far above that. Nobody has to wait for it: guests set out at eight, 48 game minutes after it has begun, and that is more than two minutes. But a day like that has to be tried in the real game first.

**How the script is made.** `core.py` holds the rules in a small part of Python that means the same in Papyrus. `build_script.py` turns it into `SIFabric.psc` line by line and compiles it. `same.py` compares every number every day with **the very day of the model** with which everything else was measured. `dialect.py` watches for divisions, sizes and places below nought that Papyrus would treat differently.

**How the game drives it.** `SIFabricClock` is the only one who turns the days. Its own timer wakes it at seven every evening, and a load wakes it too. It reckons from the calendar how many days are missing. A second caller goes away, a dead one is replaced where he stopped. The street sees only the last day. Boxes are filled, and deeds go into the books, only while no more than today is missing. After a month in jail that takes about five minutes at 60 frames, and until then the town stays as it was.

**Later versions.** Rows have their full length from the first day (512 numbers: 15 towns, 64 grounds, 144 other places, 286 homes, the visitor). A changed table is a new property and so gets its new values from the plugin. `Newcomer()` fills an empty number with a new home. `Migrate()` calls `Renew()` once for a land of the second version, which fills the 20 new rows for the people who live there. Two functions and three tables of the second version stay in the script under their old names, because a save can hold somebody in the middle of an evening who still calls them.

## The stock game's coin

**[read]** The 93 stock counters hold at least 41,650 coins and refill about every two days. The whole fabric has about 69,000. So the stock game makes more coin in two days than the fabric can take.

**Built for bread, ale, mead and iron ingots since step 2, proposed for the rest:** the stock counters are a second far harbour. They buy loot and sell what the fabric does not know (potions, spells, enchanted gear), and their coin is not in the books. Bread, ale, wood, ore, plain iron, cloth and jewels are sold only at counters with a real till behind them. Then only what the player spends there enters the land.

An ordinary adventurer was let into Whiterun as a sixth life. **[measured]** in 12 worlds, middle case against the twin, after half a year:

| He spends in a week | coin in the town | bread | ale | iron ware | wages |
| --- | --- | --- | --- | --- | --- |
| 8 coins (control) | x1.04 | x1.00 | x1.03 | x1.01 | x0.97 |
| 300 | x1.32 | x1.31 | x1.43 | x1.36 | x1.09 |
| 1,400 | x1.91 | x2.09 | x1.72 | x2.17 | x1.42 |

Twenty swords from a cave, offered every week at a stall, bring him 12 coins a week, because nobody needs them.

**The ships soften this, but do not solve it.** Whiterun has no way out of its own, so its coin has to reach the ports in local carts first. Six new worlds, middle case, spending 1,400 a week: **[measured]** with `tides.py`

| Bread against the twin | after half a year | one year | three years |
| --- | --- | --- | --- |
| Whiterun, without ships | x1.8 | x3.4 | x3.8 |
| Whiterun, with ships | x2.0 | x2.7 | x2.8 |
| the land in the mean, without ships | x1.1 | x1.7 | x3.4 |
| the land in the mean, with ships | x1.2 | x1.6 | x1.7 |

His effect levels off now instead of growing for ever. Whoever spends much is still a great patron, and his town grows dear.

## How the masses are seen in ordinary Skyrim

One visible head stands for one home in a city, for two or three people in a town of under fifteen homes. The channels and their proof come from the engine team. The pairing is ours.

| What happens | What one sees | The number (`mSign`, or as named) | State |
| --- | --- | --- | --- |
| Payday | the inn is full on that evening. At two farms the hands line up and get real coin, and whoever got nothing stays there | 5 seats, `mTonight` for each home, `mPayon`, `mLaid` and `Pay_due()` for each farm | live as parts |
| An empty or full town | dark or lit rooms over the shops | **16 homes** | live |
| Strangers in town | rooms at the inn cost more or are gone, and somebody sleeps in the hall | `mBeds`, `mSlept`, `Asks()`, `mOutside` | live as parts |
| Gold without an owner | purses, sacks or a heap, and every evening less of it | `mLies` | live as parts |
| Bread, ale or iron gets dear | the price in the barter window. **Each of the three needs its own copies at each price step,** as release 2 does with swords. One price line for a whole inn is wrong on every second visit | 10 to 12 | live |
| Hunger | beggars, only for homes that are hungry **and** cannot pay | 19 | built, not live |
| Work, or none | hands in field, wood and mine, people at the gate | 7 to 9, 2 | live as absence |
| Carts | people on foot with a beast on the road between two towns, stalls on the market | `mGoing` for each road, `mFreight` what they carry, 17 | live for one porter |
| Danger on the road | **stock camps are switched on and off** by fear, because nobody can tell a few robbers of ours from the 665 bandits of the stock game | 18, 3 | not live |
| A strongroom | a counter with the box behind it, or only a locked door, or a cellar | 15, `mSafe` | bedrolls live |
| Rags, guards, temple, sky | clothes, a watch in its own colour, people at the shrine, rain that the books reckon with | 1, 4, 6, 14 | not live |
| Who did it | one sentence of whoever you ask about what happened **to him**. Never the cause of a price | `mWhat`, `mWhom`, `mMuch`, and for a place `Cause()` | live |

**Would somebody notice?** **[measured]**, limits chosen by us. After 30 days away 3.6 to 3.9 of thirteen things have changed far enough in a city or a village, also in Riverwood, and only in one of 100 visits nothing has. The surest signs are the inn on payday, the carts and the prices. Guards and iron hardly ever change. Three days of Whiterun in one world: a good one with 47 lit houses, 22 hands at work and 29 at the inn on payday, a usual one with 33, 17 and 18, a bad one with 35 houses, 11 hands, 14 at the inn and 3 beggars.

## Whiterun of release 2 as a close-up

Release 2 keeps its places, faces, boxes and words. What goes are the rules that say **when** something happens.

| Release 2 | In the fabric |
| --- | --- |
| The Gildergate Bank | a strongroom of Whiterun with an owner who can fail, lend, hide his box and be robbed |
| Stillhammer with Brokk, Asgrim, Flavian and Hallbera | the mine of Whiterun, its master and three homes with fixed numbers |
| Wages every fourth day, all or nothing | a payday that the master chooses, once a week, as far as the till reaches |
| Hunting, begging, the pickaxe for five coins | rules 7 to 9 and 26. The present scenes stay as pictures of them |
| Ketil the porter | the hand of a cart |
| Warmaiden's, the captain, the Bannered Mare | a smithy, the hall, an inn |
| The captain pays, the steward gives back 25 coins a day | gone. The hall pays guards and mends roads |
| The old families, a new hand for each dead miner | gone. Nobody comes unless it pays him |
| Prices from two formulas | what people paid lately |
| Vermund from Riften | the face of the private lender or trader who does best while people are desperate |

**Saves go on.** The fabric is a second script with its own rows. On the first load a step in the present script hands over what is real, once: coin, pockets, the player's account, iron and swords, who is dead. **This step is planned, not built.** Going back to release 2 afterwards is not possible.

## What grows out of it without new kinds of rules

- **Rare goods.** Masterworks become a short list of single pieces with a holder each. They change hands by pay, gift or theft.
- **Makers' goods.** A place gets one more number, the maker of what lies on its shelf, and a cart carries it along.
- **Shares.** A claim that takes part of what goes to the owner instead of interest. The far voyages are the first ventures worth sharing.
- **Rivals and sabotage.** Robbing a rival's cart, buying up his ore and hiring away his hands work through the rules. Selling below his price hardly does, see below.
- **A book of prices.** Prices elsewhere are up to two weeks old for everybody. The book in the bank shows that row, and beside it what is asked for in vain (`mUnmet`): a need that can be seen before it is met.

## A plan in steps

| Step | What the player gets | What it proves in Skyrim |
| --- | --- | --- |
| **0. Before** | `start_values.py` writes an ordinary land that has lived seven years. The 39 stock foremen who pay out of nothing get a purse. The counters are split as above. Names of farms and mines are checked | |
| **1. The land breathes** | Release 2 as it is, and behind it the whole land. In **Whiterun and Riften** bread, ale and iron move, houses are dark or lit, and the inn has one full evening a week | A day of this size runs beside a customer at the counter, through saves and a week in jail. An old save takes it over |
| **2. Paydays, purses and weight** | Pay in person at two farms, guests with coin, rooms with a price, gold on the ground, coin that can weigh | What happens in the street is in the books before the evening, once |
| **The hand-over** | Bank, mine, smithy and hall of Whiterun hand over to the fabric | The four faces, the real boxes and the player's account agree with the books |
| **3. The many of Whiterun** | Field hands, idle people, beggars, clothes, rain that also falls on the harvest | Somebody who does not know the mod walks through a good, a usual and a bad day and says what is wrong with the town |
| **4. The road** | Riverwood as a town of its own. Loads to buy and sell at a stall, a book of old prices and of needs, carts, camps that come and go | Somebody who reads the signs can earn by hauling and lose it all in one night |
| **5. Your own business** | First a farm or a mill, which pay even if you stay away. Then an inn or a smithy in which you work yourself. A strongroom in Severio's house, hidden as well as you like | A need that can be seen is worth coin to whoever meets it |
| **6. All ten towns** | villages that empty and fill, people who go where work is and come home, enemy bands | The whole land in one save, thirty hours of play |
| **7. Names on things** | Makers, grades, masterworks with a history | A thing sold in Whiterun turns up in another hold with its maker's name |

## Weak points

1. **Loot money.** Whoever spends 1,400 coins a week at real counters doubles the price of bread in his town within half a year, with ships or without. See [The stock game's coin](#the-stock-games-coin).
2. **The digger and the owner of one smithy are not seen,** even in a village. A village of eight to ten homes changes so much by itself that one pair of hands is lost in it. We found no honest remedy for the town. Since step 2 one smith feels a digger: after a month of five ingots a day at most, the smith in Riften shows 37 instead of 11.
3. **A business that somebody only pays for loses,** except farms and mills, and even those lose in one case of three. Strangers without skill work there half of the time, and nobody at the other. An own strongroom fails in three of four cases, probably because savers want to see more coin than a beginner has **[guess]**.
4. **The many push macro less than before,** by the yardstick.
5. **Nobody can tell who moved a price.** The tale names shelves, places and hands, and a thief only at the place that he robbed.
6. **Selling below a rival's price hardly kills him.** After five months 60 percent of the smithies are left instead of 68, inns do not feel it at all.
7. **Few hired guards,** about one in the whole land. Strongrooms and cellars do their work more cheaply. The stock guards of Skyrim are far more.
8. **Lending does not follow people or faith.** Robbers do spare their own a little.
9. **Letters instead of coin** between two strongrooms are thought through and not built. Only 2 of 100 cart trips go from one town with a strongroom to another, so they are not worth it yet. Nor does a strongroom ever pay for deposits, because good debtors are scarce and coin is not.
10. **Famines can be long.** In the coldest year up to 135 of 240 homes were hungry. Nobody dies in the model.
11. **Not in the model:** deaths and births, children, priests as a power, food for robbers' camps, a price for a share, the sale of used things. No hold changes its lord.
12. **Faith is a guess,** and so are richness of the ground, degrees and all amounts that a hand makes. Some names of farms and woods may not be on the map.
13. **Taps run dry.** On 3 to 6 of 100 dull evenings Whiterun has next to no ale, and then no gold in the world fills its inn. The start land was chosen so that a rain of gold fails there on about 3 of 100 evenings only.
14. **The third version passes the yardstick narrowly,** with a mean of 32.75 where 32.5 was asked. Single batches differ by up to three checks. Hunting for a living was tried and left out, because it brought nothing there.
15. **One "usual" for both towns.** In the long run ale stands at 72 percent of it in Whiterun and at 115 in Riften, so Whiterun looks cheap most of the time.
16. **Warmaiden's fails like any other smithy** in the books: 38 of 216 last a year. That matters with the hand-over.
17. The rules were changed while looking at the attackers' proofs and at some of the worlds in these tables. Two batches of the yardstick, the second lines of the table about weight and the two thousand worlds are new. The questions are not.

## What killed it on the way

Useful for whoever changes the rules.

- **Trust as a veto.** After a wave of robbers a town distrusted everybody, and no master hired anybody.
- **Too much blame.** With more robbers every town thought the worst of everybody, and trust told nobody apart. Now a robbery counts half and is forgotten faster.
- **A home that nobody leaves.** When people left only in need, peoples stayed apart, but boom towns and empty villages were gone. Now whoever has no work goes where it is, and comes back.
- **A fee that has to feed the keeper at once.** A new strongroom without savers asked for a thousand percent.
- **Carts that nobody hears.** They stood behind four local sellers and never met a customer. Now they cry their wares, and leave behind what nobody wants.
- **Founders who believe the price of the day.** They came when a shelf was bare and failed when it was full. Now they ask how much is wanted in vain.
- **The poorest customer set the price of a guard, a farm needed coin for two weeks of bread, the temple hoarded, no free number for a new place, a keeper paid himself the savers' coin.** All from the first version.

## A visitor with ten million coins

The owner's older character carries 10,002,412 coins, and the whole land has about 70,000. He was let into Whiterun, each world beside a twin without him. **[measured]** with `rich_visitor.py`

**Without ships the land survived him, but never found back.** Whatever he did with his coin, 95 percent and more was still there after five years, and bread cost 47 to 89 times as much. Nobody starved for his gifts. From the second or third year on there were no robbers and no strongrooms any more, probably because a sack holds 250 coins and those bought nothing.

**With ships the flood runs off.** He gives everything to the poorest third of Whiterun. Three new worlds, each against its twin:

| After | Coin in the land, in thousands | Bread in Whiterun |
| --- | --- | --- |
| one year | 9,396 to 9,743 | 69 to 415 times as dear |
| two years | 3,592 to 5,287 | 46 to 59 times |
| three years | 1,478 to 2,216 | 11 to 29 times |
| five years | 62 to 236 (the twins 76 to 114) | 2 to 5 times |

**The ebb is a hard time of its own.** In the fifth year wages and prices fall, places close and people stand idle: 52 places instead of 119 and 140 idle people instead of 21 in the worst of the three worlds. After nine years 56 places work instead of 77 in the middle of the helper's own worlds.

What he puts into a strongroom does no harm while it lies there. Buying every place of work in the town that is for sale costs him 22,000 to 40,000 coins only.

**It works the other way round as well.** A land that is short of coin is cheap, so ships come to buy. One world that began its ten years with 32,000 coins had 76,000 at their end, and others stayed between 47,000 and 88,000. In an ordinary year about 16 ships come, fetch some 3,800 loaves and bring wood, bread and ore. A town that a miser has drained does not recover faster than before.

He has found a fault, too. The weekly income of a strongroom with more than 6 million coins, and wages times prices where bread costs a hundred coins, did not fit into a script's whole numbers. Both are reckoned in two parts now. Ten ordinary worlds of four years are the same as before, down to the last number.

## Files

All in [`fabric/`](../fabric/core.py). Python 3.10, no packages. The first versions, the four other models and the attackers' proofs are not part of the repository.

| File | What it is |
| --- | --- |
| **core.py** | the rules and the visitor's deeds, the only place where they are written |
| **land.py** | towns, ground, sky, goods, peoples, and the numbers that never move |
| **model.py** | first day, numbers, the yardstick's contract, the tale, unmet needs (`ventures`) |
| build_script.py | writes the script line by line, for trials into build/fabric and with `ship` into integration/scripts |
| start_values.py | chooses and writes the land of the first day, and measures what is usual |
| [SIFabricClock.psc](../integration/scripts/SIFabricClock.psc) | the clock that turns the days in the game |
| same.py, clock.py, update.py, dialect.py | script against model, the clock with several callers and thefts, an old save with a newer script, sizes |
| sliced.py | the simulated game with the engine's speed limit |
| measure.py, lives.py | the yardstick with its eight demands, and the lives of a player |
| gauge.py, rich_visitor.py, tides.py | one page about a version, the visitor above, and coin that comes and goes. Begin with these after every change |
| [test_fabric.py](../tests/test_fabric.py) | 34 tests, six minutes |
