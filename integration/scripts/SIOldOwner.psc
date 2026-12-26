Scriptname SIOldOwner extends ReferenceAlias
{On Severio. The battle for the city kills him and sends his body to his home, as the save remembers it.

In an older game that is the bank, in a new one the farmhouse where Nimriel lives. So he is buried as soon as nobody
sees it. Whoever kills him elsewhere finds him where he fell. But the battle does not ask whether he is dead already. It
sends him home all the same, even out of his grave. So somebody looks again every hour, for as long as he is dead.

Switching the body off is not enough. A script of the stock game on Severio (CWDisableDuringSiegeScript) switches him on
again whenever somebody enters the room he lies in. So he goes to a room that nobody can enter.}

Cell Property House Auto
Cell Property Farm Auto
ObjectReference Property Grave Auto

Event OnInit()
    RegisterForSingleUpdateGameTime(1.0) ; He may have died before the bank moved in
EndEvent

Event OnDeath(Actor killer)
    RegisterForSingleUpdate(5.0) ; The battle moves him right after it has killed him
EndEvent

Event OnUpdate()
    Look()
EndEvent

Event OnUpdateGameTime()
    Look()
EndEvent

Function Look()
    Actor body = GetActorReference()
    If !body || !body.IsDead()
        Return
    EndIf
    RegisterForSingleUpdateGameTime(1.0)
    Cell here = body.GetParentCell()
    If here == House || here == Farm
        If Game.GetPlayer().GetParentCell() == here
            RegisterForSingleUpdate(30.0)
        Else
            body.MoveTo(Grave)
            body.Disable()
        EndIf
    EndIf
EndFunction
