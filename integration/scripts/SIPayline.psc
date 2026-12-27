Scriptname SIPayline extends Quest
{The line of people before whoever pays them at one farm, with real coin that goes from pocket to pocket.

SIPayBag calls Gather(), and people come and stand in the line. At six it calls Pay(), and one after the other steps
forward. Aliases of this quest hold them, so nobody needs a script or a package of their own. As soon as an alias lets
go of somebody, they do what they do otherwise.

Coin moves with one RemoveItem from one pocket into the other. So it can be late or missing, but never doubled or lost.
Whose turn it is stands in Next, which a save keeps. If the player goes away, nobody goes on: the books pay the rest. The
same holds if whoever pays does not come within a minute, or if their coin is gone and nobody has taken it.}

ObjectReference Property Desk Auto
{Where whoever pays stands.}
ObjectReference[] Property Marks Auto
{The places in the line, the one at the desk first.}
ObjectReference[] Property Bags Auto
{A small, a middling and a large bag of coin beside the desk. One of them shows how much is left.}
ObjectReference[] Property Fields Auto
{Where people can come from. Nobody sees them in the first one from the desk,}
Float Property Veiled Auto
{or from anywhere so near to it.}
MiscObject Property Gold Auto
Idle Property Gives Auto
Idle Property Takes Auto
WorldSpace Property Wilds Auto
{The land outside the walls. The city has the same coordinates.}
SIWatch Property Watch Auto
{Asks who has seen a theft, and sets the bounty for it.}

; The numbers of the aliases
Int Property ToBank = 1 AutoReadOnly Hidden
{On the way to the bank.}
Int Property FromBank = 2 AutoReadOnly Hidden
{On the way back.}
Int Property AtDesk = 3 AutoReadOnly Hidden
Int Property InLine = 4 AutoReadOnly Hidden
{The first of the places in the line. After as many as there are marks come as many for those who were not paid.}

Float Property Reach = 95.0 AutoReadOnly Hidden
{So near to a mark is there. People stop some way before it.}
Int Property Patience = 12 AutoReadOnly Hidden
{Looks, half a second and a little more apart, that whoever pays waits for somebody whose turn it is.}
Int Property Absence = 100 AutoReadOnly Hidden
{And so many that everybody waits for whoever pays, about a minute.}
Int Property Rooted = 3 AutoReadOnly Hidden
{So many reminders in a row find whoever pays on the same spot until somebody helps them, and as many again until they
have to come from somewhere else.}
Float Property Sight = 6000.0 AutoReadOnly Hidden
Float Property Longest = 1.0 AutoReadOnly Hidden
{Hours after which nobody goes on paying.}

Actor[] Property Hands Auto Hidden
Int[] Property Due Auto Hidden
{What each of them still has to get.}
Int[] Property Got Auto Hidden
{What each of them has got,}
Int[] Property Booked Auto Hidden
{and so much of it is in the books.}
Int[] Property Told Auto Hidden
{0 waits, 1 was called once and did not come, 2 got everything, 3 got too little, 4 did not come at all.}
Int Property Many = 0 Auto Hidden
Int Property Next = 0 Auto Hidden
{Whose turn it is. All before this one are done.}
Bool Property Paying = False Auto Hidden
Int Property Sour = 0 Auto Hidden
{So many stay around the desk because they were not paid.}
Float Property SourAt = 0.0 Auto Hidden
{When the last of them was not.}
Int Property Shows = 0 Auto Hidden
{Gestures that the game has accepted, for tests.}
Int Property Tries = 0 Auto Hidden
{Gestures that were asked for. Nobody holds out an empty hand.}
Int Property Helped = 0 Auto Hidden
{How often whoever pays was made to begin anew on the spot, and 100 for each time they had to come from the fields. For
tests.}
Int Property Ended = 0 Auto Hidden
{Why the last line broke off: 0 it did not, or somebody went away, 1 nobody came to pay, 2 their coin was gone.}

Float openedAt = 0.0
Int holder = 0
Int calls = 0 ; How often those who are not there yet are still asked to come
Int alone = 0 ; Looks since everybody has been waiting for whoever pays
Float stoodX = 0.0 ; Where the last reminder found whoever pays,
Float stoodY = 0.0
Int stood = 0 ; and how many in a row have found them there

SIPayer Function Purse()
    Return GetAlias(0) as SIPayer
