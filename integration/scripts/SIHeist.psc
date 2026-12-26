Scriptname SIHeist extends Quest
{Robs the bank with nobody at the keyboard. Not part of the mod.

A customer watches the guard on his round until the door is locked behind him. At night, while nobody looks, he takes
most of the coin. By day he takes the rest before witnesses and pays the fine. The next time he goes to jail for it.
In the end the guard dies, and then the man who has taken his place. Every line is written at once, so an early end
keeps what was learned before.}

Import SIPaydayTest

SIBranch Property Branch Auto
SIWatch Property Law Auto
Faction Property Hold Auto
{Keeps the bounty.}
Actor Property Solveig Auto
Actor Property Skarde Auto
Actor Property Watchman Auto
{Takes Skarde's place once he is dead.}
ObjectReference Property StreetDoor Auto
ObjectReference Property ExitDoor Auto
{The same door from inside. Both have one lock.}
ObjectReference Property Gate Auto
ObjectReference Property Counter Auto
{Where a customer of the bank stands.}
ObjectReference[] Property Stops Auto
{Where the guard stops on his round: the gate, the counter, the street door.}
ObjectReference Property Bed Auto
ObjectReference Property Away Auto
{In a bare room. He waits there while hours go by, because people come and go only where nobody sees it.}
Key Property RoomKey Auto
MiscObject Property Gold Auto
GlobalVariable Property Errands Auto
{How many letters and parcels the stock courier has to bring.}
GlobalVariable Property GameHour Auto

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
    Evening()
    Night()
    Morning()
    Fine()
    Jail()
    Funeral()
    Finish("heist,done," + today)
EndEvent

; --- The story

; Before any midnight. The clock runs by itself from half past seven until the door has been locked, long enough for a
; round of the guard. The customer stays inside.
Function Evening()
    GameHour.SetValue(19.5)
    player.MoveTo(Counter)
    player.SetAngle(0.0, 0.0, 100.0)
    Utility.Wait(5.0)
    Say("heist,courier," + (Errands.GetValue() as Int)) ; Nobody needs the letter any more
    Door("evening")
    Int at = -1
    Bool open = True
    Float since = Utility.GetCurrentRealTime()
    Float enough = since + 170.0
    Float wrote = since
    While Utility.GetCurrentRealTime() < enough
        Int now = AtStop()
        If open && now != at ; Whoever stays after that can bring him away from his round
            at = now
            Say("heist,round," + at + "," + (Utility.GetCurrentRealTime() - since) + "," + Where(Skarde))
        ElseIf Utility.GetCurrentRealTime() - wrote > 60.0 ; session.py ends a game that says nothing for two minutes
            wrote = Utility.GetCurrentRealTime()
            Say("heist,waits," + GameHour.GetValue())
        EndIf
        If open && ExitDoor.IsLocked()
            open = False
            Say("heist,round,-1," + (Utility.GetCurrentRealTime() - since) + "," + Where(Skarde)) ; So far he was there
            enough = Utility.GetCurrentRealTime() + 25.0 ; Time for two warnings and a report
            Door("closing time")
            Picture("closing time")
        EndIf
        Utility.Wait(0.5)
    EndWhile
    Bool talks = Skarde.IsInDialogueWithPlayer()
    Say("heist,warned," + Hold.GetCrimeGold() + "," + (talks as Int) + "," + Skarde.GetDistance(player))
    Picture("somebody has stayed")
    Hold.SetCrimeGold(0)
    If talks ; Whoever is gone for a moment ends the talk
        player.MoveTo(Away)
        Utility.Wait(2.0)
        player.MoveTo(Counter)
        Utility.Wait(3.0)
    EndIf
    ExitDoor.Activate(player)
    Utility.WaitMenuMode(6.0)
    Say("heist,leaves," + (Inside() as Int) + "," + (StreetDoor.IsLocked() as Int))
EndFunction

; Half past one. Solveig sleeps in her room, and Skarde walks his round alone.
Function Night()
    Until(1, 1.5)
    Utility.Wait(8.0) ; Or she is still on her way through the hall. While nobody is there she is in bed at once
    Int before = Solveig.GetSleepState()
    player.MoveTo(Bed, 73.0, 185.0, 2.0)
    player.SetAngle(0.0, 0.0, 205.0)
    player.StartSneaking()
    Float since = Utility.GetCurrentRealTime()
    Int asleep = 0 ; 2 she lies down, 3 she sleeps. Whoever notices somebody beside the bed gets up again, which is 4
    While asleep < 3 && Utility.GetCurrentRealTime() - since < 40.0
        Int now = Solveig.GetSleepState()
        If now > 1
            asleep = now
        EndIf
        Utility.Wait(0.5)
    EndWhile
    String row = before + "," + asleep + "," + (Utility.GetCurrentRealTime() - since)
    Say("heist,sleeps," + row + "," + Where(Solveig))
    Picture("Solveig at night")
    ; In the strongroom, as if he had picked the lock and shut the gate behind him
    player.SetPosition(-110.0, 505.0, 68.0)
    player.SetAngle(0.0, 0.0, 220.0)
    Utility.Wait(2.0)
    Picture("from inside the strongroom")
    Float waited = Moment(False, 90.0)
    If waited < 0.0
        player.MoveTo(Away) ; They never look away. So nobody at all is there
        Utility.Wait(1.0)
    EndIf
    Take("night", 700, waited)
    player.StartSneaking() ; Gets up again
EndFunction

; The clock runs by itself again. Wages are due on this day, so Brokk waits at the door.
Function Morning()
    Until(1, 7.7)
    player.MoveTo(StreetDoor, -82.0, -400.0, -158.0)
    player.SetAngle(0.0, 0.0, 20.0)
    Utility.Wait(3.0)
    Door("before eight")
    Picture("before eight")
    Float since = Utility.GetCurrentRealTime()
    While ExitDoor.IsLocked() && Utility.GetCurrentRealTime() - since < 60.0
        Utility.Wait(0.5)
    EndWhile
    Door("opening time")
    Until(1, 8.1)
EndFunction

; The rest of the coin, before witnesses. The fine makes good for the night as well. At the gate Skarde stands with his
; back to the strongroom, so perhaps only Solveig has seen it. But whoever stole there has to come out, past him.
Function Fine()
    Int own = player.GetItemCount(Gold) - Law.StillMissing
    Int stolen = Law.StillMissing + Rob("day")
    Say("heist,knows," + (player.IsDetectedBy(Skarde) as Int) + "," + (player.IsDetectedBy(Solveig) as Int))
    Float since = Utility.GetCurrentRealTime()
    Bool outside = !Caught(10.0)
    If outside
        player.MoveTo(Counter)
        Caught(60.0)
    EndIf
    String row = (Skarde.IsInDialogueWithPlayer() as Int) + "," + (Utility.GetCurrentRealTime() - since)
    Say("heist,caught," + row + "," + Skarde.GetDistance(player) + "," + (outside as Int))
    Picture("the guard stops the thief")
    Int held = player.GetItemCount(Gold)
    Int asked = Hold.GetCrimeGold() ; For the thefts, and perhaps for having stayed after closing time as well
    Hold.PlayerPayCrimeGold(True, False)
    Utility.WaitMenuMode(1.0)
    Say("heist,fine," + (held - player.GetItemCount(Gold)) + "," + Hold.GetCrimeGold() + "," + asked)
    player.MoveTo(Away) ; Ends his speech. The coin comes back wherever the thief is
    Utility.WaitMenuMode(10.0)
    Back("fine", own, stolen)
    Say("heist,gate," + (Gate.IsLocked() as Int))
EndFunction

Function Jail()
    Int own = player.GetItemCount(Gold)
    Int stolen = Rob("again")
    Float day = Utility.GetCurrentGameTime()
    Hold.SendPlayerToJail(True, True)
    Utility.WaitMenuMode(14.0)
    Say("heist,jailed," + player.GetItemCount(Gold) + "," + Law.StillMissing)
    Picture("in jail")
    Game.ServeTime()
    Utility.WaitMenuMode(20.0)
    CatchUp(Branch)
    Say("heist,served," + (Utility.GetCurrentGameTime() - day))
    Back("jail", own, stolen)
    Picture("after the sentence")
EndFunction

; A watchman stands at the gate after the next closing time, and Skarde's body goes a day after somebody has missed him.
; Then the watchman dies too. He has to be alive again at the next closing time, with a key of his own.
Function Funeral()
    today = Branch.DayNumber
    Until(today + 1, 11.0)
    player.MoveTo(Counter)
    Utility.Wait(5.0)
    Skarde.GetActorBase().SetProtected(False)
    Skarde.Kill()
    Utility.Wait(3.0)
    Guards("dead")
    Until(today, 12.2)
    Until(today, 20.5)
    Guards("evening")
    Until(today + 1, 13.0)
    Guards("next day")
    player.MoveTo(Counter)
    player.SetAngle(0.0, 0.0, 55.0)
    Utility.Wait(5.0)
    Picture("the watchman at the gate")
    Watchman.Kill()
    Utility.Wait(3.0)
    Guards("both dead")
    Until(today, 20.5)
    Guards("another one")
EndFunction

; --- What a thief does

; Does Skarde speak to him within so many seconds?
Bool Function Caught(Float patience)
    Float since = Utility.GetCurrentRealTime()
    While !Skarde.IsInDialogueWithPlayer() && Utility.GetCurrentRealTime() - since < patience
        Utility.WaitMenuMode(0.5)
    EndWhile
    Return Skarde.IsInDialogueWithPlayer()
EndFunction

; Stands before the open box until somebody sees him, and takes all that is in it. Returns how much that was.
Int Function Rob(String title)
    player.MoveTo(Counter)
    Utility.Wait(5.0)
    Gate.Lock(False) ; As if he had picked it
    Gate.SetOpen(True)
    player.SetPosition(-196.0, 472.0, 69.0)
    player.SetAngle(0.0, 0.0, 3.0)
    Utility.Wait(1.0)
    Float waited = Moment(True, 50.0)
    If waited < 0.0 ; Nobody has come by. At the counter he stands before her eyes
        Say("heist,alone," + title)
        player.MoveTo(Counter)
        waited = Moment(True, 50.0)
    EndIf
    Branch.Refresh()
    Int all = Branch.VaultBox.GetItemCount(Gold)
    Take(title, all, waited)
    Return all
EndFunction

; Waits until one of the two has seen him for a second, or neither. Returns the seconds, or -1 if that does not come.
Float Function Moment(Bool seen, Float patience)
    Float since = Utility.GetCurrentRealTime()
    Int looks = 0
    While looks < 5
        If Utility.GetCurrentRealTime() - since > patience
            Return -1.0
        ElseIf (player.IsDetectedBy(Skarde) || player.IsDetectedBy(Solveig)) == seen
            looks += 1
        Else
            looks = 0
        EndIf
        Utility.Wait(0.2)
    EndWhile
    Return Utility.GetCurrentRealTime() - since
EndFunction

; Takes coin out of the strongbox and writes down what that costs. The books have a look right after it.
Function Take(String title, Int count, Float waited)
    Int bounty = Hold.GetCrimeGold()
    Int missing = Law.StillMissing
    Branch.VaultBox.RemoveItem(Gold, count, True, player)
    Utility.WaitMenuMode(3.0) ; The watch can be busy, and then it takes a second longer
    String row = title + "," + count + "," + (Hold.GetCrimeGold() - bounty) + "," + (Law.StillMissing - missing)
    Say("heist,theft," + row + "," + waited + "," + AtStop() + "," + Skarde.GetDistance(player))
    Branch.Refresh()
EndFunction

; Is everything back: the coin in the box, and in his purse no more and no less than his own?
Function Back(String title, Int own, Int stolen)
    Branch.Refresh()
    String row = title + "," + stolen + "," + (player.GetItemCount(Gold) - own) + "," + Law.StillMissing
    Say("heist,back," + row + "," + Hold.GetCrimeGold() + "," + Branch.MissingCoin + "," + Branch.VaultCoin)
EndFunction

; --- What is written down

Function Door(String title)
    String row = title + "," + GameHour.GetValue() + "," + (ExitDoor.IsLocked() as Int)
    Say("heist,door," + row + "," + (StreetDoor.IsLocked() as Int) + "," + (player.IsTrespassing() as Int))
EndFunction

Bool Function Inside()
    Return player.GetParentCell() == Solveig.GetParentCell()
EndFunction

; The stop at which the guard is, or -1 on his way to the next one.
Int Function AtStop()
    Int i = Stops.Length - 1
    While i >= 0 && Skarde.GetDistance(Stops[i]) > 100.0
        i -= 1
    EndWhile
    Return i
EndFunction

String Function Where(Actor who)
    Return who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetPositionZ()
EndFunction

; Skarde: dead, gone. The watchman: dead, gone, how many keys he has, and his place.
Function Guards(String title)
    String row = title + "," + (Skarde.IsDead() as Int) + "," + (Skarde.IsDisabled() as Int)
    row += "," + (Watchman.IsDead() as Int) + "," + (Watchman.IsDisabled() as Int)
    Say("heist,guards," + row + "," + Watchman.GetItemCount(RoomKey) + "," + Where(Watchman))
EndFunction

Function Until(Int day, Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    today = Pass(Branch, GameHour, today, day, hour)
EndFunction
