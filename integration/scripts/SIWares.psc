Scriptname SIWares extends Quest
{Bread, ale, mead and iron in the ordinary shops, at what people pay for them in that town.

The land gives three numbers for each town. No script can change what a thing is worth, so what lies for sale is a copy
of ours with another value, and only while the player talks to the merchant. Whoever buys one gets the ordinary thing at
once. The same number says how many lie there, because what is dear is scarce, but never more than the books have.

A merchant asks one price for one thing. So everything else that the window would offer is put away or goes to the rest:
the bottle in the merchant's own pocket, and what the player has just sold.

Whatever goes over these counters goes through the books of the land. What the player pays leaves the chest at once and
waits in a row of ours. Before the next evening it is in the till of the place that has sold: the fullest barn or cellar
of that town, or the smith who deals with the player. What the merchant pays for bread, ale and iron comes back into the
chest at once, because that till pays for it, and no more than it can spare. So the merchant's own gold, which the stock
game brings every two days, stays as it is and pays for everything else.

Each kind of thing has one script. Swords, and ingots in Whiterun, belong to SIShops.}

SIFabric Property Books Auto
{Asked only with the news of an evening and before the next one: what lies behind our counters, and where the deals go.}
SIShops Property Shops Auto
GlobalVariable[] Property Land Auto
{Bread, ale and iron of Whiterun, then of Riften, as the land writes them every evening.}
Int[] Property Middle Auto Hidden
{Of the first land. An old save keeps its numbers for ever, so those of the next land have a new name.}
Int[] Property Normal Auto
{What each of the three is in the long run. That counts as the ordinary price. If it changes, it needs a new name.}
FormList Property Goods Auto
{What the player really gets: bread, ale, mead, an iron ingot.}
Int[] Property Sorts Auto
{Which of the three numbers each good follows. As long as there are goods.}
FormList Property Plain Auto
{All ordinary things of these kinds. There are two sorts of bread.}
Int[] Property Kinds Auto
{Which good each of them is.}
FormList Property Copies Auto
{All copies, good by good, the cheapest first.}
Int[] Property Percents Auto
{How dear each of them is, in percent of the ordinary value.}
Int[] Property Worths Auto
{And what one of it is worth.}
Int[] Property Worth Auto
{What an ordinary piece of each good is worth.}
Int[] Property First Auto
{Where the copies of each good begin, and at last the end of the list.}
MiscObject Property Gold Auto
Int[] Property Places Auto
{The number of each town in the books.}
Int[] Property Stuff Auto
{Which good of the books each of the three is.}
Int[] Property Pieces Auto
{And how many pieces of it one of ours is. An ingot is two pieces of ore.}
Int[] Property Ore Auto
{How much ore one piece of each good in the books needs.}
MiscObject Property Mark Auto
{Lies unseen in a chest that has been looked after. The refill takes it away. It is not playable.}
ObjectReference Property Desk Auto
{Out of reach. What is taken from the player is counted here, and what the merchant carries waits here for the end of
the talk.}
ObjectReference[] Property Tables Auto
{Markers. The loaves, bottles and ingots that stand about in a shop come and go with them.}
Cell[] Property TableRooms Auto
Int[] Property TableTowns Auto
Int[] Property TableSorts Auto
Int[] Property TableBare Auto
{From how many percent on that table is bare.}

; Pieces that the player has ever bought, town by town: bread, ale, iron
Int[] Property Dealt Auto Hidden

; What the books have not heard of yet, in the same order: pieces that went to the player and the coin for them, pieces
; that came and the coin for those. Pieces are those of the books. Sometimes a place owes some of it for a day longer
Int[] Property Went Auto Hidden
Int[] Property Paid Auto Hidden
Int[] Property Came Auto Hidden
Int[] Property Got Auto Hidden

; What the books say about the place behind the counter, less all that they have not heard of: pieces that lie there,
; pieces that it still takes, and coin that it can spare
Int[] Property Lying Auto Hidden
Int[] Property Room Auto Hidden
Int[] Property Till Auto Hidden
Bool Property Known = False Auto Hidden
Int Property Plenty = 1000000 AutoReadOnly Hidden
{Where nothing limits a deal.}

; The day of the land that the last news was about. Before the first news every shop is as in the stock game
Bool told = False
Int today = 0

; One talk at a time. beat shows that its thread is alive
Bool attending = False
SIWaresKeeper next
Int beat = 0
Actor guest ; Whose own goods wait on the desk,
SIWaresKeeper owner ; and what we know about their pocket

