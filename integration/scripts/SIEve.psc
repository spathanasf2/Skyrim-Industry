Scriptname SIEve extends Quest
{A new game with the package of town-4b lives for a week and is saved in the full Mare, on the evening before Whiterun's
payday. Not part of the mod.

SIRenewed goes on with this save and the release of today. That one has neither this script nor its quest. So nothing here
may be under way in the save: the script asks for it and goes to sleep at once, as in SIBefore.}

SIFabric Property Books Auto
SIFabricClock Property Clock Auto
GlobalVariable Property GameHour Auto
ObjectReference Property Inn Auto
{Something that stands in the Bannered Mare.}
Float[] Property Spot Auto
{Where the player stands there, and which way they look.}

Actor player
Bool started = False

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    Debug.OpenUserLog("SIEve")
    SIAlone.Settle()
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
    player = Game.GetPlayer()
    Say("begin," + Utility.GetCurrentGameTime() + "," + Clock.Version + "," + Books.sDays)
    Settle("joined")
    Int days = 7
    While days > 0
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        days -= 1
        Utility.Wait(0.1)
    EndWhile
    Settle("week")
    GameHour.SetValue(19.4)
    Utility.Wait(0.5)
    Settle("evening")
    GameHour.SetValue(20.8) ; The inn fills up at eight
    Utility.Wait(1.0)
    player.MoveTo(Inn)
    player.SetPosition(Spot[0], Spot[1], Spot[2])
    player.SetAngle(0.0, 0.0, Spot[3])
    Utility.Wait(12.0) ; Whoever is there looks for a seat
    Debug.TraceUser("SIEve", "1|picture|the Mare before the update")
    Utility.Wait(1.0)
    Look()
    Game.RequestSave()
    Utility.Wait(6.0) ; Until the file is whole
    Say("done")
    Debug.CloseUserLog("SIEve")
    Utility.WaitMenuMode(1.5)
    Debug.QuitGame()
EndEvent

; Until the books are on the day of the calendar. Nobody waits for ever: after a minute and a half it goes on.
Function Settle(String name)
    Float began = Utility.GetCurrentRealTime()
    Float took = 0.0
    While (!Clock.Known || Books.sDays < Clock.Today() || Books.sPhase != 4) && took < 90.0
        Utility.Wait(0.2)
        took = Utility.GetCurrentRealTime() - began
    EndWhile
    Say("day," + name + "," + Books.sDays + "," + Books.sPhase + "," + Clock.Today() + "," + took)
EndFunction

; What the next release has to take over: the day, all coin of the land, all hands, the guests of both inns, and how many
; places of Whiterun pay on the next evening.
Function Look()
    Int[] coin = Books.mCoin
    Int[] pot = Books.mPot
    Int[] signs = Books.mSign
    Int[] hands = Books.mHands
    Int[] kind = Books.mKind
    Int[] home = Books.mHome
    Int[] boss = Books.mBoss
    Int[] seen = Books.mSeen
    Int all = 0 - Books.sSea
    Int i = coin.Length
    While i > 0
        i -= 1
        all += coin[i]
    EndWhile
    i = pot.Length
    While i > 0
        i -= 1
        all += pot[i]
    EndWhile
    Int team = 0
    Int due = 0
    Int f = 16
    While f < 224
        If kind[f] >= 0
            team += hands[f]
            i = boss.Find(f, 224)
            If kind[f] < 7 && home[f] == 0 && i >= 0
                If seen[i] + 7 == Books.sDays + 1
                    due += 1
                EndIf
            EndIf
        EndIf
        f += 1
    EndWhile
    String line = "kept," + Books.sDays + "," + Books.sPhase + "," + Clock.Version + "," + Clock.Joined + "," + all + "," + team
    line += "," + signs[5] + "," + signs[85] + "," + due + "," + Utility.GetCurrentGameTime()
    Say(line + "," + ((player.GetParentCell() == Inn.GetParentCell()) as Int))
EndFunction

Function Say(String line)
    Debug.TraceUser("SIEve", "eve," + line)
EndFunction
