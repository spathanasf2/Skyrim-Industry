Scriptname SIWaresTest extends Quest
{Bread, ale and iron at the prices of the land in the shops of Whiterun and Riften. Not part of the mod.
Nobody sits at the keyboard. A test copy of the barter window buys and sells by itself, as the errand in the player's
bag tells it. session_wares.py knows what each visit has to find.}

SIWares Property Wares Auto
SIShops Property Shops Auto
SIBranch Property Branch Auto
SIFabric Property Books Auto
SIFabricClock Property Clock Auto
GlobalVariable[] Property Land Auto
{Bread, ale and iron of Whiterun, then of Riften.}
Actor[] Property People Auto
ObjectReference[] Property Chests Auto
ObjectReference[] Property Stalls Auto
{Where those trade who have no shop of their own. They sell only near it.}
String[] Property Names Auto
Int[] Property Visits Auto
{Whom the player visits, and what for, one after the other. Before the pause the land has its own numbers.}
Int[] Property Errands Auto
Int Property Pause Auto
{Before which visit three days pass and the test sets the numbers.}
Int[] Property Dear Auto
{Those numbers.}
Int Property Poor Auto
{At which visit the chest has a single coin left. Then the merchant pays out of their own purse as well.}
FormList Property Copies Auto
FormList Property Older Auto
{The copies of SIShops.}
FormList Property Plain Auto
{Both kinds of bread, ale, mead, an ingot.}
MiscObject Property Mark Auto
MiscObject Property Gold Auto
MiscObject Property Errand Auto
ObjectReference Property Desk Auto
ObjectReference Property Quiet Auto
Actor[] Property Talkers Auto
{Brynjolf and Maul. They begin to talk to a new player by themselves, and nobody would answer them here.}
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

