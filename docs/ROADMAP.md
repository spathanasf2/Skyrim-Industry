# Skyrim Industry

## Start with the census

The current task is in [STATUS.md](STATUS.md). What comes next is under [after the second release](#after-the-second-release). The first release plan below follows the census. Its time estimates cover the pilot only.

| Stage | Deliverable | Evidence for completion |
| --- | --- | --- |
| C0 · Reproduce the count | One local command and a small synthetic example. Record available game and tooling versions separately. | Count a direct entry and a list entry, flag unknowns and avoid double counting shared inventories. Run without a game installation. |
| C1 · Inspect installed records | Local, read-only inventory of the selected game profile. Start with the [ten merchant records](CURRENCY_AUDIT.md) and expand to actors, containers, loot, rewards, resets, goods, recipes and candidate removals. | Each row has a source. Report verified, variable and unresolved entries separately. Explain differences from the published sample. |
| C2 · Observe the game | The three merchant experiments, then a 30-game-day baseline with an untouched control and a trading run. | Record cash and goods independently. Separate confirmed transfers from unexplained increases and losses. Report coverage and possible effects of visiting the shop. |
| C3 · Prove conservation | Replay a gem sale in an isolated model with a fixed coin supply. | Refusal, cancellation, reload and a 72-hour wait preserve both holdings. An explicit resale changes them exactly once. |

## First playable release · Payday in Whiterun

[The Gildergate Bank](BRANCH.md) is the playable part. The first release was a bank, a smithy and a notice between them. The second one adds the mine and its people, the ordinary shops, a letter, an errand and the law, and its effects arrive late and elsewhere. [Where the milestones stand](#where-the-milestones-stand) lists what it covers. The [offline trial](PILOT.md) explores an earlier form of the rules over a month. The live C2 baseline remains open.

**The bet** — A theft in one building can change the price and availability of swords across town. A player who understands the connection can avert the shortage, exploit it, or earn a living fixing it.

**Project direction** — Wealth has weight and a location. Banks hold physical reserves. People and businesses have obligations. What happens to one business can affect its workers, suppliers, customers and competitors. Eventually the player can own and operate any link in the chain.

**Planning assumptions** — This is a proposed development order for PC Skyrim Special Edition. All quantities, names and dates below are test values. The first branch, mine and forge can use temporary locations and staff. Keep the pilot separate from ordinary quest transactions until the accounting survives playtesting.

## What the player should experience

The mine foreman comes to the bank to collect a cash payroll. The clerk opens the vault and finds it short. The foreman posts a rush job to bring in coin. If nobody takes it, the smith spends two days working through stored iron. The smith starts bidding more for iron as stocks fall. A guard captain who ordered swords eventually gets an incomplete delivery.

No board explains any of this. The effects travel. A few days later the shops ask several times the usual price for a sword and have hardly any. The inn is quiet on the evening after a payday, because the miners are out on the plain looking for food. The player should run into these things first and wonder. A player who then asks around, and who never visited the bank, should be able to trace the shortage back to it. A player who planned the theft should be able to anticipate the effects. [The calendar](BRANCH.md#after-a-full-robbery) shows how the second release does this.

## Six milestones

Budget roughly 11–18 weeks for this pilot at 10–15 focused hours a week. Treat that as a first estimate. Re-estimate after M0 using actual time to build, launch, test and debug. Full province coverage, custom art and the ownership campaign come later.

| Stage | Budget | Build | Move on when |
| --- | --- | --- | --- |
| M0 · The round trip | 1–2 weeks | A test counter, one fully backed account and a game clock. Keep the commercial-bank example below in a separate test. | Deposit 100, save, quit, reload, withdraw 100 exactly once. Reload the earlier save and get its earlier balance. |
| M1 · The weight of money | 2–3 weeks | A configurable personal coin limit tied to carrying ability, one branch, a stash, and a way to settle a large purchase directly through the bank. | A lightly equipped character can carry more. A large purchase works without hauling the entire price. Excess coin always has a known owner and location. |
| M2 · The iron trade | 2–3 weeks | One mine, one forge, one funded buyer, paid shifts, deliveries, iron stocks and sword orders. Show bid price, inventory and delivery dates. | Stop ore shipments for three days. Existing stocks delay missed orders. Deliver replacement iron and see production resume without a quest reset. |
| M3 · Payday | 2–3 weeks | Connect cash reserves to payroll, add a timed cash shipment, and let the player cover a shortfall or deliver iron. Use a test action to remove vault cash. | The three runs below diverge for the right reasons. The bank can be short of cash even when the mine has enough on deposit. |
| M4 · The heist | 2–4 weeks | A guarded vault, finite coin loads, a hired wagon with a capacity and travel time, and persistent cargo at risk. Let theft use the same inventory as withdrawals. | One load leaves payroll intact. Two loads can interrupt it. The player can make extra trips, arrange transport or leave money behind. Saving in transit cannot duplicate the cargo. |
| M5 · The quiet month | 2–3 weeks | A month of unattended trading, a compact ledger, readable notices, compatibility checks and recovery paths. | A normal month stays viable. A disrupted month can recover. Waiting, travel, leaving town and reloading agree with ordinary play for the same decisions. |

### The fabric comes before the stories

Decided on 26 December 2026. The aim is an economy in which the masses react to large trends that shape one another, in ways that nobody can foresee or write down. The present town is rule-based but predictable: one chain, four people with reactions made by hand, and nothing happens unless a player acts. So the next large step is a fabric of many holders in several towns, with purses, stocks and choices of their own. Prices, wages, credit, work and migration have to come out of what they do. The root is physical: coin has weight, takes room and can be taken. So deposits, strongholds, guards, shipments, robbers, lending, usury, corruption, speculation and books have to grow as answers that pay, and wither where nobody needs them. The many are peoples, not extras. They seek chances, migrate, flee from war, grow rich and poor, and hold together by people, faith, side, trade and town. Their day is a choice under a budget. A player walks in with one question: what kind of economy do I want to encourage? Five lives test the fabric: the honest digger, the robber, the owner of an industry, the hoarder and the giver. Each has to leave another land behind, at a price of its own, and the mod rewards none of them. Single stories, such as a pawned pickaxe or a pawnbroker from Riften, may turn up in it. They are no longer goals of their own. The releases listed below keep their ideas but not their order.

Five models competed, with layers for peoples, greed and weather. Judges and two teams of attackers took them apart, and the best parts became one set of rules for 240 households in ten towns. [FABRIC.md](FABRIC.md) describes it, with what it does by itself, what it costs and where it is weak.

### The fabric enters the game in seven steps

Each step is playable, and each settles one doubt in the running game before the next one builds on it.

| Step | What the player gets | What it has to prove |
| --- | --- | --- |
| **1. The land breathes** | The present release, with the whole land behind it. In Whiterun and Riften bread, ale and iron move in the ordinary shops, houses are dark or lit, and the inn has one full evening a week. | A day of this size runs beside ordinary play, through saves and a month in jail. An old save takes it over. **Built and seen in the running game on 27 December 2026.** |
| **2. Paydays, purses and weight** | Paydays that the masters choose and that one can watch at two farms, and rob. Guests with real coin in the pocket. Rooms with a price, gold on the ground that people find, purchases that somebody earns from. Coin can weigh in the player's own purse. | What happens in the street is in the books before the evening, every coin once, and gold that rains on a dull day fills the inn. **Built and seen in the running game on 27 December 2026.** |
| **The gold rush** | First the crowd: gold that falls on a market is fetched by people who run, carry and come again. Then what it does to the land: news that travels and grows, strangers who sleep in tents before the gate, and a second inn with guests and a price of its own. | Every coin is once on the ground, in a hand or in the books. Whoever sits in an inn by the books sits there before one's eyes. Rushes also come without the player. |
| **The hand-over, the other half of step 2** | Bank, mine, smithy and hall of Whiterun hand over to the fabric. | Faces, real boxes and the player's account agree with the books. A bank of this land lasts long enough now. What becomes of Warmaiden's faces when their smithy fails has to be decided. |
| **3. The many of Whiterun** | Hands in the fields, idle people, beggars, clothes, and rain that also falls on the harvest. | Somebody who does not know the mod walks through a good, a usual and a bad day and says what is wrong with the town. |
| **4. The road** | Riverwood as a town of its own, loads to buy and sell, a book of old prices and of what people ask for in vain, carts, and camps that come and go. | Somebody who reads the signs can earn by hauling, and can lose it all in one night. |
| **5. Your own business** | A farm or a mill first, then an inn or a smithy in which you work yourself, and a strongroom in the bank's house, hidden as well as you like. | A need that can be seen is worth coin to whoever meets it. |
| **6. All ten towns** | Villages that empty and fill, people who follow work and come home, bands paid by the other side. | The whole land in one save, thirty hours of play. |
| **7. Names on things** | Makers, grades, and masterworks with a history. | Something sold in Whiterun turns up in another hold under its maker's name. |

What the pawnbroker, the second market, the own bank, freight, the broker and the shares were meant to show belongs to steps 3 to 7. They become places, goods and faces of the fabric and get no rules of their own.

### Where the milestones stand

26 December 2026. This is about the second release, which is whole and proven offline. Skyrim has run a build of all its parts together, and what it showed has been repaired since. [STATUS.md](STATUS.md) keeps the two apart.

| Stage | There | Missing |
| --- | --- | --- |
| M0 | Deposit, save, load and withdraw exactly once. Skyrim repeats it by itself. | Nothing |
| M1 | One bank, an account that pays for a sword, and coin that weighs if the player wants it | A stash |
| M2 | A mine with four people, a porter who brings the iron at noon, a smith, a captain with a purse, and prices in the ordinary shops that rise as iron and swords run low. Everything recovers without a reset. | A player's verdict |
| M3 | Wages in coin from the strongbox. A player can carry them, keep them, make up what is lacking or bring iron. A legal withdrawal has the same effects as a theft. | The mine's takings still go up to the bank by themselves. |
| M4 | A guard, opening hours, locks and keys, a bounty that fits the loot, and coin that comes back after a fine. Four boxes, the porter's bag and every pocket can be robbed. | A wagon and cargo on the road |
| M5 | A quiet year stays quiet, robbed towns recover, and one long wait equals many short ones. Saves of the first release go on. | Other mods in the same game |

**If time slips**, keep the consequences and cut presentation first. Use a hired wagon parked at loading points before tackling drivable carts. A temporary vault behind a plain door is enough to test a robbery. Save excavation, custom interiors and voice acting for proven gameplay.

## Four-day test for a later bank with loans

**Scope.** Use full backing for the early custody experiment. The example below assumes an existing loan book and partial cash reserves. Use it as a separate stress test for a later commercial bank. A physical loss can also impair a fully backed vault. In that case record the loss and the outstanding depositor claims.

## The three runs that decide whether it works

Use the same starting save for every run. The bank has 1,200 septims in cash, 4,800 in outstanding loans and 5,000 in customer deposits. The mine owns 2,000 of those deposits and needs 600 in cash before the first shift. The crew accepts a full payroll only for this test. The bank has 1,000 in equity, so even an 800-septim theft leaves it solvent.

The forge begins with 20 iron. The 600 pays for the remaining shifts in this four-day example. Each paid shift supplies 10 iron before crafting. Each day the forge can turn 10 iron into five swords for a buyer who wants five. Raise the iron bid when closing stock falls below 20. A payment on an existing loan brings 600 coin to the branch before work on day four. The next regular payroll is outside this four-day test. For a closed ledger, fund the borrower, the rescue depositor and the sword buyer at setup. The loan repayment debits the borrower and reduces outstanding principal.

| Run | Cash left before payroll | First paid shift | Forge stock after days 1–4 | Swords made on days 1–4 |
| --- | --- | --- | --- | --- |
| Carry away 400 | 800 | Day 1 | 20, 20, 20, 20 | 5, 5, 5, 5 |
| Carry away 800 | 400 | Day 4 | 10, 0, 0, 0 | 5, 5, 0, 5 |
| Take 800, then bring in a 200 cash deposit before payroll | 600 | Day 1 | 20, 20, 20, 20 | 5, 5, 5, 5 |

The rescue deposit creates a new 200-septim claim on the bank. It restores liquidity and leaves the theft loss on the books. In the second run, reopening the mine restores current output. The buyer is still five swords short. Give that backlog to a rival supplier in the next release.

**The decisive test** — Remove the robbery entirely and cause the same cash shortage with a legitimate large withdrawal. The downstream production result should match. The bank's equity and the depositor balances should differ. No forge logic should ever ask whether a robbery occurred.

## Engineering rules for the pilot

- Keep the economic calculations independent of Skyrim. A small portable C++ library is a candidate. Validate the game connection before committing to a large framework.
- Give each shipment, account and payment a stable identity. Cash in a wagon is unavailable to both branches. A deposit is a claim, so do not count it as additional physical coin.
- Advance events in game time. Loading a location should reveal its current state. A visible wagon and an off-screen shipment must represent the same cargo.
- Record external sources and sinks, including vanilla rewards, purchases and imports. Reconcile changes to cash, claims, goods and losses. Keep each save's state independent of the latest session.
- Test overflow from quest rewards and sales. Define explicit rules for followers, horses, fast travel and temporary strength effects. Never silently delete excess money or strand a mandatory quest.
- Make every economic change observable through an ordinary interaction. Keep detailed event logs available for debugging.

## After the second release

The second release left these things out on purpose. This list is older than [the seven steps](#the-fabric-enters-the-game-in-seven-steps), which decide the order now. It stays as a collection of ideas and of what is ready for them.

**The first of them is built:** the bank has left the arch and lives in Severio Pelagia's house above the market, also in a game that is already running, and the battle for Whiterun does not burn it down. A stranger finds it from the street, and the outside fits the inside. The house has a second counter and an office, which a broker or an owner can use. [STATUS.md](STATUS.md#the-banks-house) says what Skyrim has shown of it and what not.

| Release | Left to it | Ready for it | Proof that it earns its place |
| --- | --- | --- | --- |
| **Hard times** | A stranger from Riften, whose stall stands on the market only while people are desperate. The more of them wait before it, the less he pays and the more he asks. Pledges and warm clothes. | A pickaxe is a real thing with an owner. Its buyer pays with coin of his own and keeps it in his own pocket. Nobody digs without one, and a gift is remembered. A place on the market, [a range of numbers](../integration/README.md#numbers) and one value of each person stay free. | Offers fall and interest rises with the number of hungry sellers, because the buyer's coin is finite and he knows it. A pawned pickaxe keeps a miner idle even after wages return, so a robbery lasts longer. Coin from outside, honest credit or a buyer who competes brings the prices back. |
| **A second market** | Riverwood with a rival mine, a wagon, a guard who fetches swords there, a caravan and taxes. A sign on the road to the mine. Other weapons than swords at a price of their own. A stash, a house bought through the account, a carter and later letters. | A price belongs to a merchant and a day. Smith, captain, inn and Belethor have purses of their own. The new rules go into the same script, which takes over older saves step by step. | A shortage attracts imports only when the price difference covers time, freight and risk. Imports close the gap. |
| **Owning the bank** | Buy the bank, set its rates, lend, pay guard and clerk, keep the trust of the customers, or lose it. | Loans, deposits and the bank's own money are separate figures. Whoever belongs to the owners of the bank may already take what he likes. A prototype has run in Skyrim for 21 game days. | A profitable bank can still miss withdrawals after lending too much. An owner can recover by recalling loans, selling assets or bringing in cash. |

Hard times comes before the second market, because it needs only the people of Whiterun and their purses. It is the other side of lending, so an own bank later competes with it. Riften's Pawned Prawn is a natural home for goods that nobody in Whiterun can afford.

**Later** come an inside for the mine, faces for new miners and a new porter, coin that weighs something by default, and a loading screen that names the bank. During the battle for Whiterun everybody goes on working for now. Fine goods, makers and a broker in the bank follow [below](#expansion-order-after-the-pilot).

**These doors stay open for all of them.** A good has a holder and a place. A price belongs to a merchant and a day. Nothing that a player has improved is taken from him unasked. No rule asks why something is scarce.

## Expansion order after the pilot

This is what follows those four releases. Rival banks come after the player's own, because they need a second town and somebody who competes.

The [markets](MARKETS.md), [banking](BANKING.md) and [freight and timber](CORRIDOR.md) experiments test the economic choices below with synthetic holdings. The [joint month](TOWN.md) lets the player's bank fund the same mine that supplies the forge. The earlier benchmarks remain available independently. Region names, world locations, balance and release scope still need playtesting.

| Release | New choice | Proof that it earns its place |
| --- | --- | --- |
| Rival banks | Choose between two banking houses with different fees, local reserves, transfer times, loyalties and vault defenses. Add a third when it offers a distinct strategy. | Moving an account changes what can be bought, where cash is available and which risks the player takes. |
| Freight and insurance | Own wagons, hire escorts, insure cargo or underwrite other people's shipments. | A lost load affects both markets. A claim transfers the loss to an insurer with finite reserves. Guard costs compete with expected losses. |
| Land and expansion | Add logging, mills, construction and wagon repairs, then farms and food. Expand to more holds and introduce wartime demand. | Timber shortages affect freight and mine expansion through actual input requirements. A bad harvest reaches the inn and the wages that people ask for. New regions primarily need data and world content. |
| A maker's name | Improve or enchant a piece and put it into circulation. A smith with a style of his own and a cheap source of soul gems turns out many plain but good axes. Haul them, steal them, or undercut him. | Something sold in Whiterun turns up weeks later with a guard, a bandit or a shop in another hold, under its maker's name and at a price that follows freight and scarcity. Selling below cost ruins a rival only as long as the attacker's own coin lasts. |
| Rare means rare | An optional part that stops the stock game from dealing out enchanted and top-grade gear at random. Masterworks become a short list of single pieces, each with an owner and a history. The part about enchanted gear [is built](RARE.md). | Whoever carries one is dangerous or rich for a reason. A piece that was taken is gone from its old owner and is never rolled again. |
| The broker's desk | An office in the bank with a book of prices by town and good. News travels by courier, so a distant price is some days old. Buy and sell for later delivery. | A player who knows more than the book earns on it. Every contract ends in real goods or real coin. |
| Shares and ventures | Buy parts of trading houses. A company sends out ships or caravans with real cargo. Read the portfolio at home. Protect a company, or sabotage its rival. | A share is worth what the company owns, earns and is expected to earn. An expedition returns or does not because of cargo, route, guards, pirates and weather. What the player does to a warehouse shows in the price. Nothing is scripted. |

The last four build on several towns and an own bank. They are meant for the months after the pilot. A study of the installed game found a way to each of them without SKSE. A single famous piece cannot have a price of its own in every region, and rare gear and the captain's own masterwork can come early. The stock game already has the houses for them: the East Empire Company in Solitude, Shatter-Shield in Windhelm, Black-Briar in Riften, Silver-Blood in Markarth and Honningbrew at Whiterun.

Keep free-form building and terrain excavation as separate experiments. Neither should delay opening a player-owned bank at a prepared site.
