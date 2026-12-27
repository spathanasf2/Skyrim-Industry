Scriptname SIGuest extends ReferenceAlias
{The pocket of one guest of the Bannered Mare. It knows what has to be in there, whose coin that is in the books of the
land, and what has gone from there to the player and back. SIPockets fills it every evening.

The game makes the pocket of such a person anew when it loads them for the first time, and what lay in there is gone. So
after each load whatever is missing is put back. Only what has gone to the player counts as stolen.}

SIPockets Property Pockets Auto

Int Property Evening = -1 Auto Hidden
{The day whose evening is in this pocket.}
Int Property Mugs = 0 Auto Hidden
{Coin in this pocket for the mugs of tonight. In the books the innkeeper has it since seven in the evening.}
Int Property Pay = 0 Auto Hidden
{Coin in this pocket from their master. In the books it lies at home. It goes home with the next evening.}
Int Property Spare = 0 Auto Hidden
{Coin in this pocket that the player has slipped in. It lasts until midnight, then the rest goes home.}
; Since it was last written into the books:
Int Property Stolen = 0 Auto Hidden
{Coin that the player has taken out,}
Int Property Short = 0 Auto Hidden
{so much of it out of the coin for mugs, which the innkeeper will never see.}
Int Property Slipped = 0 Auto Hidden
{Coin that the player has put in,}
Int Property Drunk = 0 Auto Hidden
{and so much of it is now with the innkeeper.}

Int Function Least(Int a, Int b) Global
    If a < b
        Return a
    EndIf
    Return b
EndFunction

Event OnLoad()
    Mend() ; At once, or they would get up and leave
    Utility.Wait(2.0) ; Nobody has seen at which moment the game empties the pocket
    Mend()
EndEvent

Function Mend()
    Actor who = GetActorReference()
    If !who.IsDead() && who.GetItemCount(Pockets.Gold) < Mugs + Pay + Spare
        Pockets.Give(who, Mugs + Pay + Spare - who.GetItemCount(Pockets.Gold))
        who.EvaluatePackage()
    EndIf
EndFunction

; Somebody slips coin in, or a master pays them. Whoever has a mug's price in the pocket wants to go to the inn.
Event OnItemAdded(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, ObjectReference akSourceContainer)
    If akBaseItem != Pockets.Gold || !akSourceContainer || akSourceContainer == Pockets.Till
        Return
    ElseIf akSourceContainer == Game.GetPlayer()
        Slipped += aiItemCount
        Spare += aiItemCount
        Pockets.Told = True
    Else
        Pay += aiItemCount
    EndIf
    GetActorReference().EvaluatePackage()
EndEvent

; Somebody takes coin out, of the living or of the dead. Whoever else than the player it was, the books do not hear of it.
Event OnItemRemoved(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, ObjectReference akDestContainer)
    If akBaseItem != Pockets.Gold || !akDestContainer || akDestContainer == Pockets.Till
        Return
    EndIf
    Int part = Least(aiItemCount, Mugs)
    Int more = Least(aiItemCount - part, Pay)
    Mugs -= part
    Pay -= more
    Spare -= Least(aiItemCount - part - more, Spare)
    If akDestContainer == Game.GetPlayer()
        Stolen += aiItemCount
        Short += part
        Pockets.Told = True
    EndIf
    GetActorReference().EvaluatePackage()
EndEvent

; A new evening. The pay is at home by now, and this is what they leave at the inn tonight. What lies with a body stays.
Function Fill(Int coins, Int today)
    Actor who = GetActorReference()
    Evening = today
    If who.IsDead()
        Return
    EndIf
    Mugs = coins
    Pay = 0
    Int over = who.GetItemCount(Pockets.Gold) - Mugs - Spare
    If over > 0
        who.RemoveItem(Pockets.Gold, over, True, Pockets.Till)
    ElseIf over < 0
        Pockets.Give(who, -over)
    EndIf
EndFunction

; Another full hour of that evening. left: so many of them are still to come tonight, with this one. They drink a mug an
; hour, or more if the coin would not be gone by midnight. Then all of it is, and what the player gave them goes home.
; there: they are at the inn, or nobody has seen where they were. Returns whether they have to go home now.
Bool Function Drink(Int today, Int left, Int mug, Bool there)
    Actor who = GetActorReference()
    If today != Evening || Mugs + Spare == 0 || (!there && left > 1) || who.IsDead()
        Return False
    EndIf
    Int coins = Mugs + Spare
    If left == 1
        coins = Mugs
    ElseIf coins > mug * left
        coins = (coins + left - 1) / left
    Else
        coins = Least(coins, mug)
    EndIf
    Int part = Least(coins, Mugs)
    Mugs -= part
    If left == 1
        Pay += Spare ; It goes home with the next evening, and until then it is no coin for a mug
        Spare = 0
    Else
        coins = part + Least(coins - part, 3 * mug) ; Nobody can drink a fortune
        Spare -= coins - part
        Drunk += coins - part
        Pockets.Told = Pockets.Told || coins > part
    EndIf
    If coins > 0
        who.RemoveItem(Pockets.Gold, coins, True, Pockets.Till)
    EndIf
    Return Mugs + Spare < mug
EndFunction

; Somebody else has the place now, with nothing in the pocket.
Function Born()
    Mugs = 0
    Pay = 0
    Spare = 0
EndFunction
