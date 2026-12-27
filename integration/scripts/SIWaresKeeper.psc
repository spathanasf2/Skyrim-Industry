Scriptname SIWaresKeeper extends ReferenceAlias
{A merchant of the stock game who sells bread, ale or iron. Nothing about them changes. When the player begins to talk
to them, SIWares looks after their shelf until the talk is over.}

SIWares Property Wares Auto
ObjectReference Property Chest Auto
{What they sell from.}
FormList Property Sells Auto Hidden
{Of the first releases. Nobody reads it any more, but a save knows it.}
FormList Property Buys Auto
{The ordinary things that the player can sell here. In that chest they give way to ours.}
Int Property Deals Auto
{So many of the goods, from the first one on. Only the ingots at the Drunken Huntsman belong to SIShops.}
Int Property Town Auto
{0 Whiterun, 1 Riften.}
Int[] Property Usual Auto
{How many of each good lie there in ordinary times. 0: nothing is laid in for them.}
SIWaresKeeper Property Partner Auto Hidden
{Somebody else who sells from the same chest. The two share these notes.}

; The day of their last fresh goods, and what is left of them
Int Property Day = -1 Auto Hidden
Int[] Property Rest Auto Hidden

; What was in their own pocket after the last talk, for each of the ordinary things, and whether the game had put one of
; them there by itself
Int[] Property Pocket Auto Hidden
Bool[] Property Filled Auto Hidden

Function Learn()
    If !Pocket
        Pocket = new Int[8]
        Filled = new Bool[8]
    EndIf
EndFunction

Event OnActivate(ObjectReference akActionRef)
    If akActionRef == Game.GetPlayer() && !GetActorReference().IsDead() ; The dead keep what they carried
        Wares.Attend(Self)
    EndIf
EndEvent

; What somebody slips into their pocket is theirs, and no sign that the game has filled it. For that nobody is named as
; the giver.
Event OnItemAdded(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, ObjectReference akSourceContainer)
    If akSourceContainer && akSourceContainer != Wares.Desk
        Int k = Wares.Kinds.Length
        While k > 0
            k -= 1
            If Wares.Plain.GetAt(k) == akBaseItem
                Learn()
                Pocket[k] = Pocket[k] + aiItemCount
            EndIf
        EndWhile
    EndIf
EndEvent
