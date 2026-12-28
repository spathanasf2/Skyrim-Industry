Scriptname SILodgingTest extends Quest
{Rooms at the two inns with nobody at the keyboard. It writes the numbers of the land for an evening, so that it knows
what has to be seen. Not part of the mod.}

SILodging Property Lodging Auto
SIFabricClock Property Clock Auto
SIUsher Property Porter Auto
GlobalVariable Property Step Auto
{How the next talk begins: 1 it asks a keeper for a room by itself, 2 it asks a lodger for the bed, 3 with a short greeting
and the list of the player, 0 as in the stock game.}
ObjectReference[] Property Arrivals Auto
{Just inside the door of each inn.}
ObjectReference Property Elsewhere Auto
{In the inn of Riverwood.}
Actor[] Property Hosts Auto
Actor[] Property Talkers Auto
{They begin to talk to a new player by themselves.}
ObjectReference[] Property Seats Auto
{In the order of the people. The lodger has none.}
ObjectReference Property Quiet Auto
Float[] Property Xs Auto
{Views: where the player stands, then what they look at.}
Float[] Property Ys Auto
Float[] Property Zs Auto
Float[] Property Easts Auto
Float[] Property Norths Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

String log = "SILodgingTest"
Bool started = False
Int shot = 0
Actor player
MiscObject gold

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(6.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog(log)
    Debug.SetGodMode(True)
    player = Game.GetPlayer()
    gold = Lodging.Gold
    TimeScale.SetValue(1.0)
    Game.ForceFirstPerson()
    Int i = Talkers.Length
    While i > 0
        i -= 1
        Talkers[i].Disable()
    EndWhile
    player.MoveTo(Quiet)
    player.AddItem(gold, 1000, True)
    Until(20.4)
    Elsewhere()

    ; A quiet evening in the Mare: one room of three is left
    Tonight(0, 3, 2, 9, 1)
    Enter(0)
    List(0, "Hulda has a room for 18")
    ; Two hours later the house is full. Nobody has seen how they came
    player.MoveTo(Quiet)
    Tonight(0, 3, 3, 9, 4)
    Until(22.4)
    Enter(0)
    List(0, "Hulda has none left")
    Ask(Hosts[0], 1, "full", 0)
    Hall(0, 3)
    Climb(0)
    View(0, "the bed for rent is taken")
    Refuse()
    Sale()
    ; Late in the evening those without a bed lie down
    Until(23.1)
    Hall(0, 0)
    View(1, "they sleep on the floor of the Mare")
    ; At noon every room is empty
    player.MoveTo(Quiet)
    Until(12.3)
    Rest("noon", 0)
    ; Whoever comes by day pays the price of the day
    Tonight(0, 3, 3, 22, 4)
    Enter(0)
    Ownership("day", 0)
    List(0, "Hulda has a room for 22")
    Ask(Hosts[0], 1, "rent", 0)
    Lead()
    Ownership("mine", 0)
    ; The evening is reckoned. A full house does not take away what is paid for
    player.MoveTo(Quiet)
    Int before = Lodging.Owed[0]
    Until(20.4)
    Say("booked," + before + "," + Lodging.Owed[0])
    Tonight(0, 3, 3, 9, 4)
    Ownership("kept", 0)
    ; A day after the rent the stock script has taken the bed back, and somebody else has it
    Until(13.5)
    Until(20.4)
    Tonight(0, 3, 3, 9, 4)
    Ownership("next", 0)

    ; The Bee and Barb
    Tonight(1, 4, 4, 5, 3)
    Until(22.4)
    Enter(1)
    List(1, "Keerava has none left")
    Ask(Hosts[1], 1, "bee", 1)
    Hall(1, 3)
    Climb(1)
    View(3, "the bed for rent at the Bee is taken")
    Tonight(1, 4, 3, 5, 3)
    List(1, "Keerava has a room for 12")
    Say("done," + shot)
    Debug.CloseUserLog(log)
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

Function Say(String what)
    Debug.TraceUser(log, "lodging," + what)
EndFunction

Function Shoot(String title)
    shot += 1
    Debug.TraceUser(log, shot + "|picture|" + title)
    Utility.Wait(1.5)
EndFunction

; The next time that the clock shows this hour. If an evening lies between, the land works it off first.
Function Until(Float hour)
    Calm() ; Or it would not notice that hours have gone by
    If GameHour.GetValue() > hour
        hour += 24.0
    EndIf
    Int day = Lodging.Books.sDays
    GameHour.SetValue(hour)
    Utility.Wait(2.0)
    Int turns = 0
    While turns < 30 && (Clock.Behind() > 0 || Lodging.Books.sPhase != 4)
        turns += 1
        Utility.Wait(1.0)
    EndWhile
    If Lodging.Books.sDays != day
        Utility.Wait(4.0) ; It tells the inns a moment later, and they need another
    EndIf
    Utility.Wait(2.0)
    Say("hour," + hour + "," + Lodging.Books.sDays + "," + turns)
EndFunction

; SIUsher has looked often enough after the last news.
Function Calm()
    Int turns = 0
    While !Porter.Settled && turns < 40
        turns += 1
        Utility.Wait(1.0)
    EndWhile
EndFunction

; What the land has reckoned for tonight, as this test wants it: rooms, how many are taken, their price at first, and how
; many parties have none.
Function Tonight(Int inn, Int all, Int slept, Int price, Int outside)
    Int t = Lodging.Towns[inn]
    SIFabric books = Lodging.Books
    books.mBeds[t] = all
    books.mSlept[t] = slept
    books.mBed[t] = price
    books.mOutside[t] = outside
    books.mSleeper[t] = 224 + t ; Somebody who lives in the land
    Int looks = Lodging.Looks
    Lodging.News()
    Int turns = 0
    While Lodging.Looks == looks && turns < 50
        turns += 1
        Utility.Wait(0.2)
    EndWhile
    String row = inn + "," + all + "," + slept + "," + price + "," + outside
    Say("tonight," + row + "," + Lodging.Rooms[inn] + "," + Lodging.Cost[inn])
EndFunction

Function Elsewhere()
    player.MoveTo(Elsewhere)
    Utility.Wait(3.0)
    Say("elsewhere," + Lodging.RoomCost.GetValueInt() + "," + Lodging.Left.GetValueInt())
EndFunction

; How long after the player has come in are the words of the keeper right? Nobody tells SILodging here.
Function Enter(Int inn)
    Calm()
    player.MoveTo(Arrivals[inn])
    Float since = Utility.GetCurrentRealTime()
    While !Told(inn) && Utility.GetCurrentRealTime() - since < 8.0
        Utility.Wait(0.1)
    EndWhile
    String row = inn + "," + (Utility.GetCurrentRealTime() - since)
    Say("enter," + row + "," + Lodging.RoomCost.GetValueInt() + "," + Lodging.Left.GetValueInt())
    Utility.Wait(3.0)
EndFunction

Bool Function Told(Int inn)
    Return Lodging.RoomCost.GetValueInt() == Lodging.Cost[inn] && Lodging.Left.GetValueInt() == Lodging.Rooms[inn]
EndFunction

; Before somebody, face to face.
Function Face(Actor who)
    player.MoveTo(who, 75.0 * Math.Sin(who.GetAngleZ()), 75.0 * Math.Cos(who.GetAngleZ()), 8.0)
    Utility.Wait(0.5)
    player.SetAngle(0.0, 0.0, player.GetAngleZ() + player.GetHeadingAngle(who))
    Utility.Wait(0.5)
EndFunction

; The list of the player with its figure. Only a picture can show it. Whoever has just been in another talk does not
; listen at first.
Function List(Int inn, String title)
    Step.SetValueInt(3)
    Int tries = 0
    Bool talks = False
    While !talks && tries < 4
        tries += 1
        Face(Hosts[inn])
        Hosts[inn].Activate(player)
        Utility.Wait(4.5) ; The greeting comes first
        talks = Hosts[inn].IsInDialogueWithPlayer()
        If !talks
            Utility.Wait(3.0)
        EndIf
    EndWhile
    Say("list," + inn + "," + (talks as Int) + "," + tries)
    Shoot(title)
    Step.SetValueInt(0)
    Leave(Hosts[inn])
EndFunction

; A speaker who is gone ends the talk. Skyrim makes people wait five seconds between two of them.
Function Leave(Actor who)
    who.Disable()
    Utility.Wait(1.0)
    who.Enable()
    Utility.Wait(5.5)
EndFunction

; The same talk as with somebody at the keyboard: a greeting of this test goes on to the topic by itself. The keeper gives
; the first answer that fits, ours or one of the stock game.
Function Ask(Actor who, Int kind, String name, Int inn)
    Int coin = player.GetItemCount(gold)
    Int theirs = who.GetItemCount(gold)
    Int turned = Lodging.Refused
    Step.SetValueInt(kind)
    Int tries = 0
    While player.GetItemCount(gold) == coin && Lodging.Refused == turned && tries < 4
        tries += 1
        If !who.IsInDialogueWithPlayer()
            Face(who)
            who.Activate(player)
        EndIf
        Float since = Utility.GetCurrentRealTime()
        Bool heard = False
        While !heard && Utility.GetCurrentRealTime() - since < 7.0
            Utility.Wait(0.25)
            heard = player.GetItemCount(gold) != coin || Lodging.Refused != turned
        EndWhile
    EndWhile
    Utility.Wait(1.5)
    Step.SetValueInt(0)
    String row = name + "," + tries + "," + (Lodging.Refused - turned) + "," + (coin - player.GetItemCount(gold))
    Say("ask," + row + "," + (who.GetItemCount(gold) - theirs) + "," + (Hosts[inn].GetActorValue("Variable09") as Int) + "," + Whose(inn))
    If name != "rent" && kind == 1 ; Whoever has let a room shows the way
        Leave(who)
    EndIf
EndFunction

; The keeper goes ahead and waits for whoever does not follow. The stock package ends 250 units before the bed, and
; people stop a little earlier.
Function Lead()
    ObjectReference bed = Lodging.Beds[0]
    Float since = Utility.GetCurrentRealTime()
    While Hosts[0].GetDistance(bed) > 330.0 && Utility.GetCurrentRealTime() - since < 110.0
        Utility.Wait(3.0)
        If player.GetDistance(Hosts[0]) > 250.0 ; Three steps behind
            Float turn = Hosts[0].GetAngleZ()
            player.MoveTo(Hosts[0], -90.0 * Math.Sin(turn), -90.0 * Math.Cos(turn), 8.0)
        EndIf
    EndWhile
    Say("leads," + (Utility.GetCurrentRealTime() - since) + "," + Hosts[0].GetDistance(bed))
EndFunction

; 1 the player, 2 the keeper, 3 the lodgers, 0 somebody else
Int Function Whose(Int inn)
    ObjectReference bed = Lodging.Beds[inn]
    If bed.GetActorOwner() == player.GetActorBase()
        Return 1
    ElseIf bed.GetActorOwner() == Lodging.Keepers[inn]
        Return 2
    ElseIf bed.GetFactionOwner() == Lodging.Guild
        Return 3
    EndIf
    Return 0
EndFunction

Function Ownership(String when, Int inn)
    String row = when + "," + inn + "," + Whose(inn) + "," + Lodging.Holder[inn] + "," + Lodging.Taken[inn].GetValueInt()
    Say("owner," + row + "," + (Hosts[inn].GetActorValue("Variable09") as Int))
EndFunction

; The people without a bed. sits: 3 if they have to sit there, 0 if they have to lie. Each has a while to get there.
Function Hall(Int inn, Int sits)
    Int i = 1
    While i < 3
        Actor who = Lodging.People[inn * 3 + i]
        ObjectReference place = Seats[inn * 3 + i]
        If sits == 0
            place = Lodging.Kits[inn * 3 + i]
        EndIf
        Float since = Utility.GetCurrentRealTime()
        Bool there = False
        While !there && Utility.GetCurrentRealTime() - since < 45.0
            Utility.Wait(1.0)
            there = (sits == 3 && who.GetSitState() == 3) || (sits == 0 && who.GetSleepState() == 3)
        EndWhile
        String row = inn + "," + sits + "," + i + "," + (Utility.GetCurrentRealTime() - since)
        row += "," + who.GetDistance(place) + "," + who.GetSitState() + "," + who.GetSleepState()
        Say("hall," + row + "," + (Lodging.Kits[inn * 3 + i].IsDisabled() as Int))
        i += 1
    EndWhile
    If sits == 3
        View(1 + inn * 3, "somebody waits in the hall, inn " + inn)
        View(2 + inn * 3, "somebody else waits there, inn " + inn)
    EndIf
EndFunction

; The lodger sleeps already. Once more from the street door, now on foot past everything that lies there.
; The bard can call them to his audience on the way. That takes forty seconds
Function Climb(Int inn)
    Actor who = Lodging.People[inn * 3]
    ObjectReference bed = Lodging.Beds[inn]
    Say("bed," + inn + "," + who.GetDistance(bed) + "," + who.GetSleepState())
    who.MoveTo(Arrivals[inn])
    who.EvaluatePackage()
    Float since = Utility.GetCurrentRealTime()
    Float far = who.GetDistance(bed)
    While who.GetSleepState() != 3 && Utility.GetCurrentRealTime() - since < 110.0
        Utility.Wait(2.0)
    EndWhile
    String row = inn + "," + far + "," + who.GetDistance(bed) + "," + who.GetSleepState()
    Say("climb," + row + "," + (Utility.GetCurrentRealTime() - since))
EndFunction

Function View(Int i, String title)
    Float east = Easts[i] - Xs[i]
    Float north = Norths[i] - Ys[i]
    Float heading = 90.0
    If east < 0.0
        heading = 270.0
    EndIf
    If north != 0.0
        heading = Math.atan(east / north)
        If north < 0.0
            heading += 180.0
        EndIf
    EndIf
    player.SetPosition(Xs[i], Ys[i], Zs[i])
    player.SetAngle(0.0, 0.0, heading)
    Utility.Wait(1.5)
    Shoot(title)
EndFunction

; The player tries the bed all the same.
Function Refuse()
    ObjectReference bed = Lodging.Beds[0]
    bed.Activate(player)
    Utility.WaitMenuMode(0.5)
    Bool window = Utility.IsInMenuMode()
    Say("refused," + (window as Int) + "," + Lodging.People[0].GetSleepState())
    If window ; Nobody could close it
        Say("done,0")
        Debug.CloseUserLog(log)
        Debug.QuitGame()
    EndIf
EndFunction

; The lodger sells the bed, gets up and goes down to the bedroll. Every two seconds it says where they are, the number of their
; package at SIUsher, whether they sleep, and how often they have had to begin anew.
Function Sale()
    Actor who = Lodging.People[0]
    Ask(who, 2, "buy", 0)
    Float since = Utility.GetCurrentRealTime()
    ObjectReference roll = Lodging.Kits[0]
    Int helped = Porter.Helped
    Float gone = 0.0
    While (who.GetSleepState() != 3 || who.GetDistance(roll) > 90.0) && gone < 110.0
        Utility.Wait(2.0)
        gone = Utility.GetCurrentRealTime() - since
        String here = gone + "," + who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetPositionZ()
        Int way = Porter.Evenings.Find(who.GetCurrentPackage())
        Say("goes," + here + "," + way + "," + who.GetSleepState() + "," + (Porter.Helped - helped))
    EndWhile
    Int sleeper = Lodging.Books.mSleeper[Lodging.Towns[0]]
    String row = who.GetDistance(roll) + "," + who.GetSleepState() + "," + (Utility.GetCurrentRealTime() - since)
    Say("down," + row + "," + sleeper)
    Ownership("bought", 0)
EndFunction

; Who is still there, what still lies there, and what the lodger has in the pocket.
Function Rest(String when, Int inn)
    Calm()
    Lodging.News() ; Once more, now that they have gone
    Utility.Wait(3.0)
    Int left = 0
    Int lies = 0
    Int i = inn * 3
    While i < inn * 3 + 3
        If Lodging.People[i].GetParentCell() == Lodging.Beds[inn].GetParentCell()
            left += 1
        EndIf
        If !Lodging.Kits[i].IsDisabled()
            lies += 1
        EndIf
        i += 1
    EndWhile
    Say("rest," + when + "," + left + "," + lies + "," + Lodging.People[inn * 3].GetItemCount(gold) + "," + Whose(inn))
EndFunction