; The shelf in hand, from the first word of a talk to its end, whatever the land does meanwhile
ObjectReference chest
FormList sold ; What the player can sell here
Int[] usual
Int[] left
Form[] copy
Int town
Int day
Bool fresh
Int deals = 0 ; So many of the goods this counter takes, and what one of each is worth here today
Int[] value
Int purse = 0 ; The player's gold at the last look,
Int bag = 0 ; and what the merchant carried beside the chest

; Why a deal has not become what the window said
Bool poor
Bool full
Bool cheap

; --- The books

; For SIStreet, before the land reckons an evening. What the player has bought and sold since the last one goes into the
; books here and nowhere else. Returns how many pieces and coins that were.
Int Function Before()
    Int moved = 0
    If Went && Books.mCoin
        Int row = 0
        While row < 6
            If Books.sPhase == 4 ; Else this has taken too long, and the rest waits for the next evening
                moved += Hand(row)
            EndIf
            row += 1
        EndWhile
    EndIf
    Return moved
EndFunction

; The note is taken away first, so nothing is told twice, not even by two who ask at once. What the books do not take goes
; back. What was bought and sold back on the same day has never left the counter. Its coin has.
Int Function Hand(Int row)
    Int[] coin = Books.mCoin
    Int place = Places[row / 3]
    Int good = Stuff[row % 3]
    Int n = Went[row] - Came[row]
    Int cost = Most(Paid[row], 0) ; See Square()
    Int due = Got[row]
    Went[row] = 0
    Came[row] = 0
    Paid[row] = Paid[row] - cost
    Got[row] = 0
    Int moved = cost + due
    If n > 0 || cost > 0
        Int want = Most(n, 0)
        moved += want
        coin[510] = coin[510] + cost
        want -= Books.Bought(place, good, want, cost)
        Went[row] = Went[row] + want ; It was there in the morning. The place still owes it
    EndIf
    If n < 0 || due > 0
        Int brought = Most(0 - n, 0)
        moved += brought
        If Books.Counter(place, good, 1) < 0
            Came[row] = Came[row] + brought ; Nobody deals in it now
        Else
            Int given = Books.Sold(place, good, brought, due)
            coin[510] = coin[510] - given ; The player has it already
            due -= given
        EndIf
        Got[row] = Got[row] + due
    EndIf
    Return moved
EndFunction

; What the books know about the places behind our counters. Only between two evenings. Before that nothing limits a deal.
Function Ask()
    Int row = 0
    If !Went
        Paid = new Int[6]
        Came = new Int[6]
        Got = new Int[6]
        Lying = new Int[6]
        Room = new Int[6]
        Till = new Int[6]
        Went = new Int[6]
        While row < 6
            Lying[row] = Plenty
            Room[row] = Plenty
            Till[row] = Plenty
            row += 1
        EndWhile
    EndIf
    Int[] coin = Books.mCoin
    If !coin || Books.sPhase != 4
        Return
    EndIf
    Int[] counted = Books.mLaid
    Int[] hands = Books.mHands
    Int[] wage = Books.mWage
    Int[] makes = Books.mGood
    Int[] stock = Books.mStock
    Int[] heap = Books.mIn1
    row = 0
    While row < 6
        Int place = Places[row / 3]
        Int good = Stuff[row % 3]
        Bool iron = row % 3 == 2
        Int buyer = Books.Counter(place, good, 1)
        Int seller = buyer ; Behind the counter of a smith stands one smith, whichever way the ore goes
        If !iron
            seller = Books.Counter(place, good, 0)
        EndIf
        Int lies = 0
        If seller >= 0
            If makes[seller] == good
                lies = stock[seller]
            Else
                lies = heap[seller]
            EndIf
        EndIf
        Int takes = Plenty
        Int spare = 0
        If buyer >= 0
            ; Never the wages of a week, or the player's own trade would leave the hands unpaid
            spare = Most(coin[buyer] - Most(counted[buyer], hands[buyer] * wage[buyer]), 0)
            If iron && Ore[makes[buyer]] > 0
                takes = Need(buyer, place) - heap[buyer]
            EndIf
        EndIf
        Lying[row] = lies - Went[row] + Came[row]
        Room[row] = takes + Went[row] - Came[row]
        Till[row] = spare - Got[row]
        row += 1
    EndWhile
    Known = True
EndFunction

