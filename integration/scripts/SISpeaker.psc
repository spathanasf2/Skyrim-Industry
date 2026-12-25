Scriptname SISpeaker extends ReferenceAlias
{Keeps the figures fresh while its person is near.}

Event OnInit() ; He may stand before the player already when the quest starts in an old save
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
