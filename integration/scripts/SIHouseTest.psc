Scriptname SIHouseTest extends Quest
{A day and a night in the bank's house, in a new game. Not part of the mod.

By day the player comes up from the road and from the market, goes in through the door, looks at every room, climbs
down into the cellar and looks at the strongbox through the bars. In the evening he watches the porter and the runner
come and go, and the guard on his round, and he is in the cellar when the bank closes. At night he sees the clerk on her
way to bed and visits the old owner on his farm. Then somebody empties the strongbox, so two days later the foreman
waits before the closed door, and at eight everybody comes to work. Nobody is told where to go. session_house.py
judges.}

Import SIPaydayTest

SIBranch Property Branch Auto
SIHouse Property Mover Auto
Faction Property Owners Auto
{Whoever belongs to it is no trespasser in the closed bank.}
Actor[] Property People Auto
{Solveig, Sigga, Brokk, Ketil and Skarde.}
ObjectReference Property StreetDoor Auto
ObjectReference Property WayDown Auto
{The trapdoor in the office.}
ObjectReference Property WayUp Auto
{The ladder in the cellar. Both have one lock.}
ObjectReference Property Post Auto
{Something in the street from where nobody knows the bank yet.}
ObjectReference Property MapMark Auto
{The place on the compass.}
Actor Property Nimriel Auto
{Severio lives with her at the farm.}
ObjectReference Property Away Auto
{In a bare room. He waits there while hours go by, because people come and go only where nobody sees it.}
ObjectReference Property Loot Auto
{In the same room. Whoever empties the strongbox puts the coin here.}
String[] Property Titles Auto
{The stops, by name.}
Float[] Property Xs Auto
Float[] Property Ys Auto
Float[] Property Zs Auto
Float[] Property Headings Auto
{Degrees clockwise from north. No script can make a player look up or down.}
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Actor player
Bool started = False
Int today = 0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    player = Game.GetPlayer()
    Begin()
    player.AddItem(Gold, 500, True)
    TimeScale.SetValue(1.0)
    Street()
    Rooms()
    Cellar()
    Evening()
    Below()
    Night()
    Farm()
    Morning()
    Open() ; Last of all, because nobody closes the window of the box
    Finish("house,done," + today)
EndEvent

; --- The story

; Eleven in the morning. The compass, the signs, and the door from both sides.
Function Street()
    Until(0, 11.0)
    Weather clear = Game.GetFormFromFile(0x10A240, "Skyrim.esm") as Weather
    If clear
        clear.ForceActive(True)
    EndIf
    Say("house,mover," + Mover.Repairs + "," + (Mover.Done as Int))
    Owner("by day")
    player.MoveTo(Post)
    Utility.Wait(4.0)
    Compass("before")
    Look("the house from the road")
    Look("the house from the market")
    Look("the door by day")
    Compass("after")
    String row = (Mover.Shell.IsDisabled() as Int) + "," + (Mover.Shell.Is3DLoaded() as Int)
    row += "," + (Mover.Ruin.IsDisabled() as Int) + "," + (Mover.Notice.IsDisabled() as Int)
    Say("house,stands," + row)
    Door("day")
    Use("in", StreetDoor)
EndFunction

Function Rooms()
    Gate("at first")
    Look("inside from the door")
    Look("the counter")
    Look("the back room")
    Look("the office")
    Int got = Branch.Deposit(player, 300)
    String row = got + "," + Branch.Withdraw(player, 100) + "," + Branch.PlayerAccount + "," + Branch.VaultCoin
    Say("house,business," + row + "," + Mover.Strongbox.GetItemCount(Gold))
EndFunction

; Down through the trapdoor and up again. What does the crosshair hold there? A script cannot look down, but somebody
; small enough looks straight at the strongbox, as others do who look down at it: his eyes are as high as the box,
; between the bars of the gate and above its middle.
Function Cellar()
    Hatch("at first")
    WayDown.Lock(False) ; As if somebody had picked it
    Climb("down", WayDown)
    Look("the cellar")
    Look("crosshair on the gate")
    player.SetScale(0.66)
    Look("crosshair between the bars of the gate")
    Mover.Bars.Lock(False)
    Mover.Bars.SetOpen(True)
    Utility.Wait(2.0)
    Look("crosshair on the strongbox")
    player.SetScale(1.0)
    Gate("left open")
    Hatch("left open")
    Climb("up", WayUp)
    Use("out", Mover.InnerDoor)
