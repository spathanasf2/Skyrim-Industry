# Rival banks and the player's cave

These offline trials use 1,440 synthetic coins, two existing houses and an unused cave. All fees, loyalties, guard limits and loan terms are invented. The commercial experiment runs separately from the [custody counter](PILOT.md#try-separate-saves-at-the-counter) and Payday.

```powershell
python -B banking.py
python -B banking.py --json
python -B -m unittest tests.test_banking -q
```

## Move a deposit

Each merchant takes direct payment from its local bank. The seller hands over one item and receives the price from that vault in the same posting. A deposit in the other town cannot pay the bill.

| House | Opening reserves | Fee to send | Travel hours | One-coin discount | Guarded coins | Local order |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| Bridge | 90 | 2 | 12 | Mine | 15 | Timber for 190 |
| Citadel | 160 | 6 | 6 | Caravan | 60 | Sword for 195 |
| Cave after setup | 80 | 4 | 8 | Player | 20 | No shop |

Bridge debits the player's 200 claim, keeps 2 in its vault and loads 198 onto its wagon. The player owns this cargo and bears any loss. Neither bank can spend it en route. The Citadel credits only what arrives. A loss of three still leaves exactly enough for the sword. A loss of four leaves the player one coin short. The bandit keeps the four.

In the opposite direction, 194 reaches Bridge in six hours and buys the timber with four left over. Each house has a single wagon carrying at most 500 coins. A vault raid can take only the balance above the guarded amount. An attack leaves customer claims intact.

## Run the cave

The player contributes 100. A builder receives 10 to prepare the cave. A guard and clerk receive 5 each. The first 24 hours are covered and the vault holds 80. The mine deposits 400. A forge borrows 300 and returns 330 at hour six, spending its opening 30 on interest. Each loan charges 10% rounded up to whole coins, recognized on repayment. The cave has now earned 10 after costs.

The bank lends the mill another 300. The vault holds 210 when the mine asks for 400. The loan is still worth 300 on the books, so the bank has 110 in equity. It cannot meet the withdrawal. At hour twelve the trial compares four decisions.

| Decision | Mine receives | Vault | Principal | Claims | Equity | Profit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wait | 0 | 210 | 300 | 400 | 110 | 10 |
| Recall the loan for 330 | 400 | 140 | 0 | 0 | 140 | 40 |
| Add 190 of the player's cash | 400 | 0 | 300 | 0 | 300 | 10 |
| Write off the mill loan | 0 | 210 | 0 | 400 | −190 | −290 |

In the last branch the mill pays its whole 360 purse to its crew and misses the call. This trial allows a full write-off only for an empty borrower purse. Accrued interest, collateral, partial collections and a bankruptcy process are outside scope.

Recapitalization leaves no spare cash for the next wage bill. Each day costs 10. If the bank cannot pay in full, the staff leave. Deposits, lending and new remittances stop. The owner personally accepts loan repayments and handles emergency withdrawals subject to the same cash and claim checks. A sufficient capital contribution hires staff again.

## Fork a delivery

Use Python from the project root. Each decision ID preserves its terms and result, including refusals and cancellations. A later request needs a fresh ID. A cancelled request still needs the correct arguments, recognized parties and positive whole amounts. Malformed requests leave the ID available. Loading rebuilds both physical transfers and separate commercial books, then checks them against the saved journal and statement. This detects inconsistent records. It does not authenticate the save.

```python
from banking import Banking

trial = Banking()
trial.decide("in", "deposit", "bridge", "player", 200)
trial.decide("east", "send", "bridge", "citadel", "player", 200)
trial.advance_to(3)
earlier = trial.to_json()
trial.decide("ambush", "loss", "east", 4)
trial.advance_to(12)
assert trial.decide("order", "buy", "citadel", "player") == "account_short"

safe = Banking.from_json(earlier)
safe.advance_to(12)
assert safe.decide("order", "buy", "citadel", "player") == "bought"
assert safe.report()["physical_coin"] == trial.report()["physical_coin"] == 1440
```

## Share the clock with another trade

An enclosing simulation can add distinct opening holdings with `Banking(extra_stock={"quarry": {"stone": 9}, "cart": {}, "buyer": {}})`. Use its `ledger` for external freight and `advance_to(hour)` for **all** clock changes. Arrivals settle in due-hour and shipment-ID order before wages. Only bank remittances appear in the bank statement and create deposit claims. A remittance already on the road still earns credit for the surviving cargo if the cave loses its staff before arrival.

Give all shipments distinct IDs. Keep outside postings clear of the bank vaults, bank wagons and event prefixes `bank:`, `loss:`, `shift:` and `shipment:`. Standalone bank saves preserve the extra opening stock. Once another simulation makes its own postings, it must also replay those decisions on reload. The standalone loader rejects a journal that it cannot reproduce.
