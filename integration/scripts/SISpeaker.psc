Scriptname SISpeaker extends ReferenceAlias
{On everybody who speaks. Keeps the figures of SITalk fresh while he is near the player.}

Event OnInit() ; In an old save he may stand before the player already when the quest starts
    Watch()
EndEvent

Event OnLoad()
    Watch()
EndEvent

Event OnUpdate()
    Watch()
EndEvent

Function Watch()
    ObjectReference me = GetReference()
    If me && me.Is3DLoaded()
        RegisterForSingleUpdate(5.0)
        (GetOwningQuest() as SITalk).Look()
    EndIf
EndFunction
