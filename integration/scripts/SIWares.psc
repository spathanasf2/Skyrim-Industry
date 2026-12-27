Scriptname SIWares extends Quest
{Bread, ale, mead and iron in the ordinary shops, at what people pay for them in that town.

The land gives three numbers for each town. No script can change what a thing is worth, so what lies for sale is a copy
of ours with another value, and only while the player talks to the merchant. Whoever buys one gets the ordinary thing at
once. The same number says how many lie there, because what is dear is scarce.

A merchant asks one price for one thing. So everything else that the window would offer is put away or goes to the rest:
the bottle in the merchant's own pocket, and what the player has just sold.

Each kind of thing has one script. Swords, and ingots in Whiterun, belong to SIShops.}

SIFabric Property Books Auto
{Only for the day.}
SIShops Property Shops Auto
GlobalVariable[] Property Land Auto
{Bread, ale and iron of Whiterun, then of Riften, as the land writes them every evening.}
Int[] Property Middle Auto
{What each of the three is in the long run. That counts as the ordinary price.}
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
Int[] Property First Auto
{Where the copies of each good begin, and at last the end of the list.}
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

; Pieces that the player has bought, town by town: bread, ale, iron. They stay outside the books of the land
Int[] Property Dealt Auto Hidden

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
FormList sold
Int[] usual
Int[] left
Form[] copy
Int town
Int day
Bool fresh

; Called by the land after every evening, every absence and every load. It must not wait for us
Function News()
    RegisterForSingleUpdate(0.2)
EndFunction

Event OnUpdate()
    today = Books.sDays
    told = True
    Shops.LandMiddle = Middle[2] ; First, because it is a divisor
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
    Return now * 100 / Middle[sort]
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
    Float patience = 5.0 ; Seconds until the talk has to begin
    While patience > 0.0 && (!next || (next == speaker && day == today))
        If next ; The same one again
            next = None
            patience = 5.0
        EndIf
        beat += 1
        If Utility.IsInMenuMode()
            If chest.GetItemCount(Mark) == 0
                Lay()
            EndIf
            PutAway() ; Whatever they have picked up since the first word
            Tell()
            While Utility.IsInMenuMode()
                Exchange()
                TakeIn()
                beat += 1
                Utility.WaitMenuMode(0.1)
            EndWhile
            Settle()
            patience = 1.0
        ElseIf guest.IsInDialogueWithPlayer()
            patience = 1.0
        EndIf
        Utility.WaitMenuMode(0.1)
        patience -= 0.2 ; What a round takes, with the calls in it
    EndWhile
    Settle()
    chest.RemoveItem(Copies, 99999, True)
    GiveBack()
    Sweep()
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

; Fresh goods come once a day, with the news of the evening. What is left of them stays until the next day.
Function Open(SIWaresKeeper keeper)
    If !copy
        copy = new Form[8]
        Dealt = new Int[8]
    EndIf
    If !keeper.Rest
        keeper.Rest = new Int[8]
    EndIf
    chest = keeper.Chest
    sold = keeper.Sells
    town = keeper.Town
    usual = keeper.Usual
    left = keeper.Rest
    day = today
    fresh = keeper.Day != day
    keeper.Day = day
    Int i = 0
    While i < Sorts.Length
        copy[i] = None
        If usual[i] > 0
            Int now = Percent(town, Sorts[i])
            copy[i] = Copies.GetAt(Nearest(i, now))
            If fresh
                left[i] = Count(usual[i], now)
            EndIf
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
        If usual[i] > 0 && left[i] > 0
            chest.AddItem(copy[i], left[i], True)
        EndIf
        i += 1
    EndWhile
    If !clean
        chest.RemoveItem(sold, 99999, True)
        chest.RemoveItem(sold, 99999, True)
    EndIf
EndFunction

; Whoever holds a copy gets the ordinary thing for it. Only what reaches the desk was still in the bag.
Function Exchange()
    Actor player = Game.GetPlayer()
    If player.GetItemCount(Copies) == 0
        Return
    EndIf
    Int i = 0
    While i < Sorts.Length
        If copy[i]
            Swap(player, copy[i], i)
        EndIf
        i += 1
    EndWhile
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

; What the player has sold goes to the rest on the shelf and costs what the rest costs. Here too only what reaches the
; desk counts. The merchant's own bottle may lie there already.
Function TakeIn()
    If chest.GetItemCount(sold) == 0
        Return
    EndIf
    Bool moved = False
    Int k = Kinds.Length
    While k > 0
        k -= 1
        Int i = Kinds[k]
        If usual[i] > 0
            Form thing = Plain.GetAt(k)
            If chest.GetItemCount(thing) > 0
                Int n = Desk.GetItemCount(thing)
                chest.RemoveItem(thing, 99999, True, Desk)
                n = Desk.GetItemCount(thing) - n
                If n > 0
                    Desk.RemoveItem(thing, n, True)
                    chest.AddItem(copy[i], n, True)
                    left[i] = left[i] + n
                    moved = True
                EndIf
            EndIf
        EndIf
    EndWhile
    If moved
        Tell()
    EndIf
EndFunction

; The window is closed. What is missing from the shelf has been bought.
Function Settle()
    Exchange()
    TakeIn()
    Int i = 0
    While i < Sorts.Length
        beat += 1
        If usual[i] > 0
            Int now = chest.GetItemCount(copy[i])
            Int row = town * 3 + Sorts[i]
            Dealt[row] = Dealt[row] + left[i] - now
            left[i] = now
        EndIf
        i += 1
    EndWhile
EndFunction
