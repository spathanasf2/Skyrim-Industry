Scriptname SIForgeBook extends ObjectReference
{The smith's order book. Shows the iron bid and the swords, and trades with the player.}

SIBranch Property Branch Auto
SINotice Property Board Auto
MiscObject Property Iron Auto
Weapon Property Sword Auto
Message Property Orders Auto
{Iron, goods missing from the crate, bid, overdue swords, swords on the rack and their price, the
captain's last order, then the last two days' output.
Sell 5 ingots, sell all. Buy a sword, buy one on account. Deliver one overdue sword, deliver all.
Ask about the mine. Leave.}

Auto State Closed
    Event OnActivate(ObjectReference who)
        GotoState("Open")
        If who == Game.GetPlayer()
            Serve(who as Actor)
        EndIf
        GotoState("Closed")
    EndEvent
EndState

; One conversation at a time. Coming back later always starts a new one.
State Open
    Event OnActivate(ObjectReference who)
    EndEvent
    Event OnLoad()
        GotoState("Closed")
    EndEvent
EndState

Function Serve(Actor who)
    Int choice = 0
    While choice >= 0 && choice < 7
        If !Branch.Refresh()
            Busy()
            Return
        EndIf
        choice = Orders.Show(Branch.IronStock, Branch.MissingGoods, Branch.Bid(), Branch.Overdue, Branch.SwordStock, Branch.Retail(), Branch.LastOrder, Branch.MadeBefore(2), Branch.MadeBefore(1))
        If choice == 0
            Sell(who, 5)
        ElseIf choice == 1
            Sell(who, who.GetItemCount(Iron))
        ElseIf choice == 2
            Bought(Branch.BuySword(who), "You cannot afford one.")
        ElseIf choice == 3
            Bought(Branch.BuyOnAccount(who), WhyNotOnAccount())
        ElseIf choice == 4
            Fill(who, 1)
        ElseIf choice == 5
            Fill(who, who.GetItemCount(Sword))
        ElseIf choice == 6
            Board.Read()
        EndIf
    EndWhile
EndFunction

Function Sell(Actor who, Int amount)
    If who.GetItemCount(Iron) < 1
        Debug.Notification("You carry no iron ingots.")
        Return
    EndIf
    Int got = Branch.SellIron(who, amount)
    If got < 0
        Busy()
    ElseIf got == 0 && Branch.IronStock >= Branch.Buffer
        Debug.Notification("The smith has enough iron. He buys from you when he has fewer than twenty ingots.")
    ElseIf got == 0
        Debug.Notification("The smith has no coin for more iron today.")
    EndIf
EndFunction

String Function WhyNotOnAccount()
    If Branch.PlayerAccount < Branch.Retail()
        Return "Your account does not cover one."
    EndIf
    Return "The branch cannot pay the smith for you now."
EndFunction

Function Bought(Int price, String refusal)
    If price < 0
        Busy()
    ElseIf price == 0 && Branch.SwordStock == 0
        Debug.Notification("The rack is empty.")
    ElseIf price == 0
        Debug.Notification(refusal)
    EndIf
EndFunction

Function Fill(Actor who, Int amount)
    If who.GetItemCount(Sword) < 1
        Debug.Notification("You carry no iron swords.")
        Return
    EndIf
    Int got = Branch.DeliverSwords(who, amount)
    If got < 0
        Busy()
    ElseIf got == 0 && Branch.Overdue == 0
        Debug.Notification("The guard has no overdue orders.")
    ElseIf got == 0
        Debug.Notification("The guard captain has no coin left for swords.")
    EndIf
EndFunction

Function Busy()
    Debug.Notification("The smith is busy. Try again in a moment.")
EndFunction
