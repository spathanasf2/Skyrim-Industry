Scriptname SIRoomsTest extends Quest
{Shows the rooms of Whiterun and Riften with all, half and few of the homes lived in, at noon and at ten in the evening.
Not part of the mod.}

SIRooms Property Rooms Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto
ObjectReference Property Quiet Auto
{In a bare room.}
GlobalVariable[] Property Ours Auto
{Homes that this test counts, in place of those that the land counts.}
ObjectReference[] Property Spots Auto
{Where the player stands.}
Int[] Property SpotTown Auto
String[] Property SpotName Auto
String[] Property TownName Auto
String[] Property StateName Auto
Int[] Property Levels Auto
{How many homes there are in the first town in each state, then in the second.}
Int[] Property Wanted Auto
{And how many rooms have to be boarded up then.}
ObjectReference[] Property Boards Auto
{The first ones of each room. The same goes for lamps and glow.}
ObjectReference[] Property Lamps Auto
ObjectReference[] Property Glow Auto

String log = "SIRoomsTest"
Actor player
Bool started = False
Int count = 0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(6.0)
    EndIf
EndEvent

Function Say(String line)
    Debug.TraceUser(log, line)
EndFunction

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog(log)
    Debug.SetGodMode(True)
    player = Game.GetPlayer()
    TimeScale.SetValue(1.0)
    Game.ForceFirstPerson()
    player.MoveTo(Quiet)
    Utility.Wait(3.0)
    Land()
    Rooms.Homes = Ours ; From here on the land may count what it likes
    Indoors()
    player.MoveTo(Spots[0])
    Utility.Wait(10.0)
    ; Riften empties and fills while nobody is there
    Tell(1, Levels[5])
    Say("rooms,elsewhere," + Levels[5] + "," + Row(1))
    Tell(1, Levels[3])
    Town(0)
    Pace("few")
    Bool loaded = SIAlone.Survive(log)
    Say("rooms,loaded," + (loaded as Int) + "," + Ours[0].GetValueInt() + "," + Row(0))
    Clear()
    Place(0, 2.5)
    Shoot("Whiterun few after a load")
    Change(0, Levels[0], Wanted[0], True) ; People move in again while he stands there
    Int there = 0
    While SpotTown[there] == 0
        there += 1
    EndWhile
    Place(there, 12.0)
    Town(1)
    Say("rooms,done," + count)
    Debug.CloseUserLog(log)
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

; Tells the rooms that a town has so many homes, as the land does in the evening.
Function Tell(Int town, Int homes)
    Ours[town].SetValueInt(homes)
    Rooms.News()
    Utility.Wait(2.0)
EndFunction

; Whether the rooms do what the land says. In a new game it may still be busy with its first days, so ask again if its
; numbers have changed in the meantime.
Function Land()
    Int first = 0
    Int second = 0
    Int tries = 0
    While tries < 9 && (first != Rooms.Homes[0].GetValueInt() || second != Rooms.Homes[1].GetValueInt())
        first = Rooms.Homes[0].GetValueInt()
        second = Rooms.Homes[1].GetValueInt()
        Rooms.News()
        Utility.Wait(3.0)
        tries += 1
    EndWhile
    Say("rooms,land," + first + "," + Row(0))
    Say("rooms,land," + second + "," + Row(1))
EndFunction

; While he is in a room every other room may change at once.
Function Indoors()
    Tell(0, Levels[2])
    Say("rooms,indoors," + Levels[2] + "," + Row(0))
    Tell(0, Levels[0])
    Say("rooms,indoors," + Levels[0] + "," + Row(0))
    Tell(1, Levels[3])
EndFunction

Function Town(Int town)
    Int s = 0
    While s < 3
        Hour(12.0)
        Clear()
        Int stop = 0
        While SpotTown[stop] != town
            stop += 1
        EndWhile
        Place(stop, 2.0)
        Change(town, Levels[town * 3 + s], Wanted[town * 3 + s], False)
        Round(town, s, "noon")
        Hour(22.0)
        Round(town, s, "night")
        If town == 0 && s == 0
            Pace("full") ; At the same hour and place as the other one, or it would compare day with night
        EndIf
        s += 1
    EndWhile
