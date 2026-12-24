"""Synthetic guard change, pack trips and a hired wagon on the Payday clock."""

import argparse
import json

from ledger import amount, name
from logistics import coin_limit, dispatch, intercept
from payday import Payday


PACK_LIMIT = coin_limit(100, 60)
WAGON_LIMIT, FEE = 800, 10
TRAVEL = {"pack": 2, "wagon": 6}
GUARD_LEAVES, GUARD_RETURNS = 1, 5


def start_heist(*, replacement_day=None):
    """Start before the guard leaves. The loading bay and both carriers are empty."""
    return Payday(extra_holders=("bay", "pack", "wagon", "driver", "stash", "bandit"),
                  replacement_day=replacement_day)


def take_load(run, shipment_id, coins, *, wagon=False):
    """Return a new Payday branch with one departure, preserving the input on failure.

    The pack's two hours include returning to the bank. A wagon hire takes
    the player along. The driver collects the fee at the loading bay.
    """
    if type(wagon) is not bool:
        raise ValueError("choose whether to hire the wagon")
    carrier = "wagon" if wagon else "pack"
    limit, fee = (WAGON_LIMIT, FEE) if wagon else (PACK_LIMIT, 0)
    if amount(coins, fee + 1) > limit:
        raise ValueError("load exceeds carrier capacity")

    branch = Payday.from_json(run.to_json())
    book = branch.ledger
    lift = f"heist:lift:{name(shipment_id)}"
    if not book.event(lift):
        if not GUARD_LEAVES <= book.hour < GUARD_RETURNS:
            raise ValueError("guard is on duty")
        if shipment_id in book.shipments:
            raise ValueError("shipment ID already taken")
        if any(t.cargo in TRAVEL and not t.arrived for t in book.shipments.values()):
            raise ValueError("still travelling")

    if not book.post(lift, "vault_lift", [("vault", "bay", "coin", coins)], note=carrier):
        return branch
    if fee:
        book.post(f"heist:fee:{shipment_id}", "wagon_hire", [("bay", "driver", "coin", fee)])
    dispatch(book, shipment_id, "bay", carrier, "stash", "coin", coins - fee, limit, TRAVEL[carrier])
    return branch


def setup_heist(loads=2, *, wagon=False, replacement_day=None):
    """Return Payday before payroll after lifting one or two 400-coin loads.

    On foot, each trip is complete. With a wagon, shipment 'haul' leaves at
    hour 1 and arrives at hour 7. Use intercept(run.ledger, 'haul', 'raid',
    'bandit', coins) before arrival, then run.advance_to(8) for payroll.
    """
    if amount(loads) > 2 or type(wagon) is not bool:
        raise ValueError("choose one or two loads and a travel mode")
    run = start_heist(replacement_day=replacement_day)
    run.advance_to(GUARD_LEAVES)
    if wagon:
        return take_load(run, "haul", loads * PACK_LIMIT, wagon=True)
    for trip in range(1, loads + 1):
        run = take_load(run, f"walk-{trip}", PACK_LIMIT)
        run.advance_to(run.ledger.hour + TRAVEL["pack"])
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loads", type=int, choices=(1, 2), default=2)
    parser.add_argument("--wagon", action="store_true")
    parser.add_argument("--intercept", type=int, metavar="COINS", help="take coins from the wagon")
    args = parser.parse_args()
    run = setup_heist(args.loads, wagon=args.wagon)
    if args.intercept is not None:
        if not args.wagon:
            parser.error("interception requires --wagon")
        run.advance_to(4)
        try:
            intercept(run.ledger, "haul", "raid", "bandit", args.intercept)
        except ValueError as error:
            parser.error(str(error))
    run = Payday.from_json(run.to_json())
    book = run.ledger
    checkpoint = {k: book.balance(k) for k in ("vault", "pack", "wagon", "stash", "driver", "bandit")}
    checkpoint["hour"] = book.hour
    run.advance_to(96)
    report = run.report()
    print(json.dumps(dict(evidence="synthetic", checkpoint=checkpoint, stash=book.balance("stash"),
                          first_paid_shift=report["first_paid_shift"], backlog=report["backlog"],
                          physical_coin=book.total()), indent=2))


if __name__ == "__main__":
    main()
