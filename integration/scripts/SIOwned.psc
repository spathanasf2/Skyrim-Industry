Scriptname SIOwned extends ObjectReference
{On every box of the town. Tells the watch what the player takes out of it or puts back, and keeps the strongbox out of
reach of those who only look at it through the bars.

The town script moves its own coin and goods through the clerk's desk, so its transfers never look like that.}

SIWatch Property Watch Auto
Int Property Slot = 0 Auto
{Its place in the list of the watch, from 0.}
ObjectReference Property Gate Auto Hidden
{Of the strongroom, on the box that stands behind it. The others have none.}

; In Skyrim one reaches through bars whatever lies under the crosshair. So SIHouse has told the game to leave the
; strongbox to this script, which opens it only for somebody who is in the strongroom.
Event OnActivate(ObjectReference who)
    If Gate && Within(who)
        Activate(who, True)
    ElseIf Gate && who == Game.GetPlayer()
        Debug.Notification("You can't reach it from here.")
    EndIf
EndEvent

; Behind the gate, between the bars on both sides, and not on top of the cage? The box stands in the middle.
Bool Function Within(ObjectReference who)
    Bool behind = who.GetPositionY() > Gate.GetPositionY()
    behind = behind && Math.abs(who.GetPositionX() - GetPositionX()) < 130.0
    Return behind && Math.abs(who.GetPositionZ() - GetPositionZ()) < 130.0
EndFunction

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
