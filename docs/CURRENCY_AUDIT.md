# Skyrim Industry | Where the septims go

**Vanilla currency baseline and proposed first test · December 23, 2026**

Individual merchants have limited budgets, but repeatable payments and merchant refreshes allow cumulative earnings to exceed any starting cash pool. A useful first measurement is the change in a specific town’s cash and goods between two observations.

## Ten merchant chest records

Each row links a container to its base coin source. The public record index labels these entries as checked against build 1.7.104.0. The [C1 scan](EARLIER.md#reproduce-c1) matched all ten base amounts on the same installed build. Each template counts once. Actual trading balances can reflect personal coins, previous trades, perks and which references are active. The sample does not establish relative regional wealth.

| Area | Chest record | Base coin source | Septims |
| --- | --- | --- | ---: |
| Whiterun Hold | [Warmaiden’s](https://skyrim-db.elderscrolls.top/containers/merchantwhiterunwarmaidensblacksmithchest/) | [VendorGoldBlacksmith](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldblacksmith/) | 1,000 |
| Whiterun Hold | [Arcadia’s Cauldron](https://skyrim-db.elderscrolls.top/containers/merchantwhiterunarcadiascauldronchest/) | [VendorGoldApothecary](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldapothecary/) | 500 |
| Whiterun Hold | [Riverwood Trader](https://skyrim-db.elderscrolls.top/containers/merchantriverwoodtraderchest/) | [VendorGoldMisc](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldmisc/) | 750 |
| Riften | [Madesi](https://skyrim-db.elderscrolls.top/containers/merchantriftengrandplazamadesichest/) | [VendorGoldMisc](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldmisc/) | 750 |
| Riften | [Grelka](https://skyrim-db.elderscrolls.top/containers/merchantriftengrandplazagrelkachest/) | [VendorGoldMisc](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldmisc/) | 750 |
| Riften | [The Pawned Prawn](https://skyrim-db.elderscrolls.top/containers/merchantriftenpawnedprawnchest/) | [VendorGoldMisc](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldmisc/) | 750 |
| Riften | [The Scorched Hammer](https://skyrim-db.elderscrolls.top/containers/merchantriftenscorchedhammerblacksmithchest/) | [VendorGoldBlacksmith](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldblacksmith/) | 1,000 |
| Solitude | [Bits and Pieces](https://skyrim-db.elderscrolls.top/containers/merchantsolitudebitsandpieces/) | [VendorGoldMisc](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldmisc/) | 750 |
| Solitude | [Blacksmith](https://skyrim-db.elderscrolls.top/containers/merchantsolitudeblacksmith/) | [VendorGoldBlacksmith](https://skyrim-db.elderscrolls.top/leveled-items/vendorgoldblacksmith/) | 1,000 |
| Caravan | [Caravan B](https://skyrim-db.elderscrolls.top/containers/merchantcaravanbchest/) | [Gold001 directly](https://skyrim-db.elderscrolls.top/items/gold001/) | 750 |
| **Sample** | **10 templates** | | **8,000** |

The sample includes 2,250 in Whiterun Hold, 3,250 in Riften, 1,750 in Solitude and 750 in a caravan. The caravan is a useful test for an automated census. A scan limited to vendor gold lists misses its directly assigned coins.

### Distinct merchant inventories

The selected profile has **15 vendor-faction links to 10 placed chests**. Warmaiden’s has three links to one inventory. Arcadia’s Cauldron, Riverwood Trader and Bits and Pieces have two each. Each of the ten templates has one placement in this sample. Counting by placement yields the same **8,000 base coins** as counting by template. Adding the two figures would count every coin twice.

The selected container versions come from Update.esm for Riverwood Trader, HearthFires.esm for Caravan B and Skyrim.esm for the other eight. The report separates 20 additional candidate entries involving Investor, Master Trader or blacksmith stock. Nine templates have a conditional gold path. Madesi’s has only fixed gold in the inspected inventory. None of these observations measure what is spendable at a particular moment.

### Riverwood Trader | First live sale

On the stock 1.7.104.0 profile, the player sold Lucan one plain Iron Dagger for **3 septims**. The player's gold rose from 282 to 285 and Lucan's displayed budget fell from 789 to 786. After barter, the player counted 39 on Lucan and 747 in the linked chest. Together they account for the entire display. Adding the display again would double the merchant's observed coins.

The [paired saves](EARLIER.md#iron-dagger-sale) show the chest losing three coins and gaining one dagger. Lucan's saved personal entries showed no change in either. The initial purse and chest were not counted live. The untouched visit had a different personal gold entry, so compare each trade with its own entry save. The result covers one sale before any revisit or refresh.

### Riverwood Trader | A purchase from loose stock

On an independent visit from the same outdoor save, the player bought a plain Iron Dagger for **31 septims**. Player gold fell from 282 to 251 and Lucan's display rose from 790 to 821. The chest gained all 31. The player reported one dagger on Lucan and none in the chest after the purchase.

The [purchase comparison](EARLIER.md#iron-dagger-purchase) found a fourth holding. A loose, shop-owned dagger in the interior changed to deleted as the player gained a dagger. Counting only the player, Lucan and the linked chest would leave one unexplained gain. The sale and purchase occurred on different visits, so the two prices do not describe a resale of the same object. Whether the loose dagger returns with vendor stock remains open.

### Riverwood Trader | Purchase revisits

| Interval from Save 5 | Saved change in chest and purse gold by reentry | Display when opened | Offered daggers | Saved change across opening |
| --- | ---: | ---: | ---: | --- |
| 24 hours | 0 | 821 | 1 | 0 in the tracked gold and dagger adjustments |
| 48 hours, original visit | 0 | 790 | 1 | No post-barter save |
| 48 hours, replay from the same entry | 0 | 790 | 1 | Chest −31, purse and player unchanged |

The [48-hour replay](EARLIER.md#purchase-replay-at-48-hours) narrowed the change to the interval between loading the entry save and saving after barter. The chest's saved gold entry dropped from 781 to 750, matching the 31-septim decline in displayed buying power. Just seven chest entries remained identical, compared with all 43 across the 24-hour opening. The loose shop dagger stayed marked deleted. The one offered dagger does not establish that the loose one returned.

The evidence is consistent with a vendor stock refresh. Loading, elapsed time, dialogue and barter are still possible triggers. The net loss of 31 from the tracked gold adjustments has no observed recipient. Do not treat it as a confirmed transfer or proof of destruction.

### Riverwood Trader | Isolated chest experiment

In the [paired plugin trial](EARLIER.md#live-riverwood-comparison), two disposable profiles started from identical copies of the stock 48-hour entry. With Respawns on, the chest's saved gold fell from 781 to 750 and Lucan displayed 790. With Respawns off, the chest stayed at 781 and Lucan displayed 821. The player and Lucan's personal purse had unchanged saved entries in both runs.

Both menus offered one plain Iron Dagger. Of the 42 original merchandise entries, six matched exactly in the control and seven with Respawns off. The loose dagger stayed deleted. This pair supports retention of the 31-septim receipt on one visit. It leaves the source of replacement stock, future refreshes and the behavior of a depleted till unresolved.

**Correction, read from the game program and not yet seen in play.** [Barter itself triggers the reset](../integration/RIVERWOOD.md#what-the-game-does-when-barter-opens), and the first barter after every launch always does. The purchase and the 24-hour visit shared one game process. The 48-hour visit and both replays each had a new one. The table above therefore cannot separate “two days passed” from “the game was restarted”. The missing 31 were most likely destroyed when the chest was emptied and refilled. That fits the search below, which found no matching gain anywhere.

### Looking for the other side of the 31

The [wider audit](../c2_gold.py) compared signed gold adjustments by the same stable reference ID and plugin groups across each pair. An absent gold row in a decoded inventory means zero saved adjustment. An absent inventory list leaves the holding unknown. The reader excludes generated references because their identities can be reused.

| Comparison | Fixed holdings compared | Increases | Decreases | Net change in comparable rows |
| --- | ---: | ---: | ---: | ---: |
| Save 6 to Save 7, 24-hour barter | 612 | 0 | 0 | 0 |
| Save 5 to Autosave 2, 48-hour entry | 610 | 0 | 0 | 0 |
| Autosave 2 to Save 8, replay | 616 | 0 | 1 | −31 |

The only decrease in the replay occurred in the shop chest. None of the other 615 comparable inventories gained even one coin. Of 10,684 actor and object change records, 10,030 lacked inventory fields at both endpoints. Another 27 could not be decoded on either side, one only decoded after the visit, and ten decoded pairs used generated IDs. The audit cannot rule out unobserved holdings, offsetting transactions within one holding or a reset that replaced a stack.

The [synthetic shop](../merchant_trade.py) demonstrates the intended accounting. A player buys the last loose dagger. Even after 30 days the chest still holds the proceeds. A supplier must own a replacement and receive payment before another dagger appears. The budget displayed at the counter sums the chest and purse without creating another place to spend the same money.

## Ruin urns and loose change

The practical question is whether walking past a row of pots feels like leaving money behind. A template used hundreds of times matters more to that decision than a one-off treasure container.

The scan found **1,323 distinct placement records** for nine Skyrim.esm container templates whose editor IDs start with `TreasRuinsUrn`. This includes references that may be disabled, inaccessible or never visited.

| Gold source in the template | Placements |
| --- | ---: |
| Conditional gold only | 1,060 |
| No gold path found | 263 |
| Fixed gold entry | 0 |

Of the 1,323 references, 135 are grouped under a worldspace and nine start disabled or have an enable parent. These are overlapping filters. A worldspace group cannot identify roadside placement. The figures describe opportunities for a roll, never a measured drop rate.

For example, `TreasRuinsUrnSmall02` points to `LootUrnSmallTreasure30`. Its chance-of-nothing field is 70. The remaining choices include gems, rings and `LootUrnGoldChange`, which lists amounts from 1 to 9. Golden Touch and Imperial Luck each follow separate global-dependent paths. A 30% chance of selecting treasure would therefore overstate the ordinary chance of getting coins.

The broader name and model search found 42 jar or urn candidates, ten with possible gold. This group includes unusual chests and a special 20,000-coin urn. Another urn template has 20 fixed coins plus conditional loot. Changing every matching template would risk touching quest rewards.

For the [stash experiment](DESIGN.md#loose-change-and-hidden-stashes), first observe an actual route. Log how many objects a player opens, how many pay out and the largest share of coin found in a single place. Record perks and repeat visits separately. Leave vanilla loot untouched during the census.

### Proximity to roads in Tamriel

The [read-only screen](../roadside.py) used the same 80-file selection on Skyrim SE 1.7.104.0. It found 1,601 distinct winning references across the broader 42 jar and urn templates. Of these, 1,422 belonged to CELL groups, 102 to other worldspaces and 77 to Tamriel. All 77 had usable coordinates and passed the initial enable checks.

| Maximum distance to a road piece in game units | References | Conditional gold only | Fixed gold entry |
| ---: | ---: | ---: | ---: |
| 512 | 0 | 0 | 0 |
| 1,024 | 1 | 1 | 0 |
| 2,048 | 9 | 9 | 0 |

These are cumulative thresholds chosen for screening. Distances use three-dimensional placement origins. A road piece can extend well beyond its origin. The screen does not measure distance to a traversable path or account for walls, ownership, quests, terrain, perks or accessibility. All nine hits use ruin urn templates. Seven share Labyrinthian as the nearest named map marker in the selection. A ruin beside a road may contain graves that the stash experiment should leave alone. There is no evidence here for a guaranteed 20-coin payout in an ordinary roadside pot.

The reader resolves the world-children group through the source file's master order. Only winning Tamriel placements count. It compares 5,258 usable road pieces from 142 static templates named for chunks, straight sections, curves, transitions or three-way junctions. It excludes 242 potential road pieces that start disabled, have an enable parent or lack a valid location. Signs and generic markers cannot substitute for road pieces. Only 144 usable map markers had editor IDs. Another 191 lacked names and 48 failed the initial filters, so a closer landmark may exist.

For a future spot check, first establish whether the nearest candidate is an ordinary searchable container on a walking route. Skip it for redistribution if it belongs to a grave, a quest, a shop or an existing holding. Keep the vanilla test separate from the synthetic [courier experiment](../stash.py). No objects or loot tables have been changed.

## Where to look for changes

| Mechanism | Evidence from vanilla gameplay or records | What to check in the game |
| --- | --- | --- |
| Trade | The [game manual](https://cdn.akamai.steamstatic.com/steam/apps/72850/manuals/skyrim_gfw_manual-07.pdf?t=1647357402#page=8) shows buyer gold and explains Speech pricing. A [merchant chest and purse](https://gaming.stackexchange.com/questions/145576/do-merchants-ever-run-out-of-items-or-can-they-sell-items-off-their-shelves/145582) can both contribute. | Count each physical source once. Use the barter screen as a cross-check. |
| Restock | Players report [cash and stock replenishment](https://gaming.stackexchange.com/questions/36529/do-shops-npcs-houses-replenish-their-contents-after-an-act-of-thievery) roughly every two days. [Sold inventory can disappear](https://gaming.stackexchange.com/questions/39209/once-something-has-been-sold-to-a-merchant-does-it-disappear). | Test both depleted and overfunded tills. Record changes to coin and goods independently. |
| Perks | [Investor and Master Trader](https://primagames.com/eguides/elder-scrolls-v-skyrim-special-edition-eguide/Training/training-part-1-character-creation/stealth-skills-path-shadow-speech) increase purchasing power. Master Trader advertises an extra 1,000 per merchant. | Compare purse, chest and displayed budget before and after the perk and subsequent refresh. |
| Jobs | [Activity favors](https://primagames.com/eguides/elder-scrolls-v-skyrim-special-edition-eguide/Quests/favors/part-1-activity-favors) pay 5 per firewood, 7 per iron ore and 50 per gold ore. | Follow the employer’s cash and goods. Repeat after exhausting the normal till. |
| Quests | [College book procurement](https://primagames.com/eguides/elder-scrolls-v-skyrim-special-edition-eguide/Quests/the-college-of-winterhold-radiant-quests/valuable-book-procurement) can repeatedly pay 120% of the delivered books’ value. | Identify a matching debit to the College or classify the reward as an unresolved inflow. |
| Loot | A [boss loot list](https://skyrim-db.elderscrolls.top/leveled-items/lootcwsonsgoldboss/) varies the coin amount by level. | Separate first discovery from refill. Test a resetting dungeon and a non-resetting location. |
| Spending | Paying a bounty or buying [Breezehome](https://wiki.eso-ui.com/index.php/Skyrim%3ABreezehome) reduces player cash. Some [trainers retain the fee](https://gaming.stackexchange.com/questions/44223/does-the-trainer-you-use-make-a-difference). | Trace each recipient. [Removal without a destination](https://papyrus.bellcube.dev/skyrimse/script/objectreference/function/removeitem/) can destroy coin. Check for a separate credit before classifying a sink. |

## First test | The same item three days later

1. Record game version, enabled content, location, time, level, Speech and perks. Use one willing merchant and an ordinary item whose starting quantity is known. A plain weapon or iron ore works for this test. Preserve a clean save.
2. Record player cash, merchant purse, associated chest, displayed buying power and counts of the item. Track each distinct reference once. [GetItemCount](https://papyrus.bellcube.dev/skyrimse/script/objectreference/function/getitemcount/) can inspect a known inventory. Avoid creating new inventories just to count them.
3. Branch from that save three ways. Leave the merchant untouched, sell one unit of the chosen item, or buy enough to take the till above its starting amount. Record both sides immediately.
4. Compare the first reopening after 24, 48 and 72 game hours on separate branches. Sample before and after opening barter if possible. Visiting the shop may itself trigger a refresh.
5. Reload an earlier save and repeat. Trace unmatched changes through the installed records and scripts. A missing event alone cannot prove destruction. Repeat with firewood, training and bounty payment.

**Proposed mod test.** Start with 20 player coins, one gem and 750 merchant coins. At an agreed price of 200 the player finishes with 220 and the merchant with 550 plus the gem. With no further activity those holdings should survive 72 hours and a reload. A later sale, shipment, crafting operation or theft must account for any change. If the merchant has only 80, the player can decline or explicitly accept 80 plus goods on hand. Cancellation leaves both parties whole.

## Proposed rules for the pilot

- **Coin and claims.** Count each physical septim once, including cargo, vaults and buried caches. Track deposit claims separately. Report spendable local cash alongside total metal coin.
- **Goods.** Preserve reference values for comparison. Let buyers price actual stock, demand and resale costs. Record consumption, crafting, exports and loss. Give the final buyers a budget so a shop has a reason to purchase the next gem.
- **Boundaries.** Track imports, exports and vanilla payments separately. Recovering buried coin can increase active cash while leaving total coin unchanged.
- **Mint.** Give Solitude a weekly issue limit, bullion inventory and production time. Mint up to the remaining approved shortfall after available cash, receipts and borrowing. Carry excess obligations as unpaid bills. Let [transmuted metal](https://gaming.stackexchange.com/questions/222437/how-do-you-improve-smithing-really-well-without-using-the-iron-dagger-techniqu) sell at a variable bid, with no right to automatic conversion.
- **Regional payment.** Whiterun could accept grain and iron against contracts. Riften could trade filled gems graded by [actual soul strength](https://primagames.com/eguides/elder-scrolls-v-skyrim-special-edition-eguide/Training/inventory/crafting-enchantments). [Recharging consumes ordinary gems](https://gaming.stackexchange.com/questions/35475/how-do-you-recharge-an-enchanted-item). Both regions can still quote prices in septims.
- **Purchasing power.** Track a fixed basket of staples in each hold alongside wages, sales volume, stockouts and unpaid bills. An iron shortage alone tells us little about general prices.

**Daily reconciliation**

> Closing physical coins = opening coins + new issue + imports − exports − retired coins + net unexplained change.

Transfers within the boundary cancel. Report unexplained gains and losses separately, since equal errors can cancel too. Run the first closed test with the mint off and no outside trade. Require zero unexplained changes before testing policy.
