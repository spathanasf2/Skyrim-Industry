"""Synthetic carrying limits and single-asset shipments on the shared ledger.

Each wagon uses a dedicated, initially empty holding. The load records the
route and duration. All other state is reconstructed from ledger events, so
loading an earlier save also restores the corresponding shipment schedule.
"""

import json
from dataclasses import dataclass, replace

from postings import amount as count, cash_moves, name


def _external_id(event_id):
    if name(event_id).startswith("shipment:"):
        raise ValueError("reserved shipment event ID")


def coin_limit(carry, equipped, coins_per_unit=10):
    """Use current whole weight units, including any active strength effects."""
    return max(0, count(carry, 0) - count(equipped, 0)) * count(coins_per_unit)


def _distinct(ledger, *holders):
    for holder in holders:
        ledger.inventory(holder)
    if len(set(holders)) != len(holders):
        raise ValueError("expected distinct holdings")


def receive_cash(ledger, event_id, source, holder, amount, limit, stash):
    """Route overflow to the owner's stash, leaving any existing excess in place.

    The vault cannot take part. Its cash moves only with a matching bank transaction.
    """
    _external_id(event_id)
    count(amount)
    count(limit, 0)
    _distinct(ledger, source, holder, stash)
    note = json.dumps([source, holder, amount, limit, stash])
    previous = ledger.event(event_id)
    if previous:
        # A replay must preserve the split even if the purse has since changed.
        if previous["kind"] != "cash_receipt" or previous["note"] != note:
            raise ValueError("conflicting receipt")
        return False
    _available(ledger.shipments, source, holder, stash)
    transfers = cash_moves(ledger, source, holder, amount, limit, stash)
    return ledger.post(event_id, "cash_receipt", transfers, note=note)


@dataclass(frozen=True)
class _Trip:
    cargo: str
    destination: str
    asset: str
    remaining: int
    due: int
    arrived: bool = False

    def unloading(self):
        if not self.remaining:
            return []
        return [[self.cargo, self.destination, self.asset, self.remaining]]


def _available(trips, *holders):
    for trip in trips.values():
        if not trip.arrived and trip.cargo in holders:
            raise ValueError("cargo is in transit")


def _validate_load(ledger, trips, source, cargo, destination, amount, capacity, hours):
    count(hours)
    _distinct(ledger, source, cargo, destination)
    _available(trips, source, cargo, destination)
    if cargo == ledger.vault or ledger.inventory(cargo):
        raise ValueError("wagon must be an empty, separate holding")
    if any(t.destination == cargo and not t.arrived for t in trips.values()):
        raise ValueError("wagon is awaiting a delivery")
    if count(amount) > count(capacity):
        raise ValueError("over capacity")


def prepare_shipment(ledger, event):
    """Validate an event against the manifest without changing the ledger.

    The ledger updates this derived index only once every debit has passed.
    This keeps cargo reserved even when a sale or withdrawal bypasses dispatch.
    """
    trips = ledger.shipments
    kind, moves, note = event["kind"], event["transfers"], event["note"]
    event_id = event["id"]
    if kind not in ("shipment_load", "shipment_loss", "shipment_arrival"):
        _external_id(event_id)
        if trips:
            for source, target, _, _ in moves:
                _available(trips, source, target)
            if event["craft"]:
                _available(trips, event["craft"][0])
        return None
    if event["claims"] or event["loans"]:
        raise ValueError("unexpected account change in shipment")
    if kind == "shipment_load":
        key = name(event_id.removeprefix("shipment:load:"))
        route = json.loads(note)
        if (key == event_id or key in trips or len(moves) != 1
                or not isinstance(route, list) or len(route) != 3):
            raise ValueError("invalid shipment record")
        source, cargo, asset, amount = moves[0]
        destination, capacity, hours = route
        _validate_load(ledger, trips, source, cargo, destination, amount, capacity, hours)
        return key, _Trip(cargo, destination, asset, amount, ledger.hour + hours)

    trip = trips.get(note)
    if not trip or trip.arrived:
        raise ValueError("no active shipment")
    if kind == "shipment_loss":
        _external_id(event_id)
        if len(moves) != 1 or ledger.hour >= trip.due:
            raise ValueError("invalid interception")
        cargo, thief, asset, n = moves[0]
        _available(trips, thief)
        if cargo != trip.cargo or asset != trip.asset or n > trip.remaining:
            raise ValueError("loss does not match shipment")
        return note, replace(trip, remaining=trip.remaining - n)
    if (event_id != f"shipment:arrival:{note}" or ledger.hour < trip.due
            or moves != trip.unloading()):
        raise ValueError("delivery does not match shipment")
    return note, replace(trip, arrived=True)


def dispatch(ledger, shipment_id, source, cargo, destination, asset, amount, capacity, travel_hours):
    """Load at the current game hour. Capacity is in units of the given asset."""
    name(shipment_id)
    key = f"shipment:load:{shipment_id}"
    note = json.dumps([destination, capacity, travel_hours])
    return ledger.post(key, "shipment_load", [(source, cargo, asset, amount)], note=note)


def intercept(ledger, shipment_id, event_id, thief, amount):
    """Move a stolen load to a real holding before the scheduled arrival."""
    _external_id(event_id)
    trips = ledger.shipments
    trip = trips.get(name(shipment_id))
    if not trip:
        raise ValueError("unknown shipment")
    if not ledger.event(event_id):
        if trip.arrived or ledger.hour >= trip.due:
            raise ValueError("too late to intercept shipment")
        _available(trips, thief)
    return ledger.post(event_id, "shipment_loss", [(trip.cargo, thief, trip.asset, amount)],
                       note=shipment_id)


def _arrive(ledger, key, trip):
    if trip.arrived:
        return False
    if ledger.hour < trip.due:
        raise ValueError("shipment has not reached its destination")
    return ledger.post(f"shipment:arrival:{key}", "shipment_arrival", trip.unloading(), note=key)


def deliver(ledger, shipment_id):
    """Close a due shipment once, including a completely empty wagon."""
    trip = ledger.shipments.get(name(shipment_id))
    if not trip:
        raise ValueError("unknown shipment")
    return _arrive(ledger, shipment_id, trip)


def advance_shipments(ledger, hour):
    """Process all arrivals by due hour and stable ID before returning control."""
    ledger.check_hour(hour)
    trips = ledger.shipments
    for key, trip in sorted(trips.items(), key=lambda pair: (pair[1].due, pair[0])):
        if not trip.arrived and trip.due <= hour:
            ledger.advance_to(max(ledger.hour, trip.due))
            _arrive(ledger, key, trip)
    ledger.advance_to(hour)
