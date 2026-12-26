Scriptname SITour extends Quest
{Shows the finished mod to a camera with nobody present. Not part of the mod.

Goes from stop to stop, by day, in the rain and at night, and writes a line at each one that makes
integration/session.py take a picture. On its way it uses both doors of the bank and travels by map to the bank and
to the mine. It reports whether everything that the plugin has placed is really there, and what the compass knows.
Opens a page at the very end, because that one waits for a player.}

String[] Property Titles Auto
Int[] Property Rooms Auto
{0 is Whiterun, 1 the bank and 2 the open land. Each has coordinates of its own.}
ObjectReference[] Property Anchors Auto
{Something close to the stop. Who comes from another room goes there first, so that the surroundings load.}
ObjectReference[] Property Journeys Auto
{A place on the map, if the player travels to one to be at this stop. Most have none. Each of our places comes once.}
Float[] Property Xs Auto
Float[] Property Ys Auto
Float[] Property Zs Auto
{Floor height.}
Float[] Property Headings Auto
{Degrees clockwise from north. No script can make a player look up or down.}
Float[] Property Hours Auto
Int[] Property Skies Auto
{0 is clear, 1 is a rainstorm.}
ObjectReference[] Property Things Auto
Int[] Property ThingStops Auto
{The stop at which each thing has to be loaded.}
ObjectReference Property StreetDoor Auto
ObjectReference Property ExitDoor Auto
ObjectReference Property Gate Auto
ObjectReference Property ReadLast Auto
{Only one. The game shows a second page when somebody has answered the first.}
SIBranch Property Branch Auto
Quest Property Courier Auto
Book Property Letter Auto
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

Function Say(String name, String values)
    Debug.TraceUser("SITour", "tour," + name + "," + values)
EndFunction

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SITour")
    Actor player = Game.GetPlayer()
    TimeScale.SetValue(1.0)
    Game.ForceFirstPerson()
    Prepare(player)
    Int room = -1
    Int sky = -1
    Float hour = -1.0
    Int i = 0
    While i < Titles.Length
        If Hours[i] != hour
            hour = Hours[i]
            GameHour.SetValue(hour)
            Utility.Wait(6.0) ; People go where they belong at that hour
        EndIf
        If Journeys[i]
            Game.EnableFastTravel()
            Game.FastTravel(Journeys[i])
            Utility.Wait(8.0)
        Else
            If Rooms[i] != room
                Enter(player, i, room)
            EndIf
            player.SetPosition(Xs[i], Ys[i], Zs[i])
            player.SetAngle(0.0, 0.0, Headings[i])
        EndIf
        If Rooms[i] != 1 && (Rooms[i] != room || Skies[i] != sky) ; Another world may have a sky of its own
            sky = Skies[i]
            Turn(sky)
            Utility.Wait(4.0)
        EndIf
        room = Rooms[i]
        Utility.Wait(2.5)
        Report(i, player)
        Debug.TraceUser("SITour", i + "|picture|" + Titles[i])
        Utility.Wait(1.7)
        i += 1
    EndWhile
    ReadLast.Activate(player)
    Utility.WaitMenuMode(4.0)
    Debug.TraceUser("SITour", i + "|picture|open page")
    Utility.WaitMenuMode(2.0)
    Say("done", i)
    Debug.CloseUserLog("SITour")
    Utility.WaitMenuMode(2.0) ; An ordinary wait stands still while a page is open
    Debug.QuitGame()
EndEvent

; What has to be asked before the walk begins.
Function Prepare(Actor player)
    Say("branch", (Branch.Refresh() as Int) + "," + Branch.VaultCoin + "," + Branch.IronStock + "," + Branch.SwordStock)
    Float bare = player.GetActorValue("InventoryWeight")
    player.AddItem(Gold, 1000, True)
    Utility.Wait(0.5)
    Say("coin", player.GetActorValue("InventoryWeight") - bare)
    Debug.SetGodMode(True) ; After the weighing, because it lifts the carrying limit
    WICourierScript service = Courier as WICourierScript
    If service.pCourierContainer.GetItemCount(Letter) > 0 ; Else the courier would run up in the first pictures
        service.pCourierContainer.RemoveItem(Letter, 1, True)
        service.decrementItemCount()
    EndIf
EndFunction

; Into another room. Into the bank and out of it through the doors, as a visitor does.
Function Enter(Actor player, Int stop, Int from)
    If Rooms[stop] == 1
        player.MoveTo(StreetDoor)
        Utility.Wait(4.0)
        Pass(player, "in", StreetDoor)
        Return
    ElseIf from == 1
        Gate.Lock(False) ; As if somebody had picked it
        Gate.SetOpen(True)
        Utility.Wait(2.0)
        Pass(player, "out", ExitDoor)
        Say("gate", (Gate.IsLocked() as Int) + "," + Gate.GetOpenState())
    EndIf
    player.MoveTo(Anchors[stop])
    Utility.Wait(5.0)
EndFunction

; Use a door and report where it leads.
Function Pass(Actor player, String way, ObjectReference between)
    between.Activate(player)
    Utility.Wait(6.0)
    Say(way, ((player.GetParentCell() == ExitDoor.GetParentCell()) as Int) + "," + Place(player))
EndFunction

Function Turn(Int sky)
    Int number = 0x10A240 ; SkyrimClearTU
    If sky == 1
        number = 0x10A241 ; SkyrimStormRainTU
    EndIf
    Weather now = Game.GetFormFromFile(number, "Skyrim.esm") as Weather
    If now
        now.ForceActive(True)
    EndIf
EndFunction

String Function Place(ObjectReference what)
    Return what.GetPositionX() + "," + what.GetPositionY() + "," + what.GetPositionZ()
EndFunction

; Where the player stands, whether the bank is locked, which places he knows and can travel to, and what belongs here.
Function Report(Int stop, Actor player)
    Say("stop", stop + "," + Place(player))
    Say("door", stop + "," + (StreetDoor.IsLocked() as Int))
    String row = stop
    Int i = 0
    While i < Journeys.Length
        If Journeys[i]
            row += "," + (Journeys[i].IsMapMarkerVisible() as Int) + "," + (Journeys[i].CanFastTravelToMarker() as Int)
        EndIf
        i += 1
    EndWhile
    Say("known", row)
    i = 0
    While i < Things.Length
        If ThingStops[i] == stop
            ObjectReference thing = Things[i]
            Say("thing", i + "," + (thing.Is3DLoaded() as Int) + "," + (thing.IsDisabled() as Int) + "," + Place(thing))
        EndIf
        i += 1
    EndWhile
EndFunction
