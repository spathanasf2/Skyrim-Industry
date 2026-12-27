Scriptname SILodgingAnswer extends TopicInfo Hidden
{What follows from an answer about a bed at an inn.}

SILodging Property Lodging Auto
Int Property What Auto
{0: there is none left tonight. 1: a lodger gives up theirs.}

Function Fragment_0(ObjectReference speaker)
    If What == 1
        Lodging.Buy(speaker as Actor)
    Else
        Lodging.Turned()
    EndIf
EndFunction
