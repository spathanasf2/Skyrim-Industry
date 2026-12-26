Scriptname SITakenOver extends Quest
{A release of the mod takes over a save of an earlier one. Not part of the mod.

Neither save knows this quest, so it begins twice: in a new game, whose save is replaced before the player dies,
and then in the old one. There it writes down what has become of the town, lets nine days go by, looks at the bank
and saves once more. The books keep their own journal meanwhile. integration/session_takeover.py repeats it.

Of the mod's objects it has only the numbers. A save keeps the place of whatever a script names, and a later release
could not move that any more.}

SIBranch Property Branch Auto
SICrew Property Crew Auto
{Knows the eight people, and where the packages of those with a way lead.}
Quest[] Property Quests Auto
{What the old save does not know and what has to begin by itself.}
Quest Property Courier Auto
Book Property Letter Auto
Cell Property Bank Auto
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property DaysPassed Auto
GlobalVariable Property TimeScale Auto
Int[] Property Pairs Auto
{Doors and signs of the bank in the arch, then those that stand in their places, and the sheet in the arch.}
Int[] Property Numbers Auto
{Every object that may have kept an old place, and where this release wants it.}
Float[] Property Xs Auto
Float[] Property Ys Auto
Float[] Property Zs Auto

Bool started = False

Event OnInit()
    If started
        Return
    EndIf
    started = True
    If Old() ; What the file has brought, before anybody asks the books for anything
        Debug.OpenUserLog("SkyrimIndustry")
        People()
    EndIf
    RegisterForSingleUpdate(4.0)
EndEvent

; The old game has been played for a week.
Bool Function Old()
    Return DaysPassed.GetValue() >= 3.0
EndFunction

Function Say(String name, String values)
    Debug.TraceUser("SkyrimIndustry", "takeover," + name + "," + values)
EndFunction

ObjectReference Function Mod(Int number)
    Return Game.GetFormFromFile(number, "SkyrimIndustry.esp") as ObjectReference
EndFunction

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SkyrimIndustry")
    Say("begin", DaysPassed.GetValue())
    If Old()
        Watch()
    Else ; Nothing should come back from this but the old save
        Say("not_replaced", SIAlone.Survive("SkyrimIndustry") as Int)
    EndIf
    Say("done", 1)
    Debug.CloseUserLog("SkyrimIndustry")
    Utility.WaitMenuMode(2.0)
    Debug.QuitGame()
EndEvent

Function Watch()
    Actor player = Game.GetPlayer()
    TimeScale.SetValue(1.0)
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
    Branch.Refresh()
    Branch.Tag = "town" ; From now on the books write their journal
    People()
    Say("trader", Branch.Merchant.GetItemCount(Gold) + Branch.Store.GetItemCount(Gold)) ; Can he pay for a pickaxe?
    Look(player)
    String row = ""
    Int i = 0
    While i < Quests.Length
        row += "," + (Quests[i].IsRunning() as Int)
        i += 1
    EndWhile
    Say("quests", i + row)
    Places()
    Debug.TraceUser("SkyrimIndustry", "1|picture|the smithy in the old save")
    Utility.Wait(2.0)
    Say("business", Branch.Deposit(player, 100) + "," + Branch.Withdraw(player, 100))
    player.MoveTo(Game.GetForm(0x08AFC4) as ObjectReference) ; Riverwood's inn, out of everybody's sight
    Int day = 0
    While day < 9
        day += 1
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        Utility.Wait(3.0)
        Int tries = 0
        While Branch.Behind && tries < 80
            Utility.Wait(0.25)
            tries += 1
        EndWhile
        If Branch.Behind
            Say("late", day)
        EndIf
        Everybody()
        Look(player)
    EndWhile
    Visit(player)
    Say("wall", (Game.GetForm(0x1051D7) as ObjectReference).IsDisabled() as Int) ; For the session without the mod
    Look(player)
    Say("again", SIAlone.Survive("SkyrimIndustry") as Int)
    People()
    Look(player)
    Places()
EndFunction

; How many of the crew the books know, whether there is a crate at the pit, and what each of the four does by day.
Function People()
    String row = Branch.People.Length + "," + ((Branch.PitBox != None) as Int)
    Int i = 0
    While i < 4
        row += "," + Branch.DayOf(i)
        i += 1
    EndWhile
    Say("people", row)
EndFunction

