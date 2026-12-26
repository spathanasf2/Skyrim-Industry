Scriptname SIPaydayTest extends Quest
{Carries the miners' wages with nobody at the keyboard. Not part of the mod.

The courier brings a letter. Before three paydays a stranger takes the wages from the clerk. He hands over all of
them, then half, then nothing. In the end six pieces of food lie in a miner's pocket over night. Test copies of two
windows choose his sentences and close the pages, see session_errand.py. What they fail to do the script does by
itself, so that one fault does not hide the next.

The global functions at the end are for the other sessions as well.}

SIBranch Property Branch Auto
SIStory Property Journal Auto
{Posts the letter and keeps two lines in the player's journal: 5 the way to the bank, 10 the errand.}
SITalk Property Talk Auto
Quest Property Courier Auto
Book Property Letter Auto
Actor Property Solveig Auto
Actor Property Brokk Auto
Actor Property Hallbera Auto
ObjectReference Property Smithy Auto
{Its front door. The courier comes to somebody who is outdoors.}
ObjectReference Property StreetDoor Auto
ObjectReference Property Counter Auto
{Where a customer of the bank stands.}
ObjectReference Property Away Auto
{In a bare room. He waits there while hours go by, because people are put in place only where nobody sees it.}
Potion[] Property Food Auto
{Three kinds. She gets two of each.}
FormList Property Meals Auto
{All that a miner can eat.}
GlobalVariable Property Way Auto
{Tells the window what to say, by the numbers of WAYS in session_errand.py.}
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto

Actor player
Bool started = False
Bool running = False
Int misses = 0 ; How often in a row the window has failed to choose. After two of these it is not asked again
Int job = 0 ; What another thread does for this one
Int talks = 0
Int today = 0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    If running ; In a thread of its own, because a page holds up whoever opens it
        Answer()
        job = 0
        Return
    EndIf
    running = True
    player = Game.GetPlayer()
    Begin()
    player.AddItem(Gold, 500, True)
    GameHour.SetValue(11.0)
    Utility.Wait(1.0)
    ByHand(8) ; Is there anybody who closes a page?
    Look("begin")
    All()
    Half()
    Nothing()
    Night()
    Finish("errand,done," + today)
EndEvent

; --- The story

; Before any midnight: the courier, the letter, the way to the bank, and all of the wages.
Function All()
    ObjectReference post = (Courier as WICourierScript).pCourierContainer
    Say("errand,posted," + post.GetItemCount(Letter))
    player.MoveTo(Smithy)
    Float since = Utility.GetCurrentRealTime()
    Bool shown = False
    While player.GetItemCount(Letter) == 0 && Utility.GetCurrentRealTime() - since < 60.0
        Utility.Wait(0.5)
        If !shown && Utility.GetCurrentRealTime() - since > 6.0
            shown = True
            Picture("the courier")
        EndIf
    EndWhile
    String row = (Utility.GetCurrentRealTime() - since) + "," + player.GetItemCount(Letter)
    Say("errand,courier," + row + "," + post.GetItemCount(Letter))
    If player.GetItemCount(Letter) == 0 ; The rest does not need him
        post.RemoveItem(Letter, 1, True, player)
    EndIf
    Utility.Wait(6.0) ; He says goodbye
    ; Used on the ground, it opens as from the bag. Whoever loses the controls loses the page
    ObjectReference sheet = player.DropObject(Letter)
    Utility.Wait(1.0)
    sheet.Activate(player)
    Utility.WaitMenuMode(3.0)
    Picture("the letter")
    Game.DisablePlayerControls()
    Utility.WaitMenuMode(0.5)
    Game.EnablePlayerControls()
    Utility.WaitMenuMode(1.0)
    player.AddItem(Letter, 1, True)
    Look("read")
    player.MoveTo(StreetDoor, -60.0, -200.0, -111.0)
    player.SetAngle(0.0, 0.0, 15.0)
    Utility.Wait(5.0)
    Picture("the mark at the door of the bank")
    StreetDoor.Activate(player)
    Utility.WaitMenuMode(6.0)
    Say("errand,inside," + ((player.GetParentCell() == Solveig.GetParentCell()) as Int))
    Customer(0.0)
    Look("inside")
    ; His visit has completed the first line of the journal. Once more, for the picture
    Journal.SetObjectiveCompleted(5, False)
    Journal.SetObjectiveDisplayed(5, True, True)
    Utility.Wait(1.5)
    Picture("the mark over Solveig")
    Journal.SetObjectiveCompleted(5)
    Speak(Solveig, 1)
    Look("carries all")
    Meet(Brokk)
    Picture("the mark over Brokk")
    Speak(Brokk, 2)
    Look("brings all")
    Until(1, 8.4)
    Look("paid")
EndFunction

; The missing half counts as lost on the morning of the payday. He makes up for it.
Function Half()
    Until(4, 11.0)
    Customer(0.0)
    Speak(Solveig, 3)
    Look("carries half")
    Meet(Brokk)
    Speak(Brokk, 4)
    Look("brings half")
    Until(5, 8.4)
    Until(5, 9.7) ; The journal looks at the books once in an hour
    Look("late")
    Customer(-90.0) ; Brokk stands before the counter until eleven
    Face(Brokk)
    Speak(Brokk, 6)
    Face(Solveig)
    Speak(Solveig, 5)
    Look("makes good")
    Until(6, 8.4)
    Look("paid late")
EndFunction

Function Nothing()
    Until(9, 11.0)
    Customer(0.0)
    Speak(Solveig, 3)
    Look("keeps all")
    Until(10, 8.4)
    Until(10, 9.7)
    Look("lost")
    Customer(0.0)
    Speak(Solveig, 7)
EndFunction

; The wages are late, so nobody goes to the inn, and a meal counts. Does Hallbera leave her food alone until eight in
; the morning, also while somebody is near? And is the right number gone after that?
Function Night()
    Until(10, 19.0)
    Meet(Hallbera)
    Int i = 0
    While i < Food.Length
        Hallbera.AddItem(Food[i], 2, True)
        i += 1
    EndWhile
    Pocket("seven")
    Picture("Hallbera in the camp")
    Utility.Wait(40.0)
    Pocket("later")
    Until(11, 5.1)
    Meet(Hallbera)
    Utility.Wait(15.0)
    Pocket("after bed")
    Until(11, 7.5)
    Pocket("half past seven")
    Until(11, 8.5)
    Pocket("half past eight")
    Look("fed")
EndFunction

; --- Talking

; Speaks to somebody until he answers. When the scripts asked for the talk only once, not one of eight came about, and
; nobody knows why. Players look at whom they speak to, and those who are busy may need a moment. Later one of five did
; not come about in three tries. So whoever has not answered twice is gone for a moment, which ends all that he does.
Bool Function Begins(Actor who)
    Int tries = 0
    Float since = Utility.GetCurrentRealTime()
    While !who.IsInDialogueWithPlayer() && tries < 4
        If tries == 2
            who.Disable()
            Utility.Wait(1.0)
            who.Enable()
            Utility.Wait(3.0)
        EndIf
        Face(who)
        who.Activate(player)
        tries += 1
        Float asked = Utility.GetCurrentRealTime()
        While !who.IsInDialogueWithPlayer() && Utility.GetCurrentRealTime() - asked < 3.0
            Utility.WaitMenuMode(0.1)
        EndWhile
    EndWhile
    Bool speaks = who.IsInDialogueWithPlayer()
    Say("errand,opened," + (speaks as Int) + "," + tries + "," + (Utility.GetCurrentRealTime() - since))
    Return speaks
EndFunction

; A conversation in this way. The window chooses the sentences and leaves, and the pages close by themselves.
Function Speak(Actor who, Int number)
    Int before = Branch.PlayerAccount
    Int figure = Talk.WagesAt.GetValueInt()
    Int count = 0
    Bool done = False
    talks += 1
    If misses < 2
        Way.SetValueInt(number)
        UpdateCurrentInstanceGlobal(Way)
        Begins(who)
        Utility.Wait(1.2)
        Picture("talk " + talks)
        count = Pages(who)
        If who.IsInDialogueWithPlayer() ; Somebody who is gone ends the talk
            who.Disable()
            Utility.Wait(1.0)
            who.Enable()
            Utility.Wait(3.0)
        Else ; Only the second way has no page, and only the last two leave the account alone
            done = (count > 0 || number == 2) && (Branch.PlayerAccount != before || number > 5)
        EndIf
    EndIf
    If done
        misses = 0
    Else
        misses += 1
        Talk.Refresh()
        count = ByHand(number)
    EndIf
    Say("errand,talk," + number + "," + (done as Int) + "," + count + "," + figure)
    Utility.Wait(1.0)
EndFunction

; The same without the window. Returns how many pages came.
Int Function ByHand(Int number)
    job = number
    RegisterForSingleUpdate(0.05)
    Return Pages(None)
EndFunction

; What the answers of each way call.
Function Answer()
    If job == 1
        Talk.AskWork()
        Talk.Carry()
    ElseIf job == 2
        Talk.GiveAll()
    ElseIf job == 3
        Talk.Carry()
        Talk.AskWork()
    ElseIf job == 4
        Talk.GiveHalf()
    ElseIf job == 5
        Talk.AskLittle()
        Talk.Repay()
        Talk.Rescue()
    ElseIf job == 6
        Talk.AskForeman()
    ElseIf job == 7
        Talk.AskLittle()
    Else
        Talk.AskHouse()
    EndIf
EndFunction

; Waits until the talk is over, or what another thread does, and takes a picture of each page. Returns how many came.
Int Function Pages(Actor who)
    Int count = 0
    Float since = Utility.GetCurrentRealTime()
    While Busy(who) && Utility.GetCurrentRealTime() - since < 60.0
        If Utility.IsInMenuMode()
            count += 1
            Picture("talk " + talks + " page " + count)
            Float opened = Utility.GetCurrentRealTime()
            While Utility.IsInMenuMode()
                Utility.WaitMenuMode(0.1)
                If Utility.GetCurrentRealTime() - opened > 15.0 ; The game stands still, and nothing else can be tried
                    Finish("errand,done,nobody closes the page")
                EndIf
            EndWhile
        EndIf
        Utility.WaitMenuMode(0.1)
    EndWhile
    Return count
EndFunction

Bool Function Busy(Actor who)
    Return job > 0 || Utility.IsInMenuMode() || (who && who.IsInDialogueWithPlayer())
EndFunction

; --- Going there

; Before the counter, or so many units north of there. Whoever is near him then renews the figures in his sentences.
Function Customer(Float north)
    player.MoveTo(Counter, 0.0, north)
    Face(Solveig)
    Utility.Wait(5.0)
EndFunction

; Beside somebody at the mine, who may have walked on while the place was loading. North-east of the desk and of the
; seats around the fire the ground is free.
Function Meet(Actor who)
    player.MoveTo(who, 92.0, 92.0, 40.0)
    Utility.Wait(5.0)
    player.SetPosition(who.GetPositionX() + 92.0, who.GetPositionY() + 92.0, who.GetPositionZ() + 40.0)
    Face(who)
EndFunction

Function Face(Actor who)
    player.SetAngle(0.0, 0.0, player.GetAngleZ() + player.GetHeadingAngle(who))
    Utility.Wait(1.5)
EndFunction

Function Until(Int day, Float hour)
    player.MoveTo(Away)
    Utility.Wait(1.0)
    today = Pass(Branch, GameHour, today, day, hour)
EndFunction

; --- What is written down

; The books, the two lines of the journal and the purse at this moment.
Function Look(String title)
    String row = title + "," + (Branch.Refresh() as Int) + "," + Branch.VaultCoin + "," + Branch.Pouched
    row += "," + Branch.WagesOnTheRoad + "," + Branch.WagesLacking + "," + Branch.PlayerAccount
    row += "," + Branch.Notice + "," + Branch.DaysLost + "," + Branch.CrewState
    Say("errand,state," + row + "," + Goal(5) + "," + Goal(10) + "," + player.GetItemCount(Gold))
EndFunction

; 0 not in the journal, 1 shown, 2 completed, 3 failed
Int Function Goal(Int number)
    If Journal.IsObjectiveFailed(number)
        Return 3
    ElseIf Journal.IsObjectiveCompleted(number)
        Return 2
    EndIf
    Return Journal.IsObjectiveDisplayed(number) as Int
EndFunction

; Hallbera's food: each of the three kinds, all together, and what she does at the moment.
Function Pocket(String title)
    String row = title
    Int i = 0
    While i < Food.Length
        row += "," + Hallbera.GetItemCount(Food[i])
        i += 1
    EndWhile
    Package does = Hallbera.GetCurrentPackage()
    Say("errand,pocket," + row + "," + Hallbera.GetItemCount(Meals) + "," + does.GetFormID() % 0x1000000)
EndFunction

; --- For all sessions

Function Begin() Global
    SIAlone.Settle()
    Debug.OpenUserLog("SkyrimIndustry") ; The town writes its journal there, too
    Utility.SetINIBool("bDialogueSubtitles:Interface", True) ; The pictures show what people say
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
EndFunction

; Lets hours go by until this day and hour, a day at once at most. The scripts of the mod have to wake up by
; themselves. Returns the day that it is then.
Int Function Pass(SIBranch town, GlobalVariable clock, Int from, Int day, Float hour) Global
    While from < day || clock.GetValue() < hour
        Float next = hour
        If from < day
            from += 1
            next = clock.GetValue() + 24.0
            If from == day
                next = hour + 24.0
            EndIf
        EndIf
        clock.SetValue(next)
        Utility.Wait(0.5)
        CatchUp(town)
        Utility.Wait(2.5) ; The crew's script looks after the town has caught up
    EndWhile
    Return from
EndFunction

Function CatchUp(SIBranch town) Global
    Float since = Utility.GetCurrentRealTime()
    While town.Behind && Utility.GetCurrentRealTime() - since < 20.0
        Utility.WaitMenuMode(0.1)
    EndWhile
    If town.Behind
        Say("late," + town.DayNumber)
    EndIf
EndFunction

; All at one moment: every figure of the books, what really lies in the five boxes, in the pockets of the four and in
; the player's purse, and what the four have been told to do.
String Function Figures(SIBranch town, SICrew crew) Global
    town.Refresh()
    String row = town.Statement() + "," + town.VaultBox.GetItemCount(town.Gold)
    row += "," + town.MineBox.GetItemCount(town.Gold)
    row += "," + town.ForgeBox.GetItemCount(town.Iron) + "," + town.ForgeBox.GetItemCount(town.Sword)
    row += "," + town.PitBox.GetItemCount(town.Iron)
    Int i = 0
    While i < 4
        row += "," + crew.People[i].GetItemCount(town.Gold)
        i += 1
    EndWhile
    row += "," + Game.GetPlayer().GetItemCount(town.Gold)
    i = 0
    While i < 4
        row += "," + (crew.People[i].GetActorValue("Variable06") as Int)
        i += 1
    EndWhile
    Return row
EndFunction

Function Say(String line) Global
    Debug.TraceUser("SkyrimIndustry", line)
EndFunction

Function Picture(String title) Global
    Say("0|picture|" + title)
    Utility.WaitMenuMode(1.0)
EndFunction

Function Finish(String line) Global
    Say(line)
    Debug.CloseUserLog("SkyrimIndustry")
    Utility.WaitMenuMode(2.0)
    Debug.QuitGame()
    Utility.WaitMenuMode(60.0)
EndFunction
