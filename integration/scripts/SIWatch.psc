Scriptname SIWatch extends Quest
{The law around the bank: opening hours, the bounty for what a witness saw, and what comes back.

It moves real coin between real holders and tells nobody. SIBranch finds the coin in its box at the next
count, as from any other visitor. No rule of the town asks this script anything.}

Faction Property Hold Auto
{Whiterun's crime faction. It keeps the bounty.}
Faction Property Owners Auto
{Owns the bank, its boxes and the token. Whoever is in it may take what he likes. It needs a member who exists only
once and tells crimes to the hold, or the engine never looks for a witness. The guard stays out of it, because a
member who sees the thief only warns him the first time each day.}
ObjectReference Property Token Auto
{A priced thing of the owners in a room that nobody visits. The engine looks for witnesses on its behalf. For
a box it would ask for a bounty of 0, because a box has no price.}
ObjectReference[] Property Boxes Auto
{Every box of the town. The script SIOwned on each knows its place in here.}
MiscObject Property Gold Auto
Cell Property Bank Auto
{SIHouse changes this, the door and the gate in a save from the time when the bank was in the arch.}
ObjectReference Property BankDoor Auto
{The bank's inner door. The street door shares its lock and its owner.}
Actor Property Guard Auto
Actor Property Deputy Auto
{A watchman without a name. He waits until the guard is dead.}
ObjectReference Property DeputyPost Auto
{His place. A man who follows a dead one appears where a save has first seen that one, and the bank may have moved.}
Actor Property Clerk Auto
Key Property RoomKey Auto
{A key that was stolen from the clerk is replaced by the morning.}
ObjectReference[] Property Retired Auto
{The gate and the sign of the first release. Newer ones stand in their places.}
ObjectReference Property Gate Auto
{The strongroom's gate of today.}
GlobalVariable Property Witnessed Auto
{1 after somebody saw who took coin out of the strongbox. Only what people say asks for it.}

Float Property Opens = 7.9 AutoReadOnly Hidden
{Six minutes before the packages of the day begin. The foreman and the runner have no key.}
Float Property Closes = 20.2 AutoReadOnly Hidden
{Twelve minutes after they end. The porter needs some nine seconds to the street.}

Bool due = False ; The bank has opened or closed, and nobody has looked yet who is missing
Int[] lost ; Coin that the player took out of each box and that has not come back
Int worth = 0 ; Value of everything taken since the last look,
Bool vault = False ; and whether some of it was coin from the strongbox
Int bounty = 0 ; The bounty in this hold at the last look
Int fine = 0 ; The fine that was paid since then
Bool looking = False

; --- Opening hours

Event OnInit()
    If !lost
        lost = new Int[8]
    EndIf
    Int i = 0
    While i < Retired.Length ; In a save of the first release they may still be there
        If !Retired[i].IsDisabled()
            Retired[i].Disable()
        EndIf
        i += 1
    EndWhile
    Round(True)
EndEvent

Event OnUpdateGameTime()
    Round(True)
EndEvent

Bool Function IsOpen()
    Float now = Utility.GetCurrentGameTime()
    Float clock = (now - (now as Int)) * 24.0 + 0.01 ; The margin absorbs the rounding of the clock
    Return clock >= Opens && clock < Closes
EndFunction

; On time is shortly before eight and shortly after twenty, and also at the start and after a long wait. SIOwned calls
; this whenever the player has left a box behind. Then a door whose lock he has picked is locked again, but whoever he
; has killed is missed only at the next opening or closing. Doing it twice changes nothing.
Function Round(Bool onTime)
    RegisterForSingleUpdateGameTime(0.25) ; First. Whatever happens below, the watch comes round again
    Bool open = IsOpen()
    Bank.SetPublic(open)
    If BankDoor.IsLocked() == open
        BankDoor.Lock(!open)
    EndIf
    due = due || onTime
    If Game.GetPlayer().GetParentCell() != Bank && due ; Nobody comes or goes before his eyes
        due = False ; At once. Of several calls at the same time only one gets here
        Attend(Deputy, Guard.IsDead())
        If open && !Clerk.IsDead() && Clerk.GetItemCount(RoomKey) < 1
            Clerk.AddItem(RoomKey, 1, True)
        EndIf
    EndIf
    Sleep()
    If open != IsOpen() ; The hour has come in the middle of this, and a later call may have been faster at the door
        Round(True)
    EndIf
EndFunction

; Brings a man without a name in or sends him home. If he has died, another one comes, with a key of his own.
Function Attend(Actor person, Bool present)
    If person.IsDead()
        person.Disable()
        person.Reset()
        person.MoveTo(DeputyPost)
    EndIf
    If present && person.IsDisabled()
        person.Enable()
    ElseIf !present && !person.IsDisabled()
        person.Disable()
    EndIf
EndFunction

; Until the next change. Asked again if the clock jumped in the middle.
Function Sleep()
    Float asked = -1.0
    While Utility.GetCurrentGameTime() - asked > 0.01
        asked = Utility.GetCurrentGameTime()
        Float clock = (asked - (asked as Int)) * 24.0
        Float next = Opens
        If clock + 0.01 >= Closes
            next = Opens + 24.0
        ElseIf clock + 0.01 >= Opens
            next = Closes
        EndIf
        RegisterForSingleUpdateGameTime(next - clock + 0.04)
    EndWhile
EndFunction

; --- What the player takes. SIOwned calls these while the box is still open.

Bool Function IsThief(Actor who)
    Actor player = Game.GetPlayer()
    Return (who == player || who.IsPlayerTeammate()) && !player.IsInFaction(Owners)
EndFunction

Function Took(Int slot, Form item, Int count)
    Int each = 1
    If item != Gold
        each = item.GetGoldValue()
    Else
        If StillMissing == 0
            bounty = 0 ; Nobody has looked since the last loot came back. What was settled in between does not count
            fine = 0
            Witnessed.SetValueInt(0)
        EndIf
        lost[slot] = lost[slot] + count
        vault = vault || slot == 0
    EndIf
    worth += count * each
    RegisterForSingleUpdate(0.1) ; This timer stands still while the box is open
EndFunction

Function Brought(Int slot, Form item, Int count)
    If item == Gold
        lost[slot] = Most(0, lost[slot] - count)
    EndIf
EndFunction

Event OnUpdate()
    If looking
        RegisterForSingleUpdate(1.0)
        Return
    EndIf
    looking = True
    Int value = worth
    worth = 0
    Bool coin = vault
    vault = False
    If value > 0 && Report(value) && coin
        Witnessed.SetValueInt(1)
    EndIf
    Settle()
    looking = False
    If StillMissing > 0
        RegisterForSingleUpdate(5.0) ; Until he is caught, for this or for another crime in this hold
    EndIf
EndEvent

; The engine decides who saw it, calls the guards who are near enough and books one gold. A seen theft costs half
; of what was taken, as everywhere in Skyrim, so the rest is added here. Only the engine's part shows by itself. True
; if somebody saw it.
Bool Function Report(Int value)
    Int before = Hold.GetCrimeGold()
    Token.SendStealAlarm(Game.GetPlayer())
    Int seen = Hold.GetCrimeGold() - before
    Int rest = value / 2 - seen
    If seen > 0 && rest > 0
        Hold.ModCrimeGold(rest)
        Debug.Notification(rest + " bounty added to Whiterun") ; Skyrim shows its own bounties like this
    EndIf
    Return seen > 0
EndFunction

; SIPurse calls this for coin that left the player's purse and went to nobody. Only a fine is as large as the bounty
; and leaves none. If the bounty has changed since the last look, the fine is not known, and the bank gets less.
Function Paid(Int count)
    If bounty > 0 && count == bounty && Hold.GetCrimeGold() == 0
        fine = count
    EndIf
EndFunction

; Whoever has paid the fine, served the time or been let off gives the coin back. Skyrim never marks coin as stolen, so
; its guards would leave it with the thief. A fine is taken out of the same purse and destroyed. The part that belongs
; to the bank is made again here, so no coin is lost or won.
Function Settle()
    Int now = Hold.GetCrimeGold()
    If bounty > 0 && now == 0
        If StillMissing > 0
            GiveBack()
        EndIf
        fine = 0
    EndIf
    bounty = now
EndFunction

; Takes nothing but coin. Whatever else the player carries, he may have made or improved it himself.
Function GiveBack()
    Utility.Wait(2.0) ; Whoever leaves the jail has his own things back by then
    Actor player = Game.GetPlayer()
    Int held = player.GetItemCount(Gold)
    Int i = 0
    While i < Boxes.Length
        Int owing = Least(lost[i], fine + held)
        Int made = Least(owing, fine)
        lost[i] = 0
        fine -= made
        held -= owing - made
        If made > 0
            Boxes[i].AddItem(Gold, made, True)
        EndIf
        If owing > made
            player.RemoveItem(Gold, owing - made, False, Boxes[i]) ; Shows how much gold is gone, as for any loss
        EndIf
        i += 1
    EndWhile
EndFunction

; Coin that is still with the thief
Int Property StillMissing Hidden
    Int Function Get()
        Int total = 0
        Int i = 0
        While i < lost.Length
            total += lost[i]
            i += 1
        EndWhile
        Return total
    EndFunction
EndProperty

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
