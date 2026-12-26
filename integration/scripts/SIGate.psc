Scriptname SIGate extends ObjectReference
{On the strongroom's gate and on the trapdoor. Once a visitor has left the bank, both are shut and locked again.}

Event OnCellDetach()
    SetOpen(False)
    Lock(True)
EndEvent
