Scriptname SIPockets extends SIPart
{Who the guests of the Bannered Mare are, and what they have in their pockets.

Each of the nineteen faces stands for homes of Whiterun, and for the same ones as long as these live there. Everybody who
works at a farm with a pay line has a face alone, so whoever knows a face can see who was not paid. The other homes share
the faces that are left.

After every evening a pocket gets the coin that the books say those homes leave at the inn tonight. That coin decides who
goes there and for how long: the packages only ask whether it buys a mug. With each full hour a mug is paid into the till.
The books have given it to the innkeeper at seven already, so the coin in pockets and till is a picture of theirs, and it
goes round between the two. Only what the player takes out or puts in changes the books, before the next evening.}

SIFabric Property Books Auto
SIUsher Property Usher Auto
MiscObject Property Gold Auto
GlobalVariable Property Mug Auto
{The price of a mug. The packages for the evening compare the coin in a pocket with it.}
GlobalVariable Property Seats Auto
{How many homes sit at the inn tonight, as the land shows it.}
ObjectReference Property Till Auto
{Out of reach.}
Int[] Property Lines Auto
{The farms with a pay line. The hands of the first one get their faces first.}
Int[] Property Hands Auto
{The faces that are meant for them.}
Int[] Property Ranks Auto
{Up to the last release each came as soon as so many homes sat there.}
Int[] Property Face Auto
{For each home of the land, from the first one on, who stands for it. -1: nobody, because it is in another town.}
Int[] Property Alone Auto
{For each face the home that has it alone, or -1. Counted like the row above.}

Int Property Home0 = 224 AutoReadOnly Hidden
{The number of the first home in the books.}
Int Property First = 21 AutoReadOnly Hidden
{The hour with which the first mug is empty.}
Int Property Shown = -1 Auto Hidden
{The day whose evening is in the pockets.}
Int Property Ready = -1 Auto Hidden
{The same, once all of them are filled.}
Int Property Hour = 0 Auto Hidden
{The last full hour of that evening after which somebody has looked. It goes on to 24.}
Bool Property Told = False Auto Hidden
{The player has been at one of the pockets, and the books do not know it yet.}

; The answer of Muster()
Actor[] Property Crew Auto Hidden
Int[] Property Due Auto Hidden

SIGuest Function Guest(Int i)
    Return GetAlias(i) as SIGuest
EndFunction

; Out of the till, so that the same coin goes round. What is not there yet is made.
Function Give(Actor who, Int coins)
    Int lacks = coins - Till.GetItemCount(Gold)
    If lacks > 0
        Till.AddItem(Gold, lacks, True)
    EndIf
    Till.RemoveItem(Gold, coins, True, who)
EndFunction

; --- The evening

; SIUsher calls it when the land has news, before it asks anybody what they want. If somebody has been cut off in here, as by
; an update, the next one does it all again.
Function Fill()
    Int today = Books.sDays
    If Books.sPhase != 4 || Ready == today
        Return
    EndIf
    Bool early = Ready < 0 ; The first evening of all in this save
    Shown = today
    Hour = 24 ; Nobody drinks before all pockets are filled
    Know()
    Int[] tonight = Books.mTonight
    Int[] purse = new Int[32]
    Int all = 0
    Int i = Face.Length
    While i > 0
        i -= 1
        If Face[i] >= 0 && tonight[Home0 + i] > 0
            purse[Face[i]] = purse[Face[i]] + tonight[Home0 + i]
            all += 1
        EndIf
    EndWhile
    Int price = Price()
    If early && all == 0
        ; A save of an older release. The books have not said yet who goes out, but people sit there. They stay tonight
        i = Ranks.Length
        While i > 0
            i -= 1
            If Ranks[i] <= Seats.GetValueInt()
                purse[i] = price * 4
            EndIf
        EndWhile
    EndIf
    i = Alone.Length
    While i > 0 ; Some have paid less, because they drank elsewhere in town. For them this has to buy a mug as well
        i -= 1
        If purse[i] > 0 && purse[i] < price
            price = purse[i]
        EndIf
    EndWhile
    Mug.SetValueInt(price)
    i = Alone.Length
    While i > 0
        i -= 1
        Guest(i).Fill(purse[i], today)
    EndWhile
    If Shown == today
        Hour = First - 1
        Ready = today
    EndIf
EndFunction

; Somebody else has the place of a dead guest, with the same homes and an empty pocket. If the evening is not over, they go
; out like others.
Function Born(Int f)
    Int coins = 0
    If Hour < 24 && Shown == Books.sDays
        Int[] tonight = Books.mTonight
        Int i = Next(f, -1)
        While i >= 0
            coins += tonight[Home0 + i]
            i = Next(f, i)
        EndWhile
    EndIf
    Guest(f).Born()
    Guest(f).Fill(coins, Shown)
EndFunction

