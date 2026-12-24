"""Synthetic iron dagger trade. The shop owns its shelf, chest and purse."""

import argparse
import json

from ledger import Ledger


RETAIL = 31
WHOLESALE = 19
DAGGER = "iron_dagger"


class Shop:
    def __init__(self):
        self.ledger = Ledger({"player": {"coin": 62}, "purse": {"coin": 4},
                              "chest": {"coin": 3}, "shelf": {DAGGER: 1},
                              "supplier": {DAGGER: 2}})

    @property
    def budget(self):
        """The display is a view of two holdings. It has no inventory of its own."""
        return self.ledger.balance("chest") + self.ledger.balance("purse")

    def _offer(self, action):
        book = self.ledger
        if action == "buy":
            source = "shelf" if book.balance("shelf", DAGGER) else "chest"
            if not book.balance(source, DAGGER):
                return "sold_out", []
            if book.balance("player") < RETAIL:
                return "short_purse", []
            return "settled", [(source, "player", DAGGER, 1), ("player", "chest", "coin", RETAIL)]

        # A supplier delivers to the shelf. The shop keeps returns in the chest.
        seller, destination = ("supplier", "shelf") if action == "order" else ("player", "chest")
        if not book.balance(seller, DAGGER):
            return "sold_out", []
        if self.budget < WHOLESALE:
            return "short_budget", []
        chest = min(WHOLESALE, book.balance("chest"))
        payments = [("chest", chest), ("purse", WHOLESALE - chest)]
        moves = [(seller, destination, DAGGER, 1)]
        moves.extend((holder, seller, "coin", n) for holder, n in payments if n)
        return "settled", moves

    def decide(self, event_id, action, *, cancel=False):
        """Buy at retail, sell back to the shop, or order one from the supplier."""
        if action not in ("buy", "sell", "order") or type(cancel) is not bool:
            raise ValueError("choose a shop action and whether to cancel it")
        terms = json.dumps([action, cancel])
        earlier = self.ledger.event(event_id)
        if earlier:
            if earlier["note"] != terms or not earlier["kind"].startswith("shop."):
                raise ValueError("conflicting shop decision")
            return "replay"
        result, moves = ("cancelled", []) if cancel else self._offer(action)
        self.ledger.post(event_id, "shop." + result, moves, note=terms)
        return result

    def report(self):
        book = self.ledger
        return dict(evidence_type="synthetic", hour=book.hour, player=book.balance("player"),
                    purse=book.balance("purse"), chest=book.balance("chest"), budget=self.budget,
                    supplier=book.balance("supplier"), physical_coin=book.total(),
                    daggers={h: book.balance(h, DAGGER) for h in ("player", "shelf", "chest", "supplier")})

    def to_json(self):
        return self.ledger.to_json()

    @classmethod
    def from_json(cls, text):
        """Recheck which inventory supplied each dagger and every coin on reload."""
        saved = Ledger.from_json(text)
        shop = cls()
        for event in saved.events:
            shop.ledger.advance_to(event["hour"])
            terms = json.loads(event["note"])
            if not isinstance(terms, list) or len(terms) != 2:
                raise ValueError("invalid shop terms")
            shop.decide(event["id"], terms[0], cancel=terms[1])
        shop.ledger.advance_to(saved.hour)
        if shop.to_json() != saved.to_json():
            raise ValueError("journal does not match the shop decisions")
        return shop


def demonstration():
    shop = Shop()
    rows = {"opening": shop.report()}

    def offer(event_id, action):
        outcome = shop.decide(event_id, action)
        return dict(shop.report(), outcome=outcome)

    rows["purchase"] = offer("first", "buy")
    shop.ledger.advance_to(30 * 24)
    shop = Shop.from_json(shop.to_json())
    rows["retry"] = offer("first", "buy")
    rows["empty"] = offer("second", "buy")
    rows["delivery"] = offer("restock", "order")
    rows["buyback"] = offer("return", "sell")
    rows["unfunded"] = offer("another", "order")
    return rows


def story(rows):
    start, sale, waited = rows["opening"], rows["purchase"], rows["empty"]
    order, sale_back, end = rows["delivery"], rows["buyback"], rows["unfunded"]
    return "\n".join((
        "Synthetic shop trial | Iron daggers",
        f"The trader starts with {start['chest']} coins in the chest and {start['purse']} in a purse. "
        f"The counter shows {start['budget']}.",
        f"You buy the last loose dagger for {RETAIL}. Your purse falls from {start['player']} to "
        f"{sale['player']}. The chest rises to {sale['chest']} and the counter shows {sale['budget']}.",
        f"After {waited['hour'] // 24} days, a reload and a retry, you still have {waited['player']} coins. "
        "The shelf is still empty, so a second purchase fails.",
        f"The supplier delivers one replacement and receives {order['supplier']} coins. "
        f"The trader has {order['budget']} left to spend.",
        f"You sell your dagger back for {WHOLESALE}. The trader pays {order['chest'] - sale_back['chest']} "
        f"from the chest and {order['purse'] - sale_back['purse']} from the purse. You now have {sale_back['player']}.",
        f"The counter shows {end['budget']}. The supplier keeps the last dagger when another order fails.",
        "The replacement stays on the shelf. Your old dagger is in the shop chest.",
        f"The same {end['physical_coin']} coins and {sum(end['daggers'].values())} daggers remain in the market.",
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    results = demonstration()
    print(json.dumps(results, indent=2) if parser.parse_args().json else story(results))
