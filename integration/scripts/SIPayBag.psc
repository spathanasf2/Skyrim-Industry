Scriptname SIPayBag extends SIPart
{The bag with the pay of one farm, from the evening on which its master counts it out until the next one, on which the
books pay what is still owed.

The books decide the day, the sum and who gets what. Here people only do it. At half past seven whoever pays sets out
for the bank in town, has the coin at nine and is back at work before eleven. From then on the bag is in their pocket.
At half past five the hands come from the fields, and at six SIPayline pays them. At twelve past seven the evening
begins. What has really gone from hand to hand goes into the books then, what the player took or put in as well, and all
the rest the books pay by themselves.

So nothing is lost if nobody is there to see it, if whoever pays is dead, or if the farm has another master, for whom
nobody stands there. Then nobody walks and nobody waits.}

SIFabric Property Books Auto
SIFabricClock Property Clock Auto
{Knows whether the books are open.}
SIPockets Property Faces Auto
{Knows who stands for which home.}
SIPayline Property Line Auto
Actor Property Payer Auto
Int Property Farm Auto
{Its number in the books.}
ObjectReference Property Counter Auto
{In the bank, where visitors stand.}
ObjectReference[] Property Fields Auto
{Where the hands come from. From the desk nobody sees them there.}
ObjectReference Property InnDoor Auto
{The battle for Whiterun locks it, as soon as somebody comes into the city.}
Quest Property Siege Auto
{That battle. It begins at the farms, while the door is still open.}
WorldSpace Property City Auto

; Hours of payday
Float Property Leaves = 7.5 AutoReadOnly Hidden
Float Property Counted = 9.0 AutoReadOnly Hidden
Float Property Latest = 10.0 AutoReadOnly Hidden
{Whoever is not at the counter by then has been there without being seen.}
Float Property AtWork = 11.5 AutoReadOnly Hidden
Float Property Comes = 17.5 AutoReadOnly Hidden
Float Property Opens = 18.0 AutoReadOnly Hidden
Float Property Closes = 18.7 AutoReadOnly Hidden
{Later nobody begins any more.}
Float Property Evening = 19.2 AutoReadOnly Hidden
{The books pay what is left.}
Float Property Gone = 20.4 AutoReadOnly Hidden
{Whoever has coin for a mug after all is on the way to the inn by then.}
Float Property Night = 23.0 AutoReadOnly Hidden

Int Property Day = -1 Auto Hidden
{The evening of the books that pays what is counted out now. -1: nothing is.}
Int Property Master = -1 Auto Hidden
{The home that was master here when the mod came. Whoever pays stands for it.}
Int Property Stage = 0 Auto Hidden
{0 nothing to do, 1 the bag is still in town, 2 whoever pays goes to fetch it, 3 it is in their pocket, 4 the hands are
called, 5 they are being paid, 6 nobody does anything any more today}
Bool Property Back = False Auto Hidden
{They are on their way home with it.}
Int Property Paid = 0 Auto Hidden
{Coins that the line has given out and the books have written down, since the mod came. For tests.}
Int Property Robbed = 0 Auto Hidden
Int Property Behind = 0 Auto Hidden
{Stolen coins that the books still have at this farm. If somebody empties the bag while the evening is being reckoned, the
books have given that coin to the hands already. The till makes it good as soon as it can.}

; The hour of payday. The evening of day 5 lies in the night to the fifth midnight.
Float Function Hour()
    Return (Utility.GetCurrentGameTime() - Day + 1.0) * 24.0
EndFunction

; The hour of any day.
Float Function TimeOfDay()
    Float now = Utility.GetCurrentGameTime()
    Return (now - (now as Int)) * 24.0
EndFunction

Function News()
    RegisterForSingleUpdate(0.7)
EndFunction

Event OnUpdate()
    Look()
EndEvent

Event OnUpdateGameTime()
    Look()
EndEvent

Function Wake(Float hours)
    If hours < 0.03
        hours = 0.03
    EndIf
    RegisterForSingleUpdateGameTime(hours)
EndFunction

