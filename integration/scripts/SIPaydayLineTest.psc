Scriptname SIPaydayLineTest extends Quest
{Plays the payday of both farms in the finished mod. Whoever pays at Chillfurrow sets out in the morning, has the coin
in the bank and comes home with it. In the evening everybody is paid there. At Pelagia the bag is taken from beside the
desk after half of them, the player dies and loads, and the unpaid stay. A week later somebody dies with the bag in the
pocket. session_payday.py says what has to come of it. Not part of the mod.

Nothing here waits for ever. Whoever does not come is named with place and package, and the test goes on.}

SIFabric Property Books Auto
SIPayBag[] Property Farms Auto
{Chillfurrow, Pelagia}
SIPayline[] Property Lines Auto
MiscObject Property Gold Auto
Faction Property Hold Auto
Package Property Fetches Auto
Package[] Property Pays Auto
{What leads whoever pays to the desk of each farm.}
ObjectReference Property Gate Auto
{Before the gate of the town.}
ObjectReference Property Inn Auto
{Something that stands in the Bannered Mare.}
ObjectReference Property Quiet Auto
ObjectReference Property Courier Auto
{He would step before the camera.}
Actor Property Giant Auto
{The Companions fight him near Pelagia Farm as soon as somebody comes there for the first time.}
GlobalVariable Property Mug Auto
{What a mug costs. Whoever has less does not go to the inn.}
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Actor player
Bool started = False
Int shot = 0
Int own = 0
Float since = 0.0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(6.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SIPaydayLineTest")
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
    player = Game.GetPlayer()
    own = player.GetItemCount(Gold)
    player.MoveTo(Quiet)
    TimeScale.SetValue(20.0)
    Utility.Wait(20.0) ; The bank moves house first
    Eve()
    Say("eve," + Books.sDays + "," + Books.mLaid[18] + "," + Books.mLaid[17])
    Morning()
    Paid()
    Robbed()
    Evening()
    Killed()
    Say("done," + shot)
    Debug.CloseUserLog("SIPaydayLineTest")
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

; --- The way of the bag

Function Morning()
    SIPayBag day = Farms[0]
    SIPayline line = Lines[0]
    Actor payer = day.Payer
    player.MoveTo(line.Desk)
    GameHour.SetValue(GameHour.GetValue() + 24.0 - 19.4 + 7.4)
    Look(31850.0, -10000.0, -4110.0, 275.0)
    Mark()
    While (payer.GetCurrentPackage() != Fetches || !payer.Is3DLoaded()) && Gone() < 60.0
        Utility.Wait(0.5)
    EndWhile
    Float x = payer.GetPositionX()
    Float y = payer.GetPositionY()
    Say("out," + (payer.GetCurrentPackage() == Fetches) as Int + "," + Gone() + "," + GameHour.GetValue() + "," + payer.GetItemCount(Gold))
    Utility.Wait(20.0)
    Say("way," + Way(payer, x, y) + "," + payer.GetDistance(day.Counter))
    ; The rest of the way to the bank, from before the gate
    payer.MoveTo(Gate)
    player.MoveTo(day.Counter)
    GameHour.SetValue(8.6)
    Look(-150.0, 60.0, 67.0, 300.0)
    Mark()
    While payer.GetParentCell() != day.Counter.GetParentCell() && Gone() < 150.0
        Utility.Wait(0.5)
    EndWhile
    Say("bank," + (payer.GetParentCell() == day.Counter.GetParentCell()) as Int + "," + Gone() + "," + GameHour.GetValue() + "," + payer.GetItemCount(Gold))
    If GameHour.GetValue() < 8.95
        GameHour.SetValue(8.95)
    EndIf
    Mark()
    While day.Stage != 3 && Gone() < 60.0
        Utility.Wait(0.5)
    EndWhile
    Float hour = GameHour.GetValue()
    Pocket(0)
    Say("fetched," + day.Stage + "," + payer.GetDistance(day.Counter) + "," + hour + "," + payer.GetItemCount(Gold) + "," + line.Purse().Lies + "," + line.Purse().Again)
    Picture("whoever pays at Chillfurrow stands in the bank and has just got the bag")
    x = payer.GetPositionX()
    y = payer.GetPositionY()
    Utility.Wait(10.0)
    Say("leaves," + Way(payer, x, y) + "," + (payer.GetParentCell() == day.Counter.GetParentCell()) as Int)
    ; And the last part of the way home
    payer.MoveTo(line.Fields[0])
    player.MoveTo(line.Desk)
    GameHour.SetValue(10.4)
    Look(31850.0, -10000.0, -4110.0, 290.0)
    Mark()
    While day.Back && Gone() < 60.0
        Utility.Wait(0.5)
    EndWhile
    Utility.Wait(3.0)
    Pocket(1)
    Say("home," + (!day.Back) as Int + "," + Gone() + "," + GameHour.GetValue() + "," + payer.GetItemCount(Gold) + "," + line.Purse().Again)
    Picture("they are back at the farm with the bag in the pocket")
EndFunction

; The coin that lies in the pocket and the note about it, every second until they agree, for ten seconds at most. The till
; is where the coin comes from.
Function Pocket(Int place)
    SIPayer purse = Lines[0].Purse()
    Float began = Utility.GetCurrentRealTime()
    Int coins = -1
    Int round = 0
    While round < 10 && coins < purse.Lies
        coins = purse.Who().GetItemCount(Gold)
        Say("pocket," + place + "," + (Utility.GetCurrentRealTime() - began) + "," + coins + "," + purse.Lies + "," + purse.Till.GetItemCount(Gold) + "," + purse.Again + "," + purse.Loads)
        round += 1
        Utility.Wait(1.0)
    EndWhile
EndFunction

; --- Chillfurrow. Everybody is paid

Function Paid()
    SIPayBag day = Farms[0]
    SIPayline line = Lines[0]
    GameHour.SetValue(17.45)
    Come(0, 110.0)
    Look(31980.0, -10060.0, -4120.0, 285.0)
    Picture("the hands stand in a line before the farmhouse, before six")
    Look(31700.0, -10560.0, -4160.0, 345.0)
    Picture("the same from behind the last one")
    Look(31330.0, -9880.0, -4060.0, 30.0)
    Serve(0, 99)
    Rows(0)
EndFunction

; --- Pelagia, a little later on the same evening. The bag is stolen after half of them

Function Robbed()
    SIPayline line = Lines[1]
    player.MoveTo(line.Desk)
    Look(18420.0, -17640.0, -4500.0, 110.0)
    Come(1, 60.0)
    Picture("the hands before the desk at Pelagia Farm, a little later")
    Look(18700.0, -17600.0, -4480.0, 120.0)
    Serve(1, line.Many / 2)
    Int before = Hold.GetCrimeGold()
    Int there = line.Purse().Lies
    Int had = player.GetItemCount(Gold)
    Int i = 0
    While i < line.Bags.Length
        If !line.Bags[i].IsDisabled()
            line.Bags[i].Activate(player)
        EndIf
        i += 1
    EndWhile
    Utility.Wait(1.5)
    Say("grab," + line.Next + "," + there + "," + (player.GetItemCount(Gold) - had) + "," + (Hold.GetCrimeGold() - before) + "," + line.Bags[0].IsDisabled() as Int + line.Bags[1].IsDisabled() as Int + line.Bags[2].IsDisabled() as Int)
    Hold.SetCrimeGold(0)
    player.StopCombatAlarm()
    Bool loaded = SIAlone.Survive("SIPaydayLineTest")
    Debug.SetGodMode(True)
    Say("life," + loaded as Int + "," + (player.GetItemCount(Gold) - had))
    Serve(1, 99)
    Rows(1)
    Utility.Wait(4.0)
    Look(18420.0, -17640.0, -4500.0, 110.0)
    Picture("the unpaid stay around the desk")
EndFunction

; --- The books, and where everybody is later

Function Evening()
    NextEvening()
    Int i = 0
    While i < 2
        Say("books," + i + "," + Farms[i].Paid + "," + Farms[i].Robbed + "," + Books.mGave[Farms[i].Farm] + "," + Farms[i].Payer.GetItemCount(Gold) + "," + Farms[i].Day)
        i += 1
    EndWhile
    Say("visitor," + Books.mCoin[510])
    GameHour.SetValue(20.1)
    player.MoveTo(Quiet)
    Utility.Wait(10.0) ; Until everybody has set out. From the farms it is a long way, so some of it goes by at once
    GameHour.SetValue(20.7)
    Utility.Wait(15.0)
    player.MoveTo(Inn)
    Look(-128.0, -1075.0, 72.0, 340.0)
    Mark()
    While !Drinkers() && Gone() < 60.0
        Utility.Wait(1.0)
    EndWhile
    Utility.Wait(8.0)
    Say("mug," + Mug.GetValue() + "," + GameHour.GetValue())
    i = 0
    While i < 2
        Int k = 0
        While k < Lines[i].Many
            Actor who = Lines[i].Hands[k]
            Say("later," + i + "," + k + "," + Lines[i].Told[k] + "," + (who.GetParentCell() == Inn.GetParentCell()) as Int + "," + who.GetItemCount(Gold) + "," + who.GetActorValue("Variable06"))
            k += 1
        EndWhile
        i += 1
    EndWhile
    Picture("the Mare on the evening of both paydays")
EndFunction

; Whether somebody who was paid is at the Mare.
Bool Function Drinkers()
    Int i = 0
    While i < 2
        Int k = 0
        While k < Lines[i].Many
            If Lines[i].Told[k] == 2 && Lines[i].Hands[k].GetParentCell() == Inn.GetParentCell()
                Return True
            EndIf
            k += 1
        EndWhile
        i += 1
    EndWhile
    Return False
EndFunction

; --- A week later. Somebody kills whoever pays, with the bag in the pocket

Function Killed()
    player.MoveTo(Quiet)
    Eve()
    SIPayBag day = Farms[0]
    SIPayline line = Lines[0]
    Actor payer = day.Payer
    Int laid = Books.mLaid[18]
    GameHour.SetValue(GameHour.GetValue() + 24.0 - 19.4 + 12.0)
    player.MoveTo(line.Desk)
    Mark()
    While (day.Stage != 3 || line.Purse().Lies == 0) && Gone() < 60.0
        Utility.Wait(0.5)
    EndWhile
    player.MoveTo(payer, 150.0, 0.0)
    Say("again," + laid + "," + payer.GetItemCount(Gold) + "," + line.Purse().Lies)
    payer.Kill(player)
    Utility.Wait(2.0)
    payer.RemoveItem(Gold, 20, True, player)
    Hold.SetCrimeGold(0)
    player.MoveTo(line.Desk)
    GameHour.SetValue(17.6)
    Utility.Wait(25.0)
    Say("dead," + line.Purse().Lies + "," + payer.GetItemCount(Gold) + "," + line.Paying as Int + "," + day.Stage)
    Int robbed = day.Robbed
    NextEvening()
    Say("body," + payer.GetItemCount(Gold) + "," + (day.Robbed - robbed) + "," + Books.mCoin[510] + "," + (line.Purse().GetReference() == None) as Int)
EndFunction

; --- What all of them use

; Both farms count out their coin on the evening after the next one. Usually the land decides when that is and who works
; where. So that every land will do, they get hands and coin before it.
Function Eve()
    NextEvening()
    Staff(18, 6)
    Staff(17, 4)
    NextEvening()
EndFunction

Function Staff(Int farm, Int many)
    Int[] boss = Books.mBoss
    Int[] coin = Books.mCoin
    Int[] days = Books.mPayon
    days[farm] = Books.sDays + 2
    coin[farm] = coin[farm] + 1000
    Int n = 0
    Int i = boss.Find(farm, 224)
    While i >= 0
        If Books.mOwner[farm] != i
            n += 1
        EndIf
        i = boss.Find(farm, i + 1)
    EndWhile
    i = 224
    While i < 464 && n < many
        If Books.mTown[i] == 0 && Books.mAway[i] <= Books.sDays && boss[i] != 17 && boss[i] != 18 && Books.mOwner.Find(i) < 0
            If boss[i] >= 0
                Books.Leave(i)
            EndIf
            Books.Hire(i, farm)
            n += 1
        EndIf
        i += 1
    EndWhile
    Int[] seen = Books.mSeen
    i = boss.Find(farm, 224)
    While i >= 0
        seen[i] = days[farm] - 7 ; A whole week is owed to everybody. New hands are paid out of the till
        i = boss.Find(farm, i + 1)
    EndWhile
EndFunction

; The next evening of the books, at half past seven. From then on the street knows of it.
Function NextEvening()
    Int before = Books.sDays
    Int had = Farms[0].Day
    If GameHour.GetValue() < 19.3
        GameHour.SetValue(19.4)
    Else
        GameHour.SetValue(43.4)
    EndIf
    Mark()
    While (Books.sDays == before || Books.sPhase != 4) && Gone() < 60.0
        Utility.Wait(0.25)
    EndWhile
    Mark()
    While ((Farms[0].Day >= 0 && Farms[0].Day <= Books.sDays) || (Farms[1].Day >= 0 && Farms[1].Day <= Books.sDays)) && Gone() < 20.0
        Utility.Wait(0.25)
    EndWhile
    Utility.Wait(3.0)
    Say("evening," + Books.sDays + "," + Books.sPhase + "," + had + "," + Farms[0].Day)
EndFunction

; Until everybody stands in the line, or no longer than that.
Function Come(Int farm, Float longest)
    SIPayline line = Lines[farm]
    Mark()
    While (line.Many == 0 || Farms[farm].Stage < 4) && Gone() < 60.0
        Utility.Wait(0.5)
    EndWhile
    Say("called," + farm + "," + line.Many + "," + Gone() + "," + GameHour.GetValue())
    Mark()
    Int there = 0
    While (there < line.Many || line.Purse().Who().GetDistance(line.Desk) >= line.Reach) && Gone() < longest && line.Next == 0 && line.Ended == 0
        Utility.Wait(1.0)
        there = 0
        Int i = 0
        While i < line.Many
            If line.Hands[i].GetDistance(line.Marks[i]) < line.Reach
                there += 1
            EndIf
            i += 1
        EndWhile
    EndWhile
    Say("come," + farm + "," + there + "," + Gone() + "," + (line.Purse().Who().GetDistance(line.Desk) < line.Reach) as Int + "," + GameHour.GetValue())
    Where(farm)
    If !line.Paying
        Utility.Wait(5.0) ; Whoever has just come still has to turn round
    EndIf
    Int i = 0
    While i < line.Many
        Actor who = line.Hands[i]
        Say("stands," + farm + "," + i + "," + who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetAngleZ() + "," + who.GetDistance(line.Marks[i]) + "," + line.Due[i] + "," + who.GetItemCount(Gold))
        i += 1
    EndWhile
EndFunction

; Until so many have had their turn, or the line is over.
Function Serve(Int farm, Int turns)
    SIPayline line = Lines[farm]
    Mark()
    While !line.Paying && line.Next == 0 && Gone() < 60.0
        Utility.Wait(0.25)
    EndWhile
    Mark()
    Float told = 15.0
    Int seen = line.Next
    While line.Paying && line.Next < turns && Gone() < 150.0
        If Gone() > told
            told += 15.0
            Where(farm)
        EndIf
        If line.Next != seen
            seen = line.Next
            told = Gone() + 15.0
            Say("turn," + farm + "," + seen + "," + Gone() + "," + line.Purse().Lies)
            If turns == 99 && farm == 0 && (seen == 1 || seen == 3)
                Picture("somebody at Chillfurrow has just been paid, and the bag beside the desk")
            EndIf
        EndIf
        Utility.Wait(0.25)
    EndWhile
    Say("served," + farm + "," + line.Next + "," + Gone() + "," + line.Shows + "," + line.Tries + "," + line.Ended)
EndFunction

; Where whoever pays is and what they are about. If they are not at the desk, this is what somebody has to know. The game
; names our package also while they watch a fight and do not follow it.
Function Where(Int farm)
    SIPayline line = Lines[farm]
    Actor who = line.Purse().Who()
    Cell room = who.GetParentCell()
    Bool inside = False
    If room
        inside = room.IsInterior()
    EndIf
    String row = farm + "," + who.GetDistance(line.Desk) + "," + (who.GetCurrentPackage() == Pays[farm]) as Int + "," + who.Is3DLoaded() as Int
    row += "," + inside as Int + "," + who.IsInCombat() as Int + "," + who.IsDead() as Int
    row += "," + who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetItemCount(Gold) + "," + line.Purse().Lies
    Say("payer," + row + "," + who.GetAngleZ() + "," + who.GetSitState() + "," + line.Helped)
    Say("fight," + farm + "," + Giant.IsInCombat() as Int + "," + Giant.IsDead() as Int + "," + who.GetDistance(Giant))
EndFunction

Function Rows(Int farm)
    SIPayline line = Lines[farm]
    Int i = 0
    While i < line.Many
        Actor who = line.Hands[i]
        Say("got," + farm + "," + i + "," + line.Told[i] + "," + line.Got[i] + "," + line.Due[i] + "," + who.GetItemCount(Gold) + "," + who.GetActorValue("Variable06") + "," + who.GetDistance(line.Desk))
        i += 1
    EndWhile
EndFunction

Float Function Way(Actor who, Float x, Float y)
    Float east = who.GetPositionX() - x
    Float north = who.GetPositionY() - y
    Return Math.sqrt(east * east + north * north)
EndFunction

; Time is counted from here.
Function Mark()
    since = Utility.GetCurrentRealTime()
EndFunction

Float Function Gone()
    Return Utility.GetCurrentRealTime() - since
EndFunction

Function Look(Float x, Float y, Float z, Float heading)
    player.SetPosition(x, y, z)
    player.SetAngle(0.0, 0.0, heading)
    Utility.Wait(1.0)
EndFunction

Function Picture(String title)
    If !Courier.IsDisabled() ; He comes by himself with a letter
        Courier.Disable()
    EndIf
    Utility.Wait(0.5)
    Debug.TraceUser("SIPaydayLineTest", shot + "|picture|" + title)
    shot += 1
    Utility.Wait(1.5)
EndFunction

Function Say(String line)
    Debug.TraceUser("SIPaydayLineTest", "payday," + line)
EndFunction
