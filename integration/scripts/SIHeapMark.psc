Scriptname SIHeapMark extends ReferenceAlias
{The mark in the middle of a place where gold lies. As long as an alias holds it, no reset of its cell takes it away.}

SIHeap Property Keeper Auto

Event OnCellAttach()
    Keeper.Wake(0.1)
EndEvent

Event OnCellDetach()
    Keeper.Wake(0.1)
EndEvent
