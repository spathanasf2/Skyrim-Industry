# Keeping the mine open

This is a synthetic 30-day experiment. It puts the [owner's bank](BANKING.md), [mine and forge](PILOT.md), [rival sellers](MARKETS.md) and [freight](CORRIDOR.md) on the same clock. No Skyrim assets, plugins or saves are involved.

```powershell
python -B town_trial.py
python -B town.py
python -B town.py --json
python -B town_sweep.py
python -B -m unittest tests.test_town -q
```

Open `build/Town.html` in a browser. Seven decisions each compare two months under four market settings. Change the day to follow the cause through each business. Changing the market preserves the day. Changing the decision picks its most informative day and market. The page contains all 56 forecasts and works offline.

Try **Cheap iron** with a hired wagon. Incoming iron replenishes the smith's stock by the end of day three. The local mine sells ten iron for 150 instead of 200 on day four. At the next payday its claim is only 350. Left alone, it misses the shift and the buyer eventually receives just 40 swords. A 50 advance makes the difference between 40 and 150. Switch to **Local forge only** and both sides deliver 150 without an advance.

The sweep separately checks 432 months. It pairs 18 boundary conditions with six responses and four markets. It compares actual inventory, wage and sales postings with claims, withdrawals, remittances, repayments and buyer orders. A subset compares interrupted reloads with continuous play. The cases deliberately target failures and cannot estimate their frequency in normal play.

## The missing shift

The mine needs 400 at the start of each four-day block. It tries again each morning after a refusal. Even if it pays late, it must pay the full amount to work the remaining days in that block. The forge starts with enough iron for two days. It can make at most five swords a day, and the buyer places five new orders each day.

Recall a 300 loan by 08:00 on day three. The mill returns 330 before the shift. The mine earns 200 each on days three and four, just enough for the next payroll. The smith supplies all 150 swords.

Wait one hour longer. The crew misses day three. On day four the mine can still use its original 400 deposit, but the single iron sale earns just 200. On day five the branch has 300 and the mine can claim only 200. The mine needs another 200 in earnings. The bank alone cannot fix that by filling its vault.

The player can advance that 200 from a personal purse and accept repayment only from new iron sales. Here the first sale clears it at noon. If deliveries stop, the debt stays open. The smith still owes five swords for the missed day.

| Decision with local supply | First paid day | Buyer receives | Overdue | Branch equity at hour 720 |
| --- | ---: | ---: | ---: | ---: |
| Lend 110 and leave it out | 1 | 150 | 0 | 110 |
| Lend 111 and leave it out | None | 10 | 140 | −190 |
| Lend 300, recall at hour 7 | 1 | 150 | 0 | −160 |
| Same with a service fee of 40 | 1 | 150 | 0 | 120 |
| Recall at hour 57 | 4 | 15 | 135 | −160 |
| Recall at hour 57 and advance wages once | 4 | 145 | 5 | −160 |
| Lend 280, dispatch from Citadel at hour 22, lose 15 | 2 | 150 | 0 | 100 |
| Same dispatch, lose 16 | None | 10 | 140 | −190 |

## Where the money goes

- Physical stock starts at 10,840 coins and 432 iron equivalents including swords. A cave owner subscribes 100 out of 500. The builder gets 10 and the first staff shift costs 10. The mine deposits its existing 400. A forge loan of 300 returns 330 at hour six, leaving 510 to fund the mill or pay depositors. The forge also has its operating stock from the market trial. The original standalone Payday trial keeps its separate 600 payroll and automatic loan recovery.
- A second loan, an optional attempted theft and a chosen owner response occur in that order, starting at hour six. Recall depends on the mill's actual purse, which also pays loggers. In the default case the mill spends its remaining cash on workers before the write-off. A capital injection reserves the next staff bill if it falls before the next morning shift. Only available player cash can be used.
- Relief sends the caravan's 200 from Bridge or Citadel. Loyalty leaves 195 on the faster wagon or 198 on the slower one. The bandit keeps any loss. The caravan gets a deposit for the surviving coins. This improves cash on hand without increasing the cave's equity.
- Arrivals settle before staff bills, followed by the response and then the shift at 08:00. The mine deposits on-site receipts at the next block boundary if the branch has staff. A one-time advance may cover missing receipts only when the remaining claim is drawable. The forge buys local iron at noon before settling imports. Daily reports close at 18:00. The month ends at hour 720 and includes the next staff prepayment if affordable.
- Staff cost 10 every 24 hours. An unpaid branch can redeem claims and collect loans through the owner, but cannot accept fresh deposits. The mine can pay from cash kept on site. This explains how a 110 loan can sustain production after staff leave. Negative equity by itself does not close a staffed branch in this experiment.
- An optional cash fee comes out of on-site receipts only if the mine can still reserve the entire next payroll. With early recall, seven payments of 40 shift 280 of value from the mine to the bank. The fee, calendar, loan rates and advance terms are balance experiments. No policy has been chosen for the game.

## Replay a decision

```python
from town import Town

run = Town(action="recall", hour=57, advance=True)
run.advance_to(104)
assert run.report()["advance_due"] == 200
resumed = Town.from_json(run.to_json())
resumed.advance_to(108)
assert resumed.report()["advance_due"] == 0
resumed.advance_to(720)
assert resumed.report()["backlog"] == 5
```

Use the constructor for bank decisions. Use `raid` for an in-flight trade shipment and `loss` for the bank remittance. The loader rebuilds decisions, claims, sales, wages and any outstanding advance, then compares the resulting journal with the saved one. Editing the bank separately is outside that replay contract.
