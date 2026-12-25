Scriptname SISheet extends ObjectReference
{A sheet with one page.}
Message Property Page Auto
Auto State Closed
    Event OnActivate(ObjectReference who)
        GotoState("Open")
        If who == Game.GetPlayer()
            Page.Show()
        EndIf
        GotoState("Closed")
    EndEvent
EndState
State Open
    Event OnActivate(ObjectReference who)
    EndEvent
    Event OnLoad()
        GotoState("Closed")
    EndEvent
EndState