; Finds out what has to be done now and when to look again. What has been done stands in Stage, so a second caller goes
; on from there, and so does the first one after a load.
Function Look()
    If Books.sPhase == 4 && Day >= 0 && Books.mPayon[Farm] != Day
        Finish() ; The evening is over, or somebody has turned the calendar
    EndIf
    If Books.sPhase == 4 && Day < 0 && Books.mPayon[Farm] == Books.sDays + 1
        Begin()
    EndIf
    If Line.Sour > 0
        Float now = TimeOfDay()
        Bool stale = Line.Hours() - Line.SourAt > 12.0 ; It was yesterday
        If now >= Night || now < Comes - 2.0 || stale || Battle()
            Line.Release()
        Else
            Line.Excuse()
            If now < Gone
                Wake(Gone - now)
            ElseIf now + 0.4 < Night
                Wake(0.4)
            Else
                Wake(Night - now)
            EndIf
        EndIf
    EndIf
    If Day < 0 || Stage == 6
        Return
    EndIf
    If Payer.IsDead() || Payer.IsDisabled()
        Stage = 6
        Line.Close()
        Line.Send(0)
        Return
    EndIf
    Bool battle = Battle()
    If battle && (Stage == 2 || Back) ; Whoever is on the way turns round, and nobody sees how the bag comes
        If Stage == 2
            Stage = 1
        EndIf
        Back = False
        Line.Send(0)
    ElseIf battle && Stage >= 4 ; The hands run home
        Stage = 5
        Line.Close()
        Line.Release()
    EndIf
    Float at = Hour()
    If at >= Evening ; News() comes soon
        Return
    EndIf
    If Stage == 1
        If at >= Counted
            Take()
        ElseIf at < Leaves
            Wake(Leaves - at)
        ElseIf battle || !Around()
            Wake(Counted - at)
        Else
            Stage = 2
            Line.Send(Line.ToBank)
        EndIf
    EndIf
    If Stage == 2
        If at >= Latest || (at >= Counted && SIPlace.Near(Payer, Counter, 400.0))
            Take()
        Else
            Payer.EvaluatePackage() ; Some choose late
            Wake(0.1)
        EndIf
    EndIf
    If Stage == 3
        If Back && (at >= AtWork || SIPlace.Near(Payer, Line.Desk, 900.0))
            Back = False
            Line.Send(0)
        EndIf
        Line.Purse().Put() ; In case the game has not told anybody that they are loaded
        Line.Purse().Mend() ; And in case their pocket does not hold what the note says
        If Back
            Payer.EvaluatePackage()
            Wake(0.25)
        ElseIf at < Comes
            Wake(Comes - at)
        ElseIf at < Closes
            Call()
            If Stage == 3 ; Nobody would see it. Somebody may still come by
                Wake(0.1)
            EndIf
        Else
            Stage = 6
        EndIf
    EndIf
    If Stage == 4
        If Line.Many == 0 ; Somebody else is still calling them
            Wake(0.05)
        ElseIf at >= Opens
            Stage = 5
            Line.Pay()
        Else
            Wake(Opens - at)
        EndIf
    EndIf
    If Stage == 5
        If Line.Paying
            Wake(0.1)
        Else
            Stage = 6
            If Clock.Open() ; So that there is less to do in the evening, when everybody has something to tell
                Tell()
            EndIf
        EndIf
    EndIf
EndFunction

; Tomorrow is payday, and the coin lies there.
Function Begin()
    Day = Books.sDays + 1
    Stage = 1
    Back = False
    Int owner = Books.mOwner[Farm]
    If Master < 0
        Master = owner
    EndIf
    If owner < 0 || owner != Master || Payer.IsDead()
        Stage = 6
    ElseIf Books.mLaid[Farm] == 0
        Stage = 3 ; Nothing to fetch. The hands come all the same, and somebody may still give their master coin for them
        Line.Purse().Fill(0)
    EndIf
EndFunction

; The books have paid. What is still in the pocket goes back.
Function Finish()
    Line.Close()
    Line.Send(0)
    Line.Purse().Empty()
    If Payer.IsDead() && Line.Purse().GetReference()
        Line.Purse().Clear() ; As long as an alias holds a body, the game never takes it away
    EndIf
    Day = -1
    Stage = 0
    Back = False
EndFunction

; The bag changes hands in the bank, or nobody has seen that. Two may come here at once, and the second one is too late.
Function Take()
    If Stage > 2
        Return
    EndIf
    Bool walks = Stage == 2
    Stage = 3
    Back = walks
    Line.Purse().Fill(Books.mLaid[Farm])
    If walks
        Line.Send(Line.FromBank)
    EndIf
