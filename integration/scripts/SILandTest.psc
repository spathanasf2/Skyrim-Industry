Scriptname SILandTest extends Quest
{The land joins an older game and lives there for more than two weeks. Not part of the mod.

It begins twice: in a new game, whose save is replaced before the player dies, and then in the old one. After each step
it writes down what stands in the books, and integration/session_land.py lives the same days by the rules. Meanwhile a
customer measures how long the smith, his window and the counter of the bank make somebody wait.}

SIFabric Property Books Auto
SIFabricClock Property Clock Auto
SIStreet Property Crier Auto
SILandPart Property Part Auto
{Stands in the place of the gold on the ground at the end, to answer late.}
SIBranch Property Branch Auto
SIShops Property Shops Auto
Actor Property Smith Auto
ObjectReference Property Shelf Auto
MiscObject Property Errand Auto
{Tells the window to buy one iron ingot, see robot.py. In hard times the smith may have no sword.}
MiscObject Property Ingot Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Actor player
Bool started = False
Int goal = 0
; Pictures of the screen: how many, how long altogether, the longest, and when the last one came
Int beats = 0
Float frames = 0.0
Float longest = 0.0
Float mark = 0.0
Int shots = 0
Float parted = 0.0 ; When the last talk ended

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    Debug.OpenUserLog("SILandTest")
    SIAlone.Settle()
    player = Game.GetPlayer()
    Say("begin," + Utility.GetCurrentGameTime() + "," + Clock.Joined + "," + Books.sDays + "," + Books.sPhase)
    If Clock.Renewed > 0
        Older() ; session_renew.py: the older game has a land already
        Leave()
        Return
    EndIf
    If Utility.GetCurrentGameTime() < 3.0
        SIAlone.Survive("SILandTest")
        Say("not_replaced")
        Leave()
        Return
    EndIf
    TimeScale.SetValue(1.0)
    Debug.SetGodMode(True)
    Utility.Wait(20.0) ; The bank moves house first
    goal = Clock.Today()
    Finish("joined")
    Say("land," + Clock.Joined + "," + Books.sSeed + "," + Clock.Today() + "," + Clock.Version)
    Smith.MoveToPackageLocation()
    Utility.Wait(0.5)
    player.MoveTo(Smith, 90.0, 90.0, 10.0)
    Utility.Wait(5.0)
    Counter("quiet")
    Speak("quiet")
    Utility.Wait(1.0)
    Open("quiet")

    ; A little after seven, when everything that belongs to an evening is due
    GameHour.SetValue(19.4)
    Utility.Wait(0.5)
    goal = Clock.Today()
    Finish("today")
    Jump(1)
    Finish("evening")

    ; The window opens in the middle of the day. Nothing goes on until it is shut
    Speak("")
    Jump(1)
    Begins()
    Open("reckoning")
    Finish("window")

    ; A talk in the middle of the day. Skyrim gives a person five seconds after each talk, and whoever speaks to them
    ; again waits for the rest of it. That was once taken for the work of the land. So the smith has his rest before every
    ; talk but this one, with nothing to reckon
    Speak("before")
    Depart(False)
    Speak("soon")
    Depart()
    Jump(1)
    Begins()
    Speak("reckoning")
    Counter("reckoning")
    Shoot("the smith talks while a day is reckoned")
    Watch(4.0)
    Depart()
    Finish("talk")

    ; The same talk at the same moment after a jump, but only the bank has a day to catch up with, and then three
    Speak("")
    Depart()
    Clock.UnregisterForUpdateGameTime()
    Jump(1)
    Utility.Wait(0.24)
    Speak("alone")
    Counter("alone")
    Depart()
    Jump(3)
    Utility.Wait(0.24)
    Speak("away")
    Counter("away")
    Depart()

    ; Seven days of the land and three of the bank, with the window open
    Clock.RegisterForSingleUpdateGameTime(1.0)
    Jump(3)
    Begins()
    Speak("absence")
    Utility.Wait(1.0)
    Open("absence")
    Counter("absence")
    Finish("absence")

    ; Save, death and load in the middle of a day
    Jump(1)
    Begins()
    Say("half," + Books.sDays + "," + Books.sPhase)
    Bool loaded = SIAlone.Survive("SILandTest")
    Say("loaded," + (loaded as Int) + "," + Books.sDays + "," + Books.sPhase)
    Finish("life")

    ; Somebody in the street does not answer when the evening asks. It goes on without them after two seconds at most. What
    ; they have to say comes later, between two evenings, and with the next evening they are asked again
    SIPart owner = Crier.Heap
    Part.Slow = 60.0 ; Longer than any evening takes
    Part.Fresh = 3000
    Crier.Heap = Part
    Asks("slow")
    Finish("slow")
    Float began = Utility.GetCurrentRealTime()
    Say("silent," + Part.Answers + "," + Part.Fresh)
    While Part.Answers == 0 && Utility.GetCurrentRealTime() - began < 80.0
        Utility.Wait(0.5)
    EndWhile
    Say("late," + Part.Answers + "," + Part.Fresh)
    Part.Slow = 0.0
    Part.Fresh = 200
    Asks("last")
    Finish("last")
    Crier.Heap = owner
    Leave()
