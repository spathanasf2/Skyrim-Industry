Scriptname SIHeapPlayer extends ReferenceAlias
{On the player. Hears of gold that they drop, and knows when they carry so much of it that they cannot walk away.

Gold that is paid, stored or taken by a quest names a receiver, or no thing that lies there. Only a drop names it.

Skyrim lets anybody carry anything at a walk. With coin that weighs, whoever carries more than three times their limit,
and more than one full load of it in coin, stands still but for a few steps. That is a spell of a few seconds which this
script casts again as long as it is so. It ends by itself if nobody does.}

SIHeap Property Keeper Auto
MiscObject Property Gold Auto
Spell Property Burden Auto
{Its conditions leave alone whoever rides, sits, swims, is in a scene or has the body of a beast.}
ObjectReference Property Scale Auto
{A box that nobody can reach. Coin goes there and back to find out what it weighs.}

Bool Property Held = False Auto Hidden
Int Property Looks = 0 Auto Hidden
{How often this script has looked while somebody was held.}

Float Property Times = 3.0 AutoReadOnly
Int Property Again = 3 AutoReadOnly
{Every so many looks, a second apart, the spell is cast again. It lasts for five.}

Event OnInit()
    AddInventoryEventFilter(Gold)
    RegisterForSingleUpdate(2.0)
EndEvent

; The plugin that lets coin weigh may have come or gone since the save.
Event OnPlayerLoadGame()
    Keeper.Loaded()
    RegisterForSingleUpdate(1.0)
EndEvent

Event OnItemAdded(Form item, Int count, ObjectReference ref, ObjectReference source)
    If item == Gold
        RegisterForSingleUpdate(0.2)
    EndIf
EndEvent

Event OnItemRemoved(Form item, Int count, ObjectReference ref, ObjectReference target)
    If item != Gold
        Return
    EndIf
    If ref && !target
        Keeper.Dropped(ref, count)
    EndIf
    If Held
        RegisterForSingleUpdate(0.1)
    EndIf
EndEvent

Event OnUpdate()
    Actor player = GetActorReference()
    If !player
        Return
    EndIf
    Int load = LoadOf(player)
    Bool holds = load == 2 && Free(player)
    If holds && !Held ; Weighed once more before anybody is held
        Keeper.Weigh(player, Scale)
        load = LoadOf(player)
        holds = load == 2
    EndIf
    If holds
        If !Held
            Held = True
            Looks = 0
            Debug.Notification("You cannot walk away with so much gold. Drop some of it.")
        EndIf
        If Looks % Again == 0
            Burden.Cast(player, player)
            Step(player)
        EndIf
        Looks += 1
    ElseIf Held
        Held = False
        player.DispelSpell(Burden)
        Step(player)
    EndIf
    If load > 0
        RegisterForSingleUpdate(1.0) ; They may mount, dismount or drink something, and nobody would tell
    EndIf
EndEvent

; 0: no reason to look again. 1: more coin than one full load. 2: and more than three times the limit in all.
Int Function LoadOf(Actor player)
    Int n = player.GetItemCount(Gold)
    If n < 1000
        Return 0
    EndIf
    Float most = player.GetActorValue("CarryWeight")
    If most < 100.0 ; Nobody is held for a purse because an illness has taken all their strength
        most = 100.0
    EndIf
    Float all = player.GetActorValue("InventoryWeight")
    If all <= most
        Return 0
    EndIf
    If Keeper.Weight < 0.0
        Keeper.Weigh(player, Scale)
    EndIf
    If n * Keeper.Weight <= most
        Return 0 ; Whoever is overloaded with other things walks as in the stock game
    ElseIf all <= most * Times
        Return 1
    EndIf
    Return 2
EndFunction

; Nobody is held whom the stock game does not find overloaded, such as a rider or somebody in god mode, nor while a
; story has taken their controls. The spell asks for the rest.
Bool Function Free(Actor player)
    If !player.IsOverEncumbered() || !Game.IsMovementControlsEnabled()
        Return False
    EndIf
    Return player.GetSitState() == 0 && !player.GetCurrentScene()
EndFunction

; Skyrim works out how fast somebody walks when their load or limit changes, but not when SpeedMult does. [read in
; SkyrimSE.exe 1.7.104: the table at 143243710 has handlers for the values 31 and 32 and none for 30]
Function Step(Actor player)
    Utility.Wait(0.1)
    player.ModActorValue("CarryWeight", 1.0)
    player.ModActorValue("CarryWeight", -1.0)
EndFunction
