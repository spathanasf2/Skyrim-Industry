Scriptname SIProbeLoad extends ReferenceAlias
{On the player. Reports a loaded save to the probe.}

Event OnPlayerLoadGame()
    (GetOwningQuest() as SIProbe).Loaded()
EndEvent