; Of one mug at the inn, in whole coins. The books count in tens.
Int Function Price()
    Int f = Books.mHost[0]
    Int ten = 0
    If f >= 0
        ten = Books.mAsk[f]
    EndIf
    If ten < 10
        Return 1
    EndIf
    Return ten / 10
EndFunction

; Every full hour since the last look costs a mug. unseen: hours have gone by at once, so all of them were at the inn.
; Returns how many have to go home for it. Meanwhile somebody else can fill the pockets for the next evening, so each
; guest hears for which one this is.
Int Function Drink(Bool unseen)
    Int dry = 0
    Int today = Shown
    While Hour < Now() && Hour < 24 && Shown == today ; In this order, because the question for the time opens the script
        Hour += 1
        Int left = 25 - Hour
        Int i = Alone.Length
        While i > 0
            i -= 1
            If Guest(i).Drink(today, left, Mug.GetValueInt(), unseen || Usher.Inside(i))
                dry += 1
            EndIf
        EndWhile
    EndWhile
    Return dry
EndFunction

; The hour, counted from the midnight before that evening. The evening of day 1 lies in the night to the first midnight.
Int Function Now()
    Return ((Utility.GetCurrentGameTime() - Shown + 1.0) * 24.0) as Int
EndFunction

; --- Faces

; Whoever has left the town gives up their face, new hands get one of their own, and new homes join those that share.
Function Know()
    Int[] town = Books.mTown
    Int[] many = new Int[32] ; Homes of each face
    Int i = 0
    While i < Face.Length
        If Face[i] >= 0 && town[Home0 + i] != 0
            If Alone[Face[i]] == i
                Alone[Face[i]] = -1
            EndIf
            Face[i] = -1
        EndIf
        i += 1
    EndWhile
    Int k = 0
    While k < Lines.Length
        Int[] boss = Books.mBoss
        Int home = boss.Find(Lines[k], Home0)
        While home >= 0 && home - Home0 < Face.Length
            If Works(home, Lines[k]) && town[home] == 0
                Introduce(home - Home0, Lines[k])
            EndIf
            home = boss.Find(Lines[k], home + 1)
        EndWhile
        k += 1
    EndWhile
    i = 0
    While i < Face.Length
        If Face[i] >= 0
            many[Face[i]] = many[Face[i]] + 1
        EndIf
        i += 1
    EndWhile
    i = 0
    While i < Face.Length
        If Face[i] < 0 && town[Home0 + i] == 0
            Int best = -1
            Int f = 0
            While f < Alone.Length
                If Alone[f] < 0 && (best < 0 || many[f] < many[best])
                    best = f
                EndIf
                f += 1
            EndWhile
            Face[i] = best
            many[best] = many[best] + 1
        EndIf
        i += 1
    EndWhile
EndFunction

; Whether this home stands in the line of that farm. Its master does not, who is there in the person of whoever pays.
Bool Function Works(Int home, Int farm)
    Return home >= 0 && Books.mBoss[home] == farm && Books.mOwner[farm] != home
EndFunction

; A hand gets a face alone. If all are taken, that of somebody who works at none of these farms any more. Otherwise two
; who work together share one.
Function Introduce(Int i, Int farm)
    If Face[i] >= 0 && Alone[Face[i]] == i
        Return
    EndIf
    Int found = -1
    Int friend = -1
    Int fewest = 0
    Int k = Hands.Length
    While k > 0
        k -= 1
        Int f = Hands[k]
        Int home = Home0 + Alone[f]
        If Alone[f] < 0
            found = f ; The first one at last
        ElseIf Works(home, farm)
            Int homes = Homes(f)
            If Face[i] == f ; They share one already, and keep it unless there is a free one
                homes = 0
            EndIf
            If friend < 0 || homes < fewest
                friend = f
                fewest = homes
            EndIf
        ElseIf found < 0 && !AtALine(home)
            found = f
        EndIf
    EndWhile
    If found < 0
        If friend >= 0
            Face[i] = friend
        EndIf
        Return
    EndIf
    k = Face.Length
    While k > 0 ; Those who had it find another one
        k -= 1
        If Face[k] == found
            Face[k] = -1
        EndIf
    EndWhile
    Alone[found] = i
    Face[i] = found
EndFunction

Int Function Homes(Int f)
    Int n = 0
    Int i = Next(f, -1)
    While i >= 0
        n += 1
        i = Next(f, i)
    EndWhile
    Return n
EndFunction

Bool Function AtALine(Int home)
    Int k = Lines.Length
    While k > 0
        k -= 1
        If Works(home, Lines[k])
            Return True
        EndIf
    EndWhile
    Return False
EndFunction

; --- Payday

