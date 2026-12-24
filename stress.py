"""Reproducible boundary sweeps and independent synthetic clock comparisons."""

import argparse
from collections import Counter
import json
from random import Random

from banking import HOUSES, RECOVERIES, owner_run, rival_run
from corridor import Corridor
from payday import DAYS, Payday


def require(condition, scenario, rule):
    # Keep checks active under python -O as well as normal execution.
    if not condition:
        raise ValueError(f"{scenario} failed: {rule}")


def inspect_books(row, scenario):
    require(row["physical_coin"] == 1440, scenario, "coin supply")
    for name, bank in row["banks"].items():
        require(bank["cash"] + sum(bank["loans"].values()) - sum(bank["accounts"].values())
                == bank["equity"] == bank["capital"] + bank["profit"], scenario, name)
        require(min(bank["cash"], *bank["accounts"].values(), *bank["loans"].values(), 0) >= 0,
                scenario, "negative holding")


def check_banks():
    stats = Counter()
    for source in ("bridge", "citadel"):
        for loss in range(201 - HOUSES[source].fee):
            scenario = f"{source} loss {loss}"
            row = rival_run(source, lost=loss)
            inspect_books(row, scenario)
            trip = row["shipments"]["order"]
            require(trip["credited"] + loss + trip["fee"] == 200, scenario, "shipment")
            payable = trip["credited"] >= row["price"]
            require(row["early"] == "account_short" and payable == (row["sale"] == "bought")
                    and row["seller_paid"] == row["price"] * payable, scenario, "payment")
            stats["remittances"] += 1
            stats["orders_filled"] += int(payable)

    for loan in range(511):
        for recovery in RECOVERIES:
            # One complete sweep without crime, one with a repeatable range of loss attempts.
            for attempt in (0, 1 + (loan * 173) % 510):
                scenario = f"loan {loan} {recovery} raid {attempt}"
                row = owner_run(loan=loan, recovery=recovery, theft=attempt)
                inspect_books(row, scenario)
                theft = min(attempt, max(0, 510 - loan - 20))
                cash = 510 - loan - theft
                require(row["at_counter"]["cash"] == cash and row["bandit"] == theft,
                        scenario, "opening exposure")
                require((row["first"] == "withdrawn") == (cash >= 400), scenario, "first draw")
                available = cash
                if recovery == "capital":
                    available = max(cash, 400)
                if recovery == "recall":
                    available += loan + (loan + 9) // 10
                require(row["mine_paid"] == (400 if available >= 400 else 0), scenario, "recovery")
                require(row["banks"]["cave"]["claims"] + row["mine_paid"] == 400,
                        scenario, "unpaid mine claim")
                stats["owner_decisions"] += 1
                stats["missed_initially"] += int(cash < 400)
                stats["paid_after_rescue"] += int(cash < 400 and available >= 400)
    return dict(stats)


def check_paydays():
    """Every possible initial vault draw, by two different causes."""
    funded = 0
    for draw in range(1201):
        theft, withdrawal = Payday(theft=draw), Payday(withdrawal=draw)
        for run in (theft, withdrawal):
            run.advance_to(96)
            book = run.ledger
            require(book.total() == 10400 and book.total("iron") + 2 * book.total("sword") == 360,
                    draw, "four-day supply")
        a, b = theft.report(), withdrawal.report()
        require(a["daily"] == b["daily"], draw, "production depends on cause")
        require((a["equity"], b["equity"]) == (1000 - draw, 1000), draw, "equity")
        require(a["first_paid_shift"] == (1 if draw <= 600 else 4), draw, "payroll threshold")
        funded += int(a["first_paid_shift"] == 1)
    return dict(pairs=1201, paid_day_one=funded, delayed=1201-funded)


def check_months(count=128, seed=8501):
    """Same decisions under a single long wait and uneven steps with an in-transit reload."""
    rng = Random(seed)
    stats = Counter()
    for i in range(count):
        args = dict(owned=bool(i & 1), cover=bool(i & 2), escort=bool(i & 4),
                    underwrite=bool(i & 8), expand=bool(i & 16), war=bool(i & 32),
                    theft=rng.choice([0, 400, 600, 601, 800, 1200]), reserve=rng.randrange(241),
                    logs=rng.randrange(12), mine_stock=rng.randrange(1, 61),
                    halt_days=tuple(range(1, rng.randrange(1, 8))))
        scenario = f"month {i} seed {seed}"
        waited = Corridor(**args)
        stepped = Corridor(**args)
        opening = waited.ledger
        cash, iron = opening.total(), opening.total("iron")
        for run in (waited, stepped):
            run.advance_to(24)
        if "iron:1" in waited.ledger.shipments:
            lost = rng.randint(1, waited.ledger.shipments["iron:1"].remaining)
            for run in (waited, stepped):
                run.raid("iron:1", "night", lost)
            stats["attacks"] += 1
        stepped = Corridor.from_json(stepped.to_json())
        waited.advance_to(DAYS * 24)
        while stepped.ledger.hour < DAYS * 24:
            stepped.advance_to(min(DAYS * 24, stepped.ledger.hour + rng.randint(1, 42)))
            book = stepped.ledger
            require(book.total() == cash and book.total("iron") + 2 * book.total("sword") == iron,
                    scenario, "cash or iron drift")
            require(book.total("plank") + 2 * book.total("log") == 2 * args["logs"]
                    and book.total("wagon") == 1, scenario, "timber or wagon drift")
        require(waited.to_json() == stepped.to_json() and waited.report() == stepped.report(),
                scenario, "divergent schedules")
        r = waited.report()
        require(r["buyer_swords"] + r["backlog"] == sum(day["ordered"] for day in r["daily"]),
                scenario, "disappearing order")
        require(r["premiums"] + args["reserve"] == r["paid"] + r["reserve"]
                and r["paid"] + r["unpaid"] == r["assessed"], scenario, "insurance funding")
        require(r["escrow"] == r["returning_coin"] == waited.ledger.balance("route_fees") == 0
                and all(t.arrived for t in waited.ledger.shipments.values()), scenario, "open shipments")
        stats["months"] += 1
        stats["backlogged"] += int(r["backlog"] > 0)
        stats["unpaid_insurance"] += int(r["unpaid"] > 0)
    return dict(stats, seed=seed)


def sweep():
    banks, payroll, routes = check_banks(), check_paydays(), check_months()
    cases = banks["owner_decisions"] + banks["remittances"] + 2 * payroll["pairs"] + routes["months"]
    return dict(evidence="synthetic", cases=cases, banks=banks, payroll=payroll, routes=routes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(sweep(), sort_keys=True, indent=2))
