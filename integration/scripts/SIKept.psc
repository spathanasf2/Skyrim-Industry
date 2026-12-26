Scriptname SIKept extends ObjectReference
{An unseen mark at the place of something that an older save keeps elsewhere, because a script has named it.

SIHouse fetches each of these things once. But the game turns a thing only if its place is loaded, so whoever comes
near the mark for the first time looks at it from the wrong side for a moment.}

ObjectReference Property Thing Auto

Event OnCellAttach()
    Fetch()
EndEvent

; Doing it twice changes nothing.
Function Fetch()
    Bool there = Thing.GetParentCell() == GetParentCell()
    there = there && Near(Thing.GetPositionX() - GetPositionX()) && Near(Thing.GetPositionY() - GetPositionY())
    there = there && Near(Thing.GetPositionZ() - GetPositionZ())
    If !there || !Near(100.0 * Math.sin((Thing.GetAngleZ() - GetAngleZ()) / 2.0))
        Thing.MoveTo(Self)
    EndIf
EndFunction

Bool Function Near(Float difference)
    Return Math.abs(difference) < 1.0
EndFunction
