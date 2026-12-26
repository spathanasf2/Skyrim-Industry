Scriptname SINotice extends ObjectReference
{The foreman's sheet, which hangs at the smithy, in the bank and at the mine. It says whether they dig and nothing
else: no number, no reason, no word about the bank.}

SIBranch Property Branch Auto
Message Property Opening Auto
{Before the first payday.}
Message Property Working Auto
Message Property VaultShort Auto
{Nobody digs. The name is from the first release, whose sheet told how much the strongbox lacked.}
Message Property After Auto
{They dig again.}

; A second press while the sheet is open would open it again.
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

; Late pay alone changes nothing on it. After they have stood idle for it, the news hangs for four days.
Function Read()
    If !Branch.Refresh()
        Return
    EndIf
    Int ago = Branch.NoticeFrom - (Branch.StrikeDay + Branch.DaysLost - 1)
    If Branch.NoticeFrom == 0
        Opening.Show()
    ElseIf Branch.CrewState == 2
        VaultShort.Show()
    ElseIf Branch.IdleDays > 0 && Branch.Recovering && ago <= 4
        After.Show()
    Else
        Working.Show()
    EndIf
EndFunction