EndFunction

ReferenceAlias Function Place(Int k)
    Return GetAlias(InLine + k) as ReferenceAlias
EndFunction

ReferenceAlias Function Corner(Int k)
    Return GetAlias(InLine + Marks.Length + k) as ReferenceAlias
EndFunction

; Whoever pays goes on an errand: ToBank or FromBank. 0: back to their own work.
Function Send(Int errand)
    Actor giver = Purse().Who()
    Int k = ToBank
    While k <= FromBank
        ReferenceAlias one = GetAlias(k) as ReferenceAlias
        If k == errand
            one.ForceRefTo(giver)
        ElseIf one.GetReference()
            one.Clear()
        EndIf
        k += 1
    EndWhile
    If giver
        giver.EvaluatePackage()
    EndIf
EndFunction

; People come and stand in the line, at most as many as there are places. coins is what each of them gets. Copies both
; rows, because those of the caller would change under it.
Function Gather(Actor[] them, Int[] coins, Int count)
    Close()
    If Sour > 0 ; From an earlier payday. Days have gone by at once
        Release()
    EndIf
    Hands = new Actor[16]
    Due = new Int[16]
    Got = new Int[16]
    Booked = new Int[16]
    Told = new Int[16]
    Next = 0
    Ended = 0
    alone = 0
    stood = 0
    Helped = 0
    Int i = 0
    While i < count && i < Marks.Length
        Hands[i] = them[i]
        Due[i] = coins[i]
        Hands[i].SetActorValue("Variable06", 1.0) ; Stands in the line
        i += 1
    EndWhile
    Many = i
    (GetAlias(AtDesk) as ReferenceAlias).ForceRefTo(Purse().Who())
    Purse().Who().EvaluatePackage()
    Stand()
    calls = 8
    RegisterForSingleUpdate(5.0)
EndFunction

; Before the pay everybody who is not there yet is asked every five seconds.
Function Ask()
    calls -= 1
    If Many == 0 || calls < 0
        Return
    EndIf
    RegisterForSingleUpdate(5.0)
    Remind()
EndFunction

; Some choose late what to do. So those who are not in their places are asked again.
Function Remind()
    Actor giver = Purse().Who()
    If giver.GetDistance(Desk) >= Reach
        giver.EvaluatePackage()
        Rouse(giver)
    EndIf
    Int first = Next
    Int i = first
    While i < Many && Next == first
        If Hands[i].GetDistance(Marks[i - first]) >= Reach
            Hands[i].EvaluatePackage()
        EndIf
        i += 1
    EndWhile
EndFunction

; Reminders do not reach everybody. Whoever watches a fight does not hear them, and the game still names our package:
; Severio stood 937 units away and looked at a giant until the line had given him up. So whoever does not move although
; nothing holds them begins anew on the spot, which takes them away from a fight and out of a seat. If that does not help
; either, they come from the fields, but only if the player sees neither how they go nor how they come.
Function Rouse(Actor giver)
    Float x = giver.GetPositionX()
    Float y = giver.GetPositionY()
    Bool moved = Math.abs(x - stoodX) + Math.abs(y - stoodY) > 30.0
    stoodX = x
    stoodY = y
    If moved || giver.IsInCombat() || giver.IsInDialogueWithPlayer() || giver.GetCurrentScene()
        stood = 0
        Return
    EndIf
    stood += 1
    If stood == Rooted
        Helped += 1
        giver.MoveTo(giver)
    ElseIf stood >= 2 * Rooted && Unseen(giver)
        ObjectReference from = Hidden()
        If from
            Helped += 100
            stood = 0
            giver.MoveTo(from)
        EndIf
    EndIf
EndFunction

; Whether the player looks elsewhere or is far away.
Bool Function Unseen(ObjectReference place)
    Actor player = Game.GetPlayer()
    Return Math.abs(player.GetHeadingAngle(place)) > 90.0 || !SIPlace.Near(player, place, 4000.0)
EndFunction

; One of the fields that the player does not see, or None.
ObjectReference Function Hidden()
    If SIPlace.Near(Game.GetPlayer(), Desk, Veiled) || Unseen(Fields[0])
        Return Fields[0]
    ElseIf Unseen(Fields[1])
        Return Fields[1]
    EndIf
    Return None
EndFunction

