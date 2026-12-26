Scriptname SIGone extends Quest
{The mod has been switched off in a week in which swords were dear. What becomes of that save? Not part of the mod.

Like SITakenOver it begins twice: in a new game, whose save is replaced before the player dies, and in the old one.}

MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto
GlobalVariable Property DaysPassed Auto
Int[] Property Wall Auto
{Numbers of the stock weapons that the mod puts away in such weeks, one after the other.}

Bool started = False

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(4.0)
    EndIf
EndEvent

Function Say(String name, String values)
    Debug.TraceUser("SIGone", "gone," + name + "," + values)
EndFunction

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog("SIGone")
    Say("begin", DaysPassed.GetValue())
    If DaysPassed.GetValue() >= 3.0 ; The old game has been played for weeks
        Watch()
    Else ; Nothing should come back from this but the old save
        Say("not_replaced", SIAlone.Survive("SIGone") as Int)
    EndIf
    Say("done", 1)
    Debug.CloseUserLog("SIGone")
    Utility.WaitMenuMode(2.0)
    Debug.QuitGame()
EndEvent

Function Watch()
    Actor player = Game.GetPlayer()
    Say("mod", (Game.GetFormFromFile(0x800, "SkyrimIndustry.esp") != None) as Int)
    WorldSpace land = player.GetWorldSpace()
    Int number = 0
    If land
        number = land.GetFormID()
    EndIf
    Say("where", number + "," + player.GetPositionX() + "," + player.GetPositionY() + "," + player.GetPositionZ())
    Say("purse", player.GetItemCount(Gold))
    Debug.TraceUser("SIGone", "1|picture|where the player wakes up without the mod")
    Utility.Wait(2.0)
    Hidden("hidden")
    GameHour.SetValue(GameHour.GetValue() + 24.0) ; The world goes on
    Utility.Wait(4.0)
    Hidden("later")
    player.SetPosition(24850.0, -5830.0, -3004.5)
    player.SetAngle(0.0, 0.0, 325.0)
    Utility.Wait(4.0)
    Debug.TraceUser("SIGone", "2|picture|the arch without the mod")
    Utility.Wait(2.0)
    ; What the guide tells a player to do in the console
    Int i = 0
    While i < Wall.Length
        (Game.GetForm(Wall[i]) as ObjectReference).Enable()
        i += 1
    EndWhile
    Utility.Wait(1.0)
    Hidden("enabled")
    Game.RequestSave()
    Utility.Wait(8.0)
EndFunction

; Which of the weapons nobody can see.
Function Hidden(String name)
    String row = ""
    Int i = 0
    While i < Wall.Length
        row += "," + ((Game.GetForm(Wall[i]) as ObjectReference).IsDisabled() as Int)
        i += 1
    EndWhile
    Say(name, i + row)
EndFunction
