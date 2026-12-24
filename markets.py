"""Synthetic iron imports and rival sword sales on the Payday clock."""

import argparse
from copy import deepcopy
import json

from ledger import amount, name, unique_fields
from logistics import dispatch, intercept
from payday import BUFFER, DAYS, PRICE, SWORDS, Payday


OUTBOUND = 14   # Depart at close, arrive before the next shift.
AT_MARKET = 4   # Wait for the noon iron market.
RETURN = 6      # Sale proceeds reach the mine by the next close.
TIME_COST = OUTBOUND + AT_MARKET + RETURN  # One septim per hour of committed time.
CAPACITY = {"pack": 5, "wagon": 10, "idle": 0}


def _ask(stock):
    """The pithead quotes a single price per lot, increasing as stock runs down."""
    return 13 + max(0, (40 - stock) // 10)


class TwoMarkets(Payday):
    """A standing hauling policy with optional raids as the only external actions."""

    def __init__(self, *, mode="wagon", theft=0, withdrawal=0, halt_days=(),
                 mine_stock=40, purse=400, freight=10, risk=1, rival=True, replacement_day=None,
                 extra_stock=None):
        if name(mode) not in CAPACITY or type(rival) is not bool:
            raise ValueError("choose a transport mode and whether to allow a rival smith")
        stock = {
            "pit": {"iron": amount(mine_stock, 0)}, "player": {"coin": amount(purse, 0)},
            "rival": {"coin": 400}, "iron_cart": {}, "sword_cart": {}, "return_cart": {},
            "iron_stall": {}, "sword_stall": {}, "order_cash": {}, "carrier": {},
            "outfitter": {}, "raiders": {},
        }
        if extra_stock is not None:
            if not isinstance(extra_stock, dict) or stock.keys() & extra_stock.keys():
                raise ValueError("additional stock needs separate holdings")
            stock.update(extra_stock)
        super().__init__(theft=theft, withdrawal=withdrawal, halt_days=halt_days,
                         replacement_day=replacement_day,
                         extra_stock=stock)
        self._market_holders = ("seam", "mine", "crew", "courier", "forge", "buyer", *sorted(stock))
        # The subclass constructor derives all other opening holdings and settings.
        self._plan = dict(theft=theft, withdrawal=withdrawal, halt_days=self._plan["halt_days"],
                          mode=mode, mine_stock=mine_stock, purse=purse, rival=rival,
                          replacement_day=replacement_day,
                          freight=amount(freight, 0), risk=amount(risk, 0))
        if extra_stock is not None:
            self._plan["extra_stock"] = deepcopy(extra_stock)
        self._orders = []

    def _freight(self, day, asset, mode, count):
        """Quote a lot without side effects. Smaller lots may be checked for affordability."""
        if mode == "pack":
            return 2, "outfitter"
        return self._plan["freight"], "carrier"

    def _restriction(self, asset):
        """Return a physical reason why an otherwise viable order cannot depart."""
        return None

    def _order(self, day, asset, demand, bid):
        """One daily quote per route. Buy and pay freight only for a viable lot."""
        book = self.ledger
        iron = asset == "iron"
        owner = "player" if iron else "rival"
        mode = self._plan["mode"] if iron else "wagon"
        inputs = 1 if iron else 2
        limit = CAPACITY[mode] if iron else SWORDS
        stock = book.balance("pit", "iron")
        ask = _ask(stock)
        funded = book.balance("forge" if iron else "buyer") // bid
        count = min(demand, funded, limit, stock // inputs)
        fee, recipient = 0, None
        while count:
            fee, recipient = self._freight(day, asset, mode, count)
            if amount(fee, 0) + count * ask * inputs <= book.balance(owner):
                break
            count -= 1
        spread = count * (bid - inputs * ask)
        risk = count * inputs * self._plan["risk"]
        margin = spread - TIME_COST - fee - risk
        if not demand:
            reason = "buffer full"
        elif mode == "idle":
            reason = "player declined"
        elif not funded:
            reason = "unfunded demand"
        elif stock < inputs:
            reason = "pit empty" if not stock else "not enough iron for one sword"
        elif not count:
            reason = "insufficient working capital"
        elif margin < 0:
            reason = "spread below costs"
        else:
            reason = self._restriction(asset) or "dispatched"
        key = f"{asset}:{day}"
        self._orders.append(dict(day=day, asset=asset, mode=mode, demand=demand, funded=funded,
                                 pit_stock=stock, ask=ask, bid=bid, quantity=count, spread=spread,
                                 time_cost=TIME_COST, freight=fee, risk=risk, margin=margin,
                                 reason=reason, shipment=key if reason == "dispatched" else None))
        if reason != "dispatched":
            return

        moves = [("pit", owner, "iron", inputs * count),
                 (owner, "pit", "coin", ask * inputs * count)]
        if fee:
            moves.append((owner, recipient, "coin", fee))
        if iron:
            moves.append(("forge", "order_cash", "coin", count * bid))
        book.post(f"market:buy:{key}", "pit_purchase", moves, note=mode)
        if not iron:
            book.craft(f"market:craft:{day}", owner, count)
        dispatch(book, key, owner, f"{asset}_cart", f"{asset}_stall", asset, count,
                 limit, OUTBOUND)

    def _deliver(self, day):
        """At noon, accept local stock first, then honor yesterday's funded imports."""
        super()._deliver(day)
        book = self.ledger
        key = f"iron:{day - 1}"
        if key in book.shipments:
            delivered = book.balance("iron_stall", "iron")
            due = delivered * self._daily[-1]["bid"]
            refund = book.balance("order_cash") - due
            moves = []
            if delivered:
                moves.extend([("iron_stall", "forge", "iron", delivered),
                              ("order_cash", "iron_stall", "coin", due)])
            if refund:
                moves.append(("order_cash", "forge", "coin", refund))
            book.post(f"market:settle:{key}", "import_settlement", moves)
            if due:
                dispatch(book, f"return:{day - 1}", "iron_stall", "return_cart", "player",
                         "coin", due, 200, RETURN)

    def _fill_backlog(self, day, backlog):
        book = self.ledger
        sold = min(backlog, book.balance("buyer") // PRICE, book.balance("sword_stall", "sword"))
        if sold:
            book.post(f"market:sale:{day}", "rival_sale",
                      [("sword_stall", "buyer", "sword", sold),
                       ("buyer", "sword_stall", "coin", PRICE * sold)])
        return sold

    def _close(self, day):
        super()._close(day)
        if day == DAYS:  # No contracts due beyond this trial's horizon.
            return
        row = self._daily[-1]
        # Overdue orders have first call on the rival mine's finite stock.
        if self._plan["rival"] and row["backlog"]:
            self._order(day, "sword", row["backlog"], PRICE)
        self._order(day, "iron", max(0, BUFFER - row["stock"]), row["bid"])

    def raid(self, shipment_id, event_id, count):
        return intercept(self.ledger, shipment_id, f"raid:{name(event_id)}", "raiders", count)

    @classmethod
    def from_json(cls, text):
        """Recompute every quote, purchase, delivery and settlement from the plan and raids."""
        try:
            raw = json.loads(text, object_pairs_hook=unique_fields)
            run = cls(**raw["plan"])
            for event in raw["ledger"]["events"]:
                if event["kind"] == "shipment_loss":
                    run.advance_to(event["hour"])
                    run.raid(event["note"], name(event["id"]).removeprefix("raid:"),
                             event["transfers"][0][3])
            run.advance_to(raw["ledger"]["hour"])
            if json.dumps(raw, sort_keys=True, separators=(",", ":")) != run.to_json():
                raise ValueError("journal does not match the market schedule")
            return run
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("malformed market snapshot") from error

    def report(self):
        result = super().report()
        book = self.ledger
        orders = deepcopy(self._orders)
        for order in orders:
            trip = book.shipments.get(order["shipment"])
            order["lost"] = order["quantity"] - trip.remaining if trip else 0
            order["arrived"] = trip.remaining if trip and trip.arrived else 0
        coin = book.balance("player")
        result.update(market_holdings={h: book.inventory(h) for h in self._market_holders},
                      orders=orders, player_coin=coin, player_profit=coin - self._plan["purse"],
                      imports=sum(o["arrived"] for o in orders if o["asset"] == "iron")
                              - book.balance("iron_stall", "iron"),
                      rival_sold=sum(d.get("rival_sold", 0) for d in self._daily),
                      buyer_swords=book.balance("buyer", "sword"), pit_stock=book.balance("pit", "iron"),
                      physical_iron=book.total("iron") + 2 * book.total("sword"),
                      raiders=book.inventory("raiders"), escrow=book.balance("order_cash"),
                      returning_coin=book.balance("return_cart"))
        return result


def market_report():
    """Compare six synthetic days, including a full loss and the following orders."""
    branches = {}
    for case, options in (
        ("normal", {}), ("unaided", dict(mode="idle", theft=800, rival=False)),
        ("rival", dict(mode="idle", theft=800)), ("pack", dict(mode="pack", theft=800)),
        ("wagon", dict(theft=800)), ("expensive", dict(theft=800, freight=50)),
        ("loss", dict(theft=800)),
    ):
        run = TwoMarkets(**options)
        if case == "loss":
            run.advance_to(24)
            run.raid("iron:1", "ambush", 10)
        run.advance_to(6 * 24)
        branches[case] = run.report()
    return branches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="include daily accounts and orders")
    args = parser.parse_args()
    results = market_report()
    if args.json:
        print(json.dumps(results, sort_keys=True, indent=2))
        return
    print("Synthetic six-day trade. Profit counts only cash back at the pit.")
    print("Case        Imports  Profit  Rival swords  Buyer swords  Overdue  Forge bid")
    for case, r in results.items():
        print(f"{case:10} {r['imports']:8} {r['player_profit']:7} {r['rival_sold']:13}"
              f" {r['buyer_swords']:13} {r['backlog']:8} {r['daily'][-1]['bid']:10}")


if __name__ == "__main__":
    main()