EndFunction

; From shortly before six until a quarter past seven. The porter brings the day's coin to the counter at six, and the
; runner goes to the inn at seven. The guard needs about two minutes for his round.
Function Evening()
    Until(0, 17.9)
    Owner("by day")
    TimeScale.SetValue(30.0)
    player.MoveTo(Mover.Counter)
    Look("the hall in the evening")
    Gate("later")
    Hatch("later")
    Watch("evening", 110.0) ; His way takes a minute
    Picture("Ketil at the counter")
    Watch("evening", 65.0)
EndFunction

; Twenty past eight, and he is still in the cellar. The bank closes above him, but the trapdoor was open when he came.
; He belongs to the bank for this hour, or the guard would speak to him as he comes up.
Function Below()
    player.AddToFaction(Owners)
    WayDown.Lock(False)
    Climb("down again", WayDown)
    today = Pass(Branch, GameHour, today, 0, 20.33)
    Utility.Wait(3.0)
    Door("closed above him")
    Climb("up again", WayUp)
    player.RemoveFromFaction(Owners)
EndFunction

; From shortly before midnight. He belongs to the bank for this hour, or guard and clerk would only look after him.
Function Night()
    Until(0, 23.85)
    player.MoveTo(Mover.Before)
    Look("the door at night")
    Door("night")
    player.AddToFaction(Owners)
    player.MoveTo(Mover.Counter)
    Look("the hall at night")
    Watch("night", 100.0, People[0])
    Int asleep = People[0].GetSleepState()
    Look("Solveig in her bed")
    Say("house,sleeps," + asleep + "," + People[0].GetSleepState() + "," + Place(People[0]))
    player.MoveTo(Away)
    player.RemoveFromFaction(Owners)
    today = 1 ; Midnight has gone by itself
EndFunction

; Five in the morning. Severio leaves the Drunken Huntsman at eleven and has a long way home, and his door is locked.
; Twice the game ended here, half a second after the first look, when he lay in a new bed of his own.
Function Farm()
    Until(1, 5.0)
    ObjectReference box = Branch.VaultBox
    box.RemoveItem(Gold, box.GetItemCount(Gold), True, Loot)
    Branch.Refresh()
    Utility.Wait(8.0)
    Owner("alone")
    player.MoveTo(Mover.FarmSpot, -240.0, -20.0)
    Int i = 0
    While i < 4
        Owner("seen")
        Utility.Wait(0.5)
        i += 1
    EndWhile
    Look("Severio at the farm")
    Owner("seen")
EndFunction

; Two days later, because by then the crew knows that there are no wages. He goes in right after the door has opened.
Function Morning()
    TimeScale.SetValue(20.0)
    Until(2, 7.75)
    player.MoveTo(Mover.Before)
    Look("the door before eight")
    Door("before eight")
    Watch("morning", 3.0)
    Float since = Utility.GetCurrentRealTime()
    While Mover.InnerDoor.IsLocked() && Utility.GetCurrentRealTime() - since < 60.0
        Utility.Wait(0.5)
    EndWhile
    Door("opening time")
    Use("in the morning", StreetDoor)
    Look("the hall in the morning")
    Watch("morning", 130.0)
    Picture("everybody at work")
EndFunction

; --- What is written down

; Every three seconds or so: the hour, then for each of the five whether he is in the house (1) and where. Before that
; whether the clerk sleeps. Ends early if somebody has been asleep for a while.
Function Watch(String title, Float seconds, Actor sleeper = None)
    Float since = Utility.GetCurrentRealTime()
    Int asleep = 0
    While Utility.GetCurrentRealTime() - since < seconds && asleep < 3
        String row = title + "," + GameHour.GetValue() + "," + People[0].GetSleepState()
        Int i = 0
        While i < People.Length
            row += "," + (Inside(People[i]) as Int) + "," + People[i].GetPositionX() + "," + People[i].GetPositionY()
            i += 1
        EndWhile
        Say("house,walk," + row)
        If sleeper && sleeper.GetSleepState() == 3
            asleep += 1
        EndIf
        Utility.Wait(2.5)
    EndWhile
EndFunction

