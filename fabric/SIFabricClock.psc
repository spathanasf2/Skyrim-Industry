Scriptname SIFabricClock extends Quest
{Works off the days of SIFabric in small parts and then shows the street its numbers. It is the only one who turns the days, wakes by itself every evening
and after a load, and never lets two callers turn them at once. Packages, shop prices and speech look only at the globals.}

SIFabric Property Books Auto
GlobalVariable[] Property Street Auto    ; for each number that the street uses one global
Int[] Property Shown Auto                ; and which number of the books (mSign) it is
GlobalVariable[] Property Roads Auto     ; for each road that the street uses one global: carts on the way
Int[] Property Ways Auto                 ; and which place of the books (mGoing) it is, one way. The other way follows from it
Bool Property Known = False Auto         ; Epoch is set
Int Property Epoch = 0 Auto              ; the day of the calendar on which the books had their day 0
Int Property Version = 0 Auto            ; the shape of the rows in this save. Raised with every step of Migrate()
Int Property Newest = 1 AutoReadOnly
Int Property Got Auto

Bool running = False
Int holder = 0                           ; the caller who turns the days now. A later one replaces him if he is dead
Int beat = 0                             ; grows while he lives

Event OnInit()
    Wake()
EndEvent

Event OnUpdateGameTime()
    Wake()
EndEvent

; Called by the alias of the player after every load as well.
Function Wake()
    RegisterForSingleUpdateGameTime(Next())
    If !Known
        Epoch = Today() - Books.sDays
        Known = True
    EndIf
    CatchUp()
EndFunction

; A day of the books ends at seven in the evening, when people go to the inn.
Int Function Today()
    Return (Utility.GetCurrentGameTime() + 0.2083) as Int
EndFunction

; Days that are missing in the books, a day that has begun and is not over counted in. The books themselves know both, so nothing is lost if
; whoever turns them stops in the middle.
Int Function Behind()
    Int n = Today() - Epoch - Books.sDays
    If Books.sPhase < 4
        n += 1
    EndIf
    Return n
EndFunction

; Hours until a little after the next evening at seven.
Float Function Next()
    Float now = Utility.GetCurrentGameTime() + 0.2083
    Return (((now as Int) + 1) as Float - now) * 24.0 + 0.05
EndFunction

; Only one at a time. Whoever comes second goes away: the first one looks at the calendar again before he stops. If he does not move for five
; seconds he is dead (an update of the script can do that), and the new one goes on where he stopped.
Function CatchUp()
    If running
        Int seen = beat
        Utility.WaitMenuMode(5.0)
        If !running || beat != seen
            Return
        EndIf
    EndIf
    running = True
    holder += 1
    Int me = holder
    Migrate()
    While holder == me && Behind() > 0
        Bool near = Behind() == 1
        If Books.sPhase == 4
            Books.Begin()
        EndIf
        While holder == me && Books.Part() > 0
            beat += 1
            If near    ; an ordinary evening has time. After a long absence there is none to lose
                Utility.Wait(0.001)
            EndIf
        EndWhile
    EndWhile
    If holder == me
        Show()
        running = False
    EndIf
EndFunction

; The street sees only the last day, never a film of the days between.
Function Show()
    Int[] signs = Books.mSign
    Int[] going = Books.mGoing
    Int i = Street.Length
    While i > 0
        i -= 1
        If Street[i].GetValueInt() != signs[Shown[i]]
            Street[i].SetValueInt(signs[Shown[i]])
        EndIf
    EndWhile
    i = Roads.Length
    While i > 0
        i -= 1
        Int back = Ways[i] % 16 * 16 + Ways[i] / 16
        Roads[i].SetValueInt(going[Ways[i]] + going[back])
    EndWhile
EndFunction

; Real boxes and pockets are filled from the books, and deeds go into them, only while no more than today is missing. Until then a room stays as it
; was and its boxes are shut.
Bool Function Open()
    Return Version == Newest && Behind() < 2
EndFunction

; A deed of the player goes through the books, never past them. -1: the books are not ready.
Function Steal(Int owner, Int coins)
    If Open()
        Got = Books.Loot(owner, coins)
    Else
        Got = -1
    EndIf
EndFunction

; What a newer version of this script has to change in an old save, one step after the other. Rows never change their length: later people and places
; have empty numbers from the first day on.
Function Migrate()
    If Version >= Newest
        Return
    EndIf
    Version = Newest
EndFunction