; The ore that the hands of a smithy work up in three weeks. More of it no smith lays in, however cheap it is.
Int Function Need(Int smith, Int place)
    Int[] makes = Books.mGood
    Int[] kind = Books.mKind
    Int[] hands = Books.mHands
    Int each = Books.Yields(smith, kind[smith], makes[smith], place, 0)
    Return (Most(hands[smith], 1) * each * 21 / 1000 + 1) * Ore[makes[smith]]
EndFunction

Int Function Most(Int a, Int b)
    If a > b
        Return a
    EndIf
    Return b
EndFunction

Int Function Between(Int n, Int low, Int high)
    If n > high
        n = high
    EndIf
    If n < low
        n = low
    EndIf
    Return n
EndFunction

; --- The shops

; Called by the land after every evening, every absence and every load. It must not wait for us
Function News()
    RegisterForSingleUpdate(0.2)
EndFunction

Event OnUpdate()
    today = Books.sDays
    told = True
    Ask()
    Shops.LandMiddle = Normal[2] ; First, because it is a divisor
    Shops.LandIron = Land[2]
    Dress()
EndEvent

Event OnUpdateGameTime()
    Dress()
EndEvent

Int Function Percent(Int place, Int sort)
    Int now = Land[place * 3 + sort].GetValueInt()
    If now <= 0
        Return 100
    EndIf
    Return now * 100 / Normal[sort]
EndFunction

; What stands about in the shops. Nothing comes or goes before the player's eyes, so that room has to wait.
Function Dress()
    Cell here = Game.GetPlayer().GetParentCell()
    Bool waits = False
    Int i = 0
    While i < Tables.Length
        Bool bare = Percent(TableTowns[i], TableSorts[i]) >= TableBare[i]
        If bare != Tables[i].IsDisabled()
            If TableRooms[i] == here
                waits = True
            ElseIf bare
                Tables[i].Disable()
            Else
                Tables[i].Enable()
            EndIf
        EndIf
        i += 1
    EndWhile
    If waits
        RegisterForSingleUpdateGameTime(1.0)
    EndIf
EndFunction

; The copy whose price comes nearest to that of the day, by ratio.
Int Function Nearest(Int good, Int percent)
    Int i = First[good]
    Int last = First[good + 1] - 1
    While i < last && percent * percent > Percents[i] * Percents[i + 1]
        i += 1
    EndWhile
    Return i
EndFunction

; Of twelve loaves seven are left at half as dear again, five at twice the price, two at three times. Then the last one,
; and from ten times on none.
Int Function Count(Int many, Int percent)
    If percent < 50
        percent = 50
    EndIf
    If percent <= 100
        Return many * 100 / percent
    ElseIf percent >= 1000
        Return 0
    EndIf
    Int n = many * (700 - percent) / (6 * percent)
    If n < 1
        n = 1
    EndIf
    Return n
EndFunction

; --- One talk

; The shelf is laid when the talk begins, so it is ready when the window opens. Only the first window after two days
; fills the chest again and with that clears it. Then it is laid once more while the window is open.
Function Attend(SIWaresKeeper keeper)
    If !told
        Return
    EndIf
    next = keeper
    If attending
        Int seen = beat
        Utility.WaitMenuMode(3.0)
        If next != keeper || (attending && beat != seen)
            Return ; The thread that is at work looks after this one as well
        EndIf
    EndIf
    attending = True
    While next
        keeper = next
        next = None
        Serve(keeper)
    EndWhile
    attending = False
EndFunction

Function Serve(SIWaresKeeper speaker)
    GiveBack() ; From a talk that was lost, for example to a crash
    guest = speaker.GetActorReference()
    owner = speaker
    owner.Learn()
    PutAway()
    SIWaresKeeper keeper = speaker
    If keeper.Partner
        keeper = keeper.Partner
    EndIf
    Open(keeper)
    Lay()
    purse = Game.GetPlayer().GetItemCount(Gold)
    Float patience = 5.0 ; Seconds until the talk has to begin
    While patience > 0.0 && (!next || (next == speaker && day == today))
        If next ; The same one again
            next = None
            patience = 5.0
        EndIf
        beat += 1
        If Utility.IsInMenuMode()
            bag = guest.GetItemCount(Gold)
            If chest.GetItemCount(Mark) == 0
                Lay()
            EndIf
            PutAway() ; Whatever they have picked up since the first word
            Tell()
            While Utility.IsInMenuMode()
                Exchange()
                beat += 1
                Utility.WaitMenuMode(0.1)
            EndWhile
            Settle()
            patience = 1.0
        ElseIf guest.IsInDialogueWithPlayer()
            patience = 1.0
        EndIf
        purse = Game.GetPlayer().GetItemCount(Gold) ; The rent for a room is no business of this counter
        Utility.WaitMenuMode(0.1)
        patience -= 0.2 ; What a round takes, with the calls in it
    EndWhile
    Settle()
    chest.RemoveItem(Copies, 99999, True)
    GiveBack()
    Sweep()
    Explain()
