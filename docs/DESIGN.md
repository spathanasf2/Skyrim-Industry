# Design | The price of a missed payroll

## Player experience

A thief opens a vault full of coin. Carrying capacity forces a choice among leaving money behind, returning for another load and arranging a horse cart with a secure destination. Hours later, a foreman asks for cash to pay miners. The player can see the same shortfall from either side of the counter.

Build toward two or three banking houses. Give each a history, geography, clientele and a reason to trust or rob it. Explore underground strongrooms, elevated vaults, magical defenses and underfunded branches. An owner should be able to secure a site, erect improvements, pay guards and clerks, maintain books and survive the same risks as a rival. Start with a prepared cave or building. Free excavation remains an experiment.

## Agreed direction

- **Wealth occupies space.** Give coin a restrictive carrying cost related to strength or available load. Let equipment, hired help, carts and caches change a player's choices. Test followers, fast travel, magic, large mandatory payments and reward overflow.
- **Trade preserves both sides.** A cash purchase requires the buyer to have the coin locally. The buyer receives the item. A reference price helps negotiation. Willingness to pay can change as local stocks, demand and transport costs change. Barter requires consent and actual assets on both sides.
- **The economy has consequences.** Scarcity reaches suppliers, workers, customers and competitors. Demand must come from funded buyers. A person who never sees the originating event should still encounter its effects. Give the player a way to trace causes through orders, prices, missing stock and dialogue.
- **Effects arrive late and elsewhere, and nobody announces the cause.** A sword costs several times as much, because few are left. Shipments failed, because no ore was dug. The miners are out looking for food instead of sitting in the inn with their wages, because somebody took the wages. The player should run into this days later in ordinary places: a merchant's real prices and shelves, an empty inn, a hungry miner on the plain. People and books may answer a player who asks. A board that explains everything spoils the discovery.
- **Fine things are rare and have a history.** Somebody with a masterwork means business. What a player improves or enchants adds real value, goes from hand to hand and can be met again far away. The stock game deals such gear out at random, so this needs an optional part that does not.
- **Start with a census.** First measure existing behavior. Next prove one conserving transaction with the mint off. Secure custody precedes credit. Long-term industries include mining, logging, freight, insurance and commodity speculation.

## Proposed implementation

Use an economic model with no game dependency for repeatable tests. A thin game adapter translates inventories, time, actor interactions, interface and save state. Keep engine-specific identifiers at that boundary. Evaluate C++, Papyrus, SKSE and the Creation Kit after recording the installed environment. Preserve portable rules and fixtures without assuming support in another game.

| State | Rule |
| --- | --- |
| Coin | Record each holding by identity and location. Distinguish buried reserves, spendable cash and cargo. |
| Claims | The bank owes a depositor money. Adding a deposit claim must never increase physical cash across the system. |
| Goods | Keep persistent counts for ordinary goods. Preserve identity and properties for unique items. Log production, crafting, consumption, sale, shipment and destruction. |
| Transit | A shipment in transit is unavailable to both endpoints. Spawning a visible wagon must preserve the shipment’s existing contents. |
| Time | Advance scheduled events in game time. Waiting, fast travel and normal play should agree for identical choices. A save restores the matching economic state. |
| Outside flows | Tag imports, exports and vanilla events. Report unexplained gains and losses separately. A missing observation is an unknown. |

## Experiments still open

### Loose change and hidden stashes

The player should feel comfortable walking past an ordinary roadside pot. A few lost septims can still turn up. Put larger sums where someone had a reason to conceal them, and give an observant player a way to narrow the search.

For example, a courier’s note mentions a missed handoff at the third mile marker. From the marker, boot prints lead behind a fallen wall to a wrapped purse. A player following the clue can find the money without opening every urn on the road. A curious player can also discover it unaided.

Test this on one route. Keep the same starting coin budget in both versions. Move part of the incidental loot into a single persistent stash with an owner and a source. Leave quest rewards, graves, merchant stock and existing savings alone. An empty stash stays empty through a reload or area reset unless someone actually replenishes it.

