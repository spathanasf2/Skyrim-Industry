"""Portable simulation ledger. Every save contains its own opening stock and journal."""

from collections import Counter
from copy import deepcopy
import json
from types import MappingProxyType

from logistics import prepare_shipment
from postings import amount, check_settlement, name

# Event names are persisted. The original "craft" rows remain the sword recipe.
RECIPES = MappingProxyType({"craft": ("iron", 2, "sword", 1),
                            "saw_logs": ("log", 1, "plank", 2)})


def _mapping(value):
    if not isinstance(value, dict):
        raise ValueError("expected a mapping")
    return value


def _stock(values):
    return {name(k): amount(v, 0) for k, v in _mapping(values).items()}


def unique_fields(pairs):
    """Reject duplicate keys when loading a saved JSON object."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate save key")
        result[key] = value
    return result


class Ledger:
    """Integer physical holdings and separate bank liabilities and loan principal.

    An event ID identifies one decision. An exact retry has no effect, even
    after the game clock moves. Reusing an ID for other terms is an error.
    """

    def __init__(self, holdings, *, claims=None, loans=None, vault="vault"):
        if not _mapping(holdings):
            raise ValueError("no holdings")
        self._stock = {name(k): Counter(_stock(v)) for k, v in holdings.items()}
        self._vault = name(vault)
        self._claims = Counter(_stock({} if claims is None else claims))
        self._loans = Counter(_stock({} if loans is None else loans))
        if self._claims or self._loans:
            self._holder(vault)
            for owner in set(self._claims) | set(self._loans):
                self._account(owner)
        self._opening = dict(holdings={k: dict(v) for k, v in self._stock.items()},
                             vault=vault, claims=dict(self._claims), loans=dict(self._loans))
        self._events = {}
        self._shipments = {}
        self._hour = 0
        self._clock_limit = None

    def _holder(self, holder):
        if name(holder) not in self._stock:
            raise ValueError(f"unknown holding {holder}")
        return holder

    def _account(self, owner):
        if self._holder(owner) == self._vault:
            raise ValueError("the vault cannot be its own customer")
        return owner

    @property
    def hour(self):
        return self._hour

    @property
    def vault(self):
        return self._vault

    @property
    def shipments(self):
        """Read-only schedule derived from this timeline's posted events."""
        return MappingProxyType(self._shipments)

    def limit_clock(self, hour):
        """Stop the clock at this hour, so no outside call can step over work a simulation has scheduled."""
        self._clock_limit = amount(hour, self._hour)

    def check_hour(self, hour):
        """Return an hour the clock can move to. Refuse the past and anything beyond the limit."""
        amount(hour, self._hour)
        if self._clock_limit is not None and hour > self._clock_limit:
            raise ValueError("a schedule holds this clock. Call advance_to on the simulation")
        return hour

    def advance_to(self, hour):
        self._hour = self.check_hour(hour)

    @property
    def events(self):
        return deepcopy(list(self._events.values()))

    def event(self, event_id):
        return deepcopy(self._events.get(name(event_id)))

    def inventory(self, holder):
        return dict(+self._stock[self._holder(holder)])

    def balance(self, holder, asset="coin"):
        return self._stock[self._holder(holder)][name(asset)]

    def total(self, asset="coin"):
        return sum(stock[name(asset)] for stock in self._stock.values())

    def claim(self, owner):
        return self._claims[self._account(owner)]

    def loan(self, owner):
        return self._loans[self._account(owner)]

    @property
    def total_claims(self):
        return sum(self._claims.values())

    @property
    def total_loans(self):
        return sum(self._loans.values())

    @property
    def equity(self):
        return self.balance(self._vault) + self.total_loans - self.total_claims

    def _changes(self, changes):
        if changes is None:
            return {}
        result = {}
        for owner, value in _mapping(changes).items():
            if type(value) is not int or value == 0:
                raise ValueError("expected a nonzero signed account change")
            result[self._account(owner)] = value
        return result

    def post(self, event_id, kind, transfers, *, claims=None, loans=None, note=""):
        """Validate all debits against opening balances before settling either side."""
        if not isinstance(transfers, (tuple, list)):
            raise ValueError("expected a list of transfers")
        moves = []
        for move in transfers:
            if not isinstance(move, (list, tuple)) or len(move) != 4:
                raise ValueError("expected source, destination, asset and count")
            source, target, asset, count = move
            if source == target:
                raise ValueError("source and destination must differ")
            moves.append([self._holder(source), self._holder(target), name(asset), amount(count)])
        return self._apply(event_id, kind, moves, self._changes(claims), self._changes(loans),
                           note, None)

    def craft(self, event_id, holder, batches, *, note="", recipe="craft"):
        """Use an explicit, replayable conversion with integral input and output."""
        if name(recipe) not in RECIPES:
            raise ValueError("unknown recipe")
        order = [self._holder(holder), amount(batches)]
        return self._apply(event_id, recipe, [], {}, {}, note, order)

    def _apply(self, event_id, kind, moves, claims, loans, note, craft):
        if not isinstance(note, str) or not (moves or craft or note.strip() or claims or loans):
            raise ValueError("an empty event requires an explanation")
        event = dict(id=name(event_id), kind=name(kind), transfers=moves, claims=claims,
                     loans=loans, note=note, craft=craft)
        prior = self._events.get(event_id)
        if prior is not None:
            if dict(event, hour=prior["hour"]) != prior:
                raise ValueError(f"conflicting event {event_id}")
            return False

        if (kind in RECIPES) != bool(craft):
            raise ValueError("craft requires a recipe")
        check_settlement(self, event)
        shipment = prepare_shipment(self, event)
        debits, credits = Counter(), Counter()
        for source, target, asset, count in moves:
            debits[source, asset] += count
            credits[target, asset] += count
        if craft:
            holder, count = craft
            raw, inputs, output, yield_per_batch = RECIPES[kind]
            debits[holder, raw] += inputs * count
            credits[holder, output] += yield_per_batch * count

        if claims or loans:
            self._holder(self._vault)
            cash = credits[self._vault, "coin"] - debits[self._vault, "coin"]
            if cash != sum(claims.values()) - sum(loans.values()):
                raise ValueError("account changes do not reconcile to vault cash")
        for (owner, asset), count in debits.items():
            if self.balance(owner, asset) < count:
                raise ValueError(f"insufficient {asset} at {owner}")
        for balances, changes in ((self._claims, claims), (self._loans, loans)):
            if any(balances[owner] + delta < 0 for owner, delta in changes.items()):
                raise ValueError("insufficient claim or principal")

        for owner, asset in debits.keys() | credits.keys():
            self._stock[owner][asset] += credits[owner, asset] - debits[owner, asset]
        self._claims.update(claims)
        self._loans.update(loans)
        if shipment:
            key, trip = shipment
            self._shipments[key] = trip
        self._events[event_id] = dict(event, hour=self._hour)
        return True

    def to_json(self):
        return json.dumps(dict(version=1, opening=self._opening, events=list(self._events.values()),
                               hour=self.hour), sort_keys=True, separators=(",", ":"))

    def replay(self, event):
        """Apply one journal row to a fresh timeline, requiring a new ID and valid terms."""
        fields = {"id", "kind", "transfers", "claims", "loans", "note", "craft", "hour"}
        if set(_mapping(event)) != fields or name(event["id"]) in self._events:
            raise ValueError("duplicate or malformed saved event")
        moves = event["transfers"]
        if not isinstance(moves, list) or not all(isinstance(m, list) for m in moves):
            raise ValueError("malformed saved transfers")
        claims, loans = _mapping(event["claims"]), _mapping(event["loans"])
        recipe = event["craft"]
        if recipe is not None and (not isinstance(recipe, list) or len(recipe) != 2
                                   or name(event["kind"]) not in RECIPES or moves or claims or loans):
            raise ValueError("malformed recipe")
        earlier = self.hour
        self.advance_to(event["hour"])
        try:
            if recipe is None:
                self.post(event["id"], event["kind"], moves, claims=claims, loans=loans,
                          note=event["note"])
            else:
                self.craft(event["id"], *recipe, note=event["note"], recipe=event["kind"])
        except ValueError:
            self._hour = earlier
            raise

    @classmethod
    def from_json(cls, text):
        """Rebuild balances by validating every event. No separate mutable balance cache."""
        try:
            raw = json.loads(text, object_pairs_hook=unique_fields)
            if set(_mapping(raw)) != {"version", "opening", "events", "hour"}:
                raise ValueError("invalid snapshot keys")
            if amount(raw["version"]) != 1 or not isinstance(raw["events"], list):
                raise ValueError("unsupported ledger format")
            opening = _mapping(raw["opening"])
            if set(opening) != {"holdings", "vault", "claims", "loans"}:
                raise ValueError("incomplete opening balances")
            ledger = cls(**opening)
            if opening != ledger._opening:
                raise ValueError("invalid opening balances")
            for event in raw["events"]:
                ledger.replay(event)
            ledger.advance_to(raw["hour"])
            return ledger
        except (KeyError, TypeError) as error:
            raise ValueError("malformed ledger snapshot") from error