Bool started = False
Int shot = 0
Actor player

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(6.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SIWaresTest")
    Debug.SetGodMode(True)
    player = Game.GetPlayer()
    TimeScale.SetValue(1.0)
    GameHour.SetValue(11.0)
    Game.ForceFirstPerson()
    Int i = 0
    While i < Talkers.Length
        Talkers[i].Disable()
        i += 1
    EndWhile
    player.AddItem(Gold, 5000, True)
    player.AddItem(Plain.GetAt(2), 3, True)
    player.AddItem(Plain.GetAt(4), 3, True)
    Settled()
    Numbers("land")
    Counters("lying")
    i = 0
    While i < Visits.Length
        If i == Pause
            Days(3)
        EndIf
        Visit(i, Visits[i], Errands[i])
        i += 1
    EndWhile
    String row = "dealt"
    i = 0
    While i < 6
        row += "," + Wares.Dealt[i]
        i += 1
    EndWhile
    Say(row)
    Books_()
    Say("done")
    Debug.CloseUserLog("SIWaresTest")
    Utility.Wait(2.0)
    Debug.QuitGame()
EndEvent

; What the shops believe to lie behind their counters: pieces, room for more of them, and coin.
Function Counters(String title)
    String row = title
    Int i = 0
    While i < 6
        row += "," + Wares.Lying[i] + "," + Wares.Room[i] + "," + Wares.Till[i]
        i += 1
    EndWhile
    Say(row)
EndFunction

; Pieces and coin that the books have not heard of yet.
String Function Noted()
    Int went = 0
    Int cost = 0
    Int came = 0
    Int gain = 0
    Int i = 0
    While i < 6
        went += Wares.Went[i]
        cost += Wares.Paid[i]
        came += Wares.Came[i]
        gain += Wares.Got[i]
        i += 1
    EndWhile
    Return went + "," + cost + "," + came + "," + gain
EndFunction

Int Function Coins()
    Int[] coin = Books.mCoin
    Int n = 0
    Int i = coin.Length
    While i > 0
        i -= 1
        n += coin[i]
    EndWhile
    Return n
EndFunction

; All that was bought and sold since the evening goes into the books now, and once more, which must not change anything.
Function Books_()
    String row = "books," + Noted()
    Int i = 0
    While i < 2
        row += "," + Coins()
        Wares.Before()
        i += 1
    EndWhile
    Say(row + "," + Coins() + "," + Noted())
EndFunction

; Until the land has caught up and everybody has heard of it.
Function Settled()
    Float began = Utility.GetCurrentRealTime()
    While (Clock.Behind() != 0 || !Shops.LandIron || Branch.Behind) && Utility.GetCurrentRealTime() < began + 60.0
        Utility.Wait(0.2)
    EndWhile
    Say("news," + Books.sDays + "," + ((Shops.LandIron as Bool) as Int) + "," + (Utility.GetCurrentRealTime() - began))
    Utility.Wait(3.0)
EndFunction

Function Numbers(String title)
    String row = title
    Int i = 0
    While i < 6
        row += "," + Land[i].GetValueInt()
        i += 1
    EndWhile
    Say(row)
EndFunction

; Three days in a quiet room. The land works them off by itself. Then its numbers are changed, as if it had been a bad
; year.
Function Days(Int count)
    String row = "evening," + Noted()
    player.MoveTo(Quiet)
    Utility.Wait(3.0)
    While count > 0
        count -= 1
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        Utility.Wait(1.0)
        Settled()
    EndWhile
    Say(row + "," + Noted())
    Int i = 0
    While i < 6
        Land[i].SetValueInt(Dear[i])
        i += 1
    EndWhile
    Wares.News()
    Utility.Wait(2.0)
    Numbers("dear")
    Counters("lying")
    row = "tables"
    i = 0
    While i < Wares.Tables.Length
        row += "," + (Wares.Tables[i].IsDisabled() as Int)
        i += 1
    EndWhile
    Say(row)
EndFunction

Function Approach(Actor person, ObjectReference stall)
    If player.GetParentCell() != person.GetParentCell() || !person.Is3DLoaded()
        person.EvaluatePackage()
        person.MoveToPackageLocation()
        Utility.Wait(0.5)
        player.MoveTo(person, 90.0, 90.0, 10.0)
        Utility.Wait(6.0)
        person.EvaluatePackage()
        person.MoveToPackageLocation()
        Utility.Wait(1.0)
    EndIf
    If stall && person.GetDistance(stall) > 200.0
        person.MoveTo(stall)
    EndIf
    player.MoveTo(person, 70.0, 70.0, 10.0)
    Utility.Wait(1.5)
EndFunction

; Goes to the merchant, talks to them, lets the window do the errand and ends the talk.
Function Visit(Int turn, Int who, Int number)
    Actor person = People[who]
    ObjectReference chest = Chests[who]
    player.RemoveItem(Errand, 99, True)
    player.AddItem(Errand, number, True)
    Approach(person, Stalls[who])
    String pocket = turn + "," + Names[who] + "," + Pocket(person)
    pocket += "," + Slip(person, Plain.GetAt(2)) + "," + Slip(person, Plain.GetAt(3))
    Float speech = player.GetActorValue("Speechcraft") ; Trade teaches, and a better speaker pays less
    Int coin = player.GetItemCount(Gold)
    Int[] had = new Int[5]
    Int i = 0
    While i < 5
        had[i] = player.GetItemCount(Plain.GetAt(i))
        i += 1
    EndWhile
    If turn == Poor
        chest.RemoveItem(Gold, chest.GetItemCount(Gold) - 1, True)
    EndIf
    person.Activate(player)
    Utility.Wait(1.5)
    Bool talking = person.IsInDialogueWithPlayer()
    person.ShowBarterMenu()
    Float began = Utility.GetCurrentRealTime()
    While !Utility.IsInMenuMode() && Utility.GetCurrentRealTime() < began + 4.0
        Utility.WaitMenuMode(0.05)
    EndWhile
    Bool opened = Utility.IsInMenuMode()
    Utility.WaitMenuMode(1.0) ; The window fills the chest when it opens
    Int till = chest.GetItemCount(Gold)
    Int purse = person.GetItemCount(Gold)
    Utility.WaitMenuMode(5.0)
    String shelves = chest.GetItemCount(Copies) + "," + chest.GetItemCount(Older) + "," + chest.GetItemCount(Mark)
    shelves += "," + person.GetItemCount(Plain) + "," + Desk.GetItemCount(Plain)
    Shoot("window " + turn + " " + Names[who] + " errand " + number)
    Float patience = Utility.GetCurrentRealTime() + 10.0
    While Utility.IsInMenuMode() && Utility.GetCurrentRealTime() < patience
        Utility.WaitMenuMode(0.1)
    EndWhile
    Bool closed = !Utility.IsInMenuMode()
    Utility.Wait(1.0)
    ; Before anybody vanishes. Whoever is shown again has another purse of 5 to 23 coins, as the game rolls it, and Hulda
    ; carries what the mine's crew has left at the inn
    till = chest.GetItemCount(Gold) - till
    String coins = till + "," + purse + "," + person.GetItemCount(Gold)
    person.Disable() ; A speaker who is gone ends the talk
    Utility.Wait(1.0)
    patience = Utility.GetCurrentRealTime() + 6.0
    While Desk.GetItemCount(Plain) > 0 && Utility.GetCurrentRealTime() < patience
        Utility.Wait(0.1)
    EndWhile
    pocket += "," + Pocket(person)
    person.Enable() ; Now the game fills the pocket again
    Utility.Wait(3.0)
    Say("pocket," + pocket + "," + Pocket(person))
    String row = turn + "," + Names[who] + "," + number
    row += "," + (talking as Int) + "," + (opened as Int) + "," + (closed as Int)
    row += "," + shelves + "," + speech + "," + (player.GetItemCount(Gold) - coin)
    i = 0
    While i < 5
        row += "," + (player.GetItemCount(Plain.GetAt(i)) - had[i])
        i += 1
    EndWhile
    row += "," + (chest.GetItemCount(Copies) + chest.GetItemCount(Older))
    row += "," + (player.GetItemCount(Copies) + player.GetItemCount(Older))
    Say("visit," + row + "," + coins + "," + person.GetItemCount(Gold))
EndFunction

; Bread of both kinds, ale and mead in somebody's own pocket.
String Function Pocket(Actor person)
    Int bread = person.GetItemCount(Plain.GetAt(0)) + person.GetItemCount(Plain.GetAt(1))
    Return bread + "," + person.GetItemCount(Plain.GetAt(2)) + "," + person.GetItemCount(Plain.GetAt(3))
EndFunction

; The player slips a bottle into a pocket that has none of its kind, as a pickpocket can. So the window has something to
; hide in every pocket, and it is theirs from then on.
Int Function Slip(Actor person, Form thing)
    If person.GetItemCount(thing) > 0
        Return 0
    EndIf
    player.AddItem(thing, 1, True)
    player.RemoveItem(thing, 1, True, person)
    Return 1
EndFunction

Function Shoot(String title)
    Debug.TraceUser("SIWaresTest", shot + "|picture|" + title)
    shot += 1
EndFunction

Function Say(String row)
    Debug.TraceUser("SIWaresTest", "wares," + row)
EndFunction