EndEvent

; A land with the rows of an earlier release. They have been brought up to date once, and it goes on for more than a week.
Function Older()
    Debug.SetGodMode(True)
    TimeScale.SetValue(1.0)
    Utility.Wait(10.0)
    goal = Clock.Today()
    Finish("renewed")
    Int[] payon = Books.mPayon
    Int[] tonight = Books.mTonight
    String line = "renewed," + Clock.Renewed + "," + Clock.Version + "," + Clock.Joined + "," + Clock.Today()
    Say(line + "," + payon.Length + "," + tonight.Length + "," + (Books.mCoin).Length)
    GameHour.SetValue(19.4)
    Utility.Wait(0.5)
    goal = Clock.Today()
    Int left = 10
    While left > 0
        Finish("later")
        Look_around()
        left -= 1
        If left > 0
            Jump(1)
        EndIf
    EndWhile
EndFunction

; All coin of the land, the guests of both towns, and how many masters should have paid by now and have not.
Function Look_around()
    Int[] coin = Books.mCoin
    Int[] pot = Books.mPot
    Int[] signs = Books.mSign
    Int[] payon = Books.mPayon
    Int[] kind = Books.mKind
    Int today = Books.sDays
    Int all = 0 - Books.sSea
    Int late = 0
    Int i = coin.Length
    While i > 0
        i -= 1
        all += coin[i]
        If i < kind.Length && i >= 16
            If kind[i] >= 0 && kind[i] < 6 && payon[i] <= today
                late += 1
            EndIf
        EndIf
    EndWhile
    i = pot.Length
    While i > 0
        i -= 1
        all += pot[i]
    EndWhile
    Say("evening," + today + "," + all + "," + signs[5] + "," + signs[85] + "," + late)
EndFunction

Function Leave()
    Say("done")
    Debug.CloseUserLog("SILandTest")
    Utility.WaitMenuMode(1.5)
    Debug.QuitGame()
EndFunction

; --- The days

Function Jump(Int days)
    While days > 0
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        days -= 1
        Utility.Wait(0.1)
    EndWhile
    goal = Clock.Today()
EndFunction

; Nobody calls the clock of the land. Its own timer wakes it, and this waits until it has begun.
Function Begins()
    Float began = Utility.GetCurrentRealTime()
    Bool late = False
    While Books.sPhase == 4 && Books.sDays < goal && !late
        late = Utility.GetCurrentRealTime() - began > 12.0
    EndWhile
    Say("begins," + goal + "," + Books.sDays + "," + Books.sPhase + "," + (Utility.GetCurrentRealTime() - began))
EndFunction

; The next evening. How long until our part is asked, and how long does it wait then until it begins?
Function Asks(String name)
    Int asked = Part.Asked
    Jump(1)
    Float began = Utility.GetCurrentRealTime()
    Float now = began
    While Part.Asked == asked && now - began < 12.0
        now = Utility.GetCurrentRealTime()
    EndWhile
    Float heard = now
    While Books.sPhase == 4 && Books.sDays < goal && now - heard < 12.0
        now = Utility.GetCurrentRealTime()
    EndWhile
    Say("asks," + name + "," + (Part.Asked - asked) + "," + (heard - began) + "," + (now - heard))
EndFunction

; Until the books are on the day of the calendar and the street has its numbers.
Function Finish(String name)
    Float began = Utility.GetCurrentRealTime()
    Rest()
    Bool open = True
    While open && mark - began < 150.0
        Look(20)
        open = Books.sDays < goal || Books.sPhase != 4
    EndWhile
    Float took = mark - began
    Int right = Right()
    While right < Clock.Street.Length && mark - began < 160.0
        Utility.Wait(0.05)
        right = Right()
        Look(2)
    EndWhile
    String line = "day," + name + "," + Books.sDays + "," + Books.sPhase + "," + took + "," + frames / beats + "," + longest
    line += "," + right + "," + Clock.Street.Length + "," + Utility.GetCurrentGameTime()
    line += "," + Sum(Books.mCoin) + "," + Sum(Books.mBoss) + "," + Sum(Books.mTown)
    Say(line + "," + Sum(Books.mTalk) + "," + Sum(Books.mStock) + "," + Sum(Books.mSign))
    ; The town of the release beside it
    Bool answers = Branch.Refresh()
    line = "town," + name + "," + (answers as Int) + "," + Branch.DayNumber + "," + Branch.VaultCoin
    Say(line + "," + Branch.VaultBox.GetItemCount(Branch.Gold))
    Say("street," + name + "," + Crier.Evening + "," + Crier.Late + "," + Crier.Moved)
EndFunction

Function Rest()
    beats = 0
    frames = 0.0
    longest = 0.0
    mark = Utility.GetCurrentRealTime()
EndFunction

