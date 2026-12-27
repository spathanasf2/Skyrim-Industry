Scriptname SILodgingPlayer extends ReferenceAlias
{On the player. Tells SILodging that they have come into another place, since every inn is a location of its own, and that
they may have paid for a room.}

SILodging Property Lodging Auto
MiscObject Property Gold Auto

Event OnInit()
    AddInventoryEventFilter(Gold)
EndEvent

Event OnLocationChange(Location before, Location now)
    Lodging.Look()
EndEvent

; RentRoomScript destroys the coin. So neither a thing nor somebody who gets it is named.
Event OnItemRemoved(Form item, Int count, ObjectReference thing, ObjectReference target)
    If item == Gold && !thing && !target
        Lodging.Paid(count)
    EndIf
EndEvent