EndFunction

; Such words show only when no window is open.
Function Explain()
    If poor
        Debug.Notification("There is no coin for more of that here today.")
    ElseIf full
        Debug.Notification("The smith has iron enough for three weeks.")
    ElseIf cheap
        Debug.Notification("That is cheap here today. Nobody pays more than it is worth.")
    EndIf
    poor = False
    full = False
    cheap = False
EndFunction

; What they carry is on offer too, at the stock price. Twice, because the pocket was filled like a chest, see Lay().
; All of it, as everywhere here. What stays behind when somebody has sold thousands would have a second price.
Function PutAway()
    guest.RemoveItem(Plain, 99999, True, Desk)
    guest.RemoveItem(Plain, 99999, True, Desk)
EndFunction

; Nobody carries a mark, so nothing moves. But the open window now reads both lists anew.
Function Tell()
    guest.RemoveItem(Mark, 1, True)
EndFunction

Function GiveBack()
    If guest
        If owner
            Renew(owner.Pocket, owner.Filled)
        EndIf
        Desk.RemoveItem(Plain, 99999, True, guest)
        guest = None
    EndIf
EndFunction

; The game fills their pocket by itself: at most one drink and one thing to eat. It does so again when the player rises
; a level, when nobody has been in a room for long and when somebody is shown again, and first takes out what it had put
; there. But it knows its own things by a mark, and whatever has been on this desk has lost it. So the old bottle would
; stay beside the new one, and there would be one more each time. If there is more now than we gave back, the game has
; filled the pocket again, and we take the old one out in its place. Everything else in there is theirs.
Function Renew(Int[] pocket, Bool[] filled)
    Int[] now = new Int[8]
    Bool more = False
    Int k = 0
    While k < Kinds.Length
        beat += 1
        now[k] = Desk.GetItemCount(Plain.GetAt(k))
        If now[k] > pocket[k]
            more = True
        EndIf
        k += 1
    EndWhile
    While k > 0
        k -= 1
        If now[k] < pocket[k]
            filled[k] = False ; Somebody has picked their pocket. What is left counts as theirs
        ElseIf more
            Bool old = filled[k]
            filled[k] = now[k] > pocket[k]
            If old
                Desk.RemoveItem(Plain.GetAt(k), 1, True)
                now[k] = now[k] - 1
            EndIf
        EndIf
        pocket[k] = now[k]
    EndWhile
EndFunction

; Fresh goods come once a day, with the news of the evening. What is left of them stays until the next day. Never more
; than lies in the books. A smith sells out of the heap that the smithy works from, so all of it is for sale.
Function Open(SIWaresKeeper keeper)
    If !copy
        copy = new Form[8]
        Dealt = new Int[8]
    EndIf
    If !Went
        Ask()
    EndIf
    If !keeper.Rest
        keeper.Rest = new Int[8]
    EndIf
    chest = keeper.Chest
    sold = keeper.Buys
    town = keeper.Town
    usual = keeper.Usual
    left = keeper.Rest
    deals = keeper.Deals
    day = today
    fresh = keeper.Day != day
    keeper.Day = day
    value = new Int[8]
    Int i = 0
    While i < Sorts.Length
        copy[i] = None
        If i < deals
            Int sort = Sorts[i]
            Int now = Percent(town, sort)
            Int step = Nearest(i, now)
            copy[i] = Copies.GetAt(step)
            value[i] = Worths[step]
            If fresh
                left[i] = 0 ; What the player has sold there went on to those who deal in it
            EndIf
            If fresh && usual[i] > 0
                left[i] = Count(usual[i], now)
            EndIf
            If Known
                Int lies = Most(Lying[town * 3 + sort], 0) / Pieces[sort]
                If i > 0 && Sorts[i - 1] == sort
                    lies = Most(lies - left[i - 1], 0) ; Ale and mead come out of the same cellar
                EndIf
                If left[i] > lies || (usual[i] > 0 && Pieces[sort] > 1)
                    left[i] = lies
                EndIf
            EndIf
        EndIf
        i += 1
    EndWhile