; Who comes for their pay at this farm, each once, and how much their homes have to get. The answer stands in Crew and Due.
Int Function Muster(Int farm)
    Crew = new Actor[16]
    Due = new Int[16]
    Actor[] people = Usher.People
    Int[] boss = Books.mBoss
    Int many = 0
    Int home = boss.Find(farm, Home0)
    While home >= 0 && home - Home0 < Face.Length
        Int f = Face[home - Home0]
        If f >= 0 && Works(home, farm)
            Int k = Crew.Find(people[f])
            If k < 0 && many < 16 && !people[f].IsDead()
                k = many
                Crew[k] = people[f]
                many += 1
            EndIf
            If k >= 0
                Due[k] = Due[k] + Books.Pay_due(home)
            EndIf
        EndIf
        home = boss.Find(farm, home + 1)
    EndWhile
    Return many
EndFunction

; So many coins of the bag are in the pocket of that person now. Returns how many the books have written down.
Int Function Handed(Int farm, Actor who, Int coins)
    Int f = Usher.People.Find(who)
    Int[] boss = Books.mBoss
    Int home = boss.Find(farm, Home0)
    Int got = 0
    While home >= 0 && home - Home0 < Face.Length && got < coins
        If Face[home - Home0] == f && Works(home, farm)
            Int part = SIGuest.Least(Books.Pay_due(home), coins - got)
            If part > 0
                got += Books.Handed(home, part)
            EndIf
        EndIf
        home = boss.Find(farm, home + 1)
    EndWhile
    Return got
EndFunction

; --- The books

; What went from the pockets to the player and back. It goes to those homes and comes from them. First the innkeeper gives
; back what never came, because the books have it with him. Each note is taken away before the deed. What the player has
; slipped to somebody and taken back on the same day was neither a gift nor a theft.
Int Function Before()
    If !Told
        Return 0
    EndIf
    Told = False
    Int moved = 0
    Int f = Alone.Length
    While f > 0
        f -= 1
        SIGuest one = Guest(f)
        Int slipped = one.Slipped
        one.Slipped = one.Slipped - slipped
        Int stolen = one.Stolen
        one.Stolen = one.Stolen - stolen
        Int back = SIGuest.Least(slipped, stolen)
        slipped -= back
        stolen -= back
        moved += back + back ; There and back
        If slipped > 0
            Int got = Gift(f, slipped)
            moved += got
            one.Slipped = one.Slipped + slipped - got
        EndIf
        Int drunk = one.Drunk
        one.Drunk = one.Drunk - drunk
        If drunk > 0
            moved += Settle(f, drunk, True)
        EndIf
        Int short = one.Short
        one.Short = one.Short - short
        If short > 0
            Settle(f, short, False)
        EndIf
        If stolen > 0
            Int lost = Loot(f, stolen)
            moved += lost
            one.Stolen = one.Stolen + stolen - lost ; The books have less there now. The rest follows on another evening
        EndIf
        Told = Told || one.Slipped > 0 || one.Stolen > 0
    EndWhile
    Return moved
EndFunction

; The next home for which a face stands, after this one. -1: there is no other. Counted from the first home on.
Int Function Next(Int f, Int i)
    If i + 1 >= Face.Length ; Find() must not begin behind the end
        Return -1
    EndIf
    Return Face.Find(f, i + 1)
EndFunction

; The player has given a guest something. The books have none of the player's coin, so it comes in for the deed.
Int Function Gift(Int f, Int coins)
    Int i = Next(f, -1)
    If i < 0
        Return 0
    EndIf
    Int[] coin = Books.mCoin
    coin[510] = coin[510] + coins
    Int got = Books.Gift(Home0 + i, coins)
    coin[510] = coin[510] - (coins - got)
    Return got
EndFunction

; Between these homes and the inn. to: they have drunk coin of which the books did not know. Otherwise the innkeeper has not
; seen what they were going to drink, and it goes back to those who had set out.
Int Function Settle(Int f, Int coins, Bool to)
    Int host = Books.mHost[0]
    Int[] tonight = Books.mTonight
    Int left = coins
    Int i = Next(f, -1)
    While host >= 0 && i >= 0 && left > 0
        Int other = Next(f, i)
        If to
            left -= Books.Pay(Home0 + i, host, left)
        ElseIf other < 0 ; The last one takes the rest
            left -= Books.Pay(host, Home0 + i, left)
        ElseIf tonight[Home0 + i] > 0
            left -= Books.Pay(host, Home0 + i, SIGuest.Least(left, tonight[Home0 + i]))
        EndIf
        i = other
    EndWhile
    Return coins - left
EndFunction

; The player has robbed a guest. However much that was, it was one theft, so no robber's sack counts here. It was the coin of
; those who are out with it tonight. Only what they do not have comes from the others for whom this face stands.
Int Function Loot(Int f, Int coins)
    Int[] coin = Books.mCoin
    Int[] tonight = Books.mTonight
    Int left = coins
    Int out = 1
    While out >= 0
        Int i = Next(f, -1)
        While i >= 0 && left > 0
            If (tonight[Home0 + i] > 0) == (out == 1)
                Int got = Books.Take(Home0 + i, left)
                coin[510] = coin[510] - got
                left -= got
            EndIf
            i = Next(f, i)
        EndWhile
        out -= 1
    EndWhile
    Return coins - left
EndFunction
