Scriptname SIBattery extends Quest
{Plays several copies of the branch side by side on one clock.

The copies differ only in what happens to them. Each writes a journal, which branch.py
repeats afterwards. This script checks from the outside: what it really moved, what the
boxes really hold and how long the copies take to catch up. Opens no menu.}

SIBranch[] Property Branches Auto
{Quiet, take 400, take 800, customer withdraws 800, take 800 and deposit 200, take 1200, trader, crowd, half, runaway.}
; Half and runaway carry the miners' wages. One brings half of them, the other nothing.
SICaller[] Property Callers Auto
{Customers of the crowded branch.}
ObjectReference Property Marker Auto
MiscObject Property Gold Auto
MiscObject Property Iron Auto
Weapon Property Sword Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Bool started = False
Bool running = False
Int clock = 0 ; Hours since the midnight before the start. The branches open at 24.
Int late = 0
Float slowest = 0.0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    If running
        Return
    EndIf
    running = True
    SIAlone.Settle()
    Actor player = Game.GetPlayer()
    player.MoveTo(Marker)
    Utility.Wait(2.0)
    ; From here on the clock moves only when this script moves it, always at six past the hour.
    ; On the hour itself the branches may still be asleep.
    TimeScale.SetValue(1.0)
    clock = GameHour.GetValue() as Int + 1
    GameHour.SetValue(clock + 0.1)
    Utility.Wait(0.1)
    player.AddItem(Gold, 3000, True)
    player.AddItem(Iron, 60, True)
    player.AddItem(Sword, 12, True)
    CatchUp()
    Say("begin", Goods(player) + "," + GameHour.GetValue())
    Opening(player)
    ; Hour by hour for five days, then whole days at a time
    While clock < 128
        Forward(1)
        If clock == 68 || clock == 88 || clock == 108
            Trade(player)
        EndIf
    EndWhile
    Crowd(player)
    While clock < 248
        Forward(24)
    EndWhile
    Boxes()
    Float savedAt = Utility.GetCurrentRealTime()
    Say("save", clock + "," + player.GetItemCount(Gold))
    Game.RequestSave()
    Utility.Wait(8.0)
    ; Everything from here on happens twice: in the game that saved, and in the one that is
    ; loaded after the player's death. Each takes 100 out of the account that the save holds.
    Bool second = SIAlone.SecondLife(savedAt)
    Debug.OpenUserLog("SkyrimIndustry") ; The branches open it too, if they learn of the loading
    Say("after", clock + "," + player.GetItemCount(Gold))
    Forward(24)
    Did(6, "withdraw", Branches[6].Withdraw(player, 100))
    While clock < 320
        Forward(24)
    EndWhile
    Boxes()
    Say("done", Goods(player) + "," + late + "," + slowest)
    If !second
        Debug.CloseUserLog("SkyrimIndustry")
        SIAlone.Die()
        Debug.OpenUserLog("SkyrimIndustry")
    EndIf
    Say("finished", second as Int)
    Debug.CloseUserLog("SkyrimIndustry")
    Utility.Wait(2.0)
    Debug.QuitGame()
EndEvent

Function Say(String name, String value)
    Debug.TraceUser("SkyrimIndustry", "battery," + name + "," + value)
EndFunction

; What the customer carries: coin, iron and swords.
String Function Goods(Actor player)
    Return player.GetItemCount(Gold) + "," + player.GetItemCount(Iron) + "," + player.GetItemCount(Sword)
EndFunction

; Something this script saw happen, in the words of the branch's own journal.
Function Did(Int which, String what, Int amount)
    Say("did", Branches[which].Tag + "," + what + "," + amount)
EndFunction

Function Forward(Int step)
    GameHour.SetValue(GameHour.GetValue() + step)
    clock += step
    Utility.Wait(0.1)
    CatchUp()
EndFunction

; The timers must do the work, so this only watches. One branch that never answers must not
; cost the others their results, so the patience ends with the first late hour.
Function CatchUp()
    Float patience = 20.0
    If late > 0
        patience = 0.5
    EndIf
    Float began = Utility.GetCurrentRealTime()
    Int i = 0
    While i < Branches.Length
        If !Branches[i].Behind
            i += 1
        ElseIf Utility.GetCurrentRealTime() - began > patience
            late += 1
            Say("late", Branches[i].Tag + "," + clock)
            i += 1
        Else
            Utility.Wait(0.05)
        EndIf
    EndWhile
    Float took = Utility.GetCurrentRealTime() - began
    If took > slowest
        slowest = took
    EndIf
EndFunction