Compare a direct walk, a search of every container and a walk following the clue. Count unnecessary searches, time, coin recovered and where that coin came from. The clue should make a focused search worthwhile. If checking every pot still pays substantially more, revise the distribution. First check actual placements and perk effects in game. The [static urn census](CURRENCY_AUDIT.md#ruin-urns-and-loose-change) cannot identify a roadside pot by itself.

### Other proposals

- A Solitude mint could issue coin only against authorized fiscal shortfalls, limited by metal on hand and production capacity. Decide whether taxes, borrowing, debasement or arrears respond first. Treat bullion and legal coin separately, especially when magic can transform ore.
- Whiterun and Riften could resist dependence on Solitude through direct barter, contracts or graded soul gems. Test what ordinary consumers actually buy, including filled gems consumed by enchanters. Quoting in septims need not require cash settlement.
- Measure the regional purchasing power of a fixed basket alongside wages, stockouts, trade volume and hoarding. Let prices respond to buyers and inventory. Determine whether abstract households and external trade are needed to clear markets.
- Establish custody and test loss before deciding who may lend, what backs credit and who absorbs a default. Keep the loan-book scenario in the [roadmap](ROADMAP.md) as an independent test.
- Should coin have weight by default? The optional plugin gives it 0.01, so a full strongbox weighs about 14. At 0.1 it would weigh 137, and an ordinary purse of 3,000 would weigh 300.
- Should the bank honour the account of somebody who has emptied its strongbox? Today it does, slowly, because no rule asks who took the coin. Refusing would also cost a helper, whose deposit saved a payday, part of that deposit.

## Decision record

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-23 | Use a single dedicated development checkout, local compute and two Git destinations. | Keep existing workloads independent and support handoffs between coding assistants. |
| 2026-12-23 | Start with a read-only inventory and money-flow census. | A sampled balance cannot establish how much currency leaves or enters play. |
| 2026-12-23 | Require conservation in the first isolated gem trade and keep new issue disabled. | A refresh or accidental duplicate should be detectable before policy or credit complicates the ledger. |
| 2026-12-24 | Let Skyrim test itself. Test plugins start by themselves, write a journal, save and quit. | One launch without a person is meant to answer what used to take dozens of single actions. |
| 2026-12-24 | Build the first playable town in Papyrus, with [branch.py](../branch.py) as the reference for the rules. No SKSE. | It should run on a stock installation. The same journal can be repeated in the reference, figure by figure. |
| 2026-12-24 | Boxes hold real items, and the books always give way to a count. Never ask who moved something. | A thief, a companion or another mod can empty a box at any moment. Theft and withdrawal then need no separate rules. |
| 2026-12-24 | Open the town in the state it keeps returning to, on the night before a payday. The loan repayment of the four-day test exists only in the test. | With that repayment, no robbery in the first three days had any effect. |
| 2026-12-24 | Let the mine earn 20 a day more than its wages. | Without a margin nothing refilled the strongbox. Small losses added up for ever. |
| 2026-12-24 | The guard captain covers a payroll after a late or missing one (from 2026-12-25 on once swords are dear enough) and pays ahead for late swords when the smith cannot afford iron. He gives up on orders beyond four days' worth. | Without him about forty stolen ingots ruined the smith for good. Without the limit, a month of thefts left 150 late swords and five months of repairs. He spends his own finite coin. |
| 2026-12-24 | The branch owes the player last. Whatever is missing beyond its own 1,000 stays unpaid in the account until the mine's profit has made up for it. | Depositing coin and stealing it back built up endless claims, and with them endless free swords. The rule reads holdings and never asks who took the coin. |
| 2026-12-24 | The smith buys iron from the player only while he holds fewer than 20 ingots, and fills up to 20 while the mine delivers. Replaced on 2026-12-25. | Three honest ingots a week closed the mine within half a year. With room for 30, one sword bought and some iron sold every evening closed it within nine days. |
| 2026-12-24 | Let the notice remember the last strike while swords are late, and show what is missing from each box beside it. Withdrawn on 2026-12-25. | Swords stay late for eleven days after a robbery. The smithy named the cause for less than two of them. |
| 2026-12-24 | The branch lends only to a captain who cannot pay for a day's swords. | Loans to the town never went out in play, and a revived town stayed 12 percent short of swords for good. |
| 2026-12-24 | Keep the mine's takings in a real cash box at the smithy from noon until seven. | A second, smaller target. Robbing it for six days leaves the strongbox 90 coins short of a payroll without anyone touching it, and no rule had to change. |
| 2026-12-24 | Let the account pay for a sword. The branch hands the smith the coin from its strongbox. | A large purchase works without carrying the price, and the coin still moves between two real holders. |
| 2026-12-24 | Put the branch into the stone gate between the market and the Gildergreen. | Everybody on the way to Dragonsreach passes it, its wall is wide and flat, and no house has to make room. |
| 2026-12-24 | The strongroom shuts and locks itself after every visit. | The cell never resets, so one picked lock would have left it open for good. |
| 2026-12-24 | Depend on `Skyrim.esm` alone and copy the bank's interior from the local installation while building. | Every official version of the Whiterun records agrees apart from data that belongs to each file. No game data enters the repository. |
| 2026-12-25 | A test loads its own save by letting the player die. | Starting from a save froze the game. After a death Skyrim loads the save it made last without a menu, so one start tests both lives. |
| 2026-12-25 | Let effects spread through real prices, stock and the way people spend their days. The notice that names the cause has to go. | A shortage should be discovered, not read. Late and distant effects are welcome. |
| 2026-12-25 | Light the bank's street door and make its sign readable from the market. | The first person to look for the bank walked through Whiterun on a rainy evening and did not find it. The door was almost black. |
| 2026-12-25 | Keep the bank in the gate for now, and look for a real building whose outside fits its inside. Taking over a stock house is allowed. | The first player looked for a building. A hall behind a door in an arch feels larger inside than outside. |
| 2026-12-25 | Add a pawn trade that grows more predatory as people grow more desperate. | It follows from people with real purses and real belongings. The owner asked for it after seeing a miner sell her pickaxe. |
| 2026-12-25 | Add makers' goods that travel under their name, rare masterworks, a broker with a book of prices, and shares in trading houses to the long plan. | Each follows from holdings, freight and news that already exist by then. No outcome is scripted. |
| 2026-12-25 | Move the bank into Severio Pelagia's house, as a step of its own after the next release. | It is seen from the road, its hall has two counters and room for a vault, staff and a later broker, and the mod has no other use for it. A new stone hall beside the market stairs stays in reserve. |
| 2026-12-25 | Everybody puts something aside: the crew its savings, the mine a pile, the smith iron and ten swords. Wages are earned by the day and paid every fourth morning. | Effects should arrive late. In the first release a sword was late on the third day, and all was over after two weeks. |
| 2026-12-25 | Count the pockets of the crew and the porter like the boxes: coin, food, pickaxes and iron. | People have real purses and real belongings. Then robbing, feeding or killing somebody needs no rule of its own. |
| 2026-12-25 | Prices follow the stock once a day, up by a quarter at most and down by a twentieth. The ordinary barter windows show them through copies of the goods, which exist only while the player talks to a merchant. | No script can change the value of a thing, and a price perk makes everything in a shop dear. |
| 2026-12-25 | Each person knows one link of the chain. No page names a cause that its speaker cannot know, and no sheet names one at all. | A shortage is discovered by asking around. An offline test finds somebody who names the cause on every dear day. |
| 2026-12-25 | The first errand is to carry the miners' wages. Only the coin that reaches the foreman counts. | Help, half of it and betrayal need no script that remembers an outcome. |
| 2026-12-25 | A visitor who does no harm meets the same story in small, because an old family fetches coin of its own. | Everybody can meet the chain once, also somebody who has done nothing wrong. |
| 2026-12-25 | The stock courier brings one letter, and the compass shows bank and mine. Nothing depends on the letter. | The first player did not find the bank. |
| 2026-12-25 | A theft that somebody saw costs half of its value. The coin comes back after a fine or jail. No rule of the town knows about it. | In the stock game an emptied box costs one septim, and a paid fine vanishes. |
| 2026-12-25 | The smith buys iron from strangers only while wages are late or nobody digs. | In good times the mine brings enough, and somebody could sell him his own ingots. |
| 2026-12-25 | The Jarl's steward replaces up to 25 coins a day of what strangers have carried off, and never more than that. New hands replace dead ones, one each payday. | A robbed town could stay dead, and one killed miner kept swords dear for ever. |
| 2026-12-25 | One module assembles the whole mod out of all plans. A form number never moves and is never used twice, and names that a save knows stay as they are. | Package, installer, tests and live sessions have to speak of the same plugin. Saves refer to numbers and names. |
| 2026-12-25 | The bank's staff belongs to marks, and no script names the bank's place on the compass. | The bank will move to another building while games go on. |
| 2026-12-26 | The player's sentences offer only what somebody has told him. | The list of subjects named the cause to people who had asked nobody yet. It was a board in disguise. |
| 2026-12-26 | What is taken from a pocket is not replaced before the next honest coin comes in, and the carrier's fee is paid once for the same coin. | A pickpocket could empty the innkeeper at every full hour and stop the town for good. |
| 2026-12-26 | A page in front of which a script can wait keeps its buttons for ever. A changed page gets a new number and a new property. | A save goes on with the old script in the middle of a visit. It would count buttons that are no longer there. |
| 2026-12-26 | Guests of the inn may gather around the bard while he sings. | It is what citizens of the stock game do, and they are still there to be seen. |
| 2026-12-26 | The bank lives in Severio Pelagia's house, with everything that it did in the arch. The stock room and its street door are taken over, the old furniture is hidden and not deleted, and no battle burns the house. The first rooms stay in the plugin, empty. | Outside and inside fit together now, about 1.9 times as in other houses of the city. Without its first rooms a game that was saved there would have no floor. |
| 2026-12-26 | The house has a new inner door with its own lock, and the stock one is gone. | A save remembers the lock of the stock door, with a key that nobody of the bank has. |
| 2026-12-26 | Whatever a save keeps at its old place has an unseen mark at the new one, and one script fetches it. | Moving is then a matter of the plans. A test compares every place and every property of an old save with a new game. |
| 2026-12-26 | Severio moves to Pelagia Farm and gets a chest and a key there. He keeps the key to his old house, though it fits nothing now. | He loses his house to us, and he should not lose more. Without the mod he lives in that house again and needs the key. He had a bed there as well, but the running game ended twice when somebody saw him lie in it. |
| 2026-12-26 | The strongroom lies in a cellar below the office, behind a locked trapdoor and a locked gate. Nothing in the hall shows it, no page and no person names it. The guard waits longest before the door of the office. | The owner's word: a vault in plain sight behind the tellers asks to be robbed, and a smart bank hides it. Whoever watches the guard may find out. |
| 2026-12-26 | The cellar is a part of the house's own room in the game, 3,000 units further down, and no room of its own. The rooms behind the arch stay closed. | Hours, law, locks and the move of an older save go on as they are, because all of them ask in which room somebody is. The first rooms have windows, a hall and whatever somebody has left there. |
| 2026-12-26 | The strongbox is a plain box again, and stands further behind the bars than a hand reaches. | For a day a script opened it only for somebody in the strongroom. In the running game it then opened for nobody. |
| 2026-12-26 | For as long as Severio is dead, a script looks every hour where he lies. | The battle for the city kills him without asking whether he is dead already, and sends his body home, which may be the bank. The game tells a script of a death only once. |
| 2026-12-26 | Solveig says whose house it was, if somebody asks her. No sum is named. | A citizen's home becomes a bank between two saves. Whoever asks around should find out how. A price would need coin that somebody really has. |
| 2026-12-26 | Make enchanted gear rare with [a plugin of its own](RARE.md), without a script. Gates before 36 stock lists ask three dials at every roll. Plain glass, ebony, daedric and dragon gear stays as it is for now. | Whoever wears something fine should stand out. A dial at 0 gives the stock game back, so a player can decide. Nobody's equipment changes, and nothing that somebody hands out for a quest. Chests at the end of a quest do. |
| 2026-12-26 | The fabric comes before the stories. Prices, wages, work, credit and migration come out of the choices of many holders. No rule names an event or an outcome. | The town of the second release is a clockwork: the same theft four days later ends exactly the same, and nothing moves by itself. The owner wants macro trends that shape one another and cannot be foreseen. |
| 2026-12-26 | Take the joined fabric as the rules of the whole land: [core.py](../fabric/core.py), 240 households in ten towns, whole numbers only. The Papyrus script is written from it line by line and never by hand. | Of five models none was good at everything. The joined one keeps the weight of coin as its root, and 33 of 38 checks of a yardstick that also marks the present town with 13. One text for both languages is the only way to be sure that the game plays what was measured. |
| 2026-12-26 | The land enters the game with a history of five years, and its clock turns a day at seven in the evening. A month that is missing is worked off in the background, and boxes stay shut until then. | A first day with equal purses would need years to become a land. Skyrim has worked off 30 days in 221 seconds without a slower picture. |
| 2026-12-27 | Let merchants of other lands come where a voyage pays them, and take the coin home. | Coin that a player brings in could not leave. Ten million of it kept bread fifty to ninety times as dear for ever. Now it runs off within about five years, and a land short of coin gets some back. No rule asks where coin comes from. |
