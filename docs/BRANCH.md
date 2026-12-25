# The Whiterun branch

The first playable economy. A bank branch pays the miners, the miners supply the smith, and the smith arms the guard. Take enough coin out of the strongbox and the guard captain is short of swords a few days later.

**Status** · Skyrim has played this page by itself and got every figure right. Nobody has judged yet how it feels to play. [STATUS.md](STATUS.md) has the evidence.

## What you can do

| Place | Object | What it offers |
| --- | --- | --- |
| The branch | Account book | Deposit, withdraw, read the branch's books and yesterday's ledger page |
| The branch | Strongbox | The real coin. Anyone can add or remove it |
| The smithy | Order book | Sell iron, buy a sword with coin or straight from your account, deliver overdue swords, ask about the mine |
| The smithy | Crate | The real iron and finished swords |
| The smithy | Mine's cash box | The real coin that the smith paid at noon, until the mine takes it to the branch at seven |
| Both | Notice from the mine | Whether the crew was paid this morning, and what was missing |

A visitor who never enters the bank can still trace a shortage back to it. The order book shows less iron, a higher bid and late swords. It also tells for how many of the five daily swords the captain had coin last evening. For as long as swords are late, the notice names the last missed payday, how much coin the strongbox lacked, how many days were lost and what the guard captain added. The notice and the order book also tell what is missing from the cash box and the crate. In the bank, a ledger page lists every movement of the day in coins, including what a count found missing.

## Where to find it

- **The branch** is in the stone gate between the market and the Gildergreen. A sign with three gold discs hangs beside its door. Inside, the strongbox stands behind a barred gate across the hall. The gate has an apprentice lock and locks itself again when a visitor has left.
- **The smithy** is Warmaiden's, just inside the city gate. The order book lies open on the workbench, with the crate beside it. The notice hangs on a porch post beside the steps, and the mine's cash box stands between the steps and the woodpile. The iron bars on the bench and the swords on the wall show what is in stock.

## Try it

This builds the mod from your own copy of Skyrim, adds its nine files and switches it on. It needs Python 3.10 or later and the free Creation Kit from Steam, whose `Data\Scripts.zip` has to be unpacked into the Data folder. Close Skyrim first and run it from the project folder.

```powershell
python -B -m integration.install
```

The same command with `--remove` takes everything out again. If you use a mod manager, run `python -B -m integration.branch_plugin` instead. It writes `SkyrimIndustry.zip` to `build/branch` and installs nothing.

While any mod is on, Skyrim gives no achievements and asks about that when you load a save. Answer yes.

The mod can join a game in progress. Keep a save from before, because nobody has played the mod for long yet.

A short first visit:

1. Read the account book in the branch. It says how many mornings are left until payday.
2. On the evening before, pick the lock of the gate and empty the strongbox.
3. After eight in the morning, read the notice at the smithy. The crew has stopped digging.
4. Come back two days later. The bench is bare and the order book lists swords that the guard still waits for.

## A day in town

