# Payday in Whiterun

These are synthetic experiments with a shared clock and ledger. No plugin, installation, ordinary save, game asset or network access is required. All quantities and timings are provisional. The [live census](EARLIER.md#purchase-revisit-at-48-hours) remains a separate investigation.

## A one-minute trial

Run `python -B pilot.py --html build/Payday.html` and open the resulting local file. The report starts on day three after two trips to the vault. Each choice selects a complete simulation, including the first two days. Click any bar to view that day’s opening cash, deliveries, bid, backlog and transfers.

1. Pick **Withdraw 800 legally**. Compare day three’s output and bank equity with the theft.
2. Reset and pick **Sell 20 iron on day 3**. Look at the order and the mine’s pay status. Try the same delivery on day five.
3. Compare the three cash returns after the two-trip theft. One arrives at the deadline, one loses a coin and one arrives at 09:00. Expand the transfers to see the exact movements.

The command `python -B pilot.py` prints the headline comparisons. Use `--json` for all 27 combinations and the roadside trial. The interactive report embeds the Python results. It needs no server and writes no saves.

## The trading month

The bank opens with 1,200 in cash and 4,800 in loans. It owes depositors 5,000, including 2,000 to the mine. Equity starts at 1,000. The borrower holds 600, the rescue depositor 200, the smith 400 and the guard buyer 8,000. The closed system holds **10,400 physical coins**. Counting deposits again would overstate that total.

| Time | Rule | Visible consequence |
| --- | --- | --- |
| 07:00 on day 4 | The borrower repays up to 600 from available cash and reduces principal. | With no payment the mine can stay closed beyond day 4. |
| 08:00 | At the start of each four-day block the mine deposits last block’s sales receipts. It draws 600 for the crew once, retrying daily if needed. A late payment funds the remaining shifts in that block. | The mine can have a large deposit and still miss payroll. A notice reports whether the branch lacks cash or the mine lacks funds. |
| After pay | A paid shift moves at most 10 iron from a seam of 320 into the mine. | A road closure leaves the ore with its owner. |
| Noon | The smith offers 15 per iron, or 20 below a reserve of 20. The mine offers up to 10. A courier can sell up to 20 more on a chosen day. | Both sellers draw on real inventory. The smith pays for whole units it can afford. |
| 18:00 | The buyer orders up to five swords at 50 each. The forge consumes two iron apiece and can make five per day. The buyer pays for filled orders. | The closing bid reflects remaining stock. Missed orders persist because normal demand already takes the full output. |

Arrivals due at a scheduled hour settle first. The forge starts with 20 iron. Together with the courier’s 20 and the seam, the total of raw iron plus twice the sword count is always 360. The simulation ends after day 30. Long-term resource renewal, competing suppliers and new credit are outside this trial.

## Interventions to compare

| Choice | First paid shift | Swords made on days 1–4 | Delivered by day 30 | Final iron / bid |
| --- | --- | --- | --- | --- |
| No disruption or one 400 theft | Day 1 | 5, 5, 5, 5 | 150 | 20 / 15 |
| Take 800 or legally withdraw 800 | Day 4 | 5, 5, 0, 5 | 145 | 0 / 20 |
| Take 800 and deposit 200 before payroll | Day 1 | 5, 5, 5, 5 | 150 | 20 / 15 |
| Take 800 and recover 200 by day 3 at 08:00 | Day 3 | 5, 5, 5, 5 | 150 | 0 / 20 |
| Lose one of those coins or arrive one hour late | Day 4 | 5, 5, 0, 5 | 145 | 0 / 20 |
| Take 800 and sell 20 replacement iron on day 3 | Day 4 | 5, 5, 5, 5 | 150 | 10 / 20 |
| Delay that iron until day 5 | Day 4 | 5, 5, 0, 5 | 145 | 20 / 15 |
| Suspend mine deliveries for three days | Day 1 | 5, 5, 0, 5 | 145 | 0 / 20 |

**Liquidity and loss.** Theft leaves equity at 200. A legal 800 withdrawal leaves equity at 1,000 and reduces the private depositor’s claim from 3,000 to 2,200. Both leave the same cash for wages and produce identical downstream deliveries. A new deposit adds a matching liability. Returning stolen money restores equity to the extent recovered.

**Risk and carrying.** In this test the guard is away from hour 1 up to hour 5. On foot, 100 units of capacity minus 60 of gear at 10 coins per unit leaves space for 400. Each return trip takes two hours. The hired wagon takes up to 800 gross and six hours. Its driver receives 10 at departure. Intercepting 200 from an 800 shipment leaves 590 in transit. Each portion remains in a named holding. The guard is represented by a time window. The wagon and the pack are logical cargo holdings.

**Limits of the comparison.** A long wait, daily steps and irregular clock advances with reloads give the same results for the same decisions. This exercises the model clock. Live fast travel, cell changes, guard behavior, menus, save attachment, other mods and load order still need an engine adapter and playtesting. The personal stash in the carrying experiment is an explicit destination. A real game needs rules for nearby storage, companions, horses and mandatory rewards.

## Try separate saves at the counter

The [custody counter](../counter.py) has its own fully backed accounts and no commercial loan book. Run from the repository root in PowerShell with Python 3.10 or later. The following creates fresh local JSON slots under the ignored build directory. Each command starts a separate process.

```powershell
$slots = New-Item -ItemType Directory -Path ("build/counter-" + [guid]::NewGuid()) -Force
python -B counter.py new "$slots/start.json"
python -B counter.py deposit "$slots/start.json" "$slots/paid.json" in-1 100
python -B counter.py advance "$slots/paid.json" "$slots/later.json" 72
python -B counter.py withdraw "$slots/later.json" "$slots/cash.json" out-1 100
python -B counter.py withdraw "$slots/cash.json" "$slots/retry.json" out-1 100
python -B counter.py show "$slots/paid.json"
python -B counter.py buy-sword "$slots/paid.json" "$slots/purchase.json" buy-1 100
```

The second withdrawal reports a replay. The earlier paid slot still has a 100 claim. Buying from that slot pays the smith once, delivers the sword, and spends the claim without filling the player’s purse. Reusing an output path is refused.

## Roadside search

Run `python -B stash.py`. On a route with twelve pots, two incidental singles and a mill courier carrying 18, compare scattered coins with a purse hidden behind a fallen wall. The clue recovers 18 of 20 in one search. Opening everything adds two coins and twelve searches. Walking, reading and opening times are assumed. Reloading after 720 hours yields no new money without an actual restock. Placement, accessibility and perk effects remain [open in-game questions](DESIGN.md#loose-change-and-hidden-stashes).
