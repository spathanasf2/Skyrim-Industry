Scriptname SIPayer extends ReferenceAlias
{The pocket of whoever pays at a farm. While there is a bag of coin in it, every coin that comes or goes is counted.

The coin is a picture of what the books of the land have counted out. It goes into a pocket only while the game has that
person loaded, because the game makes a pocket anew when it loads somebody for the first time. Until then the bag is
only a number. Nobody could take it, because nobody is there.

A note is no proof. On 27 December 2026 Skyrim lost all 342 coins that had been put into Wilmuth's pocket in the bank, and
nobody knows why. So Mend() compares the note with the pocket.}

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
Int Property Again = 0 Auto Hidden
{Coins of this bag that were missing in the pocket although nobody had taken them, and were put there once more.}
Int Property Loads = 0 Auto Hidden
{How often the game has said that they are loaded, for tests.}

Float putAt = -100.0 ; The moment of play at which somebody last put coin there

Actor Function Who()
    Return GetReference() as Actor
EndFunction

; The bag has been counted out to them. Only once for each payday.
Function Fill(Int coins)
    Inside = coins
    Lies = 0
    Again = 0
    Pays = True
    Put()
EndFunction

Event OnLoad()
    Loads += 1
    If Inside > 0
        Utility.Wait(2.0) ; Nobody has seen at which moment the game empties the pocket
        Put()
        Mend()
    EndIf
EndEvent

; What has not been put there yet. May be called at any time and by several at once: whoever comes first takes the note
; away before they do it.
Function Put()
    Actor them = Who()
    If !them || them.IsDead() || !them.Is3DLoaded()
        Return
    EndIf
    Float now = Utility.GetCurrentRealTime()
    Int missing = Inside - Lies
    Lies = Inside
    If missing > 0
        putAt = now
        Give(them, missing)
    EndIf
EndFunction

; Puts back what is missing in the pocket although nobody has taken it. Takes a second, or some more if something is missing.
; Returns False if it cannot be cured: then nobody can be paid out of this pocket. The coin of a dead body stays as it is.
Bool Function Mend()
    Int looks = 0
    Int noted = -1 ; What the note said a second ago
    While looks < 5
        Actor them = Who()
        If !them || them.IsDead() || !them.Is3DLoaded()
            Return True
        EndIf
        Float ago = Utility.GetCurrentRealTime() - putAt ; Another start of the game counts from zero again
        Int have = them.GetItemCount(Gold)
        ; From here to Put() nothing waits, so that nobody else mends the same gap
        If have >= Lies
            Return True
        EndIf
        If noted == Lies && (ago > 0.9 || ago < -0.9)
            Again += Lies - have
            Lies = have
            Put()
            noted = -1
        Else ; A theft and a hand-over are noted a moment after the coin has gone
            noted = Lies
        EndIf
        Utility.Wait(1.0)
        looks += 1
    EndWhile
    Return False
EndFunction

; Out of the till, so that the same coin goes round. What is not there yet is made. If that way has failed once, the coin
; does not go through the till a second time.
Function Give(Actor them, Int coins)
    If Again > 0
        them.AddItem(Gold, coins, True)
        Return
    EndIf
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