| Time | What happens |
| --- | --- |
| 07:00 | The guard captain pays ahead for late swords if [the smith is stuck](#who-keeps-it-going). |
| 08:00 | Every fourth day the crew gets 600 in coin for four shifts, out of the strongbox. If the coin is not there, nobody works and the clerk tries again next morning. A paid crew digs 10 iron, or 14 while the smith is short. |
| 09:00 | The mine draws its profit from the coin above 1,200. If the captain cannot pay for a day's swords, the branch lends him the rest. |
| 12:00 | The smith buys up to 14 iron. He pays 17 each, or 20 while he holds fewer than 20. |
| 18:00 | The captain orders five swords at 50. The smith makes up to six from two iron each. Late orders wait, but no more than 20. |
| 19:00 | The mine banks its takings. |
| 20:00 | Wages, the smith's profit and the captain's upkeep are spent in town and come back to the captain as taxes. |

The first payroll is due on the morning after the mod starts.

The same coin keeps going round. Whoever takes it out at one point is felt at the next.

```mermaid
flowchart LR
    captain[Guard captain] -- 50 a sword --> smith[Smith]
    smith -- 17 or 20 an ingot --> takings[Mine's cash box]
    takings -- every evening --> strongbox[Strongbox]
    strongbox -- 600 every fourth morning --> crew[Miners]
    strongbox -- the mine's profit --> town[Town]
    crew -- wages spent --> town
    town -- taxes --> captain
```

## What a robbery does

The branch can lose **770 coins** without trouble. One more on the night before a payday stops the mine. From the evening of a payday until the third morning after it, 850 are harmless, because more takings are still to come. On payday itself, between 08:00 and 19:00, the box is too low for a robbery to matter.

What was lost comes back slowly, because the mine earns a little more than its wages. After 770 coins the strongbox is full again in 40 days, after 200 in 12.

After all coin is taken on the night before payday:

| Day, counted from the missed payday | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Crew paid | no | no | no | no | yes | yes | yes | yes |
| Swords made | 5 | 5 | 0 | 0 | 6 | 6 | 6 | 6 |
| Iron left | 10 | 0 | 0 | 0 | 2 | 4 | 6 | 8 |
| Swords overdue | 0 | 0 | 5 | 10 | 9 | 8 | 7 | 6 |

The town is back to normal about two weeks after the missed payday. A visitor can change that story.

- Depositing 600 the same night prevents all of it.
- Selling the smith 20 iron on the second or third morning means no sword is late. The crew still waits.
- Delivering swords clears overdue orders at 50 each.

The mine's cash box is the smaller target. It holds about 170 coins each afternoon. Five robbed afternoons in a row do no harm. After a sixth, the strongbox is too low for the next payday, although nobody touched it.

**The cause never matters.** A theft and an ordinary withdrawal of the same amount give the same wages, iron and swords on every later day. Only the accounts differ. No rule asks whether a crime happened.

## Who keeps it going

The guard captain needs swords, so he spends his own coin when his suppliers are stuck.

- If the last payroll was late or missing, he hands the crew whatever the strongbox lacks for the next one. The mine repays him from later profits.
- If the smith cannot afford a day's iron, he pays ahead for late swords.
- He gives up on orders beyond four days' worth. An emptied crate therefore heals within about four weeks, however long the thefts went on.

The branch helps too. It lends the mine whatever its account lacks for the wages, as long as the coin is there.

The whole town holds 10,200 coins. It recovers by itself unless somebody carries off more than 7,000 of them. A dead town starts again when a visitor deposits 1,000, and 2,500 bring it back to full output.

## What the branch owes you

Your account is a promise, not a box of your own. The branch owns 1,000 itself. If more than that is stolen, the clerk holds back the rest from what he can pay you. Stealing your own deposit back therefore gains no more than that 1,000 at once.

From then on the mine leaves its profit to the branch until the branch owes no more than it owns. The clerk pays out the rest of your account over time, about 10 coins a day if you keep collecting. A deposit of 600 that saves a payday after a complete robbery costs you nothing, but it takes about three months until the last coin can be drawn.

The smith buys iron from you only while he holds fewer than 20 ingots. He fills up to 20, or to 30 while the miners are on strike. Without that limit an honest trader would push the mine out of business within months.

## Real items and written books

The strongbox, the mine's cash box and the crate hold real items. All other purses, such as the crew's and the captain's, are numbers in the script. Whenever the branch wakes, it first counts all three boxes. The books always give way to the count, so a companion, another mod or a thief can move things at any moment without creating or losing a coin.

Coin that a visitor takes or brings is recorded separately from coin that moves within the town. At any time the visitor's purse plus all the town's purses add up to the same total.

## For developers

- [branch.py](../branch.py) is the reference for the rules. [SIBranch.psc](../integration/scripts/SIBranch.psc) repeats them with the same names in the same order. Change both together.
- With its `Tag` property set, a branch writes a journal of every outside change and its books at 20:00. [journal.py](../integration/journal.py) repeats that journal in the reference and reports the first difference.
- A second visitor can arrive while a transfer is under way, because Skyrim may switch scripts at any call to another object. One flag admits one change at a time. It is never held while a menu is open.

```powershell
python -B branch.py --days 12
python -B -m unittest tests.test_branch -q
```

Hour 0 is the night before a payday. `--before` moves the decision to a later hour. All quantities are provisional.

## Not there yet

- The bank is a door in an archway, and its hall is larger than the gate could hold. Visitors look for a building. Later it should move into a real one, perhaps a house in Whiterun that this mod has no other use for.
- The bank has no clerk and no guards. The account book does the clerk's work.
- Its rooms have no walk map, so a companion may not be able to move inside.
- The mine is only a notice, a cash box and a daily delivery. Nobody carries the iron or the coin through the streets.

## Open choices

- Should coin have weight? The build also writes `SIHeavyCoin.esp`, which nothing else needs. At 0.1 per coin a full strongbox weighs 137, and an ordinary purse of 3,000 weighs 300. Pass another value with `--coin-weight`. See [the weight of money](ROADMAP.md#six-milestones).
- Should the captain receive outside income? It would let a dead town recover by itself, at the price of coin that comes from nowhere.
- Should the branch honour an account whose owner has emptied the strongbox? Today it does, at about 10 coins a day, because no rule asks who took the coin. Refusing would also cost a helper, whose deposit saved a payday, part of that deposit.
- What are the bank and its people called?
