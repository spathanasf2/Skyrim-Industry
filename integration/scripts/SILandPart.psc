Scriptname SILandPart extends SIPart
{A part of the street for tests, not of the mod. It has dropped gold on the market of Whiterun, and how long it takes to
say so is up to the test.}

SIFabric Property Books Auto
Int Property Fresh Auto
{Coins that the books do not know yet}
Float Property Slow Auto
{Seconds until it answers}
Int Property Asked Auto
Int Property Answers Auto
Int Property Told Auto
Int Property Day Auto
{The day of the books when it was asked last.}

Int Function Before()
    Asked += 1
    Day = Books.sDays
    If Slow > 0.0
        Utility.Wait(Slow)
    EndIf
    Int n = Fresh
    Fresh = 0
    Int[] coin = Books.mCoin
    coin[510] = coin[510] + n
    Int got = Books.Drop(0, n)
    coin[510] = coin[510] - (n - got)
    Fresh = Fresh + n - got
    Answers += 1
    Return got
EndFunction

Function News()
    Told += 1
EndFunction
