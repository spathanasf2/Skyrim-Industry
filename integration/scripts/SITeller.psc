Scriptname SITeller extends ObjectReference
{The account book on the counter. Moves coin between the player's purse and the strongbox.}

SIBranch Property Branch Auto
MiscObject Property Gold Auto
Message Property Counter Auto
{Purse, account, days to payroll. Deposit 100, 500, all. Withdraw 100, 500, all. Report. Leave.}
Message Property Report Auto
{Day, strongbox, loans, owed to depositors, the bank's own money, missing coin, wages earned. Yesterday's page. Back.}
Message Property Ledger Auto
{Yesterday: coin at midnight, takings, wages, loans and profits, paid in, paid out, difference, coin left.}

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
            Debug.Notification("The clerk is busy. Try again in a moment.")
            Return
        EndIf
        choice = Counter.Show(who.GetItemCount(Gold), Branch.PlayerAccount, Branch.DaysToPayroll)
        If choice == 0
            Deposit(who, 100)
        ElseIf choice == 1
            Deposit(who, 500)
        ElseIf choice == 2
            Deposit(who, who.GetItemCount(Gold))
        ElseIf choice == 3
            Withdraw(who, 100)
        ElseIf choice == 4
            Withdraw(who, 500)
        ElseIf choice == 5
            Withdraw(who, Branch.PlayerAccount)
        ElseIf choice == 6
            Books()
        EndIf
    EndWhile
EndFunction

Function Books()
    If Report.Show(Branch.DayNumber, Branch.VaultCoin, Branch.Loans, Branch.Claims, Branch.OwnMoney, Branch.MissingCoin, Branch.OwedWages) == 0
        Ledger.Show(Branch.Entry(0), Branch.Entry(1), Branch.Entry(2), Branch.Entry(3), Branch.Entry(4), Branch.Entry(5), Branch.Entry(6), Branch.Entry(7))
    EndIf
EndFunction

Function Deposit(Actor who, Int amount)
    If who.GetItemCount(Gold) < amount || amount < 1
        Debug.Notification("You do not carry that much coin.")
    ElseIf Branch.Deposit(who, amount) < 0
        Debug.Notification("The clerk is busy. Try again in a moment.")
    EndIf
EndFunction

Function Withdraw(Actor who, Int amount)
    Int held = Branch.PlayerAccount
    If held < amount || amount < 1
        Debug.Notification("Your account does not hold that much.")
        Return
    EndIf
    Int got = Branch.Withdraw(who, amount)
    If got < 0
        Debug.Notification("The clerk is busy. Try again in a moment.")
    ElseIf got < amount && Branch.OwnMoney < 0
        Debug.Notification("The branch has lost too much coin to pay more now. It still owes you " + (held - got) + ".")
    ElseIf got < amount
        Debug.Notification("The strongbox is short. The branch still owes you " + (held - got) + ".")
    EndIf
EndFunction