EndFunction

; The same for a talk that a save has kept in the middle and that began with an older version of this script.
Function Recall()
    If !Went
        Ask()
    EndIf
    deals = owner.Deals
    value = new Int[8]
    Int i = 0
    While i < deals
        Int step = Nearest(i, Percent(town, Sorts[i]))
        value[i] = Worths[step]
        If !copy[i]
            copy[i] = Copies.GetAt(step)
            left[i] = 0
        EndIf
        i += 1
    EndWhile
EndFunction

; The mark comes first. If the refill falls into the middle of the work, it is gone again, and Serve sees it.
; Twice on purpose: a kind that the refill has brought leaves an empty entry behind, and the second time clears it.
Function Lay()
    chest.RemoveItem(Copies, 99999, True)
    Bool clean = !fresh && chest.GetItemCount(Mark) > 0
    fresh = False
    If !clean
        chest.RemoveItem(Mark, 99, True)
        chest.AddItem(Mark, 1, True)
    EndIf
    Int i = 0
    While i < Sorts.Length
        beat += 1
        If copy[i] && left[i] > 0
            chest.AddItem(copy[i], left[i], True)
        EndIf
        i += 1
    EndWhile
    If !clean
        chest.RemoveItem(sold, 99999, True)
        chest.RemoveItem(sold, 99999, True)
    EndIf
EndFunction

; What has gone over the counter since the last look. Whoever holds a copy gets the ordinary thing for it. What the player
; has sold goes to the rest on the shelf and costs what the rest costs.
; No script can ask for a price, so the player's gold is counted. In the same moment something else can have been bought
; or sold. So each piece counts for no less and no more than it can cost, and what is over belongs to the other thing.
Function Exchange()
    Actor player = Game.GetPlayer()
    Int now = player.GetItemCount(Gold)
    Int held = player.GetItemCount(Copies)
    If held == 0 && chest.GetItemCount(sold) == 0
        If now != purse
            purse = now
            bag = guest.GetItemCount(Gold) ; They may have paid for something else out of it
        EndIf
        Return
    EndIf
    If deals == 0
        Recall()
    EndIf
    Int[] out = new Int[4]
    Int[] back = new Int[4]
    Int least = 0
    Int highest = 0
    Int high = 0
    Int i = 0
    While held > 0 && i < deals
        out[i] = Pull(player, copy[i])
        least += out[i] * value[i]
        highest += out[i] * Dearest(i)
        i += 1
    EndWhile
    Int k = Kinds.Length
    While k > 0
        k -= 1
        i = Kinds[k]
        If i < deals
            Int more = Pull(chest, Plain.GetAt(k))
            back[i] = back[i] + more
            high += more * Worth[i]
        EndIf
    EndWhile
    Int change = purse - player.GetItemCount(Gold)
    Int cost = Between(change, least, highest)
    Int gain = Between(cost - change, 0, high)
    purse = purse - cost + gain
    Int extra = cost - least
    Int over = gain ; What the window has paid and the till does not,
    Int due = cost ; and what the chest has too much
    Int last = 0
    i = 0
    While i < deals
        Int row = town * 3 + Sorts[i]
        Int each = Pieces[Sorts[i]]
        If out[i] > 0
            Int part = Between(extra, 0, out[i] * (Dearest(i) - value[i]))
            extra -= part
            Paid[row] = Paid[row] + part + out[i] * value[i]
            Move(row, 0 - out[i] * each)
            last = row
        EndIf
        If back[i] > 0
            Int c = Between(gain, 0, back[i] * Worth[i])
            gain -= c
            Int takes = Taken(row, each, i, back[i], c)
            c = Between(c, 0, back[i] * value[i]) * takes / back[i]
            over -= c
            due -= c
            Got[row] = Got[row] + c
            Till[row] = Till[row] - c
            Move(row, takes * each)
            If takes > 0
                left[i] = left[i] + takes
                chest.AddItem(copy[i], takes, True)
            EndIf
            out[i] = out[i] + back[i] - takes ; The player takes these home again
        EndIf
        i += 1
    EndWhile
    Square(player, over, due, last)
    While i > 0
        i -= 1
        If out[i] > 0
            player.AddItem(Goods.GetAt(i), out[i], True) ; Now the window reads everything anew
        EndIf
    EndWhile
    Tell()
