Scriptname SIPayer extends ReferenceAlias
{The pocket of whoever pays at a farm. While there is a bag of coin in it, every coin that comes or goes is counted.

The coin is a picture of what the books of the land have counted out. It goes into a pocket only while the game has that
person loaded, because the game makes a pocket anew when it loads somebody for the first time. Until then the bag is
only a number. Nobody could take it, because nobody is there.}

MiscObject Property Gold Auto
ObjectReference Property Till Auto
{Out of reach. The coin comes from there and goes back.}

Int Property Inside = 0 Auto Hidden
{Coins of the bag that belong into this pocket.}
Int Property Lies = 0 Auto Hidden
{So many of them have really been put there.}
Bool Property Pays = False Auto Hidden
{From the moment when they have the bag until the evening, also if it is empty.}
Int Property Stolen = 0 Auto Hidden
{Coins of the bag that the player has taken since they were last written into the books,}
Int Property Brought = 0 Auto Hidden
{and what he has put in.}

Actor Function Who()
    Return GetReference() as Actor
EndFunction

; The bag has been counted out to them. Only once for each payday.
Function Fill(Int coins)
    Inside = coins
    Lies = 0
    Pays = True
    Put()
EndFunction

Event OnLoad()
    If Inside > 0
        Utility.Wait(2.0) ; Nobody has seen at which moment the game empties the pocket
        Put()
        Utility.Wait(1.0) ; Coin that somebody else puts in there right now has arrived by then
        Actor them = Who()
        If Lies > 0 && them && !them.IsDead() && them.GetItemCount(Gold) < Lies
            Give(them, Lies - them.GetItemCount(Gold))
        EndIf
    EndIf
EndEvent

; What has not been put there yet. May be called at any time and by several at once: whoever comes first takes the note
; away before they do it.
Function Put()
    Actor them = Who()
    If !them || them.IsDead() || !them.Is3DLoaded()
        Return
    EndIf
    Int missing = Inside - Lies
    Lies = Inside
    If missing > 0
        Give(them, missing)
    EndIf
EndFunction

; Out of the till, so that the same coin goes round. What is not there yet is made.
Function Give(Actor them, Int coins)
    Int short = coins - Till.GetItemCount(Gold)
    If short > 0
        Till.AddItem(Gold, short, True)
    EndIf
    Till.RemoveItem(Gold, coins, True, them)
EndFunction

; Payday is over. What is left goes out of the pocket, also out of that of a dead body. The books have paid it.
Function Empty()
    Actor them = Who()
    Int left = Lies
    Inside = 0
    Lies = 0
    Pays = False
    If them && left > 0
        If left > them.GetItemCount(Gold)
            left = them.GetItemCount(Gold)
        EndIf
        If left > 0
            them.RemoveItem(Gold, left, True, Till)
        EndIf
    EndIf
EndFunction

; From somebody's hand into the bag, also after somebody has emptied it. On other days the coin is a gift to a person and
; no business of the farm.
Event OnItemAdded(Form item, Int count, ObjectReference ref, ObjectReference source)
    If item == Gold && source && source == Game.GetPlayer() && Pays
        Inside += count
        Lies += count
        Brought += count
        (GetOwningQuest() as SIPayline).Show()
    EndIf
EndEvent

; Out of the pocket, of the living or of the dead: to a hand in the line, or to the player. What he takes beyond the bag
; was their own.
Event OnItemRemoved(Form item, Int count, ObjectReference ref, ObjectReference target)
    If item != Gold || !target || target == Till || Lies <= 0
        Return
    EndIf
    Int part = count
    If part > Lies
        part = Lies
    EndIf
    Inside -= part
    Lies -= part
    If target == Game.GetPlayer()
        Stolen += part
    EndIf
    (GetOwningQuest() as SIPayline).Show()
EndEvent
