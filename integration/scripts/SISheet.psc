Scriptname SISheet extends ObjectReference
{Something with one page to read: the opening hours of the bank, and what is scratched into the door of the mine.}

Message Property Page Auto

; A second press while the page is open would open it again.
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
        GotoState("Closed") ; Whatever held it open is gone
    EndEvent
EndState