; Returns at once.
Function Pay()
    If Many > 0
        Paying = True
        openedAt = Hours()
        Purse().Put()
        RegisterForSingleUpdate(0.1)
    EndIf
EndFunction

Event OnUpdate()
    If Paying
        Serve()
    ElseIf calls > 0
        Ask()
    EndIf
EndEvent

; One after the other. A second caller takes over. So does the update that each turn asks for, if a load or an update of
; the script has left nobody in here.
Function Serve()
    holder += 1
    Int me = holder
    Actor giver = Purse().Who()
    Show()
    ; If they are dead, the coin lies with the body
    While GoesOn(me) && Next < Many && Ended == 0 && Seen() && !giver.IsDead()
        RegisterForSingleUpdate(40.0)
        Stand()
        Int left = Patience
        Int round = 0
        Bool come = Ready(giver)
        While !come && left > 0 && alone < Absence && GoesOn(me) && Seen() && !giver.IsDead()
            Utility.Wait(0.5)
            come = Ready(giver)
            round += 1
            If !come && round % 5 == 1
                RegisterForSingleUpdate(40.0) ; Nobody has to take over
                Remind()
            EndIf
            If giver.GetDistance(Desk) < Reach && !giver.IsInCombat() ; Nobody is late for somebody who is not there
                left -= 1
                alone = 0
            Else
                alone += 1
            EndIf
        EndWhile
        If GoesOn(me)
            If come && !Purse().Mend()
                Ended = 2
            ElseIf come
                Hand(me, giver)
            ElseIf left <= 0
                Miss()
            ElseIf alone >= Absence
                Ended = 1
            EndIf
        EndIf
    EndWhile
    If GoesOn(me)
        UnregisterForUpdate()
        Close()
    EndIf
EndFunction

Bool Function GoesOn(Int me)
    Return Paying && holder == me
EndFunction

; Whether the player could see it, and it is still that evening.
Bool Function Seen()
    Float gone = Hours() - openedAt
    Return gone >= 0.0 && gone < Longest && Watched(Sight)
EndFunction

; Whether the player is outside the walls and no farther than that from the desk.
Bool Function Watched(Float within)
    Actor player = Game.GetPlayer()
    Return player.GetWorldSpace() == Wilds && SIPlace.Near(player, Desk, within)
EndFunction

; Whoever is next stands before the one who pays. If the player has taken that place, they get their coin past him.
Bool Function Ready(Actor giver)
    Actor who = Hands[Next]
    If who.IsDead() || giver.GetDistance(Desk) >= Reach || giver.IsInCombat()
        Return False
    EndIf
    Float far = Reach
    If Game.GetPlayer().GetDistance(Marks[0]) < Reach
        far = 2.5 * Reach
    EndIf
    Return who.GetDistance(Marks[0]) < far
EndFunction

; Everybody who has not had a turn moves up. First all places, then the people: whoever is asked
; while they still have two places would keep the old one.
Function Stand()
    Int moved = 0
    Int k = 0
    While k < Marks.Length
        Int i = Next + k
        If i < Many
            If Place(k).GetReference() != Hands[i]
                Place(k).ForceRefTo(Hands[i])
                moved += 1
            EndIf
        ElseIf Place(k).GetReference()
            Place(k).Clear()
        EndIf
        k += 1
    EndWhile
    Int j = Next - 1 ; Whoever has just had a turn goes their way
    While moved > 0 && j < Many
        If j >= 0
            Hands[j].EvaluatePackage()
        EndIf
        j += 1
    EndWhile
EndFunction

; One hand-over takes its time. In that time another line can have begun, or the evening.
Function Hand(Int me, Actor giver)
    Int i = Next
    Actor who = Hands[i]
    who.SetLookAt(giver)
    giver.SetLookAt(who)
    If Rest(giver) > 0 ; Nobody holds out an empty hand
        Tries += 2
        Shows += giver.PlayIdle(Gives) as Int + who.PlayIdle(Takes) as Int
    EndIf
    Utility.Wait(1.2)
    ; From here to the end of the move nothing may wait. The pocket is asked now, because somebody may have been in it
    Int much = Rest(giver)
    If !GoesOn(me)
        Return
    EndIf
    If much > Due[i]
        much = Due[i]
    EndIf
    If who.IsDead() || giver.IsDead()
        much = 0
    EndIf
    Due[i] = Due[i] - much
    Got[i] = Got[i] + much
    Next = i + 1
    If much > 0
        giver.RemoveItem(Gold, much, True, who)
    EndIf
    Told[i] = 2
    If Due[i] > 0
        Told[i] = 3
        Corner(Sour).ForceRefTo(who) ; Stays around the desk
        Sour += 1
        SourAt = Hours()
        who.SetActorValue("Variable06", 2.0)
    Else
        who.SetActorValue("Variable06", 0.0)
    EndIf
    Utility.Wait(0.8)
    who.ClearLookAt()
