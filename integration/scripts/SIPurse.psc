Scriptname SIPurse extends ReferenceAlias
{On the player, in the quest of the watch. Hears of coin that leaves his purse and goes to nobody, because that is
how Skyrim takes a fine.}

MiscObject Property Gold Auto

Event OnInit()
    AddInventoryEventFilter(Gold)
EndEvent

Event OnItemRemoved(Form item, Int count, ObjectReference ref, ObjectReference target)
    If item == Gold && !target && !ref
        (GetOwningQuest() as SIWatch).Paid(count)
    EndIf
EndEvent
