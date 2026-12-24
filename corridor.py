"""Synthetic freight risk, sawmill and mine investment on the two-market schedule."""

import argparse
from copy import deepcopy
import json

from ledger import amount, name, unique_fields
from logistics import intercept
from markets import TwoMarkets


WAGON_PRICE = 40
GUARD_FEE = 7
PROTECTION = 5
BOARD_PRICE = 3
REPAIR = 2
SUPPORTS = 6
EXPANSION = 30


class Corridor(TwoMarkets):
    """The player can own a wagon, buy cargo cover or insure the rival smith.

    Losses never replace the goods. A policy covers the iron input price only.
    Each ore delivery or rival order uses the same finite local inventory.
    """

    def __init__(self, *, theft=800, owned=False, cover=False, escort=False,
                 underwrite=False, reserve=200, logs=8, expand=False, war=False,
                 mine_stock=40, rival=True, purse=500, halt_days=()):
        options = dict(owned=owned, cover=cover, escort=escort, underwrite=underwrite,
                       expand=expand, war=war)
        if any(type(value) is not bool for value in options.values()):
            raise ValueError("expected explicit route options")
        amount(reserve, 0)
        amount(logs, 0)
        stock = {
            "cartwright": {"wagon": 1}, "escort": {}, "route_fees": {},
            "underwriter": {"coin": reserve if not underwrite else 0},
            "forest": {"log": logs}, "mill": {"coin": 60}, "loggers": {},
            "running_gear": {}, "gallery": {}, "rock": {"iron": EXPANSION},
            "builders": {}, "muster": {"coin": 400},
        }
        super().__init__(theft=theft, rival=rival, purse=purse, halt_days=halt_days,
                         mine_stock=mine_stock, extra_stock=stock)
        self._plan = dict(options, theft=theft, reserve=reserve, logs=logs,
                          mine_stock=mine_stock, rival=rival, purse=purse,
                          halt_days=self._plan["halt_days"], mode="wagon", freight=10, risk=1,
                          replacement_day=None)
        self._policies = {}
        self._trips = 0
        self._disruptions = []
        moves = []
        if owned:
            moves.extend([("cartwright", "player", "wagon", 1),
                          ("player", "cartwright", "coin", WAGON_PRICE)])
        if underwrite and reserve:
            moves.append(("player", "underwriter", "coin", reserve))
        if moves:
            self.ledger.post("route:invest", "investment", moves)

    def _costs(self, asset, count):
        iron = asset == "iron"
        own = iron and self._plan["owned"]
        charges = {}
        if not own:
            charges["carrier"] = self._plan["freight"]
        elif self._trips:
            charges["mill"] = BOARD_PRICE * REPAIR
        if iron and self._plan["escort"]:
            charges["escort"] = GUARD_FEE
        if self._plan["cover" if iron else "underwrite"]:
            charges["underwriter"] = count * (1 if iron else 2)
        return charges

    def _freight(self, day, asset, mode, count):
        return sum(self._costs(asset, count).values()), "route_fees"

    def _restriction(self, asset):
        if (asset == "iron" and self._plan["owned"] and self._trips
                and self.ledger.balance("mill", "plank") < REPAIR):
            return "repair awaiting planks"
        return None

    def _order(self, day, asset, demand, bid):
        book = self.ledger
        super()._order(day, asset, demand, bid)
        order = self._orders[-1]
        if order["reason"] == "repair awaiting planks":
            self._disruptions.append(day)
            notice = "Cartwright needs two planks to repair the wagon."
            self._daily[-1]["notice"] += " " + notice
            book.post(f"route:delay:{day}", "notice", [], note=notice)
        key = order["shipment"]
        if key is None:
            return
        fees = self._costs(asset, order["quantity"])
        if asset == "iron":
            self._trips += 1
        payments = [("route_fees", who, "coin", n) for who, n in fees.items()]
        if "mill" in fees:
            payments.append(("mill", "running_gear", "plank", REPAIR))
        if payments:
            book.post("route:fees:" + key, "transport_costs", payments)
        if "underwriter" in fees:
            self._policies[key] = dict(holder="player" if asset == "iron" else "rival",
                                       premium=fees["underwriter"], quantity=order["quantity"],
                                       cost=order["ask"] * (1 if asset == "iron" else 2),
                                       assessed=None, paid=0)
            self._pay_claims("premium:" + key)

    def _pay_claims(self, event):
        """Pay assessed losses oldest first. Leave arrears visible on both sides."""
        book = self.ledger
        for key, policy in self._policies.items():
            owed = (policy["assessed"] or 0) - policy["paid"]
            paid = min(owed, book.balance("underwriter"))
            if paid:
                book.post(f"claim:{event}:{key}", "indemnity",
                          [("underwriter", policy["holder"], "coin", paid)])
                policy["paid"] += paid

    def _shift(self, day):
        super()._shift(day)
        book = self.ledger
        for key, policy in self._policies.items():
            trip = book.shipments[key]
            if policy["assessed"] is None and trip.arrived:
                policy["assessed"] = (policy["quantity"] - trip.remaining) * policy["cost"]
        self._pay_claims(f"arrival:{day}")

        # Only logged timber can be sawn. Wages come from the mill's working cash.
        logs = min(2, book.balance("forest", "log"), book.balance("mill") // 3)
        if logs:
            book.post(f"logs:{day}", "logging", [("forest", "mill", "log", logs),
                      ("mill", "loggers", "coin", 3 * logs)])
            book.craft(f"saw:{day}", "mill", logs, recipe="saw_logs")
        if self._plan["expand"] and not book.balance("gallery", "plank"):
            cost = BOARD_PRICE * SUPPORTS
            if book.balance("mill", "plank") >= SUPPORTS and book.balance("pit") >= cost + 20:
                book.post("mine:gallery", "construction",
                          [("mill", "gallery", "plank", SUPPORTS),
                           ("pit", "mill", "coin", cost), ("pit", "builders", "coin", 20)])
        if book.balance("gallery", "plank") == SUPPORTS:
            output = min(10, book.balance("rock", "iron"), book.balance("pit"))
            if output:
                book.post(f"mine:expand:{day}", "extraction",
                          [("rock", "pit", "iron", output), ("pit", "crew", "coin", output)])

    def _deliver(self, day):
        super()._deliver(day)
        # A competing buyer spends a limited military budget at the exporting mine.
        if self._plan["war"]:
            book = self.ledger
            qty = min(10, book.balance("pit", "iron"), book.balance("muster") // 20)
            if qty:
                book.post(f"levy:{day}", "military_purchase", [("pit", "muster", "iron", qty),
                          ("muster", "pit", "coin", 20 * qty)])

    def raid(self, shipment_id, event_id, count):
        """An escort protects five units of the load across all attempts on that trip."""
        book = self.ledger
        decision = "attack:" + name(event_id)
        terms = json.dumps([name(shipment_id), amount(count)])
        prior = book.event(decision)
        if prior:
            if prior["note"] != terms:
                raise ValueError("attack already recorded with different terms")
            return False
        trip = book.shipments.get(shipment_id)
        if not trip or trip.arrived or book.hour >= trip.due or count > trip.remaining:
            raise ValueError("target must be a live load of sufficient size")
        protected = PROTECTION if self._plan["escort"] and trip.asset == "iron" else 0
        lost = min(count, max(0, trip.remaining - protected))
        if lost:
            intercept(book, shipment_id, "raid:" + event_id, "raiders", lost)
        return book.post(decision, "attack", [], note=terms)

    def to_json(self):
        # Transport settings fixed by this experiment are not user inputs.
        raw = json.loads(super().to_json())
        for key in ("mode", "risk", "freight", "replacement_day"):
            del raw["plan"][key]
        return json.dumps(raw, sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text):
        """Replay player decisions. Never import a separately editable insurance balance."""
        try:
            raw = json.loads(text, object_pairs_hook=unique_fields)
            run = cls(**raw["plan"])
            for event in raw["ledger"]["events"]:
                if event["kind"] == "attack":
                    run.advance_to(event["hour"])
                    shipment, size = json.loads(event["note"])
                    run.raid(shipment, name(event["id"]).removeprefix("attack:"), size)
            run.advance_to(raw["ledger"]["hour"])
            if run.to_json() != json.dumps(raw, sort_keys=True, separators=(",", ":")):
                raise ValueError("route journal differs from decisions")
            return run
        except (KeyError, TypeError) as error:
            raise ValueError("invalid corridor snapshot") from error

    def report(self):
        result = super().report()
        book = self.ledger
        earned = sum(p["premium"] for p in self._policies.values())
        assessed = sum(p["assessed"] or 0 for p in self._policies.values())
        paid = sum(p["paid"] for p in self._policies.values())
        purse_delta = result.pop("player_profit")
        # The player's own risk capital still belongs to them, less any unpaid claims.
        reserve_equity = (book.balance("underwriter") + paid - assessed
                          if self._plan["underwrite"] else 0)
        result.update(
            purse_delta=purse_delta, owner_cash_change=purse_delta + reserve_equity,
            policies=deepcopy(self._policies), premiums=earned, assessed=assessed,
            paid=paid, unpaid=assessed - paid, reserve=book.balance("underwriter"),
            underwriting_result=earned - assessed, escort_cost=book.balance("escort"),
            owned=bool(book.balance("player", "wagon")), trips=self._trips,
            repair_boards=book.balance("running_gear", "plank"), delayed=self._disruptions[:],
            gallery_boards=book.balance("gallery", "plank"),
            built=bool(book.balance("gallery", "plank")), extracted=EXPANSION - book.balance("rock", "iron"),
            mobilized=book.balance("muster", "iron"), unsold_planks=book.balance("mill", "plank"),
            board_equivalents=book.total("log") * 2 + book.total("plank"))
        return result


def route_report():
    cases = {}
    blockade = dict(owned=True, mine_stock=20, halt_days=(1, 2, 3, 4, 5))
    for label, options, lost in (
        ("hired", {}, 0), ("raid", {}, 10), ("guard", dict(escort=True), 10),
        ("cover", dict(cover=True), 10), ("thin_cover", dict(cover=True, reserve=10), 10),
        ("owner", dict(owned=True), 0), ("no_timber", dict(owned=True, logs=0), 0),
        ("blockade", blockade, 0),
        ("expansion", dict(blockade, expand=True), 0),
        ("no_supports", dict(blockade, expand=True, logs=0), 0),
        ("mobilized", dict(blockade, expand=True, war=True), 0),
        ("underwrite", dict(blockade, logs=0, underwrite=True), 0),
        ("sword_loss", dict(blockade, logs=0, underwrite=True), 5),
    ):
        run = Corridor(**options)
        if label == "sword_loss":
            run.advance_to(96)
            run.raid("sword:4", "ambush", lost)
        elif lost:
            run.advance_to(24)
            run.raid("iron:1", "night", lost)
        run.advance_to(720)
        cases[label] = run.report()
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    trials = route_report()
    if parser.parse_args().json:
        print(json.dumps(trials, sort_keys=True, indent=2))
    else:
        print("Synthetic month    Loads  Iron  Paid  Unpaid  Repairs+pit  New ore  Buyer  Closing bid")
        for label, r in trials.items():
            print(f"{label:17} {r['trips']:5} {r['imports']:5} {r['paid']:5} {r['unpaid']:7}"
                  f" {r['repair_boards'] + r['gallery_boards']:12} {r['extracted']:8}"
                  f" {r['buyer_swords']:6} {r['daily'][-1]['bid']:12}")
