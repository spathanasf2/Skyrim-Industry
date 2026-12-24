Scriptname SIProbeStart extends Quest
{Counts how often a start-enabled quest is initialised.}

Int count = 0

Event OnInit()
    count += 1
EndEvent

Int Property Inits Hidden
    Int Function Get()
        Return count
    EndFunction
EndProperty
