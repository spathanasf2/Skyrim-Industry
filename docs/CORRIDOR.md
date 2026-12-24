# Freight, insurance and timber

These synthetic experiments extend the [two-market model](MARKETS.md) with a player wagon, real transport costs, limited insurance funds and a second production chain. They use the same 30-day clock, commodity stocks and buyer as the iron trade. They do not change the game.

```powershell
python -B corridor.py
python -B corridor.py --json
python -B workshop.py
python -B stress.py
```

Open `build/Industry.html` locally and choose **Cargo risk**. Target ten iron on the first trip. Compare the three insurance choices, then hire an escort. The side-by-side numbers below use separate runs. Quotes account for fees, so two policies can change which later trips are worthwhile.

## Who bears a loss?

A hired wagon costs ten per outbound trip. Buying a wagon transfers 40 to the cartwright and the wagon to the player. Each trip after the first requires two planks purchased from the mill at three each. A guard costs seven per departure and protects five units on that run. Additional attacks cannot strip those same guarded units.

A policy costs one coin per unit of iron input. It covers the input purchase price. The insurer assesses missing goods at arrival, pays from its own reserves in order of purchase, then keeps any unpaid claims outstanding. Later premiums can fund earlier losses. Insurance leaves stolen cargo in the raiders’ inventory.

| First ten iron targeted | Iron stolen | Indemnity paid by day 30 | Still owed | Player’s purse change |
| --- | ---: | ---: | ---: | ---: |
| Hired wagon, uncovered | 10 | 0 | 0 | −50 |
| Hired wagon with guards | 5 | 0 | 0 | −4 |
| Cover with 200 opening reserves | 10 | 130 | 0 | +20 |
| Cover with 10 opening reserves | 10 | 30 | 100 | −80 |

In the separate underwriting trial, the player capitalizes the insurer with 200 and covers five rival swords. A safe trip earns ten in premiums. Losing the cargo costs 160 in indemnity. Across personal cash and the reserve after outstanding claims, the player gained 20 in the safe run and lost 140 in the disrupted run. These figures include trading and the wagon purchase. They assign no resale value to the wagon.

## From trees to orders

The mill pays three per log to the logging crew. It can cut two logs a day, each yielding two planks. Planks move to the running gear or mine gallery and stay there. The regional pit pays for six supports plus 20 in builder wages, then pays one per additional iron mined. A finite seam holds 30. A separate wartime buyer can spend up to 400 at 20 per iron before the evening export decisions.

For the **Timber & war** trial the player buys a wagon, the rival pit starts with 20 iron and local shipments stop for five days. The military intervention and timber supply operate on the same inventories as ordinary trade.

| Decision | New iron | Iron imported | Military purchases | Guard orders filled |
| --- | ---: | ---: | ---: | ---: |
| Eight logs, no expansion | 0 | 20 | 0 | 135 of 150 |
| No logs, expansion requested | 0 | 10 | 0 | 135 of 150 |
| Eight logs, build supports | 30 | 50 | 0 | 150 of 150 |
| Eight logs, build during mobilization | 30 | 30 | 20 | 140 of 150 |

These are one-route experiments. The regions are logical markets. Actual wagon paths, escort behavior, buildings, additional holds, renewable forestry and live player interactions remain open. Attacks are controlled inputs. The examples give no estimate of real-world probabilities or intended game balance.

## Reproducible stress checks

The default sweep compares all 1,201 possible draws on the pilot vault under theft and legal withdrawal. It runs 394 bank transfers covering each possible loss on the two routes. It checks loans of 0 through 510 under four responses with and without a deterministic attempted theft. It also runs 128 seeded trading months, each with a long wait and a second replay using uneven steps and a reload. The latter pair counts as one scenario. The suite checks balances, production, obligations, finite supplies, delivery completion and exact replay agreement.

The seed is 8501. The sample deliberately includes interruptions and thin reserves. The fraction of scenarios ending with an unpaid claim or unfinished order is a diagnostic for this sample only.
