Scriptname SIHouse extends Quest
{The bank's move from the arch into Severio Pelagia's house. Runs once in every game, when that game first meets it.

A new game finds everything in its place, because the plugin puts it there. An older save keeps what it knew: the
strongbox in the first vault, the people in the first rooms, and a ruin if the battle for the city was before. This puts
that right, whatever is going on there. No coin changes hands, and the town's books never learn of it.}

SIWatch Property Watch Auto
SITalk Property Talk Auto
ObjectReference Property Strongbox Auto
{The box with the real coin. A save keeps it where it was, so it tells whether the bank has still to move.}
Cell Property OldBank Auto
{The first rooms, behind the arch. Nobody can enter them any more.}
ObjectReference Property OldExit Auto
Cell Property House Auto
ObjectReference Property InnerDoor Auto
{The house's inner door. The street door shares its lock.}
ObjectReference Property Bars Auto
{The gate of the strongroom.}
SIKept[] Property Kept Auto
{A mark at the new place of everything that a save keeps at the old one.}
Actor[] Property Staff Auto
{Whoever works in the bank or comes to its counter.}
ObjectReference[] Property Posts Auto
{Where each of them goes, in the same order.}
ObjectReference Property Before Auto
{In the street before the door.}
ObjectReference Property Counter Auto
{Where a visitor stands. Whoever saved in Severio's house might otherwise find himself behind the bars.}
ObjectReference Property Notice Auto
{A sheet at the old place, for those who go there. A new game has none.}
ObjectReference Property Stands Auto
{The house and its door are there while this mark is on, and the ruin is not. No battle switches it.}
ObjectReference Property Shell Auto
{The house itself.}
ObjectReference Property Ruin Auto
ObjectReference[] Property LeftBehind Auto
{Severio's cupboard and sacks. They are out of sight, but somebody may have put something in there.}
ObjectReference Property FarmChest Auto
Actor Property OldOwner Auto
ObjectReference Property FarmSpot Auto
Key Property FarmKey Auto
{Of the farmhouse. It is locked, and in the stock game only Nimriel can open it. He keeps the one to his old house.}
ObjectReference Property Grave Auto
{Stands in a room that nobody can enter.}

Int Property Repairs = 0 Auto Hidden
{What this game needed, for tests. 1 the bank was still in the arch, 2 the player was in there, 4 he was in Severio's
house, 8 the house was a ruin, 16 its owner lay dead in it, 32 he was brought to his farm.}
Bool Property Done = False Auto Hidden

Bool moved = False

Event OnInit()
    If !moved
        moved = True
        Move()
    EndIf
EndEvent

Function Move()
    Actor player = Game.GetPlayer()
    Bool within = player.GetParentCell() == House
    ObjectReference visitor = player ; Or the mark to which he is led
    Strongbox.BlockActivation() ; SIOwned on it says why
    If Strongbox.GetParentCell() == OldBank
        Repairs += 1
        visitor = Bring(player)
    EndIf
    If Shell.IsDisabled() || !Ruin.IsDisabled()
        Repairs += 8
        Stands.Disable() ; A save can hold a thing as it was before it got its mark. This tells each of them again
        Stands.Enable()
    EndIf
    If within ; By night the bank is closed, and he had better be outside
        Repairs += 4
        visitor = Before
        If Watch.IsOpen()
            visitor = Counter
        EndIf
        player.MoveTo(visitor)
    EndIf
    Int i = 0
    While i < LeftBehind.Length
        LeftBehind[i].RemoveAllItems(FarmChest, True)
        i += 1
    EndWhile
    If !OldOwner.IsDead()
        OldOwner.AddItem(FarmKey, 1, True)
        ; Nobody sees him vanish. Otherwise he walks. Is3DLoaded would not do, as SIPlace says
        If !SIPlace.Near(OldOwner, visitor, 6000.0)
            Repairs += 32
            OldOwner.MoveTo(FarmSpot)
            OldOwner.EvaluatePackage()
        EndIf
    ElseIf OldOwner.GetParentCell() == House
        Repairs += 16
        OldOwner.MoveTo(Grave) ; The battle leaves his body where he lived. SIOldOwner says why it has to go
        OldOwner.Disable()
    EndIf
    Done = True
EndFunction

; Everything that belongs to the bank comes along, and everybody who is in there. Whoever has just robbed it keeps what
; he has, and stands in the street with it. Returns where the player is then: the mark before the door, or himself.
ObjectReference Function Bring(Actor player)
    Watch.Bank = House ; From now on hours, locks and bounty are about the new rooms
    Watch.BankDoor = InnerDoor
    Watch.Gate = Bars
    Talk.Bank = House
    OldExit.Lock(False) ; For a companion who has stayed behind
    Int i = 0
    While i < Kept.Length
        Kept[i].Fetch()
        i += 1
    EndWhile
    ObjectReference visitor = player
    If player.GetParentCell() == OldBank
        Repairs += 2
        visitor = Before
        player.MoveTo(visitor)
    EndIf
    i = 0
    While i < Staff.Length
        If Staff[i].GetParentCell() == OldBank && !Staff[i].IsDead()
            Staff[i].MoveTo(Posts[i])
            Staff[i].EvaluatePackage()
        EndIf
        i += 1
    EndWhile
    Notice.Enable()
    Watch.Round(True)
    Return visitor
EndFunction
