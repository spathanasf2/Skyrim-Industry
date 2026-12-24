"""Synthetic spot trade. Buy one lot before the forge promises any payment."""

import json

from ledger import amount
from logistics import dispatch
from markets import CAPACITY, OUTBOUND, RETURN, TwoMarkets, _ask
from payday import BUFFER, DAYS, IRON_LOAD, _bid


class Speculation(TwoMarkets):
    """Offer a wagonload once at a chosen hour, regardless of the future price."""

    def __init__(self, *, sale_hour=42, **options):
        if amount(sale_hour, OUTBOUND) > DAYS * 24 - RETURN:
            raise ValueError("sale must leave time to return within the trial")
        settings = dict(mode="idle", theft=800, freight=25)
        settings.update(options)
        if settings["mode"] != "idle" or "extra_stock" in settings:
            raise ValueError("the spot trader has a dedicated stall and no standing contract")
        super().__init__(**settings, extra_stock={"spot_stall": {}})
        self._plan.pop("extra_stock")
        self._plan["sale_hour"] = sale_hour
        self._quote = None
        book = self.ledger
        unit = _ask(book.balance("pit", "iron"))
        moves = [("pit", "player", "iron", IRON_LOAD),
                 ("player", "pit", "coin", unit * IRON_LOAD)]
        if self._plan["freight"]:
            moves.append(("player", "carrier", "coin", self._plan["freight"]))
        book.post("spot:buy", "pit_purchase", moves)
        dispatch(book, "spot", "player", "iron_cart", "spot_stall", "iron",
                 IRON_LOAD, CAPACITY["wagon"], OUTBOUND)

    def _offer(self):
        book = self.ledger
        stock = book.balance("forge", "iron")
        bid = _bid(stock)
        cash = book.balance("forge")
        # The smith will hold at most the regular buffer plus one shift's inputs.
        demand = max(0, BUFFER + IRON_LOAD - stock)
        sold = min(demand, cash // bid, book.balance("spot_stall", "iron"))
        self._quote = dict(hour=book.hour, stock=stock, bid=bid, cash=cash, sold=sold)
        if sold:
            proceeds = sold * bid
            book.post("spot:sale", "iron_sale", [("spot_stall", "forge", "iron", sold),
                                                ("forge", "spot_stall", "coin", proceeds)])
            dispatch(book, "spot-return", "spot_stall", "return_cart", "player",
                     "coin", proceeds, 200, RETURN)
        else:
            book.post("spot:unsold", "notice", [], note="No funded sale for the spot cargo.")

    def advance_to(self, hour):
        if amount(hour, self.ledger.hour) > DAYS * 24:
            raise ValueError("outside the test month")
        due = self._plan["sale_hour"]
        if self.ledger.hour < due <= hour:
            super().advance_to(due)
            self._finished = due - 1  # Not finished before the sale is. A failure stops the month here
            self._offer()
            self._finished = due
        super().advance_to(hour)

    def report(self):
        result = super().report()
        trip = self.ledger.shipments["spot"]
        unsold = self.ledger.balance("spot_stall", "iron")
        if not trip.arrived:
            status = "in transit"
        elif not trip.remaining:
            status = "cargo lost"
        elif self._quote is None:
            status = "awaiting offer"
        elif not unsold:
            status = "sold"
        elif self._quote["sold"]:
            status = "partial sale"
        elif self._quote["stock"] >= BUFFER + IRON_LOAD:
            status = "forge full"
        else:
            status = "insufficient forge cash"
        result.update(quote=None if self._quote is None else self._quote.copy(),
                      unsold=unsold, spot_status=status,
                      imports=0 if self._quote is None else self._quote["sold"])
        return result


def speculation_report():
    """Use the same holding period whether or not another supplier reaches town."""
    cases = {}
    for case, hour, replacement in (("arrival", 14, None), ("first_close", 18, 2),
                                    ("hold", 42, None), ("outcompeted", 42, 2)):
        run = Speculation(sale_hour=hour, replacement_day=replacement)
        run.advance_to(48)
        report = run.report()
        cases[case] = {key: report[key] for key in ("evidence_type", "quote", "player_profit",
                                                   "unsold", "physical_coin", "physical_iron")}
    return cases


if __name__ == "__main__":
    print(json.dumps(speculation_report(), indent=2, sort_keys=True))
