Scriptname SICaller extends Quest
{Hurries one branch from its own thread, so that several customers arrive at once.}

SIBranch Property Branch Auto
Int Property EachDeposit = 7 Auto
Int Property EachWithdrawal = 5 Auto
Int Property Rounds = 15 Auto

; What this customer saw change hands
Int Property PaidIn = 0 Auto Hidden
Int Property TakenOut = 0 Auto Hidden
Int Property Refused = 0 Auto Hidden
Bool Property Finished = False Auto Hidden

Event OnUpdate()
    Actor player = Game.GetPlayer()
    Int i = 0
    While i < Rounds
        PaidIn += Counted(Branch.Deposit(player, EachDeposit))
        TakenOut += Counted(Branch.Withdraw(player, EachWithdrawal))
        i += 1
    EndWhile
    Finished = True
EndEvent

Int Function Counted(Int got)
    If got < 0
        Refused += 1
        Return 0
    EndIf
    Return got
EndFunction