; Stands at a stop, looks level in its direction and has a picture taken. Before that come his place, the light there
; and where he looks. At the first stop the game has twice forgotten to turn him, so he turns again.
Function Look(String title)
    Int i = Titles.Find(title)
    player.SetPosition(Xs[i], Ys[i], Zs[i])
    player.SetAngle(0.0, 0.0, Headings[i])
    Utility.Wait(1.5)
    player.SetAngle(0.0, 0.0, Headings[i])
    Utility.Wait(1.0)
    Say("house,stop," + title + "," + Place(player) + "," + player.GetLightLevel() + "," + player.GetAngleZ())
    Picture(title)
EndFunction

; Uses the strongbox like somebody who stands before it, and tells whether its window opens.
Function Open()
    Int i = Titles.Find("crosshair on the strongbox")
    player.SetPosition(Xs[i], Ys[i], Zs[i])
    Utility.Wait(1.0)
    Mover.Strongbox.Activate(player)
    Float since = Utility.GetCurrentRealTime()
    While !Utility.IsInMenuMode() && Utility.GetCurrentRealTime() - since < 4.0 ; The lid takes its time
        Utility.WaitMenuMode(0.2)
    EndWhile
    Say("house,opens," + (Utility.IsInMenuMode() as Int))
    Picture("the open strongbox")
EndFunction

; Through the trapdoor or up the ladder, in the same room of the game. Where does he arrive, and after how many tries?
Function Climb(String way, ObjectReference between)
    Float height = player.GetPositionZ()
    Int tries = 0
    While Math.abs(player.GetPositionZ() - height) < 1000.0 && tries < 4 && !between.IsLocked()
        between.Activate(player)
        Utility.Wait(4.0)
        tries += 1
    EndWhile
    Say("house,climb," + way + "," + (Inside(player) as Int) + "," + Place(player) + "," + tries)
EndFunction

; Through a door like any visitor. The game ignores him while somebody else is using it, so he tries again.
Function Use(String way, ObjectReference between)
    Bool before = Inside(player)
    Int tries = 0
    While Inside(player) == before && tries < 4 && !between.IsLocked() ; A locked one opens a menu that waits
        between.Activate(player)
        Utility.Wait(5.0)
        tries += 1
    EndWhile
    String row = way + "," + (Inside(player) as Int) + "," + Place(player) + "," + tries
    Say("house,use," + row + "," + (player.IsTrespassing() as Int))
    If Inside(player) == before ; To see at least the rest
        If before
            player.MoveTo(Mover.Before)
        Else
            player.MoveTo(Mover.Counter)
        EndIf
        Utility.Wait(3.0)
    EndIf
EndFunction

; Whether Severio sleeps, whether he can open his door, and where he is: at home (1), and the place. Then the same of
; Nimriel, but for the key.
Function Owner(String when)
    Actor who = Mover.OldOwner
    String row = when + "," + who.GetSleepState() + "," + who.GetItemCount(Mover.FarmKey)
    row += "," + ((who.GetParentCell() == Mover.FarmSpot.GetParentCell()) as Int) + "," + Place(who)
    Say("house,owner," + row + "," + Nimriel.GetSleepState() + "," + Place(Nimriel))
EndFunction

; Both sides of the door: how strong its lock is, and whether it is locked.
Function Door(String title)
    String row = title + "," + GameHour.GetValue() + "," + (StreetDoor.IsLocked() as Int)
    row += "," + (Mover.InnerDoor.IsLocked() as Int) + "," + StreetDoor.GetLockLevel()
    Say("house,door," + row + "," + Mover.InnerDoor.GetLockLevel())
EndFunction

Function Gate(String title)
    String row = title + "," + (Mover.Bars.IsLocked() as Int) + "," + Mover.Bars.GetOpenState()
    Say("house,gate," + row + "," + Mover.Bars.GetLockLevel())
EndFunction

Function Hatch(String title)
    String row = title + "," + (WayDown.IsLocked() as Int) + "," + (WayUp.IsLocked() as Int)
    Say("house,hatch," + row + "," + WayDown.GetLockLevel())
EndFunction

Function Compass(String title)
    String row = title + "," + (MapMark.IsMapMarkerVisible() as Int)
    Say("house,compass," + row + "," + (MapMark.CanFastTravelToMarker() as Int))
EndFunction

Bool Function Inside(Actor who)
    Return who.GetParentCell() == Mover.House
EndFunction

String Function Place(ObjectReference what)
    Return what.GetPositionX() + "," + what.GetPositionY() + "," + what.GetPositionZ()
EndFunction

Function Until(Int day, Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    today = Pass(Branch, GameHour, today, day, hour)
EndFunction
