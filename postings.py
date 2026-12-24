"""Validate the terms of structured transactions before posting or replaying them."""

import json


def name(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("expected a nonempty identifier without outer whitespace")
    return value


def amount(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected an integer of at least {minimum}")
    return value


def cash_moves(book, source, holder, coins, limit, stash):
    """Keep a full purse intact and route any excess to a named holding."""
    for account in (source, holder, stash):
        book.balance(account)
    if len({source, holder, stash}) != 3 or stash == book.vault:
        raise ValueError("choose a separate personal stash")
    carried = min(amount(coins), max(0, amount(limit, 0) - book.balance(holder)))
    split = [(holder, carried), (stash, coins - carried)]
    return [[source, target, "coin", n] for target, n in split if n]


def offer_result(book, decision, moves, route=None):
    """Check both the item and the entire price, including any barter items."""
    if decision not in ("accept", "decline", "cancel"):
        raise ValueError("explicit decision required")
    if (not isinstance(moves, list) or len(moves) < 2 or
            any(not isinstance(move, (tuple, list)) or len(move) != 4 for move in moves)):
        raise ValueError("an offer needs a good and a payment")
    seller, buyer, good, _ = moves[0]
    if seller == buyer or good == "coin":
        raise ValueError("invalid sale")
    available = True
    seen = set()
    for index, (source, target, item, quantity) in enumerate(moves):
        if index and (source != buyer or target != seller):
            raise ValueError("invalid payment direction")
        if name(item) in seen:
            raise ValueError("repeated good")
        seen.add(item)
        if book.balance(source, item) < amount(quantity):
            available = False
    settled = list(moves)
    if route is not None:
        if not isinstance(route, list) or len(route) != 2 or moves[1][2] != "coin":
            raise ValueError("cash overflow requires a cash price, limit and stash")
        settled[1:2] = cash_moves(book, buyer, seller, moves[1][3], *route)
    if decision == "accept":
        return ("settled", settled) if available else ("refused", [])
    return ("declined" if decision == "decline" else "cancelled"), []


def check_settlement(book, event):
    kind, moves = event["kind"], event["transfers"]
    claims, loans = event["claims"], event["loans"]
    if kind.startswith("offer."):
        terms = json.loads(event["note"])
        if not isinstance(terms, list) or len(terms) not in (2, 3):
            raise ValueError("missing offer terms")
        outcome, expected = offer_result(book, *terms)
        if kind != f"offer.{outcome}" or moves != expected or claims or loans:
            raise ValueError("transaction differs from the agreed offer")
    if kind == "cash_receipt":
        terms = json.loads(event["note"])
        if (not isinstance(terms, list) or len(terms) != 5 or claims or loans
                or cash_moves(book, *terms) != moves):
            raise ValueError("cash receipt differs from agreed split")
        if book.vault in terms[:2]:
            raise ValueError("vault cash needs a bank transaction that updates an account")
    if kind not in ("deposit", "withdrawal", "bank_purchase", "repayment", "payroll"):
        return
    if len(moves) != (2 if kind == "bank_purchase" else 1):
        raise ValueError("incomplete bank transaction")
    source, target, asset, coins = moves[0]
    inbound = kind in ("deposit", "repayment")
    if asset != "coin" or (target if inbound else source) != book.vault:
        raise ValueError("invalid vault transfer")
    if kind == "repayment":
        valid = not claims and loans == {source: -coins}
    elif kind == "payroll":
        # The account owner pays a separate crew.
        valid = not loans and list(claims.values()) == [-coins] and target not in claims
    elif kind == "bank_purchase":
        seller, customer, good, _ = moves[1]
        valid = (not loans and seller == target and good != "coin"
                 and claims == {customer: -coins})
    else:
        valid = not loans and claims == ({source: coins} if inbound else {target: -coins})
    if not valid:
        raise ValueError("bank transfer and customer accounts disagree")
