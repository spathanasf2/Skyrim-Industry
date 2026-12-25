Scriptname SIProbe extends Quest
{Asks the running game what its files could not settle. integration/probe.py reads the answers.

Runs by itself after a fresh start. Later it lets the player die, so that the game loads the
probe's own save, and goes on in there. One log line per answer: probe, name, numbers. Opens
no menu, so nobody needs to be present.}

ObjectReference Property Marker Auto
{Arrival point in the test room.}
ObjectReference Property NearBox Auto
{In the test room.}
ObjectReference Property HiddenBox Auto
{In the test room, disabled.}
ObjectReference Property FarBox Auto
{In a room nobody visits.}
ObjectReference Property FarBoxTwo Auto
ObjectReference Property FarMarker Auto
{In a third room, for the long absence.}
Cell Property TestRoom Auto
Container Property BoxType Auto
Container Property LooseType Auto
{Its only copy stands in the test room as an ordinary temporary reference.}
MiscObject Property Gold Auto
MiscObject Property Iron Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property GameDaysPassed Auto
GlobalVariable Property TimeScale Auto
SIProbeStart Property Unlisted Auto
{Start-enabled and run-once, but missing from the SEQ file.}
SIProbeStart Property Repeating Auto
{Start-enabled without run-once.}

ObjectReference LooseBox
Int inits = 0
Int wakes = 0
Int saved = 0
Float lastWake = 0.0
Bool started = False
Bool finished = False
Bool resumed = False

Event OnInit()
    inits += 1
    If !started
        started = True
        RegisterForSingleUpdate(3.0)
    EndIf
EndEvent

Event OnUpdate()
    If finished
        Return
    EndIf
    finished = True
    SIAlone.Settle()
    Debug.OpenUserLog("SIProbe")
    Startup()
    Pace()
    Room()
    Boxes("near", NearBox, HiddenBox)
    Boxes("hidden", HiddenBox, NearBox)
    Boxes("far", FarBox, FarBoxTwo)
    Boxes("mixed", FarBoxTwo, NearBox)
    Speed("near", NearBox)
    Speed("far", FarBox)
    Purse()
    Arithmetic()
    Clock()
    Absence()
    Save()
    Finish()
EndEvent

Event OnUpdateGameTime()
    wakes += 1
    lastWake = Utility.GetCurrentGameTime()
    RegisterForSingleUpdateGameTime(1.0)
EndEvent

Function Say(String name, String values)
    Debug.TraceUser("SIProbe", "probe," + name + "," + values)
EndFunction

Function Startup()
    Say("start", inits + "," + (IsRunning() as Int))
    Say("start_unlisted", Unlisted.Inits + "," + (Unlisted.IsRunning() as Int))
    Say("start_repeating", Repeating.Inits + "," + (Repeating.IsRunning() as Int))
    Say("time", Utility.GetCurrentGameTime() + "," + GameHour.GetValue() + "," + GameDaysPassed.GetValue() + "," + TimeScale.GetValue())
    Actor player = Game.GetPlayer()
    Say("player", player.GetLevel() + "," + player.GetActorValue("CarryWeight") + "," + player.GetActorValue("InventoryWeight") + "," + player.GetItemCount(Gold))
EndFunction

; Does time pass for scripts while another window has the focus?
Function Pace()
    Float real = Utility.GetCurrentRealTime()
    Float now = Utility.GetCurrentGameTime()
    Utility.Wait(5.0)
    Say("pace", (Utility.GetCurrentRealTime() - real) + "," + (Utility.GetCurrentGameTime() - now) * 86400.0)
EndFunction

Function Room()
    Actor player = Game.GetPlayer()
    player.MoveTo(Marker)
    Utility.Wait(3.0)
    Say("room", (player.GetParentCell() == TestRoom) as Int + "," + player.GetDistance(Marker))
    Placed("near", NearBox)
    Placed("hidden", HiddenBox)
    Placed("far", FarBox)
    LooseBox = Game.FindClosestReferenceOfTypeFromRef(LooseType, Marker, 5000.0)
    Say("placed_loose", ((LooseBox != None) as Int))
