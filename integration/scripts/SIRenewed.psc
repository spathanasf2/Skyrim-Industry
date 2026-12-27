Scriptname SIRenewed extends Quest
{A game whose land has lived by the rules of the release before goes on with those of today. Not part of the mod.

It begins twice: in a new game, whose save is replaced before the player dies, and then in the game that SIEve has made.
Its rows have to be brought up to date once. The first evening after that is Whiterun's payday: is the pay counted out,
does everybody get it, and does nobody leave? Then it goes on for more than a week. Every wait here has an end.}

SIFabric Property Books Auto
SIFabricClock Property Clock Auto
SIStreet Property Crier Auto
SIUsher Property Usher Auto
GlobalVariable Property Mug Auto
{The price of one at the Mare.}
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto
MiscObject Property Gold Auto
ObjectReference Property Quiet Auto
{In a bare room. The player waits there while hours go by, because guests come and go only where nobody sees it.}
ObjectReference Property Inn Auto
{Something that stands in the Bannered Mare.}
Float[] Property Spot Auto
{Where the player stands there, and which way they look.}
Int Property Many Auto
{How many of the usher's people belong to the Mare. They come first.}

Actor player
Bool started = False
Float born = 0.0
Int shots = 0
; The places that pay on the next evening, and how many hands they have together
Int[] payers
Int paying = 0
Int team = 0

Event OnInit()
    If !started
        started = True
        born = Utility.GetCurrentRealTime()
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Event OnUpdate()
    Debug.OpenUserLog("SIRenewed")
    SIAlone.Settle()
    player = Game.GetPlayer()
    payers = new Int[64]
    Say("begin," + Utility.GetCurrentGameTime() + "," + Clock.Joined + "," + Books.sDays + "," + Books.sPhase)
    If Utility.GetCurrentGameTime() < 3.0
        SIAlone.Survive("SIRenewed")
        Say("not_replaced")
        Leave()
        Return
    EndIf
    Debug.SetGodMode(True)
    TimeScale.SetValue(1.0)
    While Clock.Version < Clock.Newest && Utility.GetCurrentRealTime() - born < 60.0
        Utility.Wait(0.1)
    EndWhile
    Float took = Utility.GetCurrentRealTime() - born
    Bool moves = Finish("renewed")
    Int[] payon = Books.mPayon
    Int[] tonight = Books.mTonight
    String line = "renewed," + Clock.Renewed + "," + Clock.Version + "," + Clock.Joined + "," + Clock.Today() + "," + took
    Say(line + "," + payon.Length + "," + tonight.Length + "," + (Books.mCoin).Length)
    Numbers()
    Utility.Wait(8.0) ; What the new scripts do with whoever sat here when the player saved
    Guests("update")
    Int left = 9
    While left > 0 && moves ; A land that stands still is not worth nine waits
        Duty()
        Int heard = Usher.Heard
        player.MoveTo(Quiet)
        Utility.Wait(0.5)
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        Utility.Wait(0.3)
        moves = Finish("later")
        Numbers()
        Pay()
        If left == 9
            Visit(heard)
        EndIf
        left -= 1
    EndWhile
    Leave()
EndEvent

Function Leave()
    Say("done")
    Debug.CloseUserLog("SIRenewed")
    Utility.WaitMenuMode(1.5)
    Debug.QuitGame()
EndFunction

; Until the books are on the day of the calendar and the street has its numbers. False if they never get there.
Bool Function Finish(String name)
    Int goal = Clock.Today()
    Float began = Utility.GetCurrentRealTime()
    Float took = 0.0
    While (Books.sDays < goal || Books.sPhase != 4) && took < 90.0
        Utility.Wait(0.2)
        took = Utility.GetCurrentRealTime() - began
    EndWhile
    Int right = Right()
    While right < Clock.Street.Length && Utility.GetCurrentRealTime() - began < took + 10.0
        Utility.Wait(0.2)
        right = Right()
    EndWhile
    String line = "day," + name + "," + Books.sDays + "," + Books.sPhase + "," + Utility.GetCurrentGameTime() + "," + took
    Say(line + "," + right + "," + Clock.Street.Length)
    Say("street," + Crier.Evening + "," + Crier.Late)
    Return took < 90.0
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

; All coin of the land, all hands, the guests of both towns, and how many masters should have paid by now and have not.
Function Numbers()
    Int[] coin = Books.mCoin
    Int[] pot = Books.mPot
    Int[] signs = Books.mSign
    Int[] payon = Books.mPayon
    Int[] kind = Books.mKind
    Int[] hands = Books.mHands
    Int today = Books.sDays
    Int all = 0 - Books.sSea
    Int late = 0
    Int crew = 0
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
    i = 224
    While i > 16
        i -= 1
        If kind[i] >= 0
            crew += hands[i]
            If kind[i] < 7 && payon[i] <= today
                late += 1
            EndIf
        EndIf
    EndWhile
    Say("evening," + today + "," + all + "," + crew + "," + signs[5] + "," + signs[85] + "," + late)
EndFunction

; Who pays on the next evening? How many of them are in Whiterun, how many have counted something out, how much is it
; altogether, and how many hands wait for it?
Function Duty()
    Int[] kind = Books.mKind
    Int[] payon = Books.mPayon
    Int[] laid = Books.mLaid
    Int[] hands = Books.mHands
    Int[] home = Books.mHome
    Int next = Books.sDays + 1
    Int here = 0
    Int ready = 0
    Int all = 0
    Int f = 16
    paying = 0
    team = 0
    While f < 224 && paying < 64
        If kind[f] >= 0 && kind[f] < 7 && payon[f] == next && hands[f] > 0
            payers[paying] = f
            paying += 1
            team += hands[f]
            all += laid[f]
            If laid[f] > 0
                ready += 1
            EndIf
            If home[f] == 0
                here += 1
            EndIf
        EndIf
        f += 1
    EndWhile
    Say("due," + next + "," + paying + "," + here + "," + ready + "," + all + "," + team)
EndFunction

; What has become of them: how many have paid all, too little or nothing, and how many of their hands are still there?
Function Pay()
    Int[] gave = Books.mGave
    Int[] hands = Books.mHands
    Int full = 0
    Int short = 0
    Int stay = 0
    Int i = 0
    While i < paying
        If gave[payers[i]] == 2
            full += 1
        ElseIf gave[payers[i]] == 1
            short += 1
        EndIf
        stay += hands[payers[i]]
        i += 1
    EndWhile
    Say("paid," + Books.sDays + "," + full + "," + short + "," + (paying - full - short) + "," + team + "," + stay)
EndFunction

; --- The Mare

; heard: how often the usher had got news before this evening. Their pockets are filled first, and then they are brought in.
Function Visit(Int heard)
    Float began = Utility.GetCurrentRealTime()
    While (Usher.Heard == heard || !Usher.Settled) && Utility.GetCurrentRealTime() - began < 60.0
        Utility.Wait(0.5)
    EndWhile
    Say("settled," + (Usher.Settled as Int) + "," + (Utility.GetCurrentRealTime() - began))
    player.MoveTo(Inn)
    player.SetPosition(Spot[0], Spot[1], Spot[2])
    player.SetAngle(0.0, 0.0, Spot[3])
    Utility.Wait(12.0) ; Whoever is there looks for a seat
    Guests("payday")
EndFunction

; How many have coin for a mug, how many of those are here, and how many others are.
Function Guests(String name)
    Cell here = player.GetParentCell()
    Int price = Mug.GetValueInt()
    Int rich = 0
    Int there = 0
    Int others = 0
    Int i = 0
    While i < Many
        Actor who = Usher.People[i]
        Bool inside = !who.IsDisabled() && who.GetParentCell() == here
        If who.GetItemCount(Gold) >= price
            rich += 1
            If inside
                there += 1
            EndIf
        ElseIf inside
            others += 1
        EndIf
        i += 1
    EndWhile
    Say("guests," + name + "," + rich + "," + there + "," + others + "," + ((here == Inn.GetParentCell()) as Int))
    shots += 1
    Debug.TraceUser("SIRenewed", shots + "|picture|the Mare, " + name)
    Utility.Wait(1.0)
EndFunction

Function Say(String line)
    Debug.TraceUser("SIRenewed", "renew," + line)
EndFunction
