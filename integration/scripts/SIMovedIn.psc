Scriptname SIMovedIn extends Quest
{Games of the earlier releases go on, and the bank is in its house. Not part of the mod.

It begins in a new game, whose save is replaced before the player dies, and then once more in each of the older games,
because none of them knows this quest. In each it looks at where the move has brought the player, the people and the
strongbox, puts right what was going on, visits the bank and lets a payday go by. Then it asks for the next game. The
last one makes a save of its own. session_moved.py judges.}

Import SIPaydayTest

SIBranch Property Branch Auto
SIHouse Property Mover Auto
{Knows everything that had to move.}
SICrew Property Crew Auto
SIStory Property Journal Auto
Faction Property Hold Auto
{Keeps the bounty.}
ObjectReference Property StreetDoor Auto
ObjectReference Property Away Auto
{In a bare room. He waits there while hours go by, because people come and go only where nobody sees it.}
MiscObject Property Gold Auto
MiscObject Property Bone Auto
{SIBefore has put one more of these into his bag before each of its saves.}
String[] Property Games Auto
{Their names. The first one has no bone in it.}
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
    Int life = player.GetItemCount(Bone)
    If life == 0 && DaysPassed.GetValue() < 3.0
        life = -1 ; The new game. The first release has been played for a week
    EndIf
    Say("moved,begin," + life + "," + DaysPassed.GetValue())
    If life >= 0
        title = Games[life]
        Arrival()
        Trouble()
        Day()
        Until(5, 10.0)
        Say("moved,look," + Figures(Branch, Crew))
    EndIf
    If life + 1 < Games.Length ; The next game takes the place of this save, and nothing comes back from here
        Say("moved,not_replaced," + SIAlone.Survive("SkyrimIndustry") as Int)
    Else
        player.MoveTo(Mover.Counter)
        Utility.Wait(3.0)
        Say("moved,again," + SIAlone.Survive("SkyrimIndustry") as Int)
        title = "again"
        Say("moved,where," + title + "," + Room(player) + "," + Place(player))
        Say("moved,look," + Figures(Branch, Crew))
        Things("inside")
        Business()
    EndIf
    Finish("moved,done," + life)
EndEvent

; What has become of everything in the first seconds.
Function Arrival()
    Int tries = 0
    While !Mover.Done && tries < 40
        Utility.Wait(0.5)
        tries += 1
    EndWhile
    Say("moved,moved," + title + "," + Mover.Repairs + "," + (Mover.Done as Int) + "," + (tries * 0.5))
    Say("moved,where," + title + "," + Room(player) + "," + Place(player))
    Branch.Refresh()
    Branch.Tag = title ; From now on the books write their journal under this name
    Say("moved,trader," + title + "," + (Branch.Merchant.GetItemCount(Gold) + Branch.Store.GetItemCount(Gold)))
    Say("moved,look," + Figures(Branch, Crew))
    Staff("arrival")
    SIWatch law = Mover.Watch
    String row = title + "," + law.StillMissing + "," + Hold.GetCrimeGold() + "," + (law.Bank == Mover.House) as Int
    row += "," + (StreetDoor.IsLocked() as Int) + "," + (Mover.InnerDoor.IsLocked() as Int)
    Say("moved,law," + row + "," + (Mover.OldExit.IsLocked() as Int) + "," + (Mover.Notice.IsDisabled() as Int))
    Things("outside")
    player.SetAngle(0.0, 0.0, 15.0)
    Utility.Wait(3.0)
    Picture("before the house, " + title)
EndFunction

; A thief pays his fine, and somebody with the wages in his bag hands them over. Both have begun before the move.
Function Trouble()
    SIWatch law = Mover.Watch
    If law.StillMissing > 0
        Int held = player.GetItemCount(Gold)
        Hold.PlayerPayCrimeGold(True, False)
        player.MoveTo(Away) ; Ends whatever somebody has to say to him
        Float since = Utility.GetCurrentRealTime()
        While law.StillMissing > 0 && Utility.GetCurrentRealTime() - since < 20.0
            Utility.WaitMenuMode(0.5)
        EndWhile
        Utility.Wait(3.0)
        Branch.Refresh()
        String row = title + "," + law.StillMissing + "," + Hold.GetCrimeGold()
        row += "," + (held - player.GetItemCount(Gold)) + "," + Branch.MissingCoin
        Say("moved,back," + row + "," + Branch.VaultCoin + "," + Mover.Strongbox.GetItemCount(Gold))
    EndIf
    If Branch.WagesOnTheRoad > 0
        String row = title + "," + (Journal.IsObjectiveDisplayed(Journal.Errand) as Int)
        row += "," + Journal.Hand(Branch.WagesLacking) + "," + Branch.WagesLacking
        Say("moved,errand," + row + "," + (Journal.IsObjectiveCompleted(Journal.Errand) as Int))
    EndIf