EndFunction

Function Placed(String name, ObjectReference box)
    Say("placed_" + name, (box.GetBaseObject() == BoxType) as Int + "," + (box.Is3DLoaded() as Int) + "," + (box.IsDisabled() as Int))
EndFunction

; Are both counts right on the next line, and still right a second later?
Function Boxes(String name, ObjectReference box, ObjectReference other)
    box.AddItem(Gold, 500, True)
    Int added = box.GetItemCount(Gold)
    box.RemoveItem(Gold, 100, True, other)
    Int left = box.GetItemCount(Gold)
    Int moved = other.GetItemCount(Gold)
    Utility.Wait(1.0)
    Say("box_" + name, added + "," + left + "," + moved + "," + box.GetItemCount(Gold) + "," + other.GetItemCount(Gold))
    box.AddItem(Gold, 0, True)
    Int still = box.GetItemCount(Gold)
    box.RemoveItem(Gold, 0, True, other)
    Say("none_" + name, still + "," + box.GetItemCount(Gold) + "," + other.GetItemCount(Gold))
    ; Fifty more than there is
    box.RemoveItem(Gold, 450, True, other)
    Say("excess_" + name, box.GetItemCount(Gold) + "," + other.GetItemCount(Gold))
    ; Without a destination, coin is destroyed
    box.RemoveItem(Gold, box.GetItemCount(Gold), True)
    other.RemoveItem(Gold, other.GetItemCount(Gold), True)
    Say("empty_" + name, box.GetItemCount(Gold) + "," + other.GetItemCount(Gold))
EndFunction

; Real seconds for a hundred counts, then for a hundred single coins
Function Speed(String name, ObjectReference box)
    Float began = Utility.GetCurrentRealTime()
    Int i = 0
    Int total = 0
    While i < 100
        total += box.GetItemCount(Gold)
        i += 1
    EndWhile
    Float counted = Utility.GetCurrentRealTime()
    While i > 0
        box.AddItem(Gold, 1, True)
        i -= 1
    EndWhile
    Say("speed_" + name, (counted - began) + "," + (Utility.GetCurrentRealTime() - counted) + "," + total + "," + box.GetItemCount(Gold))
    box.RemoveItem(Gold, 100, True)
EndFunction

Function Purse()
    Actor player = Game.GetPlayer()
    player.RemoveItem(Gold, player.GetItemCount(Gold), True)
    Float bare = player.GetActorValue("InventoryWeight")
    player.AddItem(Gold, 1000, True)
    Utility.Wait(0.5)
    Float coin = player.GetActorValue("InventoryWeight") - bare
    player.AddItem(Iron, 10, True)
    Utility.Wait(0.5)
    Say("weight", bare + "," + coin + "," + (player.GetActorValue("InventoryWeight") - bare - coin))
    player.RemoveItem(Gold, 600, True, NearBox)
    Say("purse_near", player.GetItemCount(Gold) + "," + NearBox.GetItemCount(Gold))
    player.RemoveItem(Gold, 400, True, FarBox)
    Say("purse_far", player.GetItemCount(Gold) + "," + FarBox.GetItemCount(Gold))
    FarBox.RemoveItem(Gold, 400, True, player)
    Say("purse_back", player.GetItemCount(Gold) + "," + FarBox.GetItemCount(Gold))
    NearBox.RemoveItem(Gold, 600, True)
EndFunction

; What an error leaves behind. The scripts of the mod avoid all of these.
Function Arithmetic()
    Int zero = FarBoxTwo.GetItemCount(Iron)
    Int seven = 7 + zero
    Int result = 41
    result = seven / zero
    Say("divide_by_zero", result)
    result = 42
    result = seven % zero
    Say("remainder_by_zero", result)
    Say("minus_seven", ((zero - 7) / 2) + "," + ((zero - 7) % 3))
    Int[] few = new Int[3]
    few[0] = 11
    few[2] = 13
    Int at = 3 + zero
    result = few[at]
    Say("past_the_end", result)
    result = few[zero - 1]
    Say("before_the_start", result)
    Int big = 2147483647 + zero
    big += 1
    Say("overflow", big)
    Say("float_text", 1.25 + "," + 0.1 + "," + 100000.0 + "," + 0.0000001)
