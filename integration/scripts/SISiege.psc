Scriptname SISiege extends Quest
{After the battle for Whiterun the bank still stands and works. Not part of the mod.

Three games, and in each of them the battle comes at another time. In a new one it comes after the bank has moved in. In
one of the second release it is over before the bank moves in, and the player has saved in Severio's house, where the
locked strongroom is now. In one of the first release it comes right after the move, and somebody has killed Severio
before. That one saves once more. The first two are followed by the next game in the way of SIMovedIn.

The battle itself is not played. Its quest CWSiege switches one mark on and another one off, kills Severio and sends his
body home, while the player is outside the city. This does the same. session_siege.py judges.}

Import SIPaydayTest

SIBranch Property Branch Auto
SIHouse Property Mover Auto
Cell Property Farm Auto
ObjectReference Property StreetDoor Auto
ObjectReference Property BattleOn Auto
ObjectReference Property BattleOff Auto
{Two marks of the stock game. After the battle the first one is on and the second one off.}
ObjectReference[] Property Rubble Auto
{The rest of the ruin, which must not lie before the bank's door.}
ObjectReference Property Away Auto
{In a bare room, outside the city.}
MiscObject Property Gold Auto
MiscObject Property Bone Auto
{SIBefore has put three of these into the player's bag, and three into Severio's cupboard.}
GlobalVariable Property GameHour Auto
GlobalVariable Property DaysPassed Auto
GlobalVariable Property TimeScale Auto

Actor player
Bool started = False
String title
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
    TimeScale.SetValue(1.0)
    Int tries = 0
    While !Mover.Done && tries < 40
        Utility.Wait(0.5)
        tries += 1
    EndWhile
    title = "new"
    If player.GetItemCount(Bone) > 0
        title = "before"
    ElseIf DaysPassed.GetValue() >= 3.0
        title = "after"
    EndIf
    String row = title + "," + (BattleOff.IsDisabled() as Int) + "," + (Mover.OldOwner.IsDead() as Int)
    Say("siege,begin," + row + "," + Mover.Repairs + "," + Room(player) + "," + Place(player))
    If title == "before"
        Say("siege,left," + Mover.FarmChest.GetItemCount(Bone))
    Else
        Until(0, 11.0)
        BattleOn.Enable()
        BattleOff.Disable()
        If title == "after"
            Mover.OldOwner.Kill()
            Utility.Wait(7.0) ; Until SIOldOwner has looked. The battle kills him all the same and sends him home
            Body("before the battle")
        EndIf
        Mover.OldOwner.Kill()
        Mover.OldOwner.MoveToMyEditorLocation()
        Utility.Wait(7.0) ; Until SIOldOwner has looked
    EndIf
    Visit()
    If title == "after"
        player.MoveTo(Mover.Before)
        Utility.Wait(2.0)
        Say("siege,again," + SIAlone.Survive("SkyrimIndustry") as Int)
        Facts("again")
        Enter("again")
        Business("again")
        Body("again")
    Else ; The next game takes the place of this save, and nothing comes back from here
        Say("siege,not_replaced," + SIAlone.Survive("SkyrimIndustry") as Int)
    EndIf
    Finish("siege,done," + title)
EndEvent

; The house from the road, through its door to the strongbox, and once more a day later.
Function Visit()
    player.MoveTo(Mover.Before)
    Utility.Wait(4.0)
    player.SetPosition(21900.0, -7584.0, -3550.0)
    player.SetAngle(0.0, 0.0, 68.0)
    Utility.Wait(3.0)
    Facts(title)
    Picture("the house from the road, " + title)
    player.SetPosition(23470.0, -7392.0, -3262.0)
    player.SetAngle(0.0, 0.0, 20.0)
    Utility.Wait(2.0)
    Picture("the door, " + title)
    Enter(title)
    Business(title)
    Until(1, 11.0)
    player.MoveTo(Mover.Before)
    Utility.Wait(4.0)
    Enter(title + " next day")
    Business(title + " next day")
    Body(title) ; Not earlier, because he may not have been buried yet
EndFunction

; The two marks, then what is switched off: the house, its door, its ruin and how much of the rubble. Then two things
; that this mod leaves alone, another house of the city and its ruin.
Function Facts(String when)
    Int lies = 0
    Int i = 0
    While i < Rubble.Length
        lies += (!Rubble[i].IsDisabled()) as Int
        i += 1
    EndWhile
    String row = when + "," + (BattleOn.IsDisabled() as Int) + "," + (BattleOff.IsDisabled() as Int)
    row += "," + (Mover.Shell.IsDisabled() as Int) + "," + (StreetDoor.IsDisabled() as Int)
    row += "," + (Mover.Ruin.IsDisabled() as Int) + "," + lies + "," + (Mover.Shell.Is3DLoaded() as Int)
    Say("siege,house," + row + "," + Known(0x021EB1) + "," + Known(0x0FC8D6))
EndFunction

Function Enter(String when)
    Int tries = 0
    ; The game ignores him while somebody else is using the door. A locked one would open a menu that waits
    While Room(player) != 1 && tries < 4 && !StreetDoor.IsLocked()
        StreetDoor.Activate(player)
        Utility.Wait(5.0)
        tries += 1
    EndWhile
    Say("siege,inside," + when + "," + Room(player) + "," + Place(player) + "," + (player.IsTrespassing() as Int))
    If Room(player) != 1 ; To see at least the rest
        player.MoveTo(Mover.Counter)
        Utility.Wait(3.0)
    EndIf
EndFunction

; Do the books and the real box agree, is the box in the strongroom, and does the counter work?
Function Business(String when)
    player.AddItem(Gold, 100, True)
    Bool ready = Branch.Refresh()
    String row = when + "," + (ready as Int) + "," + (Branch.Behind as Int) + "," + Branch.Deposit(player, 100)
    row += "," + Branch.PlayerAccount + "," + Branch.VaultCoin + "," + Mover.Strongbox.GetItemCount(Gold)
    Say("siege,business," + row + "," + Room(Mover.Strongbox) + "," + Place(Mover.Strongbox))
EndFunction

; Is Severio dead, can he be seen, and does he lie in the bank or at his farm?
Function Body(String when)
    Actor owner = Mover.OldOwner
    String row = when + "," + (owner.IsDead() as Int) + "," + (owner.IsDisabled() as Int) + "," + Room(owner)
    Say("siege,body," + row + "," + ((owner.GetParentCell() == Farm) as Int))
EndFunction

; Is it switched off? For a thing of the stock game that is known only while it is loaded. 9 if it is not known.
Int Function Known(Int number)
    ObjectReference thing = Game.GetForm(number) as ObjectReference
    If thing
        Return thing.IsDisabled() as Int
    EndIf
    Return 9
EndFunction

; 1 in the house, 2 in the rooms behind the arch, 0 elsewhere.
Int Function Room(ObjectReference who)
    Cell here = who.GetParentCell()
    Return (here == Mover.House) as Int + 2 * ((here == Mover.OldBank) as Int)
EndFunction

String Function Place(ObjectReference what)
    Return what.GetPositionX() + "," + what.GetPositionY() + "," + what.GetPositionZ()
EndFunction

Function Until(Int day, Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    today = Pass(Branch, GameHour, today, day, hour)
EndFunction
