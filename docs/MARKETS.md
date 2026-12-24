# Two markets | The price of a wagon

This offline experiment adds a rival mine and smith to [Payday](PILOT.md). Every quantity and travel time is synthetic. Run from the project root with Python 3.10 or later.

```powershell
python -B markets.py
python -B markets.py --json
python -B -m unittest tests.test_markets -q
```

## Compare six days

Only the normal run starts with an untouched vault. Each other run removes 800. In the unaided run, the local smith misses five swords on day three. Reopening the mine restores current production on day four, leaving the old order overdue.

| Response | Imported iron | Change in player's purse | Rival swords sold | Swords received | Final forge bid |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 0 | 0 | 0 | 30 | 15 |
| Unaided | 0 | 0 | 0 | 25 | 20 |
| Rival smith only | 0 | 0 | 5 | 30 | 20 |
| Carry by pack | 10 | +66 | 0 | 30 | 20 |
| Hire a wagon | 30 | +150 | 0 | 30 | 15 |
| Wagon costs 50 | 0 | 0 | 5 | 30 | 20 |
| Lose the first wagonload | 20 | −50 | 0 | 30 | 20 |

The rival smith buys ten iron, makes five swords, pays the driver and delivers against the previous day's backlog. The buyer pays 250 on day four. The coins stay at the rival's town stall. The rival has only 400 at the mine for new purchases. Each smith can make up to five swords per day. Both the rival and player draw from the same stock of 40 iron. Overdue swords get first call.

## Follow an iron order

1. At 18:00 the forge bids for the gap between its closing inventory and its target of 20. It reserves real cash for the accepted quantity. The player pays for iron at the rival mine and hires the wagon or buys pack supplies. Freight is paid even if the shipment is lost.
2. At 08:00 survivors reach the player's town stall. At noon the forge buys local iron first and then settles its import contract at yesterday's bid. The local sale price depends on the stock already at the forge. The forge recovers the reserved cash for missing units.
3. At 18:00 the player's receipts reach the mine in time for the next purchase. The return load can also be intercepted. The reported profit is the change in the purse at the mine. Purchases reduce it immediately and receipts count only on return.

The first wagon carries ten iron. A bid of 20 against an ask of 13 gives a gross spread of 70. Deduct 24 for a day of committed time, 10 for freight and 10 for risk. The expected margin is 26. Only the freight goes to another holding. Time and risk are estimates used to decide whether to take the job. A margin of zero qualifies. At a freight charge of 37 the same run falls one coin short and stays home.

As iron leaves the pit, the next asks rise to 14, 15 and 16. Three successful loads restore the forge's buffer and its bid falls to 15. A pack carries just five iron and costs two per trip. After two loads a further trip falls one coin short. The buyer gets all the swords but the forge stays short of iron.

## Replay a loss

```python
from markets import TwoMarkets

trial = TwoMarkets(theft=800)
trial.advance_to(24)
earlier = trial.to_json()
trial.raid("iron:1", "ambush", 10)
trial = TwoMarkets.from_json(trial.to_json())
trial.advance_to(144)
assert trial.report()["player_profit"] == -50
assert not trial.raid("iron:1", "ambush", 10)

safe = TwoMarkets.from_json(earlier)
safe.advance_to(144)
assert safe.report()["player_profit"] == 150
```

Shipment IDs use the departure day, as in `iron:1`, `return:1` and `sword:3`. The saved policy and timed raids reproduce the journal. The experiment runs for 30 days and accepts no new loads on the last evening. Prices, standing orders and route capacity are trial assumptions. The second mine starts with a finite stockpile and has no extraction schedule.

## Speculate on a shortage

Run `python -B speculation.py` and `python -B -m unittest tests.test_speculation -q`. A separate synthetic trial buys ten iron for 130 at hour zero, pays 25 for a one-off wagon and picks a sale hour in advance. The forge reserves no money. It will buy only what it can afford and hold up to 30 iron. Unsold iron stays in the player's town stall.

Selling at arrival, hour 14, loses five coins at a bid of 15. After the first shift consumes iron at hour 18, the bid reaches 20 and a sale earns 45. Waiting until hour 42 earns the same amount if the shortage lasts. If another courier sells 20 iron to the forge at noon on day two, the bid falls to 15 and the same wait loses five. Each result includes the six-hour return trip for the proceeds.

## Inspect a stockpile after reopening

```powershell
python -B -c "from markets import TwoMarkets; run = TwoMarkets(halt_days=range(1, 9)); run.advance_to(720); r = run.report(); print(r['market_holdings']['mine'], r['buyer_swords'], r['backlog'])"
python -B -m unittest tests.test_markets tests.test_speculation -q
```

An eight-day delivery stoppage leaves 80 iron at the local mine. Once the road reopens, the mine adds ten each paid day and delivers at most ten. The stockpile stays at 80 through day 30, while the buyer receives 140 swords and still needs ten. The rival smith has 250 in sales at the town stall and 230 left at the pit. Those are separate purses.

`market_holdings` lists physical inventories at the businesses, staging areas and carriers. The bank accounts are reported separately. For a spot load, `Speculation.report()` also gives `spot_status` and the quantity still at the stall. A full forge can refuse a load that then remains unsold all month. The last possible spot sale is at hour 714, allowing receipts to arrive at hour 720. The tests check that stolen goods, unsold goods and cash still in transit remain in their respective holdings across reloads.
