Scriptname SIStory extends Quest
{The letter and the errand "Payday". Gives the stock courier one letter, does what a visitor agrees with the
clerk and the foreman, and keeps the journal. The town never asks this script for anything. What happens
follows from the coin alone.}

SIBranch Property Branch Auto
Quest Property Courier Auto
{WICourier of the stock game. It brings what lies in its box to the next settlement outdoors.}
Book Property Letter Auto

Int Property Visit = 5 AutoReadOnly Hidden
Int Property Errand = 10 AutoReadOnly Hidden
{The numbers of both objectives.}

Bool posted = False
Bool visited = False
Bool withdrawn = False ; The letter has been taken back from the courier
Bool shown = False ; The errand is in the journal and not over

; Can arrive twice.
Event OnInit()
    If !posted
        posted = True
        (Courier as WICourierScript).AddItemToContainer(Letter)
    EndIf
EndEvent

; The player has read the letter. The journal shows the way to the bank.
Function Read()
    If !visited
        SetObjectiveDisplayed(Visit)
    EndIf
EndFunction

; Somebody is in the bank. He needs no letter any more, and one of the old families has just been there too.
Function Welcome()
    If !visited
        visited = True
        If IsObjectiveDisplayed(Visit)
            SetObjectiveCompleted(Visit)
        EndIf
    EndIf
    WICourierScript service = Courier as WICourierScript
    If service.pCourierContainer.GetItemCount(Letter) > 0 && !withdrawn
        withdrawn = True ; At once. Three people ask at the same moment when somebody comes in
        service.pCourierContainer.RemoveItem(Letter, 1, True)
        service.decrementItemCount()
    EndIf
    Branch.FirstVisit()
EndFunction

; The clerk hands over the next wages. False if the books are in use.
Bool Function Carry()
    Welcome()
    Int got = Branch.Entrust(Game.GetPlayer())
    Follow()
    Return got >= 0
EndFunction

; The foreman takes coin for the next wages. Returns -1 if the books are in use, 0 if the player carries too little,
; 1 if that makes a part of the wages, 2 if it makes all of them, 3 if the clerk's fee is due too and 4 if he has
; signed for this coin before and somebody has stolen it back.
Int Function Hand(Int amount)
    Actor player = Game.GetPlayer()
    If player.GetItemCount(Branch.Gold) < amount
        Return 0
    EndIf
    Bool sent = Branch.WagesOnTheRoad > 0
    Int account = Branch.PlayerAccount
    If Branch.HandOver(player, amount) < 0
        Return -1
    EndIf
    Follow()
    If Branch.WagesLacking > 0
        Return 1
    ElseIf Branch.PlayerAccount <= account
        Return 4
    ElseIf sent && Branch.WagesOnTheRoad == 0
        Return 3
    EndIf
    Return 2
EndFunction

Event OnUpdateGameTime()
    Follow()
EndEvent

; Makes the journal say what the books say. Looks again every hour while wages are on the road.
Function Follow()
    If Branch.WagesOnTheRoad > 0
        If !shown
            shown = True
            SetObjectiveFailed(Errand, False) ; It may be over since an earlier payday
            SetObjectiveCompleted(Errand, False)
            SetObjectiveDisplayed(Errand, True, True)
        EndIf
        RegisterForSingleUpdateGameTime(1.0)
    ElseIf shown
        shown = False
        If Branch.PlayerAccount < 0
            SetObjectiveFailed(Errand)
        ElseIf Branch.WagesLacking == 0
            SetObjectiveCompleted(Errand)
        Else ; Brought back to the counter, or paid for out of the account
            SetObjectiveDisplayed(Errand, False)
        EndIf
    EndIf
EndFunction
