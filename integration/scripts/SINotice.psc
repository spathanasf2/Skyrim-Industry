Scriptname SINotice extends ObjectReference
{The mine's notice. Posted each morning after the clerk has tried to hand over the payroll.}

SIBranch Property Branch Auto
Message Property Opening Auto
{Before the first payroll. No numbers.}
Message Property Working Auto
{Day, days to payroll, the mine's account, coin missing from the cash box.}
Message Property VaultShort Auto
{Day, what the strongbox lacked this morning, what it holds now.}
Message Property After Auto
{Day. The last strike: its first day, the coin lacking, the days lost and what the captain paid.
Then overdue swords, days to payroll and coin missing from the cash box.}

; A second press while the notice is open would open it again.
Auto State Closed
    Event OnActivate(ObjectReference who)
        GotoState("Open")
        If who == Game.GetPlayer()
            Read()
        EndIf
        GotoState("Closed")
    EndEvent
EndState

State Open
    Event OnActivate(ObjectReference who)
    EndEvent
    Event OnLoad()
        GotoState("Closed") ; Whatever held it open is gone
    EndEvent
EndState

Function Read()
    If !Branch.Refresh()
        Return
    EndIf
    Int posted = Branch.NoticeFrom
    If posted == 0
        Opening.Show()
    ElseIf Branch.Notice != 0
        VaultShort.Show(posted, Branch.Shortfall, Branch.VaultCoin)
    ElseIf Branch.Recovering
        After.Show(posted, Branch.StrikeDay, Branch.StrikeGap, Branch.DaysLost, Branch.CaptainPaid, Branch.Overdue, Branch.DaysToPayroll, Branch.MissingTakings)
    Else
        Working.Show(posted, Branch.DaysToPayroll, Branch.MineAccount, Branch.MissingTakings)
    EndIf
EndFunction
