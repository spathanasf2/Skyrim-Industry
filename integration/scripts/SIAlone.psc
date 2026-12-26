Scriptname SIAlone Hidden
{For tests that run with nobody at the keyboard. Not part of the mod.}

; Survival Mode asks whether to begin as soon as a new player stands outdoors. The game
; would wait for an answer for ever, so mark the question as asked.
Function Settle() Global
    GlobalVariable asked = Game.GetFormFromFile(0x8DF, "ccqdrsse001-survivalmode.esl") as GlobalVariable
    If asked
        asked.SetValue(1.0)
    EndIf
EndFunction

; How a test loads its own save. It saves, goes on for a while and lets the player die. Skyrim
; then loads the save that it made last, and the script that was waiting in it goes on again.
; savedAt is the real time just before the save was asked for. The first life looks at the
; clock eight seconds later, the second one after a death and a loading screen.
Bool Function SecondLife(Float savedAt) Global
    Float since = Utility.GetCurrentRealTime() - savedAt
    Return since < 7.0 || since > 12.0
EndFunction

; Close every log first, so that the runner can read it to its end.
Function Die() Global
    Utility.Wait(1.0)
    Debug.SetGodMode(False) ; Or he may not die
    Game.GetPlayer().Kill()
    Utility.Wait(60.0) ; Only a game that loads nothing gets past this
EndFunction

; For a test that goes on in its own save, or in another one that the runner has put in the place of the first.
; Saves, lets the player die and is True in the life after that. False if nothing was loaded.
Bool Function Survive(String log) Global
    Float savedAt = Utility.GetCurrentRealTime()
    Game.RequestSave()
    Utility.Wait(8.0)
    Bool loaded = SecondLife(savedAt)
    If !loaded
        Debug.CloseUserLog(log)
        Die()
    EndIf
    Debug.OpenUserLog(log)
    Return loaded
EndFunction
