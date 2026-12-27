Scriptname SIPayday extends SIPart
{The farms whose hands come for their pay in person. SIStreet knows only this script. It passes both calls on to the
script SIPayBag of each farm.}

SIPart[] Property Farms Auto

Int Function Before()
    Int moved = 0
    Int i = 0
    While i < Farms.Length
        moved += Farms[i].Before()
        i += 1
    EndWhile
    Return moved
EndFunction

Function News()
    Int i = 0
    While i < Farms.Length
        Farms[i].News()
        i += 1
    EndWhile
EndFunction
