Scriptname SIHeapTest extends Quest
{Drops gold in the finished mod, from 4,000 to ten million: in a house, in the bank, on the market of Whiterun, by a road
and in a rented room. Lifts some, lets the land take some, saves, dies, loads, goes away for twelve days, carries too much,
and counts.
session_heap.py says what has to come of it. Not part of the mod.}

SIHeap Property Heap Auto
SIFabric Property Books Auto
SIFabricClock Property Clock Auto
MiscObject Property Gold Auto
ObjectReference Property Stairs Auto
{On the market.}
ObjectReference Property Road Auto
{A mark of the stock game by the road between Whiterun and Riverwood.}
ObjectReference Property Bank Auto
{Something in the bank.}
ObjectReference Property House Auto
{Something in Breezehome.}
ObjectReference Property Bed Auto
{For rent at the Bannered Mare.}
ActorBase Property Keeper Auto
{Whose it is otherwise.}
ObjectReference Property Quiet Auto
ObjectReference Property Chest Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property Walks Auto
{While it is 1 the player has a package that leads across the market.}
Int Property Fortune Auto

Actor player
Bool started = False
Int shot = 0
Int own = 0 ; Coins that the player has when everything begins

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(5.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SIHeapTest")
    Debug.SetGodMode(True)
    player = Game.GetPlayer()
    Utility.Wait(20.0) ; The bank moves house first
    own = player.GetItemCount(Gold)

    ; Two places where nobody comes by
    Indoors("house", House)
    Indoors("bank", Bank)

    Noon()
    player.MoveTo(Stairs)
    Utility.Wait(6.0)
    Look(330.0)
    Say("frame,empty," + Frames())
    ; 4,000 in two stacks, a second apart. Then all of it is taken up again
    Give(4000)
    Stand(50.0)
    Let(3000)
    Utility.Wait(1.0)
    Let(1000)
    Rest(4000)
    See("4,000 gold", 190.0)
    Pick(4000)
    Give(20000)
    Stand(112.0)
    Let(20000)
    Rest(20000)
    See("20,000 gold", 190.0)
    Pick(20000)

    ; A million, with a save, a death and a load, and the evening on which the town finds it
    Give(1000000)
    Stand(160.0)
    Let(1000000)
    Rest(1000000)
    See("a million gold", 330.0)
    Lift()
    Lift()
    Give(0)
    Say("before," + Things(0) + "," + Shown(0) + "," + Heap.Sum(0))
    Bool loaded = SIAlone.Survive("SIHeapTest")
    Debug.SetGodMode(True)
    Say("life," + (loaded as Int) + "," + Things(0) + "," + Shown(0) + "," + Heap.Sum(0))
    Look(330.0)
    Int seen = Things(0)
    GameHour.SetValue(19.4)
    Evening("million")
    Say("evening,looks," + seen + "," + Things(0) + "," + Shown(0) + "," + Heap.Sum(0) + "," + Books.mLies[0])
    player.SetAngle(0.0, 0.0, 120.0)
    Int i = 0
    While i < 30 && Shown(0) > Heap.Sum(0)
        Utility.Wait(0.5)
        i += 1
    EndWhile
    Say("evening,turns," + seen + "," + Things(0) + "," + Shown(0) + "," + Heap.Sum(0) + "," + Books.mLies[0])
    ; By a road, in the clear light of the next day
    GameHour.SetValue(36.0)
    player.MoveTo(Road)
    Utility.Wait(4.0)
    Give(20000)
    Let(20000)
    Rest(20000)
    Say("road," + Heap.Sum(16) + "," + Heap.Sum(25) + "," + Heap.Sum(-1))
    Shoot("20,000 gold by the road")

    Night()

    ; Twelve days in a room. After ten of them the game empties every cell of what scripts have put there
    player.MoveTo(Quiet)
    Utility.Wait(3.0)
    Say("left," + Things(0) + "," + Things(25))
    i = 0
    While i < 12
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        i += 1
        Utility.Wait(0.1)
    EndWhile
    Evening("absence")
    Again("house", House)
    Again("bank", Bank)
    player.MoveTo(Road)
    Utility.Wait(6.0)
    Say("again,road," + Heap.Sum(25) + "," + Books.mLies[25] + "," + Shown(25))
    Noon()
    player.MoveTo(Stairs)
    Utility.Wait(8.0)
    Say("again,market," + Heap.Sum(0) + "," + Books.mLies[0] + "," + Shown(0))

    TooMuch()

    ; Ten million, and then as many places as one market gets when somebody walks about with money
    Look(480.0)
    Shoot("ten million gold")
    Say("frame," + Things(0) + " things," + Frames())
    Point("ten million gold from the inn's side", 25552.0, -7670.0, -3330.0, 262.0)
    i = 0
    While i < 5
        Give(60000)
        player.SetPosition(25250.0 + 170.0 * i, -8050.0 + 40.0 * i, -3385.0)
        player.SetAngle(0.0, 0.0, 180.0)
        Utility.Wait(1.5)
        Let(60000)
        Rest(60000)
        i += 1
    EndWhile
    Int k = 0
    While k < 16
        If Heap.Lies[k] > 0 && Heap.Where[k] == 0
            Say("place," + Heap.Lies[k] + "," + Heap.Count(k) + "," + Heap.Held(k))
        EndIf
        k += 1
    EndWhile
    Look(700.0)
    Shoot("ten million and five times 60,000")
    Say("frame,many places," + Frames())
    Game.RequestSave()
    Utility.Wait(5.0)
    Say("saved")
    Say("end," + (player.GetItemCount(Gold) - own) + "," + Heap.Sum(0) + "," + Heap.Sum(-1))
    Say("done")
    Debug.CloseUserLog("SIHeapTest")
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

; --- Steps

Function Indoors(String name, ObjectReference there)
    player.MoveTo(there)
    Utility.Wait(4.0)
    Give(2000)
    Let(2000)
    Rest(2000)
    Say("inside," + name + "," + Heap.Sum(-1) + "," + Heap.Sum(0))
EndFunction

Function Again(String name, ObjectReference there)
    player.MoveTo(there)
    Utility.Wait(8.0)
    Say("again," + name + "," + Heap.Sum(-1) + "," + Things(-1) + "," + Shown(-1))
EndFunction

; Six million in the room for rent at the Mare: a night that the player has paid for, and the evening after it. The bed gets
; its owner here as RentRoomScript does it
Function Night()
    player.MoveTo(Bed)
    player.SetPosition(-150.0, 480.0, 322.0)
    player.SetAngle(0.0, 0.0, 90.0)
    Bed.SetActorOwner(player.GetActorBase())
    Utility.Wait(4.0)
    Give(6000000)
    Let(6000000)
    Rest(6000000)
    Shoot("six million gold in the rented room")
    Int k = Newest()
    GameHour.SetValue(19.4)
    Evening("rented")
    Night_of("rented", k)
    Bed.SetActorOwner(Keeper)
    GameHour.SetValue(GameHour.GetValue() + 24.0)
    Evening("over")
    player.SetAngle(0.0, 0.0, 270.0)
    Int i = 0
    While i < 30 && Heap.Held(k) > Heap.Lies[k]
        Utility.Wait(0.5)
        i += 1
    EndWhile
    Night_of("over", k)
EndFunction

Function Night_of(String name, Int k)
    String there = Heap.Where[k] + "," + Heap.Lies[k] + "," + Heap.Held(k)
    Say("room," + name + "," + there + "," + Heap.Sum(0) + "," + Books.mLies[0])
EndFunction

; Helga's fortune, all of which weighs. How far one gets in five seconds without it, with it and after dropping it
Function TooMuch()
    Give(0)
    Debug.SetGodMode(False) ; God mode bears any load
    Say("walk,light," + Walk() + "," + State_())
    Give(Fortune)
    Utility.Wait(3.0)
    Say("walk,loaded," + Walk() + "," + State_())
    Stand(290.0)
    Let(Fortune - 95000) ; What is kept is still more than three times 300
    Rest(Fortune - 95000)
    Say("walk,rest," + Walk() + "," + State_())
    Float began = Utility.GetCurrentRealTime()
    Let(95000)
    Int i = 0
    While i < 40 && player.GetActorValue("SpeedMult") < 99.0
        Utility.Wait(0.1)
        i += 1
    EndWhile
    Say("free," + (Utility.GetCurrentRealTime() - began))
    Rest(95000)
    Say("walk,after," + Walk() + "," + State_())
    Debug.SetGodMode(True)
EndFunction

String Function State_()
    Return player.GetActorValue("SpeedMult") + "," + Load()
EndFunction

String Function Load()
    Return player.GetActorValue("CarryWeight") + "," + player.GetActorValue("InventoryWeight")
EndFunction

; How far the player gets alone. Nobody has seen yet whether they obey a package. If not, it is nought every time
Float Function Walk()
    player.SetPosition(24700.0, -8150.0, -3385.0)
    Utility.Wait(0.5)
    Walks.SetValue(1.0)
    Game.SetPlayerAIDriven(True)
    player.EvaluatePackage()
    Utility.Wait(1.5)
    Float x = player.X
    Float y = player.Y
    Utility.Wait(5.0)
    x = player.X - x
    y = player.Y - y
    Walks.SetValue(0.0)
    Game.SetPlayerAIDriven(False)
    Return Math.sqrt(x * x + y * y)
EndFunction

Function Noon()
    GameHour.SetValue(12.0)
    Weather sky = Game.GetFormFromFile(0x10A240, "Skyrim.esm") as Weather ; SkyrimClearTU
    If sky
        sky.ForceActive(True)
    EndIf
    Utility.Wait(0.5)
EndFunction

; Until the clock of the land has turned every day that is missing, and the heap has heard of it. Skyrim takes some nine
; seconds for each, so twelve days are two minutes. The log hears of each, because session.py ends a game that says nothing
; for so long. If the land stands still for a minute and a half, this goes on without it, and the next line shows that.
Function Evening(String name)
    Float began = Utility.GetCurrentRealTime()
    Utility.Wait(2.0)
    Int day = Books.sDays
    Float moved = Utility.GetCurrentRealTime()
    While (Books.sDays < Clock.Today() || Books.sPhase != 4) && Utility.GetCurrentRealTime() - moved < 90.0
        Utility.Wait(0.5)
        If Books.sDays != day
            day = Books.sDays
            moved = Utility.GetCurrentRealTime()
            Say("turned," + name + "," + day)
        EndIf
    EndWhile
    Say("days," + name + "," + Books.sDays + "," + Clock.Today() + "," + (Utility.GetCurrentRealTime() - began))
    Utility.Wait(5.0)
EndFunction

; So much in the purse beside what was there at the beginning
Function Give(Int n)
    Int more = n + own - player.GetItemCount(Gold)
    If more > 0
        player.AddItem(Gold, more, True)
    ElseIf more < 0
        player.RemoveItem(Gold, 0 - more, True, Chest) ; To a box: gold that goes to nobody is a fine
    EndIf
    Utility.Wait(0.5)
EndFunction

; So that what is dropped comes to lie in the middle of the market, 25000, -7720
Function Stand(Float far)
    player.SetPosition(25000.0 + 0.866 * far, -7720.0 - 0.5 * far, -3390.0)
    player.SetAngle(0.0, 0.0, 300.0)
    Utility.Wait(1.5)
EndFunction

Function Look(Float far)
    ; From the south-east, where one can walk everywhere
    player.SetPosition(25000.0 + 0.866 * far, -7720.0 - 0.5 * far, -3390.0)
    player.SetAngle(Math.atan(100.0 / far), 0.0, 300.0)
    Utility.Wait(1.5)
EndFunction

Function See(String name, Float far)
    Look(far)
    Shoot(name)
    Say("frame," + Things(0) + " things," + Frames())
EndFunction

Function Point(String name, Float x, Float y, Float z, Float turn)
    player.SetPosition(x, y, z)
    player.SetAngle(0.0, 0.0, turn)
    Utility.Wait(1.5)
    Shoot(name)
EndFunction

; Drops it as a player does
Function Let(Int n)
    Int before = Heap.Heard
    player.DropObject(Gold, n)
    Utility.Wait(0.5)
    Say("event," + n + "," + (Heap.Heard - before))
EndFunction

; Waits until the gold has become what it is, and says what that is
Function Rest(Int n)
    Float began = Utility.GetCurrentRealTime()
    Int k = -1
    Int i = 0
    Bool ready = False
    While !ready && i < 80
        Utility.Wait(0.25)
        i += 1
        k = Newest()
        ready = k >= 0 && !Heap.Busy
        If ready
            ready = Heap.Count(k) > 0 && Heap.Held(k) >= n
        EndIf
    EndWhile
    If k < 0
        Say("lies," + n + ",0,0,0,0,0,0,0")
        Return
    EndIf
    ObjectReference middle = Heap.Marks[k].GetReference()
    ObjectReference one = Heap.Thing(k, False)
    ObjectReference other = Heap.Thing(k, True)
    String what = n + "," + Heap.Lies[k] + "," + Heap.Held(k) + "," + Heap.Count(k)
    String when = Utility.GetCurrentRealTime() - began
    String high = (one.Z - middle.Z) + "," + (other.Z - middle.Z)
    Say("lies," + what + "," + when + "," + high + "," + (other.Is3DLoaded() as Int))
EndFunction

; The nearest place with gold
Int Function Newest()
    Int found = -1
    Float least = 2000.0
    Int k = 0
    While k < 16
        If Heap.Lies[k] > 0
            ObjectReference middle = Heap.Marks[k].GetReference()
            If middle
                Float far = player.GetDistance(middle)
                If far < least
                    least = far
                    found = k
                EndIf
            EndIf
        EndIf
        k += 1
    EndWhile
    Return found
EndFunction

Int Function Things(Int w)
    Int n = 0
    Int k = 0
    While k < 16
        If Heap.Where[k] == w && Heap.Lies[k] >= 0
            n += Heap.Count(k)
        EndIf
        k += 1
    EndWhile
    Return n
EndFunction

Int Function Shown(Int w)
    Int n = 0
    Int k = 0
    While k < 16
        If Heap.Where[k] == w && Heap.Count(k) > 0
            n += Heap.Held(k)
        EndIf
        k += 1
    EndWhile
    Return n
EndFunction

Function Lift()
    Int before = player.GetItemCount(Gold)
    Int lay = Heap.Sum(0)
    ObjectReference one = Heap.Thing(Newest(), True)
    one.Activate(player)
    Utility.Wait(2.0)
    Say("lift," + (player.GetItemCount(Gold) - before) + "," + (lay - Heap.Sum(0)) + "," + Load() + "," + Heap.Weight)
EndFunction

; One thing after the other, until nothing is left
Function Pick(Int n)
    Int i = 0
    Int k = Newest()
    While k >= 0 && i < 60
        ObjectReference one = Heap.Thing(k, True)
        If one
            one.Activate(player)
        EndIf
        Utility.Wait(0.4)
        i += 1
        k = Newest()
    EndWhile
    Utility.Wait(1.5)
    Say("picked," + n + "," + (player.GetItemCount(Gold) - own) + "," + Things(0) + "," + Heap.Sum(0) + "," + i)
    Give(0)
EndFunction

; Seconds of one picture. A call that has to wait for the next one takes exactly that long
Float Function Frames()
    Float began = Utility.GetCurrentRealTime()
    Int i = 1
    While i < 120
        Utility.GetCurrentRealTime()
        i += 1
    EndWhile
    Return (Utility.GetCurrentRealTime() - began) / 120.0
EndFunction

Function Shoot(String name)
    Debug.TraceUser("SIHeapTest", shot + "|picture|" + name)
    shot += 1
    Utility.Wait(1.5)
EndFunction

Function Say(String line)
    Debug.TraceUser("SIHeapTest", "heap," + line)
EndFunction
