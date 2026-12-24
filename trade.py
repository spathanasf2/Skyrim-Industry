"""An isolated, fixed-supply market. Prices are agreed totals in septims."""

import argparse
import json

from ledger import Ledger
from postings import amount, name, offer_result


def resolve(ledger, event_id, seller, buyer, asset, coins, *, decision, quantity=1, barter=None,
            limit=None, stash=None):
    """Record the decision on one offer. Renegotiation requires a new offer ID."""
    if name(seller) == name(buyer) or name(asset) == "coin":
        raise ValueError("expected distinct traders and a non-coin good")
    amount(coins, 0)
    amount(quantity)
    if barter is None:
        barter = {}
    if not isinstance(barter, dict) or not (coins or barter):
        raise ValueError("an offer requires payment")
    if decision not in ("accept", "decline", "cancel"):
        raise ValueError("explicit decision required")

    moves = [(seller, buyer, asset, quantity)]
    if coins:
        moves.append((buyer, seller, "coin", coins))
    for item, count in barter.items():
        if name(item) in ("coin", asset):
            raise ValueError("barter requires other goods")
        amount(count)
    moves.extend((buyer, seller, item, barter[item]) for item in sorted(barter))
    route = None if limit is None and stash is None else [limit, stash]
    terms = json.dumps([decision, moves, route], separators=(",", ":"))
    previous = ledger.event(event_id)
    if previous:
        if not previous["kind"].startswith("offer.") or previous["note"] != terms:
            raise ValueError("offer ID already used for different terms")
        return "replay"

    # Check every leg before posting. No silent discount or future promise.
    outcome, transfers = offer_result(ledger, decision, moves, route)
    ledger.post(event_id, "offer." + outcome, transfers, note=terms)
    return outcome


def market(till=750):
    return Ledger({"player": {"coin": 20, "gem": 1}, "merchant": {"coin": till}})


def sale(ledger, decision="accept"):
    return resolve(ledger, "sale-1", "player", "merchant", "gem", 200, decision=decision)


def demonstration():
    rows = []

    def observe(step, ledger):
        rows.append(dict(step=step, hour=ledger.hour, player=ledger.balance("player"),
                         merchant=ledger.balance("merchant"), total=ledger.total(),
                         player_gems=ledger.balance("player", "gem"),
                         merchant_gems=ledger.balance("merchant", "gem")))

    book = market()
    initial = book.to_json()
    observe("Opening", book)
    sale(book)
    observe("Sale", book)
    sold = book.to_json()
    book.advance_to(72)
    book = Ledger.from_json(book.to_json())
    sale(book)
    observe("Wait, reload, retry", book)
    for _ in range(2):
        resolve(book, "resale-1", "merchant", "player", "gem", 200, decision="accept")
    observe("Resale and retry", book)
    observe("Reload sold", Ledger.from_json(sold))
    book = Ledger.from_json(initial)
    observe("Earlier save", book)
    sale(book, "cancel")
    observe("Cancellation", book)
    book = market(80)
    sale(book)
    observe("Refused at 80", book)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    if parser.parse_args().json:
        print(json.dumps(demonstration(), indent=2))
    else:
        print("C3   Synthetic gem market   |   Mint off")
        print("Step                 Hour   Player   Shop   Total    Gems (player/shop)")
        for row in demonstration():
            print("{step:20} {hour:4} {player:8} {merchant:6} {total:7}    "
                  "{player_gems} / {merchant_gems}".format(**row))
