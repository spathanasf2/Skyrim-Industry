# Design | The price of a missed payroll

## Player experience

A thief opens a vault full of coin. Carrying capacity forces a choice among leaving money behind, returning for another load and arranging a horse cart with a secure destination. Hours later, a foreman asks for cash to pay miners. The player can see the same shortfall from either side of the counter.

Build toward two or three banking houses. Give each a history, geography, clientele and a reason to trust or rob it. Explore underground strongrooms, elevated vaults, magical defenses and underfunded branches. An owner should be able to secure a site, erect improvements, pay guards and clerks, maintain books and survive the same risks as a rival. Start with a prepared cave or building. Free excavation remains an experiment.

## Agreed direction

- **Wealth occupies space.** Give coin a restrictive carrying cost related to strength or available load. Let equipment, hired help, carts and caches change a player's choices. Test followers, fast travel, magic, large mandatory payments and reward overflow.
- **Trade preserves both sides.** A cash purchase requires the buyer to have the coin locally. The buyer receives the item. A reference price helps negotiation. Willingness to pay can change as local stocks, demand and transport costs change. Barter requires consent and actual assets on both sides.
- **The economy has consequences.** Scarcity reaches suppliers, workers, customers and competitors. Demand must come from funded buyers. A person who never sees the originating event should still encounter its effects. Give the player a way to trace causes through orders, prices, missing stock and dialogue.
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

- A Solitude mint could issue coin only against authorized fiscal shortfalls, limited by metal on hand and production capacity. Decide whether taxes, borrowing, debasement or arrears respond first. Treat bullion and legal coin separately, especially when magic can transform ore.
- Whiterun and Riften could resist dependence on Solitude through direct barter, contracts or graded soul gems. Test what ordinary consumers actually buy, including filled gems consumed by enchanters. Quoting in septims need not require cash settlement.
- Measure the regional purchasing power of a fixed basket alongside wages, stockouts, trade volume and hoarding. Let prices respond to buyers and inventory. Determine whether abstract households and external trade are needed to clear markets.
- Establish custody and test loss before deciding who may lend, what backs credit and who absorbs a default. Keep the loan-book scenario in the [roadmap](ROADMAP.md) as an independent test.

## Decision record

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-23 | Use a single dedicated development checkout, local compute and two Git destinations. | Keep existing workloads independent and support handoffs between coding assistants. |
| 2026-12-23 | Start with a read-only inventory and money-flow census. | A sampled balance cannot establish how much currency leaves or enters play. |
| 2026-12-23 | Require conservation in the first isolated gem trade and keep new issue disabled. | A refresh or accidental duplicate should be detectable before policy or credit complicates the ledger. |