; On the evening before the branches open.
Function Opening(Actor player)
    Take(player, 1, 400)
    Take(player, 2, 800)
    Did(3, "customer_withdraws", Branches[3].CustomerWithdraws(800))
    Take(player, 4, 800)
    Did(4, "deposit", Branches[4].Deposit(player, 200))
    Take(player, 5, 1200)
    Take(player, 6, 1000) ; The smith buys from strangers only while wages are late
    Did(8, "entrust", Branches[8].Entrust(player))
    Did(8, "hand_over", Branches[8].HandOver(player, 300))
    Did(9, "entrust", Branches[9].Entrust(player))
EndFunction

; Straight out of the strongbox, the way a thief does it. The branch is not told.
Function Take(Actor player, Int which, Int amount)
    TakeFrom(player, which, Branches[which].VaultBox, Gold, "vault", amount)
EndFunction

Function TakeFrom(Actor player, Int which, ObjectReference box, Form item, String what, Int amount)
    Int before = player.GetItemCount(item)
    If amount > box.GetItemCount(item)
        amount = box.GetItemCount(item)
    EndIf
    box.RemoveItem(item, amount, True, player)
    Did(which, what, before - player.GetItemCount(item))
    Branches[which].Refresh()
EndFunction

; Three visits by one customer. Every kind of business has to have an effect, so this one
; also empties the boxes: the smith buys iron only when he is short, and the captain takes
; swords only when some are overdue.
Function Trade(Actor player)
    SIBranch shop = Branches[6]
    If clock == 68
        ; Eight in the evening
        TakeFrom(player, 6, shop.ForgeBox, Iron, "forge_iron", 25)
        Did(6, "sell_iron", shop.SellIron(player, 5))
        Did(6, "deposit", shop.Deposit(player, 500))
    ElseIf clock == 88
        ; Four in the afternoon. The cash box holds coin and the crate the noon delivery.
        Did(6, "buy_sword", shop.BuySword(player))
        Did(6, "buy_on_account", shop.BuyOnAccount(player))
        Did(6, "withdraw", shop.Withdraw(player, 300))
        Take(player, 6, 100)
        TakeFrom(player, 6, shop.MineBox, Gold, "mine", 100)
        TakeFrom(player, 6, shop.ForgeBox, Iron, "forge_iron", 60)
        TakeFrom(player, 6, shop.ForgeBox, Sword, "forge_sword", 60)
    Else
        Did(6, "sell_iron", shop.SellIron(player, 60))
        Did(6, "deliver_swords", shop.DeliverSwords(player, 12))
    EndIf
EndFunction

; Three customers and the clock all use one branch at the same time. The customers need
; about as many frames as the hours do, so once three days are over the clock waits for them.
Function Crowd(Actor player)
    Int before = player.GetItemCount(Gold)
    Int i = 0
    While i < Callers.Length
        Callers[i].RegisterForSingleUpdate(0.1)
        i += 1
    EndWhile
    Int until = clock + 72
    Float began = Utility.GetCurrentRealTime()
    While !Served() && Utility.GetCurrentRealTime() - began < 240.0
        If clock < until
            Forward(1)
        Else
            Utility.Wait(0.5)
        EndIf
    EndWhile
    If !Served() ; They go on, so nothing after this can be compared
        Say("unfinished", Utility.GetCurrentRealTime() - began)
    EndIf
    Int paidIn = Callers[0].PaidIn + Callers[1].PaidIn + Callers[2].PaidIn
    Int takenOut = Callers[0].TakenOut + Callers[1].TakenOut + Callers[2].TakenOut
    Int refused = Callers[0].Refused + Callers[1].Refused + Callers[2].Refused
    Did(7, "deposit", paidIn)
    Did(7, "withdraw", takenOut)
    Say("crowd", before + "," + player.GetItemCount(Gold) + "," + paidIn + "," + takenOut + "," + refused)
    While clock % 24 != 8
        Forward(1)
    EndWhile
EndFunction

Bool Function Served()
    Return Callers[0].Finished && Callers[1].Finished && Callers[2].Finished
EndFunction

; Do the boxes hold what the books say, with nothing left on the desk?
Function Boxes()
    Int i = 0
    While i < Branches.Length
        SIBranch one = Branches[i]
        String row = one.Tag + "," + (one.Refresh() as Int)
        row += Both(one.VaultBox, Gold, one.VaultCoin) + Both(one.MineBox, Gold, one.MineCoin)
        row += Both(one.ForgeBox, Iron, one.IronStock) + Both(one.ForgeBox, Sword, one.SwordStock)
        Say("boxes", row + "," + one.Desk.GetItemCount(Gold))
        i += 1
    EndWhile
EndFunction

; What lies in a box, and what the books say about it.
String Function Both(ObjectReference box, Form item, Int booked)
    Return "," + box.GetItemCount(item) + "," + booked
EndFunction