EndFunction

; How many of n pieces the counter keeps for which the window has paid c coins. Nobody pays more for a thing than it is
; worth there today. Or whoever talks well could buy it at one counter and sell it for more at the same one.
Int Function Taken(Int row, Int each, Int good, Int n, Int c)
    Int takes = Between(Room[row] / each, 0, n)
    If takes < n
        full = True
    EndIf
    If c > n * value[good]
        c = n * value[good]
        cheap = True
    EndIf
    Int has = Most(Till[row], 0)
    If c > 0 && c * takes / n > has
        takes = has * n / c
        poor = True
    EndIf
    Return takes
EndFunction

; Pieces of the books that go over the counter: above zero they come in.
Function Move(Int row, Int n)
    If n > 0
        Came[row] = Came[row] + n
    Else
        Went[row] = Went[row] - n
    EndIf
    Lying[row] = Lying[row] + n
    Room[row] = Room[row] - n
EndFunction

; The player gives back what the till does not pay. Then the chest gives up what was paid for our goods and gets back what
; it has paid for them, so the merchant's own gold is what it was. The window takes the coin out of the chest, and out of
; the merchant's own bag what the chest does not have. That goes back into the bag: Hulda has coin of the town in there,
; and the stock game empties every chest.
Function Square(Actor player, Int over, Int due, Int row)
    Int back = over + Most(0 - due, 0) ; All that comes back into the chest
    If over > 0
        player.RemoveItem(Gold, over, True, chest)
        purse -= over
    EndIf
    If due < 0
        chest.AddItem(Gold, 0 - due, True)
    ElseIf due > 0
        Int there = chest.GetItemCount(Gold)
        If there < due
            ; In this very moment the merchant has spent some of it on something else. The note can fall below zero, if the
            ; books have just heard of it. Then the next deal makes up for it
            Paid[row] = Paid[row] - (due - there)
            due = there
        EndIf
        If due > 0
            chest.RemoveItem(Gold, due, True)
        EndIf
    EndIf
    Int carried = guest.GetItemCount(Gold)
    back = Between(bag - carried, 0, back)
    If back > 0
        chest.RemoveItem(Gold, back, True, guest)
    EndIf
    bag = carried + back
EndFunction

; To somebody who cannot talk at all the window asks 3.3 times what a thing is worth.
Int Function Dearest(Int good)
    Return value[good] * 33 / 10 + 1
EndFunction

; Takes all of a kind out of a bag or a chest. Only what reaches the desk was still in there. The merchant's own bottle
; may lie there already.
Int Function Pull(ObjectReference holder, Form thing)
    Int has = holder.GetItemCount(thing)
    If has == 0
        Return 0
    EndIf
    Int n = Desk.GetItemCount(thing)
    holder.RemoveItem(thing, has, True, Desk)
    n = Desk.GetItemCount(thing) - n
    If n > 0
        Desk.RemoveItem(thing, n, True)
    EndIf
    Return n
EndFunction

; A copy from a talk that was lost. It can have any price, so all are tried.
Function Sweep()
    Actor player = Game.GetPlayer()
    Int i = 0
    While i < Sorts.Length && player.GetItemCount(Copies) > 0
        Int k = First[i]
        While k < First[i + 1]
            beat += 1
            Swap(player, Copies.GetAt(k), i)
            k += 1
        EndWhile
        i += 1
    EndWhile
EndFunction

Function Swap(Actor player, Form thing, Int good)
    Int held = player.GetItemCount(thing)
    If held > 0
        player.RemoveItem(thing, held, True, Desk)
        held = Desk.GetItemCount(thing)
        Desk.RemoveItem(thing, held, True)
        player.AddItem(Goods.GetAt(good), held, True) ; Now the window reads everything anew
    EndIf
EndFunction

; Exchange() does this now. A save can hold a talk with the old instructions, which still call it.
Function TakeIn()
EndFunction

; The window is closed. What is missing from the shelf has been bought.
Function Settle()
    Exchange()
    Int i = 0
    While i < Sorts.Length
        beat += 1
        If copy[i]
            Int now = chest.GetItemCount(copy[i])
            Int row = town * 3 + Sorts[i]
            Dealt[row] = Dealt[row] + left[i] - now
            left[i] = now
        EndIf
        i += 1
    EndWhile
EndFunction
