Scriptname SIFabricClock extends Quest
{Works off the days of SIFabric in small parts and then shows the street its numbers. Nobody else turns the days. It wakes
by itself every evening and after a load, and never lets two callers turn them at once. Before an evening it asks the
street what has happened there. Everything else in the mod looks at the globals and rows of the evening before. The day of
the books is always the day of the calendar.}

SIFabric Property Books Auto
SIStreet Property Crier Auto
{Asks the other parts of the mod before an evening, and tells them that there are new numbers after it.}
GlobalVariable[] Property Street Auto
{One for each number that the street sees. A save keeps this row for ever, so more towns need a row of their own.}
Int[] Property Shown Auto
{And which number of the books (mSign) it is.}
GlobalVariable[] Property Roads Auto
{One for each road that the street sees: the carts on it.}
Int[] Property Ways Auto
{And which place of the books (mGoing) it is, one way. The other way follows from it.}

Int Property Longest = 91 AutoReadOnly
{Days. If more are missing, whole weeks of them never happen, or the game would reckon for the better part of an hour.}
Int Property Purse Auto
{All coin of the land with which a new game begins. Says whether the books come from an older plugin. A save keeps it, so a
later release that has to know the same needs another name for it.}
Int Property Newest = 2 AutoReadOnly
Int Property Version = 0 Auto Hidden
{The shape of the rows in this save. Raised with every step of Migrate().}
Int Property Renewed = 0 Auto Hidden
{How often old rows were brought up to date, for tests. Never more than once.}
Bool Property Known = False Auto Hidden
{The land has joined this game.}
Int Property Joined = -1 Auto Hidden
{The day of the calendar on which it did, a Sundas.}
Int Property Skipped = 0 Auto Hidden
{Days that never happened, for tests. Less than nothing if somebody has turned the calendar back.}
Int Property Got Auto Hidden

Bool running = False
Int holder = 0 ; The caller who turns the days now. A later one takes their place if they are dead
Int beat = 0 ; Grows while they live
Bool renewing = False ; Somebody has sent the books to bring their rows up to date

Event OnInit()
    Wake()
EndEvent

Event OnUpdateGameTime()
    Wake()
EndEvent

; An evening came while the street was told of the one before.
Event OnUpdate()
    Wake()
EndEvent

; SIFabricPlayer calls it after every load as well.
Function Wake()
    RegisterForSingleUpdateGameTime(Next())
    CatchUp()
EndFunction

; A day of the books ends at seven in the evening, when people go to the inn.
Int Function Today()
    Return (Utility.GetCurrentGameTime() + 0.2083) as Int
EndFunction

; Hours until twelve minutes after the next evening at seven. By then the bank and the smithy have done what they do at
; seven.
Float Function Next()
    Float now = Utility.GetCurrentGameTime() + 0.2083
    Return (((now as Int) + 1) as Float - now) * 24.0 + 0.2
EndFunction

; Days that are missing in the books, with the one that has begun and is not over. The books themselves know both, so
; nothing is lost if whoever turns them stops in the middle. A day has the phases 0 to 3, then 5, its evening, and 4 when it
; is over.
Int Function Behind()
    Int n = Today() - Books.sDays
    If Books.sPhase != 4
        n += 1
    EndIf
    Return n
EndFunction

; Whether there is something to do. A day that has begun is always finished. If the books are one day ahead, somebody has
; only set the hour back over seven in the evening. Then they wait for the calendar, or everybody would live that day
; twice, with a second payday.
Bool Function Due()
    Int n = Behind()
    Return Books.sPhase != 4 || n > 0 || n < -1
EndFunction

