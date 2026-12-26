Scriptname SIMovedIn extends Quest
{A game that was saved in the bank behind the arch goes on with the bank in its house. Not part of the mod.

Like SITakenOver it begins in a new game, whose save is replaced before the player dies, and once more in the old one.
There it looks at where the move has brought the player, the people and the strongbox, visits the bank by day and at
night, lets the battle for the city happen as far as it concerns the house, and saves again. session_house.py judges.}

SIBranch Property Branch Auto
SIHouse Property Mover Auto
{Knows everything that had to move.}
ObjectReference Property StreetDoor Auto
ObjectReference Property Away Auto
{In Riverwood. Nobody of the bank is near.}
ObjectReference Property BattleOn Auto
ObjectReference Property BattleOff Auto
{Two marks of the stock game. After the battle the first one is on and the second one off.}
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property DaysPassed Auto
GlobalVariable Property TimeScale Auto

Actor player
Bool started = False

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    player = Game.GetPlayer()
    Debug.OpenUserLog("SIMovedIn")
    Say("begin", DaysPassed.GetValue())
    If DaysPassed.GetValue() >= 3.0
        Watch()
    Else ; Nothing should come back from this but the old save
        Say("not_replaced", SIAlone.Survive("SIMovedIn") as Int)
    EndIf
    Say("done", 1)
    Debug.CloseUserLog("SIMovedIn")
    Utility.WaitMenuMode(2.0)
    Debug.QuitGame()
EndEvent

Function Watch()
    TimeScale.SetValue(1.0)
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
    Int tries = 0
    While !Mover.Done && tries < 40
        Utility.Wait(0.5)
        tries += 1
    EndWhile
    Say("moved", Mover.Repairs + "," + (Mover.Done as Int) + "," + (tries * 0.5))
    Say("where", Room() + "," + Place(player))
    player.AddItem(Gold, 500, True)
    Things("outside")
    player.SetAngle(0.0, 0.0, 15.0)
    Utility.Wait(3.0)
    Picture("before the house")
    Day()
    Night()
    Battle()
    Say("again", SIAlone.Survive("SIMovedIn") as Int)
    Visit("again")
EndFunction

; Eleven in the morning. Everybody who works there is at his place.
Function Day()
    Clock(11.0)
    player.MoveTo(Mover.Before)
    Visit("day")
    String row = ""
    Int i = 0
    While i < 3
        row += "," + ((Mover.Staff[i].GetParentCell() == Mover.House) as Int)
        i += 1
    EndWhile
    Say("staff", i + row)
    Stand(-300.0, 60.0, 67.0, 350.0)
    Picture("the counter")
    Stand(-120.0, 262.0, 68.0, 345.0)
    Picture("the strongbox behind the bars")
EndFunction

; Half past one. She lies down while nobody is there, and gets up again once she has noticed him.
Function Night()
    Clock(25.5)
    Utility.Wait(8.0)
    player.MoveTo(Mover.Counter)
    Stand(-500.0, 470.0, 67.0, 205.0)
    Int asleep = 0
    Int looks = 0
    While looks < 20
        Int now = Mover.Staff[0].GetSleepState()
        If now > asleep
            asleep = now
        EndIf
        Utility.Wait(0.5)
        looks += 1
    EndWhile
    Say("sleeps", asleep + "," + Place(Mover.Staff[0]))
    Picture("the clerk at night")
EndFunction

; The stock quest kills Severio, sends his body home, as the save knows it, and switches its two marks.
Function Battle()
    Clock(11.0)
    BattleOff.Disable()
    BattleOn.Enable()
    Mover.OldOwner.Kill()
    Mover.OldOwner.MoveTo(Mover.Counter)
    Utility.Wait(8.0)
    player.MoveTo(Mover.Before)
    player.SetAngle(0.0, 0.0, 15.0)
    Utility.Wait(5.0)
    String row = (BattleOff.IsDisabled() as Int) + "," + (BattleOn.IsDisabled() as Int)
    row += "," + (Mover.Shell.IsDisabled() as Int) + "," + (Mover.Ruin.IsDisabled() as Int)
    Say("battle", row + "," + (StreetDoor.IsDisabled() as Int))
    Picture("the house after the battle")
    Visit("battle")
    Say("body", ((Mover.OldOwner.GetParentCell() == Mover.House) as Int) + "," + (Mover.OldOwner.IsDisabled() as Int))
EndFunction

; Through the street door to the strongbox, as a customer does, with a hundred septims in and out again.
Function Visit(String title)
    If player.GetParentCell() != Mover.House
        StreetDoor.Activate(player)
        Utility.Wait(6.0)
    EndIf
    Say("inside", title + "," + Room() + "," + Place(player))
    Things(title)
    Int got = Branch.Deposit(player, 100)
    String row = title + "," + got + "," + Branch.Withdraw(player, 100) + "," + Branch.VaultCoin
    Say("business", row + "," + Mover.Strongbox.GetItemCount(Gold))
    Say("gate", title + "," + (Mover.Bars.IsLocked() as Int) + "," + Mover.Bars.GetOpenState())
EndFunction

; Everything that a save keeps at its old place, by its place in the list of the move: how far it is from its mark, and
; by how many degrees it looks another way.
Function Things(String title)
    Int i = 0
    While i < Mover.Kept.Length
        ObjectReference mark = Mover.Kept[i]
        ObjectReference thing = Mover.Kept[i].Thing
        Float off = Math.abs(thing.GetPositionX() - mark.GetPositionX())
        off += Math.abs(thing.GetPositionY() - mark.GetPositionY())
        off += Math.abs(thing.GetPositionZ() - mark.GetPositionZ())
        Float turned = Math.abs(Math.sin((thing.GetAngleZ() - mark.GetAngleZ()) / 2.0)) * 180.0
        Say("thing", title + "," + i + "," + ((mark.GetParentCell() == Mover.House) as Int) + "," + off + "," + turned)
        i += 1
    EndWhile
EndFunction

; The player is far away while the clock jumps, as after a journey.
Function Clock(Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    GameHour.SetValue(hour)
    Utility.Wait(3.0)
    Branch.Refresh()
EndFunction

Function Stand(Float x, Float y, Float z, Float heading)
    player.SetPosition(x, y, z)
    player.SetAngle(0.0, 0.0, heading)
    Utility.Wait(2.0)
EndFunction

; 1 in the house, 2 in the rooms behind the arch, 0 elsewhere.
Int Function Room()
    If player.GetParentCell() == Mover.House
        Return 1
    ElseIf player.GetParentCell() == Mover.OldBank
        Return 2
    EndIf
    Return 0
EndFunction

String Function Place(ObjectReference what)
    Return what.GetPositionX() + "," + what.GetPositionY() + "," + what.GetPositionZ()
EndFunction

Function Picture(String title)
    Debug.TraceUser("SIMovedIn", "1|picture|" + title)
    Utility.Wait(1.7)
EndFunction

Function Say(String name, String values)
    Debug.TraceUser("SIMovedIn", "house," + name + "," + values)
EndFunction