EndFunction

; Whether the player could meet somebody on the way between the farm and the bank. Whoever is in a house can come out.
Bool Function Around()
    Actor player = Game.GetPlayer()
    Cell room = player.GetParentCell()
    If (room && room.IsInterior()) || player.GetWorldSpace() == City
        Return True
    EndIf
    Return Line.Watched(15000.0)
EndFunction

; Nobody walks to the bank or is paid before the walls while the battle lasts. It has begun as soon as the player has
; said that they will be there.
Bool Function Battle()
    Return InnDoor.IsLocked() || (Siege.IsRunning() && Siege.GetStageDone(1) && !Siege.GetStageDone(255))
EndFunction

; The hands come from behind the house or the mill. If the player is right there, they come from farther away. Whoever
; is loaded already walks from where they are.
Function Call()
    If Battle() || !Line.Watched(Line.Sight)
        Return
    EndIf
    Line.Many = 0 ; Nobody is there yet
    Stage = 4 ; Before anything that takes its time, or a second caller would call them too
    Int n = Faces.Muster(Farm)
    Actor[] all = Faces.Crew
    Int[] owed = Faces.Due
    Actor[] them = new Actor[16]
    Int[] coins = new Int[16]
    Int many = 0
    Int i = 0
    While i < n
        If owed[i] > 0 && !all[i].IsDisabled() ; Whoever is out of town or has everything does not come
            them[many] = all[i]
            coins[many] = owed[i]
            many += 1
        EndIf
        i += 1
    EndWhile
    If many == 0
        Stage = 6
        Return
    EndIf
    ObjectReference from = Fields[0]
    If SIPlace.Near(Game.GetPlayer(), from, 900.0)
        from = Fields[1]
    EndIf
    If !Payer.Is3DLoaded() && !SIPlace.Near(Payer, Line.Desk, 4000.0)
        Payer.MoveTo(from, 0.0, 70.0) ; Hours have gone by at once, and they are still in town. Nobody else stands there
    EndIf
    i = 0
    While i < many && i < Line.Marks.Length
        If !them[i].Is3DLoaded()
            them[i].MoveTo(from, 70.0 * (i % 4) - 70.0, -70.0 * (i / 4))
        EndIf
        i += 1
    EndWhile
    Line.Gather(them, coins, many)
EndFunction

; SIStreet asks before the books reckon the evening.
Int Function Before()
    Line.Halt()
    Return Tell()
EndFunction

; What has happened since the last time goes into the books. Each note is taken away before the deed, so two may come
; here at once.
Int Function Tell()
    SIPayer purse = Line.Purse()
    Int moved = 0
    Int[] coin = Books.mCoin
    Int n = purse.Brought
    purse.Brought = purse.Brought - n
    If n > 0 ; The books have none of the player's coin, so it comes in for the deed
        coin[510] = coin[510] + n
        Int took = Books.Refill(Farm, n)
        coin[510] = coin[510] - (n - took)
        moved += took
    EndIf
    ; Before the pay. If the evening does not wait any longer, it must not give out what is gone
    n = purse.Stolen
    purse.Stolen = purse.Stolen - n
    Int lost = 0
    If n > 0
        lost = Books.Snatch(Farm, n)
        Behind += n - lost
    EndIf
    n = coin[Farm] - Books.mLaid[Farm] ; Never what lies there for the next payday
    If n > Behind
        n = Behind
    EndIf
    If n > 0
        Behind -= n
        Int more = Books.Take(Farm, n) ; However much that is, it was one theft, so no robber's sack counts here
        Behind += n - more
        lost += more
    EndIf
    If lost > 0
        coin[510] = coin[510] - lost
        Robbed += lost
        moved += lost
    EndIf
    Int[] got = Line.Got
    Int[] told = Line.Booked
    Int i = 0
    While i < Line.Many
        n = got[i] - told[i]
        told[i] = told[i] + n
        If n > 0
            Int booked = Faces.Handed(Farm, Line.Hands[i], n)
            Paid += booked
            moved += booked
        EndIf
        i += 1
    EndWhile
    Return moved
EndFunction