; Only one at a time. Whoever comes second goes away, because the first one looks at the calendar again before they stop.
; If the first one does not move for five seconds, they are dead or stand still in a menu, and the new one goes on where
; they stopped. These are fifty looks, not one, or somebody who opens the menu of the game would make everybody look dead.
; After an update the new one always takes over: a save can hold somebody in the middle of a day with the old
; instructions, who would go on before Migrate() has seen the rows.
Function CatchUp()
    Int seen = beat
    Int looks = 50
    While running && looks > 0 && Version == Newest
        Utility.WaitMenuMode(0.1)
        looks -= 1
        If !running || beat != seen
            Return
        EndIf
    EndWhile
    Bool other = running
    running = True
    holder += 1
    Int me = holder
    looks = 20
    While other && Version < Newest && looks > 0 && Books.sPhase == 4
        ; The old instructions stop at their next step, because they have lost their place. Only if they are taking everybody
        ; to another day, as on the first one of a land, they go on to the end of that. No row may be read before. That
        ; happens between two days alone
        seen = beat
        Utility.WaitMenuMode(0.1)
        looks -= 1
        If beat != seen
            looks = 20
        EndIf
    EndWhile
    Migrate()
    If !Known && holder == me
        Join()
    EndIf
    Bool asked = False
    While holder == me && Due()
        If !asked && Books.sPhase == 4 && Behind() > 0 && Crier
            ; What has happened in the street belongs into the first evening that is missing, and before any date is moved. In
            ; the others nobody was there. It takes two seconds at most, less than a second caller waits
            asked = True
            beat += 1
            Crier.Before()
            beat += 1
        EndIf
        If Books.sPhase == 4 && holder == me
            Skip()
        EndIf
        Bool near = Behind() < 2
        If Books.sPhase == 4 && Behind() > 0 && holder == me ; In a menu somebody else may have taken over meanwhile
            Books.Begin()
        EndIf
        While holder == me && Books.Part() > 0
            beat += 1
            ; Whoever asks the books for something waits outside while this script or another one is in there, and Skyrim
            ; looks only once in each picture whether the door is open. Without a pause here somebody stood outside for five
            ; seconds of a long absence. An ordinary evening stands still while a window is open. An absence goes on
            If near
                Utility.Wait(0.001)
            Else
                Utility.WaitMenuMode(0.001)
            EndIf
        EndWhile
    EndWhile
    If holder == me
        Show()
        running = False
        RegisterForSingleUpdateGameTime(Next()) ; Again, because the hour may have jumped since Wake() has read it
        If Behind() > 0
            RegisterForSingleUpdate(1.0)
        EndIf
    EndIf
EndFunction

; The land of the plugin stands on Sundas, 17 Last Seed. In a game that has gone on it is taken to the last Sundas before
; today. So its months, its winters and its paydays are those of the calendar. The days since then are worked off like any
; others. And it gets a luck of its own, or every player would see the same first weeks.
Function Join()
    Joined = Today() - Today() % 7
    Move(Joined - Books.sDays)
    Books.sSeed = Utility.RandomInt(1, 1000000)
    Known = True
EndFunction

; After a very long absence whole weeks never happen. After somebody has turned the calendar back by days, the land would
; stand still until that day is reached again, so it goes back as well. Only between two days.
Function Skip()
    Int n = Today() - Books.sDays
    If n > Longest
        n = (n - Longest + 6) / 7 * 7
    ElseIf n >= -1
        n = 0
    EndIf
    If n != 0
        Move(n)
        Skipped += n
    EndIf
EndFunction

; The same people on another day, with every date that they remember.
Function Move(Int days)
    If days == 0
        Return
    EndIf
    Later(Books.mSeen, days, False)
    Later(Books.mAway, days, False)
    Later(Books.mShame, days, False)
    Later(Books.mCoat, days, False)
    Later(Books.mArmed, days, False)
    Later(Books.mNeat, days, False)
    Later(Books.mWhen, days, False)
    Later(Books.mUntil, days, False)
    Later(Books.mShut, days, False)
    Later(Books.mOwing, days, False)
    Later(Books.mPatrol, days, False)
    Later(Books.mPayon, days, False)
    Later(Books.mEta, days, True)
    Books.sDays = Books.sDays + days
EndFunction

; road: the days on which carts arrive. Nothing stands for a cart that is at home.
Function Later(Int[] row, Int days, Bool road)
    Int i = row.Length
    While i > 0
        i -= 1
        If !road
            row[i] = row[i] + days
        ElseIf row[i] + days > 0 && row[i] != 0
            row[i] = row[i] + days
        ElseIf row[i] != 0
            row[i] = 1
        EndIf
    EndWhile
    beat += 1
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
    If Crier
        Crier.News()
    EndIf
EndFunction

; Real boxes and pockets are filled from the books, and deeds go into them, only while no more than today is missing.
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

; What a newer version of this script has to change in an old save, one step after the other. Rows never change their
; length: later people and places have empty numbers from the first day on. A step that changes rows belongs into a
; function of SIFabric, which then waits until nobody else is in there.
; Two callers can be here at once, because the books take half a second for it. The later one waits for the earlier one.
Function Migrate()
    Int looks = 100
    While renewing && looks > 0 ; Ten seconds without an end: that caller will not come back
        Utility.WaitMenuMode(0.1)
        looks -= 1
    EndWhile
    If Version >= Newest
        Return
    EndIf
    renewing = True ; Before the first question to the books, which opens this script to others
    ; 2: paydays that masters choose, evenings from the purse, beds with a price. The save has the old rows and gets the new
    ; ones as the plugin has them, for a land that is not this one. A save from the first moment of its land has no version
    ; yet, but the coin of an older land
    If Version == 1 || Purse > 0 && Old()
        Renewed += 1
        Books.Renew()
    EndIf
    Version = Newest
    renewing = False
EndFunction

; Not the land that this plugin begins with, though nobody has lived in it yet.
Bool Function Old()
    Int[] coin = Books.mCoin
    Int n = 0
    Int i = coin.Length
    While i > 0
        i -= 1
        n += coin[i]
    EndWhile
    Return n != Purse
EndFunction