EndFunction

Function Step(Float target)
    Float before = Utility.GetCurrentGameTime()
    Int woken = wakes
    GameHour.SetValue(target)
    Utility.Wait(1.0)
    Say("clock", target + "," + GameHour.GetValue() + "," + (Utility.GetCurrentGameTime() - before) * 24.0 + "," + (wakes - woken) + "," + (Utility.GetCurrentGameTime() - lastWake) * 24.0)
EndFunction

Function Clock()
    TimeScale.SetValue(1.0)
    Step(6.0)
    Early()
    Step(8.0)
    Step(23.9)
    Step(24.0)
    Step(24.5)
    Step(32.0)
    Step(47.9)
    Step(12.0)
    Step(20.0)
EndFunction

; Does a timer for one hour ring at 58 or at 59 minutes? By the program file it counts
; whole thousandths of a day.
Function Early()
    Int woken = wakes
    RegisterForSingleUpdateGameTime(1.0)
    GameHour.SetValue(6.97)
    Utility.Wait(1.0)
    Int soon = wakes - woken
    GameHour.SetValue(6.99)
    Utility.Wait(1.0)
    Say("early_timer", soon + "," + (wakes - woken))
EndFunction

; Do boxes keep their contents through thirty-five days away?
Function Absence()
    NearBox.AddItem(Gold, 700, True)
    HiddenBox.AddItem(Gold, 701, True)
    FarBox.AddItem(Gold, 702, True)
    LooseBox.AddItem(Gold, 703, True)
    Actor player = Game.GetPlayer()
    player.MoveTo(FarMarker)
    Utility.Wait(3.0)
    Int woken = wakes
    Float before = Utility.GetCurrentGameTime()
    Int day = 0
    While day < 35
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        Utility.Wait(0.3)
        day += 1
    EndWhile
    Say("away", (Utility.GetCurrentGameTime() - before) + "," + (wakes - woken))
    Contents("away_boxes")
    player.MoveTo(Marker)
    Utility.Wait(3.0)
    Contents("back_boxes")
EndFunction

Function Contents(String name)
    Say(name, NearBox.GetItemCount(Gold) + "," + HiddenBox.GetItemCount(Gold) + "," + FarBox.GetItemCount(Gold) + "," + LooseBox.GetItemCount(Gold))
EndFunction

; The save is made while this function waits. In its second life the same function should
; carry on from there and end the run.
Function Save()
    saved = 5
    Float savedAt = Utility.GetCurrentRealTime()
    Say("save", Utility.GetCurrentGameTime() + "," + wakes)
    Game.RequestSave()
    Utility.Wait(8.0)
    Debug.OpenUserLog("SIProbe") ; Loaded opens it too, if the game reports the loading
    Say("after_save", (resumed as Int) + "," + saved + "," + (Utility.GetCurrentRealTime() - savedAt))
    If resumed || SIAlone.SecondLife(savedAt)
        Return
    EndIf
    NearBox.AddItem(Gold, 1000, True) ; Not in the save
    saved = 6
    Say("dying", 1)
    Debug.CloseUserLog("SIProbe")
    SIAlone.Die()
    Debug.OpenUserLog("SIProbe")
    Say("still_dead", 1)
EndFunction

Function Finish()
    Say("done", (resumed as Int))
    Debug.CloseUserLog("SIProbe")
    Utility.Wait(2.0)
    Debug.QuitGame()
EndFunction

; The second life. Gives the saved function time to finish the run.
Function Loaded()
    resumed = True
    Say("loaded_unopened", 1)
    Debug.OpenUserLog("SIProbe")
    Say("loaded", saved + "," + inits + "," + Unlisted.Inits + "," + Repeating.Inits + "," + wakes + "," + Utility.GetCurrentGameTime())
    Contents("loaded_boxes")
    Utility.Wait(20.0)
    Say("not_resumed", 1)
    Finish()
EndFunction
