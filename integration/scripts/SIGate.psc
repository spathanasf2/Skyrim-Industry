Scriptname SIGate extends ObjectReference
{The strongroom's gate. Once a visitor has left the bank, it is shut and locked again.}

Event OnCellDetach()
    SetOpen(False)
    Lock(True)
EndEvent
