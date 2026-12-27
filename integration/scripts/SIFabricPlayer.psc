Scriptname SIFabricPlayer extends ReferenceAlias
{On the player. Wakes the land when a save has been loaded.}

Event OnPlayerLoadGame()
    (GetOwningQuest() as SIFabricClock).Wake()
EndEvent
