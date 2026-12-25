Scriptname SIShelf extends ObjectReference
{Lays out the smith's stock so that a passer-by can see it shrink.}

SIBranch Property Branch Auto
ObjectReference[] Property Stacks Auto
{Placed and disabled. One stack stands for up to five ingots.}
ObjectReference[] Property Blades Auto
{Placed and disabled. One for every five swords on the rack, so the wall is bare before the rack is empty.}

Event OnLoad()
    Arrange()
EndEvent

Event OnUpdate()
    Arrange()
EndEvent

; Repeats only while somebody is near enough to see it. Counts the crate first, because
; the books learn of a theft only when somebody looks.
Function Arrange()
    If Is3DLoaded()
        RegisterForSingleUpdate(5.0)
        Branch.Refresh()
        Lay(Stacks, (Branch.IronStock + 4) / 5)
        Lay(Blades, Branch.SwordStock / 5)
    EndIf
EndFunction

Function Lay(ObjectReference[] row, Int count)
    Int i = 0
    While i < row.Length
        If i < count && row[i].IsDisabled()
            row[i].EnableNoWait()
        ElseIf i >= count && !row[i].IsDisabled()
            row[i].DisableNoWait()
        EndIf
        i += 1
    EndWhile
EndFunction
