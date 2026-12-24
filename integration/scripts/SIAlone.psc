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
