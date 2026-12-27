Scriptname SIPart extends Quest
{A part of the mod that shows the land in the street. All of them are asked before an evening and told after it. This is
only the shape of the two calls, so whoever makes them does not have to know the script behind it. It names no other
script, because then a change in that one would mean to compile every part again.}

; Before the land reckons an evening: whatever has happened in the street since the last one goes into the books now.
; Returns how many coins or pieces that were, for tests. Take a note away before the deed, never after it, and do not wait.
Int Function Before()
    Return 0
EndFunction

; There are new numbers, after an evening, an absence or a load. Only make a note and work a moment later.
Function News()
EndFunction