EndFunction

; The next morning at ten. From the street through the door, like every customer.
Function Day()
    Until(1, 10.0)
    player.MoveTo(Mover.Before)
    Utility.Wait(4.0)
    Int tries = 0
    ; The game ignores him while somebody else is using the door. A locked one would open a menu that waits
    While Room(player) != 1 && tries < 4 && !StreetDoor.IsLocked()
        StreetDoor.Activate(player)
        Utility.Wait(5.0)
        tries += 1
    EndWhile
    String row = title + "," + Room(player) + "," + Place(player) + "," + tries
    Say("moved,inside," + row + "," + (player.IsTrespassing() as Int))
    If Room(player) != 1 ; To see at least the rest
        player.MoveTo(Mover.Counter)
        Utility.Wait(3.0)
    EndIf
    Things("inside")
    Staff("day")
    player.SetPosition(-300.0, 60.0, 60.0)
    player.SetAngle(0.0, 0.0, 350.0)
    Utility.Wait(2.0)
    Picture("the counter, " + title)
    player.SetPosition(-120.0, 262.0, 69.0)
    player.SetAngle(0.0, 0.0, 345.0)
    Utility.Wait(2.0)
    Picture("the strongbox behind the bars, " + title)
    Business()
EndFunction

; A hundred septims in and out again, and is the strongroom shut?
Function Business()
    player.AddItem(Gold, 100, True)
    Int got = Branch.Deposit(player, 100)
    String row = title + "," + got + "," + Branch.Withdraw(player, 100) + "," + Branch.VaultCoin
    row += "," + Mover.Strongbox.GetItemCount(Gold)
    Say("moved,business," + row + "," + (Mover.Bars.IsLocked() as Int) + "," + Mover.Bars.GetOpenState())
EndFunction

; Where everybody of SIHouse's list is, plus 10 for the dead and 100 for those whom nobody can see. By day the clerk and
; the runner are at work, but after a jump of the clock that can take some seconds.
Function Staff(String when)
    String row = ""
    Int tries = 0
    Bool late = True
    While late && tries < 15
        row = ""
        Int i = 0
        While i < Mover.Staff.Length
            Actor who = Mover.Staff[i]
            row += "," + (Room(who) + 10 * (who.IsDead() as Int) + 100 * (who.IsDisabled() as Int))
            i += 1
        EndWhile
        late = when == "day" && (Room(Mover.Staff[0]) != 1 || Room(Mover.Staff[1]) != 1)
        If late
            Utility.Wait(1.0)
        EndIf
        tries += 1
    EndWhile
    Say("moved,staff," + title + "," + when + row)
EndFunction

; Everything that a save keeps at its old place, by its place in the list of the move: how far it is from its mark, and
; by how many degrees it looks another way.
Function Things(String when)
    Int i = 0
    While i < Mover.Kept.Length
        ObjectReference mark = Mover.Kept[i]
        ObjectReference thing = Mover.Kept[i].Thing
        Float off = Math.abs(thing.GetPositionX() - mark.GetPositionX())
        off += Math.abs(thing.GetPositionY() - mark.GetPositionY())
        off += Math.abs(thing.GetPositionZ() - mark.GetPositionZ())
        Float turned = Math.abs(Math.sin((thing.GetAngleZ() - mark.GetAngleZ()) / 2.0)) * 180.0
        String row = title + "," + when + "," + i + "," + ((mark.GetParentCell() == Mover.House) as Int)
        Say("moved,thing," + row + "," + off + "," + turned)
        i += 1
    EndWhile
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