; All at one moment: every figure of the books, what really lies in the five boxes, in the pockets of the four and in
; the player's purse, and what the four have been told to do.
Function Look(Actor player)
    Branch.Refresh()
    String row = Branch.Statement() + "," + Branch.VaultBox.GetItemCount(Gold) + "," + Branch.MineBox.GetItemCount(Gold)
    row += "," + Branch.ForgeBox.GetItemCount(Branch.Iron) + "," + Branch.ForgeBox.GetItemCount(Branch.Sword)
    row += "," + Branch.PitBox.GetItemCount(Branch.Iron)
    Int i = 0
    While i < 4
        row += "," + Crew.People[i].GetItemCount(Gold)
        i += 1
    EndWhile
    row += "," + player.GetItemCount(Gold)
    i = 0
    While i < 4
        row += "," + (Crew.People[i].GetActorValue("Variable06") as Int)
        i += 1
    EndWhile
    Say("look", row)
EndFunction

; Is everybody where his package leads? After a jump of the clock the crew's own script puts people there, which takes
; it some seconds.
Function Everybody()
    String row = ""
    Int missing = 1
    Int tries = 0
    While missing > 0 && tries < 15
        Utility.Wait(1.0)
        row = ""
        missing = 0
        Int i = 0
        While i < Crew.People.Length
            Bool there = There(i)
            If !there
                missing += 1
            EndIf
            row += "," + (there as Int)
            i += 1
        EndWhile
        tries += 1
    EndWhile
    Say("there", tries + row)
EndFunction

Bool Function There(Int who)
    Actor person = Crew.People[who]
    If person.IsDisabled() || person.IsDead()
        Return False
    EndIf
    Package does = person.GetCurrentPackage()
    Int[] owners = Crew.Owners
    Package[] plans = Crew.Plans
    Int row = plans.Length - 1
    While row >= 0 && (owners[row] != who || plans[row] != does)
        row -= 1
    EndWhile
    If row < 0 ; Nobody has to put these in place, because they never leave the bank
        Return person.GetParentCell() == Bank
    EndIf
    Return SIPlace.Near(person, Crew.Places[row], Crew.Reaches[row])
EndFunction

; What is not where this release wants it, and which of the old things and the new ones nobody can see.
Function Places()
    Int i = 0
    Int there = 0
    While i < Numbers.Length
        ObjectReference what = Mod(Numbers[i])
        Float off = 1000000.0
        If what
            off = Math.abs(what.GetPositionX() - Xs[i]) + Math.abs(what.GetPositionY() - Ys[i])
            off += Math.abs(what.GetPositionZ() - Zs[i])
        EndIf
        If off < 40.0 ; The signs swing
            there += 1
        Else
            Say("elsewhere", Numbers[i] + "," + off)
        EndIf
        i += 1
    EndWhile
    Say("placed", i + "," + there)
    String row = ""
    i = 0
    While i < Pairs.Length
        row += "," + (Mod(Pairs[i]).IsDisabled() as Int)
        i += 1
    EndWhile
    Say("hidden", i + row)
EndFunction

; From the inn to Whiterun, where the courier runs up by himself, to the arch, where somebody who knows the old save
; looks for the bank, from there into the house, and to the smithy.
Function Visit(Actor player)
    ObjectReference street = Game.GetForm(0x01A6F6) as ObjectReference
    player.MoveTo(Mod(0x1662))
    Utility.Wait(5.0)
    player.SetPosition(24850.0, -5830.0, -3004.5)
    player.SetAngle(0.0, 0.0, 325.0)
    Int seconds = 0
    While player.GetItemCount(Letter) == 0 && seconds < 40
        Utility.Wait(1.0)
        seconds += 1
    EndWhile
    WICourierScript service = Courier as WICourierScript
    Say("letter", player.GetItemCount(Letter) + "," + service.pCourierContainer.GetItemCount(Letter) + "," + seconds)
    Utility.Wait(5.0) ; Until he has gone
    player.SetPosition(24850.0, -5830.0, -3004.5)
    player.SetAngle(0.0, 0.0, 325.0)
    Utility.Wait(1.0)
    Debug.TraceUser("SkyrimIndustry", "2|picture|the arch in the old save")
    Utility.Wait(2.0)
    player.MoveTo(street, -52.0, -238.0, -114.0)
    player.SetAngle(0.0, 0.0, 15.0)
    Utility.Wait(4.0)
    Debug.TraceUser("SkyrimIndustry", "3|picture|the house in the old save")
    Utility.Wait(2.0)
    street.Activate(player)
    Utility.Wait(6.0)
    Say("inside", (player.GetParentCell() == Bank) as Int)
    player.SetPosition(-300.0, 60.0, 67.0)
    player.SetAngle(0.0, 0.0, 350.0)
    Utility.Wait(2.0)
    Debug.TraceUser("SkyrimIndustry", "4|picture|the bank in the old save")
    Utility.Wait(2.0)
    player.MoveTo(Branch.ForgeBox, 0.0, 300.0, 0.0)
    Utility.Wait(5.0)
EndFunction
