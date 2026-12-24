"""Synthetic custody counter. Each command reads one ledger and creates a separate save."""

import argparse
import json
from pathlib import Path

from ledger import Ledger, amount
from logistics import advance_shipments


def open_counter():
    return Ledger({"player": {"coin": 100}, "vault": {}, "smith": {"sword": 1},
                   "stash": {}, "employer": {"coin": 400}, "thief": {}})


def _custody(book):
    if book.total_loans:
        raise ValueError("use a separate ledger for the commercial bank")


def deposit(book, event_id, owner, coins):
    _custody(book)
    return book.post(event_id, "deposit", [(owner, book.vault, "coin", amount(coins))],
                     claims={owner: coins})


def withdraw(book, event_id, owner, coins, limit):
    _custody(book)
    amount(coins)
    amount(limit, 0)
    if not book.event(event_id) and book.balance(owner) + coins > limit:
        raise ValueError("withdrawal exceeds carrying limit")
    return book.post(event_id, "withdrawal", [(book.vault, owner, "coin", coins)],
                     claims={owner: -coins})


def bank_purchase(book, event_id, owner, seller, asset, quantity, price):
    """Settle an agreed price at the branch and deliver the goods in one posting."""
    _custody(book)
    if asset == "coin" or seller == book.vault:
        raise ValueError("expected a vendor and a non-coin purchase")
    return book.post(event_id, "bank_purchase",
                     [(book.vault, seller, "coin", amount(price)),
                      (seller, owner, asset, amount(quantity))], claims={owner: -price})


def statement(book):
    return dict(evidence="synthetic", hour=book.hour, purse=book.balance("player"),
                claim=book.claim("player"), vault=book.balance(book.vault),
                stash=book.balance("stash"), swords=book.balance("player", "sword"),
                smith=book.balance("smith"), physical_coin=book.total(),
                equity=book.equity, events=len(book.events))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("new").add_argument("output", type=Path)
    commands.add_parser("show").add_argument("source", type=Path)
    for action in ("deposit", "withdraw", "buy-sword", "advance"):
        step = commands.add_parser(action)
        step.add_argument("source", type=Path)
        step.add_argument("output", type=Path)
        if action == "advance":
            step.add_argument("hour", type=int, help="absolute game hour")
        else:
            step.add_argument("event_id")
            step.add_argument("coins", type=int)
            if action == "withdraw":
                step.add_argument("--limit", type=int, default=100, help="current purse capacity")

    args = parser.parse_args()
    try:
        book = (open_counter() if args.command == "new"
                else Ledger.from_json(args.source.read_text(encoding="utf-8")))
        result = args.command
        if args.command == "advance":
            advance_shipments(book, args.hour)
        elif args.command in ("deposit", "withdraw", "buy-sword"):
            terms = (book, args.event_id, "player")
            if args.command == "withdraw":
                applied = withdraw(*terms, args.coins, args.limit)
            elif args.command == "deposit":
                applied = deposit(*terms, args.coins)
            else:
                applied = bank_purchase(*terms, "smith", "sword", 1, args.coins)
            if not applied:
                result = "replay"
        status = statement(book)
        if args.command != "show":
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(book.to_json())
    except FileExistsError:
        parser.error("choose a new output path to preserve the earlier save")
    except (OSError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "cannot access counter save")
    print(json.dumps(dict(status, result=result), sort_keys=True))


if __name__ == "__main__":
    main()
