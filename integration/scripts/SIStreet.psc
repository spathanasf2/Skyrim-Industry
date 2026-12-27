Scriptname SIStreet extends Quest
{Stands between the land and the parts of the mod that show it.

After every evening, every absence and every load SIFabricClock calls News(). A part only makes a note of it and does its
work a moment later, each at a moment of its own. So nobody holds up the clock, and nobody the others.

Before an evening it calls Before(). What has happened in the street since the last evening goes into the books then, part
by part and always in the same order: gold on the ground, the bag and the pay, the pockets of the guests, what was bought
and sold, rent and rooms. Each part does its own deeds. It takes a note away first, does the deed, and puts back what the
books did not want. So it may be asked twice, or while somebody else is asking it, and no coin is there twice. Each is
asked on a thread of its own. One that does not answer in time is left behind. What it still has to say goes into the books
later or the next evening.}

SIWares Property Wares Auto Hidden
{Hidden like all others, because the land can be built without them. A test says when one is forgotten.}
SIRooms Property Rooms Auto Hidden
SIUsher Property Usher Auto Hidden
SIPart Property Heap Auto Hidden
{Gold on the ground}
SIPart Property Payday Auto Hidden
SIPart Property Pockets Auto Hidden
{Of the guests. Whatever was taken out of them came there with the pay, so they follow it. SIUsher fills them, no news.}
SIPart Property Lodging Auto Hidden

Int Property Parts = 5 AutoReadOnly Hidden
{How many of them Hear() knows.}
Float Property Longest = 1.8 AutoReadOnly Hidden
{Seconds. No evening waits longer for all of them together, with the way to them two at most.}
Float Property Share = 0.2 AutoReadOnly Hidden
{So much of it is kept for each part that has not been asked yet.}
Int Property Evening = 0 Auto Hidden
{How often they have been asked}
Int Property Late = 0 Auto Hidden
{How often one of them was left behind, for tests.}
Int Property Moved = 0 Auto Hidden
{Coins and pieces that went into the books that way since the land joined, for tests.}

Int question = 0 ; Its number. There is one for each part and evening,
Int answered = 0 ; the last one that has an answer,
Int next = -1 ; and whom it is for, until a thread has taken it

Function News()
    If Wares
        Wares.News()
    EndIf
    If Rooms
        Rooms.News()
    EndIf
    If Usher
        Usher.News()
    EndIf
    If Heap
        Heap.News()
    EndIf
    If Payday
        Payday.News()
    EndIf
    If Lodging
        Lodging.News()
    EndIf
EndFunction

; The clock waits here. If somebody else has taken its place meanwhile, they have asked anew, and this one goes away.
; Time is counted in small steps, because the clock of the computer goes on while a window is open and begins anew after a
; load.
Function Before()
    Evening += 1
    Int me = Evening
    Float spent = 0.0
    Float mark = Utility.GetCurrentRealTime()
    Int k = 0
    While k < Parts && Evening == me
        question += 1
        Int mine = question
        next = k
        Float most = Longest - Share * (Parts - 1 - k)
        RegisterForSingleUpdate(0.01)
        While answered < mine && spent < most && Evening == me
            Utility.Wait(0.01)
            Float now = Utility.GetCurrentRealTime()
            If now - mark > Share
                spent += Share
            ElseIf now > mark
                spent += now - mark
            EndIf
            mark = now
        EndWhile
        If answered < mine
            Late += 1
        EndIf
        k += 1
    EndWhile
EndFunction

; Skyrim begins a new thread for each of these, also while an earlier one still waits for a part that is at work.
Event OnUpdate()
    Int k = next
    Int mine = question
    next = -1
    If k < 0
        Return
    EndIf
    Int n = Hear(k)
    Moved += n
    If answered < mine
        answered = mine
    EndIf
EndEvent

; The order of the parts is the one in which such things mostly happen.
Int Function Hear(Int k)
    If k == 0 && Heap
        Return Heap.Before()
    ElseIf k == 1 && Payday
        Return Payday.Before()
    ElseIf k == 2 && Pockets
        Return Pockets.Before()
    ElseIf k == 3 && Wares
        Return Wares.Before()
    ElseIf k == 4 && Lodging
        Return Lodging.Before()
    EndIf
    Return 0
EndFunction
