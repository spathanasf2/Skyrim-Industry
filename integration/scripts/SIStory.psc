Scriptname SIStory extends Quest
{First contact and the errand "Payday". Gives the stock courier one letter, does what a visitor
agrees with the clerk and the foreman, and keeps the journal. The town never asks this script for
anything. What happens follows from the coin alone.}

SIBranch Property Branch Auto
Quest Property Courier Auto
{WICourier of the stock game. It brings what lies in its box to the next settlement outdoors.}
Book Property Letter Auto

Int Property Visit = 5 AutoReadOnly Hidden
Int Property Errand = 10 AutoReadOnly Hidden
{Numbers of the two objectives.}

Bool posted = False
Bool visited = False
Bool shown = False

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

; Somebody talks to the clerk. He needs no letter any more.
Function Welcome()
    If !visited
        visited = True
        If IsObjectiveDisplayed(Visit)
            SetObjectiveCompleted(Visit)
        EndIf
    EndIf
    WICourierScript service = Courier as WICourierScript
    If service.pCourierContainer.GetItemCount(Letter) > 0
        service.pCourierContainer.RemoveItem(Letter, 1, True)
        service.decrementItemCount()
    EndIf
    Branch.FirstVisit()
EndFunction

; The clerk hands over the next wages.
Function Carry()
    Welcome()
    Branch.Entrust(Game.GetPlayer())
    Follow()
EndFunction

; The foreman takes coin for the next wages. Returns -1 if he is busy, 0 if the player carries too
; little, 1 if that makes a part of the wages, 2 if it makes all of them and 3 if the clerk's fee is due too.
Int Function Hand(Int amount)
    Actor player = Game.GetPlayer()
    If player.GetItemCount(Branch.Gold) < amount
        Return 0
    EndIf
    Bool sent = Branch.WagesOnTheRoad > 0
    If Branch.HandOver(player, amount) < 0
        Return -1
    EndIf
    Follow()
    If Branch.WagesLacking > 0
        Return 1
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
            SetObjectiveFailed(Errand, False)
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
        Else ; Brought back to the counter
            SetObjectiveDisplayed(Errand, False)
        EndIf
    EndIf
EndFunction
