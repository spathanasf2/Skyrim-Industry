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
    If Branch.NoticeFrom == 0
        Opening.Show()
    ElseIf Branch.CrewState == 2
        VaultShort.Show()
    ElseIf Branch.Recovering && Branch.NoticeFrom - (Branch.StrikeDay + Branch.DaysLost - 1) <= 4
        After.Show()
    Else
        Working.Show()
    EndIf
EndFunction
