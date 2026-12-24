Scriptname SIErrand extends Quest
{Sends somebody to a place on foot, on its own thread. That can take minutes or never end, and
the tour must not wait for it. Not part of the mod.}

Actor Property Walker Auto Hidden
ObjectReference Property Goal Auto Hidden
Bool Property Done = False Auto Hidden

Event OnUpdate()
    Walker.PathToReference(Goal, 0.5)
    Done = True
EndEvent
