Scriptname SIPlace Hidden
{Tells whether two things are near each other, also far away from the player, where nothing is loaded.}

; Are both in the same room, or outside and not far from each other? The city has the coordinates of the land
; around it. Something outside that is not loaded has no cell and no world, so its coordinates decide. Is3DLoaded
; would not do: a room stays loaded for a while after the player has left it.
Bool Function Near(ObjectReference thing, ObjectReference goal, Float within) Global
    Cell here = thing.GetParentCell()
    Cell there = goal.GetParentCell()
    If (here && here.IsInterior()) || (there && there.IsInterior())
        Return here == there
    EndIf
    WorldSpace land = thing.GetWorldSpace()
    WorldSpace yonder = goal.GetWorldSpace()
    If land && yonder && land != yonder
        Return False
    EndIf
    Float east = Math.abs(thing.GetPositionX() - goal.GetPositionX())
    Return east < within && Math.abs(thing.GetPositionY() - goal.GetPositionY()) < within
EndFunction
