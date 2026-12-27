Scriptname SILodging extends SIPart
{Rooms at the Bannered Mare and at the Bee and Barb as a scarce good.

In the stock game each inn has one bed for rent, and nobody but the player ever wants it. The land says every evening
how many rooms its strangers have taken, what the next one costs and how many found none. This script puts that into
the words of the keepers, says whose the bed is, and tells the books what the player has paid. Everywhere else a room
costs what it always did, and one is free.

The stock script RentRoomScript still takes the coin, gives the bed and takes it back a day later. Who comes to the inn
and lies down where is decided by people themselves. Their packages read Taken and Without, and SIUsher carries them
over the gap that nobody can walk.

Rooms are empty at noon and fill when the land turns, twelve minutes after seven. Whoever comes before that pays the
price of the day. Whoever comes later pays the more, the fewer are left.}

SIFabric Property Books Auto
SIUsher Property Porter Auto
{Another one than that of the guests, with the people below.}
Int[] Property Towns Auto
{The number of each inn's town in the land. This and the next four are in the order of the inns.}
ObjectReference[] Property Beds Auto
{The bed for rent. Its room is the inn.}
ActorBase[] Property Keepers Auto
{Whose it is while nobody has taken it.}
GlobalVariable[] Property Taken Auto
{0: the last bed is not taken by a lodger of ours. 1: one sleeps there. 2: they have sold it and lie on the floor.}
GlobalVariable[] Property Without Auto
{How many people without a bed are in the hall tonight.}
Int Property Most = 2 AutoReadOnly Hidden
{So many of them at most, one for two parties.}
Actor[] Property People Auto
{For each inn the lodger, then those without a bed.}
ObjectReference[] Property Kits Auto
{Their bedrolls on the floor, in the same order. What else they have beside them comes and goes with those.}
Faction Property Guild Auto
{Owns the bed while a lodger has it, and the bedrolls.}
GlobalVariable Property RoomCost Auto
{That of the stock game. Our record of it lets scripts set it.}
GlobalVariable Property Left Auto
{Rooms left where the player is. The answer "none left" asks it.}
GlobalVariable Property Here Auto
{1 where a lodger could sell the player their bed.}
GlobalVariable Property BedCost Auto
{What they ask for it.}
Quest[] Property Tellers Auto
{The quests whose sentences name RoomCost or BedCost. Each keeps a copy of the figure.}
MiscObject Property Gold Auto

Int Property Usual = 0 Auto Hidden
{What a room costs in the stock game, or in another mod.}
Int[] Property Rooms Auto Hidden
{Rooms left in each inn, what the next one costs, and who has the bed for rent: 0 nobody, 1 a lodger, 2 the player.}
Int[] Property Cost Auto Hidden
Int[] Property Holder Auto Hidden
Int[] Property Owed Auto Hidden
{What the player has paid for a room and the books do not know yet.}
Int Property Refused = 0 Auto Hidden
{How often the player asked and there was none. For tests, like the next one.}
Int Property Looks = 0 Auto Hidden

Bool told = False ; The land has spoken. Before that every inn is as in the stock game
Bool fresh = False ; And has said something new
Bool undressed = False ; All that is left to do had to wait, because the player looks at the place
Quest wish ; Of the Creation Club. It holds these beds while it runs, so they stay as they are
Bool stuck = False ; Another plugin has a RoomCost of its own that no script can set. So everybody pays that
Bool[] his ; Whether we know that the player has the bed
Float paidAt = -9.0 ; When they have last paid what a room costs
Float[] until ; When a bed that they bought from a lodger goes back. 0: they have rented it
Float[] ends ; When a rent ends. The stock script takes the bed back then, at about the same moment as we look. So it
; is a new rent only if they have also paid again
Int[] night ; The one for which that was
Int[] price ; What they have paid a lodger, likewise,
Int[] seller ; and who that is in the books
Int[] given ; What lies in that lodger's pocket, though the books have it already

Event OnInit()
    Usual = RoomCost.GetValueInt()
EndEvent

; Called after every evening, every absence and every load. Returns at once, so that nobody has to wait for the inns.
Function News()
    fresh = True
    told = True
    undressed = False
    RegisterForSingleUpdate(0.25)
EndFunction

; Called before the land reckons an evening, while its books are open. Whatever was paid since then goes in now, and
; what was paid for tonight a little later, when tonight's beds have been counted. Returns the coins, for tests.
Int Function Before()
    If !told
        Return 0
    EndIf
    Notice()
    Return Book(True)
EndFunction

; Whenever the player has come somewhere. The keeper there has to know the price before they are asked, and the rest
; takes a second or two. arriving: nobody has seen yet what lies on the floor there.
Function Look()
    If told && his
        Say()
    EndIf
    Work(True)
EndFunction

; Gold has left the player's bag and has gone nowhere. Perhaps to a keeper. The stock script is not done yet.
Function Paid(Int n)
    If told && n == RoomCost.GetValueInt()
        undressed = False
        paidAt = Utility.GetCurrentGameTime()
        RegisterForSingleUpdate(0.5)
    EndIf
EndFunction

; The keeper has said that there is none left.
Function Turned()
    Refused += 1
EndFunction

Event OnUpdate()
    If undressed
        Dress(False)
    Else
        Work(False)
    EndIf
EndEvent

Event OnUpdateGameTime()
    Work(False)
EndEvent

Function Work(Bool arriving)
    If !told
        Return
    EndIf
    If !his
        Begin()
    EndIf
    Float hours = Utility.GetCurrentGameTime() * 24.0
    RegisterForSingleUpdateGameTime(1.07 - (hours - (hours as Int))) ; At seven people leave, and at noon rooms are empty
    Bool news = fresh
    fresh = False
    If news
        wish = Game.GetFormFromFile(0xD63, "ccKRTSSE001_Altar.esl") as Quest
    EndIf
    Bool stock = wish && wish.IsRunning()
    Notice()
    Book(False)
    Int i = 0
    While i < Beds.Length
        news = Settle(i, stock) || news
        i += 1
    EndWhile
    Say()
    Dress(arriving)
    If news
        Porter.News() ; They may want to be somewhere else now
    EndIf
    Looks += 1
EndFunction

Function Begin()
    Rooms = new Int[8]
    Cost = new Int[8]
    Holder = new Int[8]
    until = new Float[8]
    ends = new Float[8]
    Owed = new Int[8]
    night = new Int[8]
    price = new Int[8]
    seller = new Int[8]
    given = new Int[8]
    his = new Bool[8]
EndFunction

; The night for which a room is let now, by the number that the books give its evening. It lasts from noon to noon.
Int Function Night_of(Float now)
    Return (now + 0.5) as Int
EndFunction

; Whose is each bed? If it has become the player's without our help, they have paid the keeper what the sentence said
; there.
Function Notice()
    If !his
        Return
    EndIf
    Float now = Utility.GetCurrentGameTime()
    ActorBase player = Game.GetPlayer().GetActorBase()
    Int i = Beds.Length
    While i > 0
        i -= 1
        Bool has = Beds[i].GetActorOwner() == player
        If has && until[i] > 0.0 && now >= until[i]
            has = False
            until[i] = 0.0
            Beds[i].SetActorOwner(Keepers[i])
        EndIf
        If has && (!his[i] || (until[i] == 0.0 && now >= ends[i] && paidAt > ends[i] - 0.5))
            his[i] = True
            ends[i] = now + 1.0
            If stuck
                Owed[i] = Owed[i] + Usual
            Else
                Owed[i] = Owed[i] + Cost[i]
            EndIf
            night[i] = Night_of(now)
        ElseIf !has
            his[i] = False
            until[i] = 0.0
        EndIf
    EndWhile
EndFunction

; How many rooms are left, what one costs, and who has the bed for rent. A player who has paid keeps it, also in a full
; house. Nobody else is put before anybody. True if somebody comes or goes because of it.
Bool Function Settle(Int i, Bool stock)
    Int t = Towns[i]
    Int all = 0
    If !stock
        all = Books.mBeds[t]
    EndIf
    Int free = 1 ; If nobody in this town lets rooms, or a story needs the bed, everything is as in the stock game
    Int asked = Usual
    Int crowd = 0
    If all > 0
        If Books.sDays >= Night_of(Utility.GetCurrentGameTime())
            asked = Books.Asks(t)
            free = all - Books.mSlept[t]
            If asked == 0 || free < 1
                free = 0
                asked = Usual
                crowd = (Books.mOutside[t] + 1) / 2
                If crowd > Most
                    crowd = Most
                EndIf
            EndIf
        Else ; Last night's guests have gone, and tonight's are not here yet
            free = all
            asked = Books.mBed[t]
        EndIf
    EndIf
    Int lodger = 0
    Int who = 0
    If his[i]
        who = 2
        If until[i] > 0.0
            lodger = 2
        EndIf
    ElseIf free < 1
        who = 1
        lodger = 1
    EndIf
    If who == 1 && Beds[i].GetFactionOwner() != Guild
        Beds[i].SetFactionOwner(Guild)
    ElseIf who == 0 && Beds[i].GetFactionOwner() == Guild
        Beds[i].SetActorOwner(Keepers[i])
    EndIf
    Rooms[i] = free
    Cost[i] = asked
    Holder[i] = who
    Bool moves = Taken[i].GetValueInt() != lodger || Without[i].GetValueInt() != crowd
    Taken[i].SetValueInt(lodger)
    Without[i].SetValueInt(crowd)
    Return moves
EndFunction

; What the keeper and the lodger say where the player is now.
Function Say()
    Cell place = Game.GetPlayer().GetParentCell()
    Int asked = Usual
    Int free = 1
    Int bed = 0
    Int i = Beds.Length
    While i > 0
        i -= 1
        If Beds[i].GetParentCell() == place
            asked = Cost[i]
            free = Rooms[i]
            If Holder[i] == 1
                bed = Books.Last_bed(Towns[i])
            EndIf
        EndIf
    EndWhile
    Left.SetValueInt(free)
    Here.SetValueInt((bed > 0) as Int)
    Tell(RoomCost, asked)
    Tell(BedCost, bed)
EndFunction

; A sentence shows the quest's own copy of a figure, which has to be renewed.
Function Tell(GlobalVariable figure, Int value)
    If figure.GetValueInt() == value
        Return
    EndIf
    figure.SetValueInt(value)
    If figure == RoomCost
        stuck = figure.GetValueInt() != value
    EndIf
    Int i = Tellers.Length
    While i > 0
        i -= 1
        If Tellers[i].IsRunning() ; A quest that has not begun copies the figure when it does
            Tellers[i].UpdateCurrentInstanceGlobal(figure)
        EndIf
    EndWhile
EndFunction

; A lodger has agreed to give up the bed. The coin goes from hand to hand, and the bed is the player's until noon.
Function Buy(Actor lodger)
    Actor player = Game.GetPlayer()
    Int n = BedCost.GetValueInt()
    Int i = People.Find(lodger) / (Most + 1)
    If n < 1 || !his || Taken[i].GetValueInt() != 1 || player.GetItemCount(Gold) < n
        Return
    EndIf
    Int who = Books.mSleeper[Towns[i]]
    Float now = Utility.GetCurrentGameTime()
    his[i] = True ; First, or it would look like a rent
    until[i] = Night_of(now) as Float + 0.5
    night[i] = Night_of(now)
    seller[i] = who
    price[i] = price[i] + n
    given[i] = given[i] + n
    Beds[i].SetActorOwner(player.GetActorBase())
    player.RemoveItem(Gold, n, False, lodger)
    Taken[i].SetValueInt(2)
    lodger.EvaluatePackage() ; To get up takes longer than the rest of this
    Work(False)
EndFunction

; Everything that the player has paid goes into the books, once. The player is a guest like all others and takes a
; room. asked: the land wants to know it before it goes on. Without that nothing goes in while it is reckoning, or
; while more than one evening is missing.
Int Function Book(Bool asked)
    If !his || Books.sPhase != 4 || (!asked && (Utility.GetCurrentGameTime() + 0.2083) as Int - Books.sDays > 1)
        Return 0
    EndIf
    Int sum = 0
    Int i = Beds.Length
    While i > 0
        i -= 1
        Int n = price[i]
        If n > 0
            price[i] = 0
            Pay(Towns[i], seller[i], n, night[i])
            sum += n
        EndIf
        n = Owed[i]
        If n > 0 && Books.sDays >= night[i] ; Before that nobody has counted tonight's beds
            Owed[i] = 0
            Pay(Towns[i], -1, n, night[i])
            sum += n
        EndIf
        If given[i] > 0
            Empty(i)
        EndIf
    EndWhile
    Return sum
EndFunction

; who: whose bed it was, -1 for a free room. Every deed takes the coin of the player from place 510. The stock script
; has destroyed it, so here it only comes back.
Function Pay(Int t, Int who, Int n, Int when)
    Int[] coin = Books.mCoin
    coin[510] = coin[510] + n
    Bool tonight = Books.sDays == when
    Int rest = n
    If tonight
        If who >= 0 || Books.Asks(t) > 0
            rest -= Books.Room_for(t, n)
        EndIf
        ; They were there before the others, for less than a bed costs now. So one of those has none
        If rest == n && who < 0
            Int[] slept = Books.mSlept
            If slept[t] < Books.mBeds[t]
                slept[t] = slept[t] + 1
            Else
                Int[] outside = Books.mOutside
                outside[t] = outside[t] + 1
            EndIf
        EndIf
    EndIf
    If who < 0
        who = Books.mHost[t]
    EndIf
    If who < 0
        who = t ; The town has no inn now. The hall takes it
    EndIf
    If rest > 0
        rest -= Books.Gift(who, rest)
    EndIf
    If rest > 0
        coin[510] = coin[510] - rest
    EndIf
EndFunction

; The coin in the pocket of a lodger is one that the books have already. So it goes as soon as nobody can see them any
; more. What is missing the player has taken back, and that was a theft.
Function Empty(Int i)
    Actor who = People[i * (Most + 1)]
    If who.Is3DLoaded() || (who.GetParentCell() == Beds[i].GetParentCell() && !who.IsDisabled())
        Return
    EndIf
    Int have = who.GetItemCount(Gold)
    Int missing = given[i] - have
    given[i] = 0
    If have > 0
        who.RemoveItem(Gold, have, True)
    EndIf
    If missing > 0
        missing = Books.Take(seller[i], missing) ; Also if a bed costs more than a robber's sack holds
        Int[] coin = Books.mCoin
        coin[510] = coin[510] - missing ; It is in the player's bag, not in the books
    EndIf
EndFunction

; Bedrolls and what belongs to them. Nothing comes or goes before the player's eyes. If they sit there and look at the
; place, it waits until they look away.
Function Dress(Bool arriving)
    Actor player = Game.GetPlayer()
    Cell place = player.GetParentCell()
    Int hour = ((Utility.GetCurrentGameTime() * 24.0) as Int) % 24
    Bool evening = hour >= 19 || hour < 7
    undressed = False
    Int i = Kits.Length
    While i > 0
        i -= 1
        ObjectReference kit = Kits[i]
        Cell inn = kit.GetParentCell()
        Int n = i % (Most + 1)
        Int row = i / (Most + 1)
        Bool wanted = Taken[row].GetValueInt() == 2
        If n > 0
            wanted = Without[row].GetValueInt() >= n
        EndIf
        wanted = wanted && evening
        If !wanted && People[i].GetParentCell() == inn && !People[i].IsDead()
            wanted = !kit.IsDisabled() ; They have not got up yet
        EndIf
        If wanted == kit.IsDisabled()
            If !arriving && inn == place && !Unseen(kit, player)
                undressed = True
            ElseIf wanted
                kit.Enable()
            Else
                kit.Disable()
            EndIf
        EndIf
    EndWhile
    If undressed
        RegisterForSingleUpdate(5.0)
    EndIf
EndFunction

; On another floor, or more than about 100 degrees away from where the player looks.
Bool Function Unseen(ObjectReference thing, Actor player)
    Float up = thing.GetPositionZ() - player.GetPositionZ()
    If up > 150.0 || up < -150.0
        Return True
    EndIf
    Float x = thing.GetPositionX() - player.GetPositionX()
    Float y = thing.GetPositionY() - player.GetPositionY()
    Float turn = player.GetAngleZ()
    Return x * Math.Sin(turn) + y * Math.Cos(turn) < -0.17 * Math.Sqrt(x * x + y * y)
EndFunction
