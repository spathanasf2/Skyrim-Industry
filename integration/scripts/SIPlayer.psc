Scriptname SIPlayer extends ReferenceAlias
{On the player. Tells the branch when a save has been loaded.}

Event OnPlayerLoadGame()
    (GetOwningQuest() as SIBranch).Loaded()
EndEvent
