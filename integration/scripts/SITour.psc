Scriptname SITour extends Quest
{Shows the finished mod to a camera with nobody present. Not part of the mod.

First walks through both doors. Then goes from stop to stop and writes a line that makes
integration/session.py take a picture. On the way it reports whether everything the plugin
placed is really there. Opens a book at the very end, because it waits for a player.}

String[] Property Titles Auto
ObjectReference[] Property Anchors Auto
{Something close to the stop. The player goes there first, so that the surroundings load.}
Float[] Property Xs Auto
Float[] Property Ys Auto
Float[] Property Zs Auto
{Floor height.}
Float[] Property Headings Auto
{Degrees clockwise from north.}
Float[] Property Pitches Auto
{Degrees below the horizon.}
ObjectReference[] Property Things Auto
{Everything placed by hand, in the order of the stops.}
Int[] Property ThingStops Auto
{The stop at which each thing has to be loaded.}
ObjectReference Property StreetDoor Auto
ObjectReference Property ExitDoor Auto
ObjectReference Property Gate Auto
ObjectReference Property ReadLast Auto
{Only one. The game shows a second page when somebody has answered the first.}
ActorBase Property Townsman Auto
{Somebody of the stock game. The mod has no people yet.}
Float[] Property ClerkAt Auto
{Position and heading behind the counter.}
SIErrand Property Errand Auto
SIBranch Property Branch Auto
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Bool started = False

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SITour")
    Actor player = Game.GetPlayer()
    TimeScale.SetValue(1.0)
    GameHour.SetValue(11.0)
    Game.ForceFirstPerson()
    Say("branch", (Branch.Refresh() as Int) + "," + Branch.VaultCoin + "," + Branch.IronStock + "," + Branch.SwordStock)
    Float bare = player.GetActorValue("InventoryWeight")
    player.AddItem(Gold, 1000, True)
    Utility.Wait(0.5)
    Say("coin", player.GetActorValue("InventoryWeight") - bare)
    Debug.SetGodMode(True) ; After the weighing, because it lifts the carrying limit
    player.MoveTo(StreetDoor)
    Utility.Wait(4.0)
    Pass(player, "in", StreetDoor)
    Gate.Lock(False) ; As if somebody had picked it
    Gate.SetOpen(True)
    Utility.Wait(2.0)
    Pass(player, "out", ExitDoor)
    Say("gate", (Gate.IsLocked() as Int) + "," + Gate.GetOpenState())
    Int i = 0
    While i < Titles.Length
        If player.GetParentCell() != Anchors[i].GetParentCell()
            player.MoveTo(Anchors[i])
            Utility.Wait(4.0)
        EndIf
        If i == 0
            Hire(player)
        EndIf
        player.SetPosition(Xs[i], Ys[i], Zs[i])
        player.SetAngle(Pitches[i], 0.0, Headings[i])
        Utility.Wait(2.0)
        Report(i)
        Say("stop", i + "," + player.GetPositionX() + "," + player.GetPositionY() + "," + player.GetPositionZ())
        Debug.TraceUser("SITour", i + "|picture|" + Titles[i])
        Utility.Wait(2.0)
        i += 1
    EndWhile
    Send(player)
    ReadLast.Activate(player)
    Utility.WaitMenuMode(4.0)
    Debug.TraceUser("SITour", i + "|picture|open book")
    Utility.WaitMenuMode(2.0)
    Say("done", i)
    Debug.CloseUserLog("SITour")
    Utility.WaitMenuMode(2.0) ; An ordinary wait stands still while a book is open
    Debug.QuitGame()
EndEvent

; Use a door the way a visitor does and report where it leads.
Function Pass(Actor player, String way, ObjectReference between)
    between.Activate(player)
    Utility.Wait(6.0)
    Say(way, player.GetPositionX() + "," + player.GetPositionY() + "," + player.GetPositionZ() + "," + ((player.GetParentCell() == ExitDoor.GetParentCell()) as Int))
EndFunction

; For a later release. The bank has no walk map. Does a clerk stand still there all the same?
Function Hire(Actor player)
    Actor clerk = player.PlaceAtMe(Townsman) as Actor
    Utility.Wait(1.0)
    clerk.SetPosition(ClerkAt[0], ClerkAt[1], ClerkAt[2])
    clerk.SetAngle(0.0, 0.0, ClerkAt[3])
    Utility.Wait(8.0)
    Say("clerk", (clerk.Is3DLoaded() as Int) + "," + clerk.GetPositionX() + "," + clerk.GetPositionY() + "," + clerk.GetPositionZ())
EndFunction

; For a later release. Can somebody carry the takings from the smithy to the bank on foot?
Function Send(Actor player)
    Errand.Walker = player.PlaceAtMe(Townsman) as Actor
    Errand.Goal = StreetDoor
    Utility.Wait(2.0)
    Errand.RegisterForSingleUpdate(0.1)
    Float began = Utility.GetCurrentRealTime()
    Float took = 0.0
    While !Errand.Done && took < 120.0
        Utility.Wait(10.0)
        took = Utility.GetCurrentRealTime() - began
        Say("walk", took + "," + Errand.Walker.GetDistance(StreetDoor))
    EndWhile
EndFunction

; Where is everything that belongs to this stop?
Function Report(Int stop)
    Int i = 0
    While i < Things.Length
        If ThingStops[i] == stop
            ObjectReference thing = Things[i]
            Say("thing", i + "," + (thing.Is3DLoaded() as Int) + "," + (thing.IsDisabled() as Int) + "," + thing.GetPositionX() + "," + thing.GetPositionY() + "," + thing.GetPositionZ())
        EndIf
        i += 1
    EndWhile
EndFunction

Function Say(String name, String values)
    Debug.TraceUser("SITour", "tour," + name + "," + values)
EndFunction
