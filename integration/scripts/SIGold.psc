Scriptname SIGold extends ObjectReference
{A purse, a sack or a piece of a heap. SIHeap knows what it holds.}

SIHeap Property Keeper Auto

Event OnActivate(ObjectReference who)
    Keeper.Take(self, who as Actor)
EndEvent