; Each of these calls waits for the next picture of the screen.
Function Look(Int times)
    mark = Utility.GetCurrentRealTime()
    While times > 0
        Float now = Utility.GetCurrentRealTime()
        beats += 1
        frames += now - mark
        If now - mark > longest
            longest = now - mark
        EndIf
        mark = now
        times -= 1
    EndWhile
EndFunction

Function Watch(Float seconds)
    Float began = Utility.GetCurrentRealTime()
    Rest()
    While mark - began < seconds
        Look(20)
    EndWhile
    Say("watch," + frames / beats + "," + longest)
EndFunction

Int Function Right()
    Int[] signs = Books.mSign
    Int i = Clock.Street.Length
    Int right = 0
    While i > 0
        i -= 1
        If Clock.Street[i].GetValueInt() == signs[Clock.Shown[i]]
            right += 1
        EndIf
    EndWhile
    Return right
EndFunction

Int Function Sum(Int[] row)
    Int n = 7
    Int i = 0
    Int last = row.Length
    While i < last
        n = (n * 31 + row[i] % 1000003) % 1000003
        i += 1
    EndWhile
    Return n
EndFunction

; --- The customer

; How long everybody waits at the counter of the bank: lock, boxes, pockets, books.
Function Counter(String name)
    Float began = Utility.GetCurrentRealTime()
    Bool all = Branch.Refresh()
    all = Branch.Refresh() && all
    all = Branch.Refresh() && all
    Say("counter," + name + "," + (all as Int) + "," + (Utility.GetCurrentRealTime() - began) / 3.0)
EndFunction

; Speaks to the smith, so that his shelf gets its swords, and stays in the talk. The last figure is for how long he had
; been left alone.
Function Speak(String name)
    If player.GetParentCell() != Smith.GetParentCell() || player.GetDistance(Smith) > 400.0
        player.MoveTo(Smith, 90.0, 90.0, 10.0)
        Utility.Wait(4.0)
    EndIf
    Float began = Utility.GetCurrentRealTime()
    Float talk = -1.0
    Float laid = -1.0
    Float now = began
    Smith.Activate(player)
    While (talk < 0.0 || laid < 0.0) && now - began < 8.0
        now = Utility.GetCurrentRealTime()
        If talk < 0.0 && Smith.IsInDialogueWithPlayer()
            talk = now - began
        EndIf
        If laid < 0.0 && Shelf.GetItemCount(Shops.Copies) > 0
            laid = now - began
        EndIf
    EndWhile
    If name != ""
        Say("talk," + name + "," + talk + "," + laid + "," + (began - parted))
    EndIf
EndFunction

; A speaker who is gone ends the talk. SIShops tidies the shelf up after that. Then the smith has his rest.
Function Depart(Bool rest = True)
    Utility.Wait(0.5)
    parted = Utility.GetCurrentRealTime()
    Smith.Disable()
    Utility.Wait(1.0)
    Smith.Enable()
    Float began = Utility.GetCurrentRealTime()
    Utility.Wait(1.5)
    While Shelf.GetItemCount(Shops.Copies) > 0 && Utility.GetCurrentRealTime() - began < 12.0
        Utility.Wait(0.3)
    EndWhile
    While rest && Utility.GetCurrentRealTime() - parted < 8.0
        Utility.Wait(0.2)
    EndWhile
EndFunction

; The window buys one ingot and shuts itself. How long until it is there, until the ingot is in the bag, until it is shut?
Function Open(String name)
    player.AddItem(Errand, 1, True)
    Int ingots = player.GetItemCount(Ingot)
    String stood = "stood," + name + "," + Books.sDays + "," + Books.sPhase + "," + Books.sTurn_
    Float began = Utility.GetCurrentRealTime()
    Smith.ShowBarterMenu()
    Float now = began
    While !Utility.IsInMenuMode() && now - began < 6.0
        now = Utility.GetCurrentRealTime()
    EndWhile
    Float shown = now - began
    Bool there = Utility.IsInMenuMode()
    Float bought = -1.0
    Bool shot = False
    began = now
    Rest()
    While Utility.IsInMenuMode() && now - began < 25.0
        Look(3)
        now = mark
        If bought < 0.0 && player.GetItemCount(Ingot) > ingots
            bought = now - began
        EndIf
        If !shot && now - began > 3.0
            shot = True
            Shoot("the window " + name)
        EndIf
    EndWhile
    stood += "," + Books.sDays + "," + Books.sPhase + "," + Books.sTurn_
    If beats == 0
        beats = 1
    EndIf
    Say("window," + name + "," + (there as Int) + "," + shown + "," + bought + "," + (now - began) + "," + frames / beats)
    Say(stood)
    player.RemoveItem(Errand, 1, True)
    Depart()
EndFunction

Function Say(String line)
    Debug.TraceUser("SILandTest", "land," + line)
EndFunction

Function Shoot(String what)
    shots += 1
    Debug.TraceUser("SILandTest", shots + "|picture|" + what)
EndFunction
