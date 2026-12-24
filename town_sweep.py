"""Deterministic boundary trials on the shared bank, payroll and freight clock."""

from collections import Counter
import json

from payday import BUFFER, DAYS, IRON_LOAD, PRICE, SWORDS
from town import ACTIONS, ROUTES, WAGES, Town


# (Mill loan, response hour, attempted vault theft, remittance loss, halt length).
# None means the full net load. Pair each row with every response and route.
BOUNDARIES = (
    (0, 6, 0, 0, 0), (110, 7, 0, 0, 0), (111, 8, 0, 0, 0),
    (280, 22, 0, 15, 0), (280, 22, 0, 16, 0), (280, 22, 0, None, 0),
    (300, 55, 0, 1, 0), (300, 56, 0, 0, 0), (300, 57, 0, 0, 0),
    (300, 57, 0, 0, 8), (300, 7, 0, 0, 30), (510, 6, 0, None, 3),
    (0, 23, 110, 0, 1), (0, 24, 111, 1, 5), (0, 25, 510, 0, 8),
    (280, 20, 0, 0, 3), (280, 26, 0, 0, 0), (509, 708, 1, 0, 29),
)


def scenarios():
    for action in ACTIONS:
        for route in ROUTES:
            wagon = route in ("wagon", "owned")
            for i, (loan, hour, theft, loss, halt) in enumerate(BOUNDARIES):
                load = {"bridge": 198, "citadel": 195}.get(action, 0)
                yield dict(loan=loan, hour=hour, theft=theft, action=action, route=route,
                           loss=load if loss is None else min(loss, load),
                           halt_days=tuple(range(1, halt + 1)), service=(0, 40, 400)[i % 3],
                           advance=i % 2 == 0, logs=(8, 0, 3, 2)[i % 4], expand=i % 3 != 0,
                           war=i in (11, 14, 15), escort=wagon and i % 2 == 0,
                           cover=wagon and i % 3 != 0)


def inspect_month(book, row, options):
    """Cross-check the report against holdings and the actual sales that funded payroll."""
    def check(condition, rule):
        if not condition:
            raise ValueError(f"{rule} failed for {options}")

    check(row["hour"] == book.hour == DAYS * 24 and len(row["daily"]) == DAYS, "clock")
    check(row["physical_coin"] == book.total() == 10840, "coin")
    check(row["physical_iron"] == book.total("iron") + 2 * book.total("sword") == 432, "iron")
    check(row["board_equivalents"] == book.total("plank") + 2 * book.total("log")
          == 2 * options["logs"] and book.total("wagon") == 1, "timber and wagon")
    check(book.total_claims == book.total_loans == 0, "duplicate bank book")
    for name, bank in row["banks"].items():
        check(bank["cash"] == book.balance(name)
              and bank["claims"] == sum(bank["accounts"].values())
              and bank["principal"] == sum(bank["loans"].values())
              and bank["cash"] + bank["principal"] - bank["claims"]
              == bank["equity"] == bank["capital"] + bank["profit"], name)

    cave = row["banks"]["cave"]
    check((row["cash"], row["claims"], row["loans"], row["equity"]) ==
          (cave["cash"], cave["claims"], cave["principal"], cave["equity"]), "cave summary")
    relief = row["remittances"].get("relief")
    check(bool(relief) == (row["response"] == "sent"), "remittance decision")
    if relief:
        check(relief["credited"] + relief["lost"] + relief["fee"] == 200
              and relief["in_transit"] == 0 and relief["arrived"]
              and book.event("shipment:arrival:relief")["hour"] == relief["due"]
              and relief["lost"] == options["loss"]
              and cave["accounts"].get("caravan", 0) == relief["credited"], "relief claim")
    check(row["bandit"] == book.balance("bandit") == cave["stolen"]
          + (relief["lost"] if relief else 0), "cash loss")
    check(all(t.arrived for t in book.shipments.values()) and
          row["escrow"] == row["returning_coin"] == book.balance("route_fees") == 0, "open freight")
    check(row["paid"] + row["reserve"] == 200 + row["premiums"]
          and row["paid"] + row["unpaid"] == row["assessed"], "insurance")

    days = row["daily"]
    wages = WAGES * sum(d["paid"] and not d["prepaid"] for d in days)
    check(row["mine_wages"] == book.balance("miners") == wages, "wages")
    sales = advanced = repaid = backlog = 0
    for day, d in enumerate(days, 1):
        sale = book.event(f"payday:mine:{day}")
        receipts = sale["transfers"][1][3] if sale else 0
        sales += receipts
        advanced += d.get("advanced", 0)
        repaid += min(receipts, advanced - repaid)
        check(d["advance_due"] == advanced - repaid, f"advance day {day}")
        backlog += d["ordered"] - d["sold"] - d.get("rival_sold", 0)
        check(d["backlog"] == backlog >= 0, f"backlog day {day}")
    check(0 <= advanced == row["advanced"] <= WAGES and repaid == row["repaid"]
          and row["advance_due"] == advanced - repaid, "advance")
    check(row["mine_claim"] == cave["accounts"].get("mine", 0)
          and row["mine_claim"] + book.balance("mine") + wages + cave["fees"]
          == WAGES + sales + row["advance_due"], "mine receipts")
    delivered = sum(d["delivered"] for d in days)
    check(row["crew_paid_days"] == sum(d["paid"] for d in days)
          and delivered + book.balance("mine", "iron") == IRON_LOAD * row["crew_paid_days"],
          "mine stock")
    check(BUFFER + delivered + row["imports"]
          == 2 * sum(d["made"] for d in days) + book.balance("forge", "iron"), "forge stock")
    swords = book.balance("buyer", "sword")
    check(row["buyer_swords"] == swords == sum(d["sold"] for d in days) + row["rival_sold"]
          and swords + row["backlog"] == sum(d["ordered"] for d in days) == DAYS * SWORDS
          and book.balance("buyer") + PRICE * swords == 8000, "buyer orders")


def sweep():
    stats = Counter()
    for i, options in enumerate(scenarios()):
        run = Town(**options)
        # Two interruptions per response/route pair, including remittances and wage advances.
        resumed = None
        if i % len(BOUNDARIES) in (4, 8):
            run.advance_to(24)
            if "iron:1" in run.ledger.shipments:
                run.raid("iron:1", "pass", 10)
                stats["attacks"] += 1
            resumed = Town.from_json(run.to_json())
            for hour in (28, 32, 57, 104, 108, 719, 720):
                resumed.advance_to(hour)
                if hour == 104:
                    resumed = Town.from_json(resumed.to_json())
            stats["replays"] += 1
        run.advance_to(DAYS * 24)
        row = run.report()
        inspect_month(run.ledger, row, options)
        if resumed and (run.to_json() != resumed.to_json() or row != resumed.report()):
            raise ValueError(f"replay mismatch for {options}")
        stats["months"] += 1
        stats["remittances"] += int(bool(row["remittances"]))
        stats["advances"] += int(row["advanced"] > 0)
        stats["unrepaid"] += int(row["advance_due"] > 0)
        stats["backlogged"] += int(row["backlog"] > 0)
    return dict(evidence_type="synthetic", **stats)


if __name__ == "__main__":
    print(json.dumps(sweep(), indent=2, sort_keys=True))
