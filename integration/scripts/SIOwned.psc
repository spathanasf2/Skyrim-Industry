Scriptname SIOwned extends ObjectReference
{On every box of the town. Tells the watch what the player takes out of it or puts back.

The town script moves its own coin and goods through the clerk's desk, so its transfers never look like that.}

SIWatch Property Watch Auto
Int Property Slot = 0 Auto
{Its place in the list of the watch, from 0.}

Event OnItemRemoved(Form item, Int count, ObjectReference ref, ObjectReference target)
    Actor who = target as Actor
    If who && Watch.IsThief(who)
        Watch.Took(Slot, item, count)
    EndIf
EndEvent

Event OnItemAdded(Form item, Int count, ObjectReference ref, ObjectReference source)
    If source && source == Game.GetPlayer()
        Watch.Brought(Slot, item, count)
    EndIf
EndEvent

; Nobody comes or goes before the player's eyes, so the watch looks again when he has left.
Event OnCellDetach()
    Watch.Round(False)
EndEvent
