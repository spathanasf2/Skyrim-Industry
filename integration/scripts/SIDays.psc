Scriptname SIDays extends Quest
{Plays the story of a robbery in the finished mod, from the evening before to the day on which all is as before.
Not part of the mod.

Nobody here tells anybody what to do. Somebody empties the strongbox once, and a customer buys in the ordinary
windows. Everything else follows from the coin. This script moves the clock and the player and writes down what it
finds. session_days.py repeats the town's journal in branch.py and compares.}

SIBranch Property Branch Auto
SIShops Property Shops Auto
SITalk Property Talk Auto
Actor[] Property People Auto
{Brokk, Asgrim, Flavian, Hallbera, Ketil, Solveig, Sigga and Skarde.}
ObjectReference[] Property Berths Auto
{The marks beside the bedrolls of the first four,}
ObjectReference[] Property Beds Auto
{and the bedrolls, which come and go with their marks.}
Actor Property Smith Auto
ObjectReference Property Chest Auto
{The stock chest that the smith sells from.}
ObjectReference Property StreetDoor Auto
ObjectReference Property ExitDoor Auto
{The two sides of the bank's door.}
ObjectReference Property Quiet Auto
{In a room of this test. The player waits there while the clock jumps, because nobody is put in his place before
the player's eyes.}
ObjectReference Property Loot Auto
{In the same room. Whoever empties the strongbox puts the coin here.}
MiscObject Property Errand Auto
{The test copy of the barter window looks how many of these the player has. One buys an iron sword, and four buy
Hallbera's pickaxe.}
ObjectReference Property Stables Auto
{Where the stock carriages to Whiterun stop.}
String[] Property Views Auto
{Where the player stands, by name.}
ObjectReference[] Property Anchors Auto
{Something near each view. The player goes there first, so that the surroundings load.}
Float[] Property Xs Auto
Float[] Property Ys Auto
Float[] Property Zs Auto
Float[] Property Headings Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Bool started = False
Actor player
Int midnight ; Hours from the beginning of the calendar to the midnight before the first payday
Int shot = 0
Int signs = 0 ; Lines that may still say that the story waits for the bank

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    GotoState("Playing")
    SIAlone.Settle()
    Debug.OpenUserLog("SkyrimIndustry")
    Game.ForceFirstPerson()
    Debug.SetGodMode(True)
    TimeScale.SetValue(20.0)
    player = Game.GetPlayer()
    player.SetActorValue("Speechcraft", 20.0)
    player.AddItem(Branch.Gold, 2000, True)
    Say("purse", Held(player, Branch.Gold)) ; A new player has some coin of his own
    midnight = (Branch.HourNow() / 24 + 1) * 24
    Eve()
    Unpaid()
    Hungry()
    SixthDay()
    Dear()
    Say("done", Held(player, Branch.Gold) + Held(Loot, Branch.Gold))
    Debug.CloseUserLog("SkyrimIndustry")
    Utility.Wait(2.0)
    Debug.QuitGame()
EndEvent

; The story runs in the event above. From then on the timer only says that it still waits, because the runner takes two
; minutes without a line for a hang. This never asks the bank, whose script may let nobody in for as long. After five
; minutes it falls silent.
State Playing
    Event OnUpdate()
        If signs > 0
            signs -= 1
            RegisterForSingleUpdate(20.0)
            Say("waiting", "," + signs)
        EndIf
    EndEvent
EndState

; --- The story

; The evening before the first payday. The mine works, the rack is full, and the strongbox too.
Function Eve()
    Clock(0, 17.0)
    GiveBack(Buy("eve", Smith, Chest, Branch.Sword, 1))
    Clock(0, 19.5)
    Stand("corner")
    Report("eve")
    Utility.Wait(12.0) ; Until all four have found their chairs
    Picture("the corner of the crew")
    Clock(0, 23.2)
    ObjectReference box = Branch.VaultBox
    box.RemoveItem(Branch.Gold, box.GetItemCount(Branch.Gold), True, Loot)
    Branch.Refresh()
EndFunction

Function Unpaid()
    Clock(1, 9.2)
    Stand("hall")
    Report("counter")
    Picture("Brokk at the counter")
    Clock(1, 19.5)
    Stand("corner")
    Report("empty")
    Picture("the empty corner")
    Clock(4, 10.4)
    Stand("smithy")
    Report("smithy")
    Picture("crossed arms before the smithy")
EndFunction

Function Hungry()
    Clock(5, 9.3)
    Stand("shop")
    Report("shop")
    Picture("Hallbera at Belethor's")
    Clock(5, 10.2) ; She sells her pickaxe at ten
    Buy("pickaxe", Branch.Merchant, Branch.Store, Branch.HerPickaxe, 4)
    Clock(5, 12.2)
    Stand("plain")
    Report("plain")
    Face(People[1], 260.0)
    Picture("Asgrim on the plain")
    Stand("field")
    Face(People[2], 220.0)
    Picture("Flavian in the field")
    Clock(5, 14.2)
    GiveBack(Buy("scarce", Smith, Chest, Branch.Sword, 1))
EndFunction

; Twice the clock runs by itself for two minutes, and nobody calls a script of the mod. In the morning the player waits
; before the bank and goes in after Brokk. In the evening he leaves after Ketil.
Function SixthDay()
    Clock(6, 7.65)
    Stand("door")
    Glance("morning")
    Picture("Brokk before the closed door")
    Watch("morning", 8.3, People[0])
    Pass("in", StreetDoor)
    Stand("hall")
    Picture("Brokk has come in")
    Watch("morning", 8.5)
    Report("asking")
    Clock(6, 12.2)
    Stand("stairs")
    Report("stairs")
    Talk.GivePickaxe(People[3]) ; As her answer to "This is yours, I think." does
    Say("gift", Held(People[3], Branch.HerPickaxe))
    Clock(6, 19.7)
    Stand("hall")
    Watch("evening", 20.17, People[4]) ; At twelve past eight the door is locked
    Pass("out", ExitDoor)
    Picture("Ketil goes home")
    Stand("door")
    Watch("evening", 20.5)
    Clock(7, 10.5)
    Stand("stairs")
    Report("gift")
    Say("wears", "," + (People[3].IsEquipped(Branch.HerPickaxe) as Int))
    Face(People[3], 350.0) ; She sits on the ground, and from close by he would look over her head
    Picture("Hallbera has her pickaxe back")
    Stand("camp")
    Picture("three bedrolls")
EndFunction

Function Dear()
    Clock(10, 11.2)
    Report("dear")
    Buy("dear", Smith, Chest, Branch.Sword, 1)
    Stand("walls")
    Picture("bare walls")
    Clock(13, 14.2)
    Stand("riverwood")
    Report("riverwood")
    Picture("the crew in Riverwood")
    Clock(13, 17.0)
    Travel()
    Clock(16, 11.2)
    Report("dearest")
    Buy("dearest", Smith, Chest, Branch.Sword, 1)
    Clock(54, 11.2)
    Buy("again", Smith, Chest, Branch.Sword, 1)
    Clock(54, 19.5)
    Stand("corner")
    Report("again")
EndFunction

; From Riverwood to the stables of Whiterun, like somebody who picks the place on his map.
Function Travel()
    Stand("village")
    Float left = Utility.GetCurrentGameTime()
    Game.EnableFastTravel()
    Game.FastTravel(Stables)
    Utility.Wait(20.0)
    Say("travel", "," + ((Utility.GetCurrentGameTime() - left) * 24.0) + "," + player.GetDistance(Stables))
    Report("travel")
EndFunction

; The customer lays the sword back into the smith's crate, so the town is as it was before. In quiet times the window
; can have sold him one of the merchant's own instead.
Function GiveBack(Int rack)
    If Branch.SwordStock < rack
        player.RemoveItem(Branch.Sword, 1, True, Branch.ForgeBox)
        Branch.Refresh()
    EndIf
EndFunction

; --- The clock and the player

; Moves the clock to an hour of this day or a later one, and lets everybody find his place. Day 0 is the one before the
; first payday. The calendar takes one day at a time, but the bank does not get the time to work it off. So it has all of
; them before it at once, as after a long time in jail.
Function Clock(Int day, Float to)
    player.MoveTo(Quiet)
    Utility.Wait(1.0)
    Int ahead = day - (Branch.HourNow() - midnight + 24) / 24
    Int days = ahead
    While ahead > 1
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        ahead -= 1
        Utility.Wait(0.1)
    EndWhile
    GameHour.SetValue(ahead * 24.0 + to)
    CatchUp(days)
    ; Most calls of the engine wait for the next picture of the screen. SICrew needs about two hundred of them to put
    ; everybody in his place, which takes longer on a slow PC. So let as many go by
    Utility.Wait(3.0)
    Int calls = 0
    While calls < 200
        player.GetPositionX()
        calls += 1
    EndWhile
EndFunction

; Until the bank has worked off every hour.
Function CatchUp(Int days)
    Float began = Utility.GetCurrentRealTime()
    signs = 15
    RegisterForSingleUpdate(20.0)
    Utility.Wait(0.5)
    Branch.Refresh()
    While Branch.Behind
        Branch.Refresh()
    EndWhile
    signs = 0
    Say("caught_up", "," + days + "," + (Utility.GetCurrentRealTime() - began))
EndFunction

Function Stand(String view)
    Int i = Views.Find(view)
    If player.GetParentCell() != Anchors[i].GetParentCell()
        player.MoveTo(Anchors[i])
        Utility.Wait(4.0)
    EndIf
    player.SetPosition(Xs[i], Ys[i], Zs[i])
    player.SetAngle(0.0, 0.0, Headings[i])
    Utility.Wait(3.0)
EndFunction

; Stands before somebody and looks at him.
Function Face(Actor who, Float away)
    Float turn = who.GetAngleZ()
    Float x = who.GetPositionX() + Math.sin(turn) * away
    Float y = who.GetPositionY() + Math.cos(turn) * away
    player.SetPosition(x, y, who.GetPositionZ() + 30.0)
    player.SetAngle(0.0, 0.0, turn - 180.0)
    Utility.Wait(1.5)
EndFunction

; Goes through a door that is open, as every visitor does. The game ignores him while somebody else is using it, so he
; tries again.
Function Pass(String way, ObjectReference between)
    Bool before = Inside(player)
    Int tries = 0
    While !between.IsLocked() && Inside(player) == before && tries < 4
        between.Activate(player)
        Utility.Wait(4.0)
        tries += 1
    EndWhile
    Say("door", "," + way + "," + (Inside(player) as Int) + "," + tries)
EndFunction

; --- The customer

; Goes to a merchant, speaks to him and opens his ordinary window. The window does the errand by itself: the goods
; appear after two seconds, the deal comes after eight and a half, and after eleven and a half it closes. Returns how
; many swords our smith had before.
Int Function Buy(String name, Actor seller, ObjectReference shelf, Form what, Int number)
    player.AddItem(Errand, number, True)
    seller.MoveToPackageLocation()
    Utility.Wait(0.5)
    player.MoveTo(seller, 90.0, 90.0, 10.0)
    Utility.Wait(5.0)
    Int coin = player.GetItemCount(Branch.Gold)
    Int had = player.GetItemCount(what)
    Int rack = Branch.SwordStock
    String row = "," + name + "," + player.GetActorValue("Speechcraft") + "," + rack
    row += "," + (seller.IsEquipped(what) as Int)
    seller.Activate(player)
    Utility.Wait(1.5)
    seller.ShowBarterMenu()
    Float began = Utility.GetCurrentRealTime()
    While !Utility.IsInMenuMode() && Utility.GetCurrentRealTime() - began < 4.0
        Utility.WaitMenuMode(0.05)
    EndWhile
    row += "," + (Utility.IsInMenuMode() as Int)
    began = Utility.GetCurrentRealTime()
    Utility.WaitMenuMode(3.5)
    ; Each sword of our smith is a copy, whose value says how dear it is
    Form goods = what
    If seller == Smith
        goods = Shops.Copies.GetAt(0)
        Int kind = 1
        While kind < Shops.Steps.Length && shelf.GetItemCount(goods) == 0
            goods = Shops.Copies.GetAt(kind)
            kind += 1
        EndWhile
    EndIf
    row += "," + goods.GetGoldValue() + "," + (shelf.GetItemCount(goods) + seller.GetItemCount(goods))
    row += "," + (seller.IsEquipped(goods) as Int)
    Utility.WaitMenuMode(6.8 - (Utility.GetCurrentRealTime() - began))
    Shoot("window " + name)
    While Utility.IsInMenuMode() && Utility.GetCurrentRealTime() - began < 20.0
        Utility.WaitMenuMode(0.1)
    EndWhile
    row += "," + ((!Utility.IsInMenuMode()) as Int)
    Utility.Wait(1.0)
    seller.Disable() ; A speaker who is gone ends the talk
    Utility.Wait(1.0)
    seller.Enable()
    player.RemoveItem(Errand, number, True)
    began = Utility.GetCurrentRealTime()
    Utility.Wait(1.5)
    ; Until SIShops has tidied up and the bank has heard of the sale. Nobody at the counter waits for that
    While shelf.GetItemCount(Shops.Copies) + Branch.ForgeBox.GetItemCount(Branch.Gold) > 0 && Utility.GetCurrentRealTime() - began < 40.0
        Utility.Wait(0.5)
    EndWhile
    Branch.Refresh()
    row += "," + (coin - player.GetItemCount(Branch.Gold)) + "," + (player.GetItemCount(what) - had)
    row += "," + Branch.SwordStock + "," + (player.GetItemCount(Shops.Copies) + shelf.GetItemCount(Shops.Copies))
    row += Held(Branch.ForgeBox, Branch.Gold)
    Int hidden = 0
    Int i = 0
    While i < Shops.Racks.Length
        hidden += Shops.Racks[i].IsDisabled() as Int
        i += 1
    EndWhile
    Say("window", row + "," + hidden)
    Return rack
EndFunction

; --- What there is to see

; Pockets, boxes, books and everybody's business. Once more if the clock strikes in the middle.
Function Report(String name)
    MiscObject gold = Branch.Gold
    MiscObject iron = Branch.Iron
    FormList tools = Branch.Tools
    Int hour = -1000
    String pockets
    String boxes
    String books
    While hour != Branch.HourNow()
        hour = Branch.HourNow()
        Branch.Refresh()
        pockets = Held(People[0], gold) + Held(People[1], gold) + Held(People[2], gold) + Held(People[3], gold)
        pockets += Held(People[1], tools) + Held(People[2], tools) + Held(People[3], tools) + Held(People[4], iron)
        pockets += Held(Branch.Merchant, tools) + Held(Branch.Innkeeper, gold)
        boxes = Held(Branch.VaultBox, gold) + Held(Branch.MineBox, gold) + Held(Branch.ForgeBox, iron)
        boxes += Held(Branch.ForgeBox, Branch.Sword) + Held(Branch.PitBox, iron) + Held(Branch.Desk, gold)
        books = "," + Branch.SwordPrice + "," + Branch.IronPrice + "," + Branch.SwordStock + "," + Branch.IronStock
        books += "," + Branch.Overdue + "," + Branch.Notice + "," + Branch.CrewState + "," + Branch.HungryDays
        books += "," + Branch.HandsLeft + "," + Branch.OwedWages + "," + Branch.OnTheShelf
    EndWhile
    Say("stop", "," + name + "," + (hour - midnight) + "," + GameHour.GetValue())
    Say("pockets", "," + name + pockets)
    Say("boxes", "," + name + boxes)
    Say("books", "," + name + books)
    Int i = 0
    While i < People.Length
        Say("person", "," + name + "," + i + Place(People[i]) + Business(i))
        i += 1
    EndWhile
EndFunction

String Function Held(ObjectReference holder, Form what)
    Return "," + holder.GetItemCount(what)
EndFunction

Bool Function Inside(Actor who)
    Cell here = who.GetParentCell()
    Return here && here.IsInterior()
EndFunction

; The number of the room, or 0 outdoors, and the coordinates.
String Function Place(Actor who)
    Int room = 0
    If Inside(who)
        room = who.GetParentCell().GetFormID() % 16777216
    EndIf
    Return "," + room + "," + who.GetPositionX() + "," + who.GetPositionY()
EndFunction

; The number of the package. For the crew also what each has been told, what the books say, and whether his mark and his
; bedroll are away.
String Function Business(Int who)
    Actor person = People[who]
    Package now = person.GetCurrentPackage()
    String row = ",0"
    If now
        row = "," + (now.GetFormID() % 16777216)
    EndIf
    If who < 4
        row += "," + (person.GetActorValue("Variable06") as Int) + "," + (person.GetActorValue("Variable07") as Int)
        row += "," + Branch.DayOf(who) + "," + (Branch.HasSupper(who) as Int)
        row += "," + (Berths[who].IsDisabled() as Int) + "," + (Beds[who].IsDisabled() as Int)
    EndIf
    Return row
EndFunction

; The hour, the lock of the bank's door, and where Brokk and Ketil are.
Function Glance(String name)
    String row = "," + name + "," + GameHour.GetValue() + "," + (StreetDoor.IsLocked() as Int)
    Say("glance", row + Place(People[0]) + Place(People[4]))
EndFunction

; Looks at the bank's door until this hour, or until somebody has gone through it.
Function Watch(String name, Float until, Actor who = None)
    Bool before = who && Inside(who)
    While GameHour.GetValue() < until && (!who || Inside(who) == before)
        Glance(name)
        Utility.Wait(3.0)
    EndWhile
    Glance(name)
EndFunction

Function Picture(String title)
    Shoot(title)
    Utility.Wait(2.0)
EndFunction

Function Shoot(String title)
    Debug.TraceUser("SkyrimIndustry", shot + "|picture|" + title)
    shot += 1
EndFunction

; row begins with a comma.
Function Say(String name, String row)
    Debug.TraceUser("SkyrimIndustry", "days," + name + row)
EndFunction