EndFunction

; First before the player's eyes, where nothing in sight may change. Then he turns round. patient waits until the rooms
; look again by themselves.
;
; Every room is out of sight in at least one of the four quarters, because he sees 200 degrees at most. So however many
; are in sight at first, four turns are enough if the rooms look around once in each quarter. They do that fifteen seconds
; after the last look, which itself takes a second or more. At first he turned every sixteen seconds. Then a look can miss a
; quarter, and on 27 December 2026 one of nine rooms was still wrong after four turns. Whoever goes on looking at a room
; keeps it as it is, for ever. That is meant so. Each of those turns writes a line, or the session would end after 120 s.
Function Change(Int town, Int homes, Int want, Bool patient)
    Int before = Off(town)
    Tell(town, homes)
    Int first = Off(town)
    Int now = first
    Int turns = 0
    While now != want && turns < 8 ; A second round, for a minute in which the scripts are slow
        turns += 1
        player.SetAngle(0.0, 0.0, player.GetAngleZ() + 90.0)
        If patient
            Utility.Wait(22.5)
        Else
            Tell(town, homes)
        EndIf
        now = Off(town)
        Say("rooms,turned," + town + "," + turns + "," + now)
    EndWhile
    Say("rooms,state," + town + "," + homes + "," + before + "," + first + "," + turns + "," + Row(town))
EndFunction

Function Clear()
    Weather sky = Game.GetFormFromFile(0x10A240, "Skyrim.esm") as Weather ; SkyrimClearTU
    If sky
        sky.ForceActive(True)
    EndIf
EndFunction

; The next time that the clock shows this hour.
Function Hour(Float to)
    If GameHour.GetValue() > to
        to += 24.0
    EndIf
    GameHour.SetValue(to)
    Utility.Wait(2.5)
EndFunction

Function Round(Int town, Int s, String when)
    Int i = 0
    While i < Spots.Length
        If SpotTown[i] == town
            Place(i, 2.5)
            If s == 2
                Say("rooms,near," + town + "," + i + "," + when + "," + Near(town))
            EndIf
            Shoot(TownName[town] + " " + StateName[s] + " " + when + " " + SpotName[i])
        EndIf
        i += 1
    EndWhile
EndFunction

Function Place(Int i, Float seconds)
    player.MoveTo(Spots[i])
    Utility.Wait(seconds)
EndFunction

Function Shoot(String name)
    count += 1
    Say(count + "|picture|" + name)
    Utility.Wait(1.6)
EndFunction

; How many rooms of a town are boarded up, and how many show their boards, a lamp and the glow.
String Function Row(Int town)
    Return Off(town) + "," + Shown(Boards, town) + "," + Shown(Lamps, town) + "," + Shown(Glow, town)
EndFunction

Int Function Off(Int town)
    Return Rooms.First[town + 1] - Rooms.First[town] - Shown(Rooms.Marks, town)
EndFunction

Int Function Shown(ObjectReference[] things, Int town)
    Int n = 0
    Int i = Rooms.First[town]
    While i < Rooms.First[town + 1]
        If !things[i].IsDisabled()
            n += 1
        EndIf
        i += 1
    EndWhile
    Return n
EndFunction

; How many boards really hang in the streets now.
Int Function Near(Int town)
    Int n = 0
    Int i = Rooms.First[town]
    While i < Rooms.First[town + 1]
        If !Boards[i].IsDisabled() && Boards[i].Is3DLoaded()
            n += 1
        EndIf
        i += 1
    EndWhile
    Return n
EndFunction

; Each call waits for the next picture of the screen, so sixty of them measure how smoothly the game runs.
Function Pace(String name)
    Place(0, 3.0)
    Float began = Utility.GetCurrentRealTime()
    Float last = began
    Float longest = 0.0
    Int i = 0
    While i < 60
        Float now = Utility.GetCurrentRealTime()
        If now - last > longest
            longest = now - last
        EndIf
        last = now
        i += 1
    EndWhile
    Say("rooms,pace," + name + "," + ((last - began) / 60.0) + "," + longest)
EndFunction
