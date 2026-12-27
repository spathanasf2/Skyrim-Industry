Scriptname SICoinBag extends ObjectReference
{The bag beside whoever pays. It stands for the coin in their pocket, so whoever takes the bag takes that.}

SIPayline Property Line Auto

Event OnActivate(ObjectReference who)
    Line.Grab(who)
EndEvent