EndFunction

; Coins of the bag that are really in that pocket.
Int Function Rest(Actor giver)
    Int lies = Purse().Lies
    Int coins = giver.GetItemCount(Gold)
    If coins > lies
        Return lies
    EndIf
    Return coins
EndFunction

; Whoever does not come when it is their turn has another one after everybody else, and then nothing from this hand. The
; books pay them later.
Function Miss()
    Int i = Next
    If Told[i] == 0 && i < Many - 1
        Actor who = Hands[i]
        Int coins = Due[i]
        While i < Many - 1
            Hands[i] = Hands[i + 1]
            Due[i] = Due[i + 1]
            Told[i] = Told[i + 1]
            i += 1
        EndWhile
        Hands[i] = who
        Due[i] = coins
        Told[i] = 1
    Else
        Told[i] = 4
        Hands[i].SetActorValue("Variable06", 0.0)
        Next = i + 1
    EndIf
EndFunction

; How much lies there, for everybody to see.
Function Show()
    Int coins = Purse().Lies
    Int size = -1
    If coins >= 120
        size = 2
    ElseIf coins >= 40
        size = 1
    ElseIf coins > 0
        size = 0
    EndIf
    Int i = 0
    While i < Bags.Length
        If i == size && Paying
            Bags[i].EnableNoWait()
        ElseIf !Bags[i].IsDisabled()
            Bags[i].DisableNoWait()
        EndIf
        i += 1
    EndWhile
EndFunction

; Somebody takes the bag from beside the desk, before everybody's eyes. Only the player can.
Function Grab(ObjectReference who)
    Actor giver = Purse().Who()
    If !Paying || who != Game.GetPlayer() || giver.IsDead()
        Return
    EndIf
    Int much = Rest(giver)
    If much > 0
        giver.RemoveItem(Gold, much, False, who)
        Watch.Report(much)
    EndIf
EndFunction

; No more coin goes from hand to hand. Everybody stays where they are.
Function Halt()
    calls = 0
    Paying = False
    holder += 1 ; Whoever is still serving stops
EndFunction

; Everybody goes their own way again, but those who got too little.
Function Close()
    Halt()
    Int k = 0
    While k < Marks.Length
        ObjectReference there = Place(k).GetReference()
        Actor who = there as Actor ; The plugin fills the places with a mark
        If there
            Place(k).Clear()
        EndIf
        If who
            If who.GetActorValue("Variable06") == 1.0
                who.SetActorValue("Variable06", 0.0)
            EndIf
            who.EvaluatePackage()
        EndIf
        k += 1
    EndWhile
    Show()
    ReferenceAlias one = GetAlias(AtDesk) as ReferenceAlias
    Actor giver = one.GetReference() as Actor
    If one.GetReference()
        one.Clear()
    EndIf
    If giver
        giver.ClearLookAt()
        giver.EvaluatePackage()
    EndIf
EndFunction

; It is late. Those who were not paid go home as well.
Function Release()
    Int k = 0
    While k < Marks.Length
        Free(k)
        k += 1
    EndWhile
    Sour = 0
EndFunction

; Whoever of them has gone to the inn after all does not come back when the last coin is gone.
Function Excuse()
    Int k = 0
    While k < Marks.Length
        ObjectReference who = Corner(k).GetReference()
        If who && !SIPlace.Near(who, Desk, 2000.0)
            Free(k)
        EndIf
        k += 1
    EndWhile
EndFunction

Function Free(Int k)
    ObjectReference there = Corner(k).GetReference()
    Actor who = there as Actor
    If there
        Corner(k).Clear()
    EndIf
    If who
        who.SetActorValue("Variable06", 0.0)
        who.EvaluatePackage()
    EndIf
EndFunction

Float Function Hours()
    Return Utility.GetCurrentGameTime() * 24.0
EndFunction
