Scriptname SIShopkeeper extends ReferenceAlias
{A merchant of the stock game. Nothing about him changes. When the player begins to talk to him, the
shops' script looks after his shelf until the talk is over.}

SIShops Property Shops Auto
ObjectReference Property Chest Auto
{What he sells from, and where the coin goes.}
Int Property Lag Auto
{Days until a shortage at the smithy is felt here.}
Bool Property OurRack Auto
{Sells the swords that our smith has made, out of the crate at the smithy.}
Bool Property Smith Auto
{Always keeps one sword back, whatever the times. A trader does not.}
SIShopkeeper Property Partner Auto Hidden
{Somebody else who sells from the same chest. The two share his notes. Hidden, because most are on their own.}

; What was left of his own swords and ingots when the talk was over, if they are dear. Done means that
; this has been settled since the last refill.
Int Property SwordsKept = 0 Auto Hidden
Int Property MetalKept = 0 Auto Hidden
Bool Property SwordsDone = False Auto Hidden
Bool Property MetalDone = False Auto Hidden

Event OnActivate(ObjectReference akActionRef)
    If akActionRef == Game.GetPlayer()
        Shops.Attend(Self)
    EndIf
EndEvent
