Scriptname SIPlace Hidden
{Puts people where they belong while nobody can see it.

People walk in game time, also when nobody looks. After a night's sleep of the player they are still on the
road. So whoever has to be somewhere at a certain hour is put there, if both he and the place are out of sight.}

; True if he is there, on foot or by this. False if somebody would have seen it, so ask again later.
Bool Function Put(Actor person, ObjectReference goal, Float within = 1500.0) Global
    If Near(person, goal, within)
        Return True
    EndIf
    If person.IsDead() || person.IsDisabled()
        Return False
    EndIf
    ; Is3DLoaded does not tell this. A room stays loaded for a while after the player has left it
    Actor player = Game.GetPlayer()
    If Near(player, person, 6000.0) || Near(player, goal, 6000.0)
        Return False
    EndIf
    person.MoveTo(goal)
    person.EvaluatePackage()
    Return True
EndFunction

; Are both in the same room, or outside and not far from each other? The city has the coordinates of the land
; around it. Something outside that is not loaded has no cell and no world, so its coordinates decide.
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
    Return Math.abs(thing.GetPositionX() - goal.GetPositionX()) < within && Math.abs(thing.GetPositionY() - goal.GetPositionY()) < within
EndFunction
