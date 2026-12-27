Scriptname SIShops extends Quest
{What a shortage at the smithy does to the ordinary shops of the stock game.

The goods and the coin of the stock merchants come from outside whenever their chest is refilled, and go
outside again. In bad times fewer of those goods arrive, so this script takes some away. It never adds any.
What is dear lies on the shelf as a copy of ours, the same thing with a higher value, because no script can
change the value itself. A copy exists only while the player talks to a merchant. Whoever buys one gets the
ordinary thing at once.

Our own swords are different. They lie in the crate at the smithy and in the books. While the player talks
to our smith, a copy stands for each of them. The coin for it leaves the merchant's chest at once and waits in the
crate until the window is closed. Then our smith gets it.}

SIBranch Property Branch Auto
Bool Property Dearer = True Auto
{False: what is short only gets less. No copies, no other prices, and our own swords stay in the crate.}
FormList Property Swords Auto
{Every sword that the lists of the merchants can bring.}
Keyword Property SwordWord Auto
{Marks a sword of any kind.}
FormList Property Metal Auto
{Ingots and ore of iron and steel.}
FormList Property Hardware Auto
{What else a smith makes of iron and steel: plain weapons and armour.}
FormList Property Arrows Auto
Int[] Property Steps Auto
{100, 115 and so on up to 600: how dear the copies are, in percent of the ordinary value.}
FormList Property Copies Auto
{An iron sword for each step. Then steel swords and iron ingots, each without the first step.}
Weapon Property IronSword Auto
Weapon Property SteelSword Auto
MiscObject Property Ingot Auto
MiscObject Property Gold Auto
MiscObject Property Mark Auto
{Lies unseen in a chest that has been looked after. The refill takes it away. Its record says that it is not
playable. The keyword VendorNoSale is not enough, because the stock perk Merchant ignores it.}
Perk Property Prices Auto
{What a smith pays while iron is dear.}
GlobalVariable Property IronAt Auto
{Iron in percent of a quiet day's price, for the conditions of that perk.}
ObjectReference[] Property Racks Auto
{Stock weapons that hang on the walls of a shop and are for sale there. They go one after the other.}
GlobalVariable Property LandIron Auto Hidden
{What the land asks for iron in this town. SIWares hands it over with the first news. The higher of the two prices
counts, so an ingot has one price.}
Int Property LandMiddle Auto Hidden
{What it asks in the long run.}
Cell Property RackRoom Auto
{That shop. Whoever buys or takes one of them still has this very thing, in his bag or on a wall of his own. There it
is his, whatever he has made of it, so nobody may make it vanish.}

; The two prices on each of the last sixteen days, in percent
Int[] swordDays
Int[] ironDays
Int lastDay = -1
Bool[] hidden ; Weapons of the racks that this script has put away. It brings back no others

; One talk at a time. beat shows that its thread is alive
Bool attending = False
SIShopkeeper next ; Spoken to since the talk in hand began
Int beat = 0
Int lastBeat = -1

; The shelf in hand. Read from the merchant's notes when the talk begins and written back at its end
ObjectReference chest
Int sword ; How dear swords and iron are in this shop today, in percent. 100 stands for everything below the second step
Int metalAt
Bool ours ; Sells the swords of our rack
Bool smith
Int swordsKept
Int metalKept
Bool swordsDone
Bool metalDone
; 0 swords from our rack, 1 his own swords, 2 his own ingots: the copy that is on the shelf, and how many
Form[] copy
Int[] laid
Int purse
Int taken ; Swords from our rack that the player really got, and what he paid for them
Int paid

Event OnInit()
    NewDay()
EndEvent

Event OnUpdateGameTime()
    NewDay()
EndEvent

; Every three hours. The prices of the day come from the books alone.
Function NewDay()
    RegisterForSingleUpdateGameTime(3.0)
    Branch.Refresh() ; After a long wait the town may have to catch up first, or an old price would be written down
    WriteDown()
    If !hidden
        hidden = new Bool[16]
    EndIf
    IronAt.SetValue(ironDays[lastDay % 16])
    Actor player = Game.GetPlayer()
    If !player.HasPerk(Prices)
        player.AddPerk(Prices)
    EndIf
    If player.GetParentCell() != RackRoom ; Nothing comes or goes before his eyes. The next look is three hours away
        Hang(swordDays[lastDay % 16])
    EndIf
    If attending && beat == lastBeat ; That talk was lost, for example to an update of this script
        attending = False
    EndIf
    lastBeat = beat
EndFunction

; From 130 percent on a weapon is missing on the walls, and one more every twenty percent.
Function Hang(Int percent)
    Int i = 0
    While i < Racks.Length
        Bool short = percent >= 130 + 20 * i
        If !short && hidden[i]
            Racks[i].Enable()
            hidden[i] = False
        ElseIf short && !hidden[i] && IsThere(Racks[i])
            Racks[i].Disable()
            hidden[i] = True
        EndIf
        i += 1
    EndWhile
EndFunction

; Something that is carried counts as deleted, but goes on telling the room that it was taken from.
Bool Function IsThere(ObjectReference thing)
    Return thing.GetParentCell() == RackRoom && !thing.IsDeleted() && !thing.IsDisabled()
EndFunction

; Days that nobody wrote down get today's prices.
Function WriteDown()
    Int today = Utility.GetCurrentGameTime() as Int
    Int swordNow = Branch.SwordPrice
    Int ironNow = Branch.IronPrice
    If LandIron
        ironNow = Most(ironNow, LandIron.GetValueInt() * 100 / LandMiddle)
    EndIf
    If !swordDays
        swordDays = new Int[16]
        ironDays = new Int[16]
        copy = new Form[3]
        laid = new Int[3]
        lastDay = today - 16
    ElseIf lastDay < today - 16
        lastDay = today - 16
    ElseIf lastDay == today
        lastDay -= 1
    EndIf
    While lastDay < today
        lastDay += 1
        ; With this between the brackets below, the compiler stores the day in place of the price
        Int i = (lastDay + 16) % 16
        swordDays[i] = swordNow
        ironDays[i] = ironNow
    EndWhile
EndFunction

Int Function At(Int[] days, Int lag)
    Return days[(lastDay - lag + 16) % 16]
EndFunction

; The copy whose price comes nearest to that of the day.
Int Function Step(Int percent)
    Int i = Steps.Length - 1
    While i > 0 && 2 * percent < Steps[i] + Steps[i - 1]
        i -= 1
    EndWhile
    Return i
EndFunction

; --- One talk

; The shelf is laid when the talk begins, so it is ready when the window opens. Only the first window after
; two days fills the chest again and with that clears it. Then the mark is gone and the shelf is laid once
; more, while the window is open.
Function Attend(SIShopkeeper keeper)
    next = keeper
    If attending
        Return ; The thread that is at work below looks after him as well
    EndIf
    attending = True
    While next
        keeper = next
        next = None
        Serve(keeper)
    EndWhile
    attending = False
EndFunction

Function Serve(SIShopkeeper speaker)
    Actor person = speaker.GetActorReference()
    TakeOff(person)
    SIShopkeeper keeper = speaker
    If keeper.Partner
        keeper = keeper.Partner
    EndIf
    WriteDown()
    If Open(keeper)
        If chest.GetItemCount(Mark) == 0
            Renew()
        EndIf
        If Lay()
            Thin()
        EndIf
        purse = Game.GetPlayer().GetItemCount(Gold)
        Float patience = 5.0 ; Seconds until the talk has to begin
        While patience > 0.0 && (!next || next == speaker)
            If next ; The same one again
                next = None
                patience = 5.0
            EndIf
            beat += 1
            If Utility.IsInMenuMode()
                ; He has no mark, so nothing moves. But the open window now reads everything anew. Always, because
                ; with slow scripts it may have been open before the shelf was laid
                If chest.GetItemCount(Mark) == 0
                    Renew()
                    If Lay()
                        person.RemoveItem(Mark, 1, True) ; First what is dear. The rest takes a moment longer
                        Thin()
                    EndIf
                EndIf
                person.RemoveItem(Mark, 1, True)
                While Utility.IsInMenuMode()
                    Exchange()
                    beat += 1
                    Utility.WaitMenuMode(0.1)
                EndWhile
                Settle()
                patience = 1.0
            ElseIf person.IsInDialogueWithPlayer()
                patience = 1.0
            EndIf
            Utility.WaitMenuMode(0.1)
            patience -= 0.1
        EndWhile
        Clear(keeper)
    EndIf
EndFunction

; The window offers what a merchant carries, but not what he wears. The game puts his best weapon on him whenever he
; comes into sight, and to a man with a dagger that is the pickaxe that a miner has sold him.
Function TakeOff(Actor person)
    If person != Branch.Merchant
        Return
    EndIf
    If person.IsEquipped(Branch.HerPickaxe)
        person.UnequipItem(Branch.HerPickaxe, False, True)
    ElseIf person.IsEquipped(Branch.Pickaxe)
        person.UnequipItem(Branch.Pickaxe, False, True)
    EndIf
EndFunction

; Take a shelf in hand. False if there is nothing to do here, which is so at most merchants in good times.
Bool Function Open(SIShopkeeper keeper)
    Int swordStep = Step(At(swordDays, keeper.Lag))
    Int metalStep = Step(At(ironDays, keeper.Lag))
    ours = keeper.OurRack
    swordsDone = keeper.SwordsDone
    metalDone = keeper.MetalDone
    If !ours && swordStep + metalStep == 0 && !swordsDone && !metalDone
        Return False
    EndIf
    sword = Steps[swordStep]
    metalAt = Steps[metalStep]
    chest = keeper.Chest
    smith = keeper.Smith
    swordsKept = keeper.SwordsKept
    metalKept = keeper.MetalKept
    copy[0] = Copies.GetAt(swordStep)
    copy[1] = Copies.GetAt(Steps.Length - 1 + swordStep)
    copy[2] = Copies.GetAt(2 * (Steps.Length - 1) + metalStep)
    laid[0] = 0
    If ours && Dearer
        laid[0] = Branch.SwordStock
    EndIf
    Return True
EndFunction

; Refilled, or never looked after. What was kept from before is gone, as in the stock game. The mark comes first:
; if the refill falls into the middle of the work, it is gone again and Serve sees it.
Function Renew()
    chest.AddItem(Mark, 1, True)
    swordsKept = 0
    metalKept = 0
    swordsDone = False
    metalDone = False
EndFunction

; Make the shelf what the times allow. Whatever the player sells from then on stays where it is, so he can buy it back.
; What he has sold since the last refill goes with the rest, a day or two before the next one would take it.
; Returns whether everything else of iron has to get scarce as well.
Bool Function Lay()
    Bool scarce = metalAt >= 150 && !metalDone
    chest.RemoveItem(Copies, 999, True) ; There are none, unless a refill has disturbed the work or a talk was lost
    If sword > 100 && !swordsDone
        Bool keep = (smith || sword < 200) && !(ours && Dearer)
        Int had = 0
        If keep ; Count by keyword. By record or by list, a kind that is sold out still counts as one
            had = chest.GetItemCount(SwordWord)
        EndIf
        ; Twice on purpose. A kind that the refill has brought leaves an empty entry behind, and that would take the
        ; quality from a better sword that the player sells. The second time nothing moves, and the entry is gone
        chest.RemoveItem(Swords, 999, True)
        chest.RemoveItem(Swords, 999, True)
        If keep ; What is really gone. The fishing rods of the official content carry the keyword as well
            swordsKept = Least(had - chest.GetItemCount(SwordWord), 1)
        EndIf
        swordsDone = True
    ElseIf sword == 100 && swordsDone ; Good times again. What was kept goes back to its place
        If swordsKept > 0
            chest.AddItem(SteelSword, swordsKept, True)
            swordsKept = 0
        EndIf
        swordsDone = False
    EndIf
    If metalAt > 100 && !metalDone
        ; Of ten ingots four are left at twice the price, two at three times and one at four times
        metalKept = chest.GetItemCount(Ingot) * (700 - metalAt) / (6 * metalAt)
        chest.RemoveItem(Ingot, 999, True)
        If scarce ; Steel and ore stay as long as iron is only a little dearer. That can last for weeks
            chest.RemoveItem(Metal, 999, True)
        EndIf
        metalDone = True
    ElseIf metalAt == 100 && metalDone
        If metalKept > 0
            chest.AddItem(Ingot, metalKept, True)
            metalKept = 0
        EndIf
        metalDone = False
    EndIf
    If !Dearer ; What is left is simply for sale
        If swordsKept > 0
            chest.AddItem(SteelSword, swordsKept, True)
            swordsKept = 0
        EndIf
        If metalKept > 0
            chest.AddItem(Ingot, metalKept, True)
            metalKept = 0
        EndIf
    EndIf
    laid[1] = swordsKept
    laid[2] = metalKept
    Int i = 0
    While i < 3
        If laid[i] > 0
            chest.AddItem(copy[i], laid[i], True)
        EndIf
        i += 1
    EndWhile
    Return scarce
EndFunction

; Of each kind of hardware one piece less at half as dear again, two at twice the price, four at four times. Plain ones
; go first. Here too no empty entry may stay behind, so everything lies on the clerk's desk for a moment, and what is
; left comes back with all its qualities.
Function Thin()
    ObjectReference desk = Branch.Desk
    chest.RemoveItem(Hardware, 999, True, desk)
    chest.RemoveItem(Hardware, 1, True) ; Nothing is left there. This only clears the entries away
    desk.RemoveItem(Hardware, metalAt / 100, True)
    desk.RemoveItem(Hardware, 999, True, chest)
    chest.RemoveItem(Arrows, metalAt / 5, True)
EndFunction

; Whoever holds a copy gets the ordinary thing for it. The purse is read first: what is missing from it
; at the next look, once a copy is there, was paid for that copy.
Function Exchange()
    Actor player = Game.GetPlayer()
    Int before = player.GetItemCount(Gold)
    If player.GetItemCount(Copies) == 0
        purse = before
        Return
    EndIf
    before = player.GetItemCount(Gold)
    Int i = 0
    While i < 3
        Int held = player.GetItemCount(copy[i])
        If held > 0
            ; Only what reaches the clerk's desk was still in the bag. He may have sold it back in this moment
            Int got = Branch.Pull(player, copy[i], held, True)
            If got > 0
                If i == 0
                    Int price = Most(0, purse - before)
                    taken += got
                    paid += price
                    If price > 0 ; At once, or the merchant spends it on what the player sells him next
                        chest.RemoveItem(Gold, price, True, Branch.ForgeBox)
                    EndIf
                EndIf
                player.AddItem(Ordinary(i), got, True) ; Now the window reads everything anew, his coin too
            EndIf
        EndIf
        i += 1
    EndWhile
    purse = before
EndFunction

Form Function Ordinary(Int i)
    If i == 0
        Return IronSword
    ElseIf i == 1
        Return SteelSword
    EndIf
    Return Ingot
EndFunction

; The window is closed. Our smith books the coin for the swords from his rack. Only what the player really got
; counts as sold. If a copy is missing for another reason, no sword leaves the crate for it.
Function Settle()
    Exchange()
    If taken > 0
        While Branch.SoldOver(Branch.ForgeBox, taken, paid) < 0
            Utility.Wait(1.0) ; The books are in use
        EndWhile
        taken = 0
        paid = 0
    EndIf
    Int i = 0
    While i < 3
        If laid[i] > 0
            laid[i] = chest.GetItemCount(copy[i])
        EndIf
        i += 1
    EndWhile
    swordsKept = laid[1]
    metalKept = laid[2]
EndFunction

; The talk is over. Nothing of ours stays in the chest but the mark, and that only while something is dear.
Function Clear(SIShopkeeper keeper)
    Settle()
    Int i = 0
    While i < 3
        If laid[i] > 0
            chest.RemoveItem(copy[i], laid[i], True)
            laid[i] = 0
        EndIf
        i += 1
    EndWhile
    If !swordsDone && !metalDone
        chest.RemoveItem(Mark, 1, True)
    ElseIf ours && metalDone && Dearer
        ; All of his own ingots have been taken away. So these are what the player has sold him, and he needs them
        Int needed = Least(chest.GetItemCount(Ingot), Branch.Buffer - Branch.IronStock)
        If needed > 0
            chest.RemoveItem(Ingot, needed, True, Branch.ForgeBox)
        EndIf
    EndIf
    keeper.SwordsKept = swordsKept
    keeper.MetalKept = metalKept
    keeper.SwordsDone = swordsDone
    keeper.MetalDone = metalDone
EndFunction

Int Function Least(Int a, Int b)
    If a < b
        Return a
    EndIf
    Return b
EndFunction

Int Function Most(Int a, Int b)
    If a > b
        Return a
    EndIf
    Return b
EndFunction
