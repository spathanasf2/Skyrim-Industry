Scriptname SIHeap extends SIPart
{Gold that the player drops lies there as what it is: purses, then sacks, then a heap. One number for each place rules,
and what one sees follows it. Things stand only where the player is, 128 at most in all, because Skyrim has frozen with
700 more on one spot. Everywhere else a place is one number and one mark.

The land hears of it. Coins of a town's market or road are of two kinds here: fresh ones, which the books do not know
yet, and those in the row mLies of the books. Before the evening the fresh ones go into the books, where people find
them. After it as much lies there as both say together. Whoever lifts gold that the books know asks them first, so nobody
gets a coin that somebody else has taken.}

SIFabric Property Books Auto
Int Property Visitor Auto
{The number of the player among the people of the books.}
MiscObject Property Gold Auto
Activator[] Property Shapes Auto
{0 purse, 1 sack, 2 large sack, 3 and 4 pieces of a heap}
Static Property Mark Auto
FormList Property Roads Auto
Location[] Property Towns Auto
{In the order of the land}
Float[] Property GateX Auto
Float[] Property GateY Auto
Keyword Property Home Auto
{Of the houses that the player can own.}
Cell[] Property Closed Auto
{The rooms of our bank. As in the player's houses, nobody comes by there.}
ObjectReference[] Property Beds Auto
{Every bed for rent in these towns. While the player owns one, nobody comes into its room.}
Int[] Property Inns Auto
{The town of each}
Float[] Property Walls Auto
{And the walls of its room, four for each: west, south, east and north.}
SIHeapMark[] Property Marks Auto
{Sixteen places at once}
Quest[] Property Finders Auto
{Of the stock game. In them somebody brings back what the player has dropped, asks for it or fights over it.}

Int[] Property Lies Auto Hidden
{Coins at each place}
Int[] Property Where Auto Hidden
{Whose it is in the books: 0 to 9 the market of a town, 16 to 25 its road, -1 nobody comes by, -2 and less the room that
the player has rented with the bed 0 and so on}
Int[] Property Fresh Auto Hidden
{For each number of Where: coins that the books do not know yet.}
Float Property Weight = -1.0 Auto Hidden
{Of one coin. Unknown after each load, because a plugin decides it.}
Bool Property Busy = False Auto Hidden
Int Property Heard = 0 Auto Hidden
{How often gold was dropped}

Int Property Most = 128 AutoReadOnly
{Things that stand there at one time, in all places together.}
Int Property Few = 50 AutoReadOnly
{Less than so many stay a coin of the stock game, for a beggar or a quest.}

Float[] slopeX
Float[] slopeY
Float[] laid ; How wide a heap was when its pieces were laid
Float[] free ; How wide the ground at a place is known to be free. Where it is not, all of it lies in purses
ObjectReference[] things
Int[] holds
Int[] at ; Which place a thing belongs to, or -1
ObjectReference[] around
ObjectReference[] fallen
Int[] amount
Int queued = 0
Float midX ; Of the place that is being laid
Float midY
Float midZ
Bool taking = False
Bool asked = False ; Somebody has called while the worker was at work
Bool told = False ; The land has new numbers
Int purses = 40 ; How many things may lie at a place with purses or sacks now, and at one with a heap
Int pieces = 128
Int beat = 0 ; Grows while somebody works
Int last = 0
Int still = 0

Event OnInit()
    If Lies.Length == 0
        slopeX = new Float[16]
        slopeY = new Float[16]
        laid = new Float[16]
        free = new Float[16]
        things = new ObjectReference[128]
        holds = new Int[128]
        at = new Int[128]
        fallen = new ObjectReference[16]
        amount = new Int[16]
        Where = new Int[16]
        Fresh = new Int[32]
        Int i = 0
        While i < 128
            at[i] = -1
            i += 1
        EndWhile
        i = 0
        While i < 16
            Marks[i].Clear() ; A plugin can only fill them
            i += 1
        EndWhile
        Lies = new Int[16]
    EndIf
EndEvent

; --- What others ask and tell

; The player has let gold fall. Nobody can pick up that coin while it becomes a purse.
Function Dropped(ObjectReference coin, Int n)
    Heard += 1
    If queued < 16 && Lies.Length > 0 && n >= Few
        fallen[queued] = coin
        amount[queued] = n
        queued += 1
        coin.BlockActivation()
        Wake(0.1)
    ElseIf n >= Few
        Stays(coin, n)
    EndIf ; Fewer always stay a coin of the stock game
EndFunction

; It stays a coin of the stock game. Skyrim keeps the count of what lies there in 16 bits, so more than 32,767 become
; another number for whoever picks them up [SkyrimSE.exe 1.7.104: 140160774, 140230FFD, 140751675]. So nobody can drop that
; much where no place is left. They keep it and read what the stock game says to whoever has no room to drop a thing.
Function Stays(ObjectReference coin, Int n)
    If n < 32768
        coin.BlockActivation(False)
    ElseIf Gone(coin)
        coin.Delete()
        Game.GetPlayer().AddItem(Gold, n, True)
        Debug.Notification(Game.GetGameSettingString("sNotEnoughRoomWarning"))
    EndIf
EndFunction

Function Wake(Float seconds)
    asked = True
    RegisterForSingleUpdate(seconds)
EndFunction

Function Loaded()
    Weight = -1.0
    Wake(0.1)
EndFunction

; For SIStreet, before the clock turns the day. Everything that was dropped since the last evening goes into the books.
; Returns the coins. What was picked up they know already.
Int Function Before()
    Vacate()
    Int n = 0
    Int w = 0
    While Fresh.Length > 0 && w < 26
        If Fresh[w] > 0
            n += Tell(w)
        EndIf
        w += 1
        If w == 10
            w = 16
        EndIf
    EndWhile
    Return n
EndFunction

; What lies in a room that the player no longer has is the town's from now on, as if it had just been dropped, and stays so
; if they rent the room again. A rent lasts a day. So if more than one evening is missing it is over, even if the stock
; script has not given the bed back yet.
Function Vacate()
    Bool over = (Utility.GetCurrentGameTime() + 0.2083) as Int - Books.sDays > 1
    ActorBase player = Game.GetPlayer().GetActorBase()
    Int k = Where.Length
    While k > 0
        k -= 1
        Int w = Where[k]
        If w < -1
            If over || Beds[-2 - w].GetActorOwner() != player
                If Where[k] == w ; Nobody else has asked meanwhile
                    w = Inns[-2 - w]
                    Where[k] = w
                    Fresh[w] = Fresh[w] + Lies[k]
                EndIf
            EndIf
        EndIf
    EndWhile
EndFunction

; For SIStreet, after the evening. Only makes a note.
Function News()
    told = True
    Wake(0.3)
EndFunction

; So many coins lie at place w of the books.
Int Function Sum(Int w)
    Int n = 0
    Int k = 0
    While k < 16
        If Where[k] == w
            n += Lies[k]
        EndIf
        k += 1
    EndWhile
    Return n
EndFunction

; How many things stand at place k, and what they hold together. A heap holds what the place holds.
Int Function Count(Int k)
    Int n = 0
    Int i = at.Find(k)
    While i >= 0
        n += 1
        i = Next(k, i)
    EndWhile
    Return n
EndFunction

Int Function Held(Int k)
    If laid[k] > 0.0
        Return Lies[k]
    EndIf
    Int n = 0
    Int i = at.Find(k)
    While i >= 0
        n += holds[i]
        i = Next(k, i)
    EndWhile
    Return n
EndFunction

ObjectReference Function Thing(Int k, Bool lastOne)
    Int i = at.Find(k)
    If lastOne
        i = at.RFind(k)
    EndIf
    If i < 0
        Return None
    EndIf
    Return things[i]
EndFunction

Int Function Next(Int k, Int i)
    If i >= 127
        Return -1
    EndIf
    Return at.Find(k, i + 1)
EndFunction

; --- The books

; The player's own coin is not in the books. So for a moment the books get what was dropped, and take it down as dropped.
Int Function Tell(Int w)
    Int n = Fresh[w]
    Fresh[w] = 0 ; Whoever lifts some of it meanwhile asks the books
    Int[] coin = Books.mCoin
    Int player = Visitor
    coin[player] = coin[player] + n
    Int got = Books.Drop(w, n)
    coin[player] = coin[player] - (n - got)
    Fresh[w] = Fresh[w] + (n - got)
    Return got
EndFunction

; The player lifts n coins that the books know. Returns how many of them nobody else has taken yet.
Int Function Fetch(Int w, Int n)
    n = Books.Pick_up(w, n)
    Int[] coin = Books.mCoin
    Int player = Visitor
    coin[player] = coin[player] - n ; They go into the real purse
    Return n
EndFunction

; After an evening: what others have taken is gone from the numbers. The things follow later, when nobody looks.
Function Leave()
    Int[] known = Books.mLies
    Int w = 0
    While known.Length > 25 && w < 26
        Int n = known[w] + Fresh[w]
        Int k = 0
        While k < 16
            If Where[k] == w && Lies[k] > 0
                If Lies[k] > n
                    Lies[k] = n
                EndIf
                n -= Lies[k]
            EndIf
            k += 1
        EndWhile
        w += 1
        If w == 10
            w = 16
        EndIf
    EndWhile
EndFunction

; --- One worker for everything that takes time

Event OnUpdate()
    If Lies.Length == 0 ; In a save that gets all this only now the land can have news before OnInit() is done
        RegisterForSingleUpdate(0.5)
        Return
    EndIf
    If Busy || taking
        ; If nothing has moved for half a minute, whoever was at work will not come back
        If beat != last
            last = beat
            still = 0
        EndIf
        still += 1
        If still < 60
            RegisterForSingleUpdate(0.5)
            Return
        EndIf
        taking = False
    EndIf
    Busy = True
    still = 0
    asked = False
    If told
        told = False
        Leave()
    EndIf
    While queued > 0
        ObjectReference coin = fallen[0]
        Int n = amount[0]
        Int i = 1
        queued -= 1
        While i <= queued
            fallen[i - 1] = fallen[i]
            amount[i - 1] = amount[i]
            i += 1
        EndWhile
        fallen[queued] = None
        Settle(coin, n)
    EndWhile
    Bool[] close = new Bool[16]
    Bool some = Look(close)
    Bool later = False
    Int k = 0
    While k < 16
        ObjectReference middle = Marks[k].GetReference()
        If middle
            beat += 1
            If close[k]
                If at.Find(k) < 0
                    Lay(k, middle)
                ElseIf !Follow(k, middle)
                    later = True
                EndIf
            EndIf
            If Lies[k] == 0 && at.Find(k) < 0
                Marks[k].Clear()
                middle.Delete()
            EndIf
        EndIf
        k += 1
    EndWhile
    Busy = False
    If queued > 0 || asked
        RegisterForSingleUpdate(0.1)
    ElseIf later
        RegisterForSingleUpdate(2.0)
    ElseIf some
        RegisterForSingleUpdate(5.0) ; In case no mark has told that somebody comes or goes
    EndIf
EndEvent

; Which places are near, and how many things each of them may have. Clears those that are far away or have too many now.
; Returns whether there is any place at all.
Bool Function Look(Bool[] close)
    Int small = 0
    Int large = 0
    Bool some = False
    Int k = 0
    While k < 16
        ObjectReference middle = Marks[k].GetReference()
        If middle
            some = True
            close[k] = Near(middle)
            If !close[k]
                Clear(k)
            ElseIf Lies[k] > 1200000 && free[k] > 0.0
                large += 1
            ElseIf Lies[k] > 0
                small += 1
            EndIf
        EndIf
        k += 1
    EndWhile
    purses = 40
    pieces = Most
    If large > 0 && small > 0
        purses = Most / 2 / small ; Half of them is kept for the heaps
    ElseIf small > 3
        purses = Most / small
    EndIf
    If purses > 40
        purses = 40
    EndIf
    If large > 0
        pieces = (Most - small * purses) / large
    EndIf
    k = 0
    While k < 16
        If close[k]
            If laid[k] == 0.0 && Count(k) > purses
                Clear(k)
            ElseIf laid[k] > 0.0 && Count(k) > pieces
                Heap(k, Marks[k].GetReference())
            EndIf
        EndIf
        k += 1
    EndWhile
    Return some
EndFunction

Bool Function Near(ObjectReference it)
    If Game.GetPlayer().GetDistance(it) > 9000.0
        Return False
    EndIf
    Cell room = it.GetParentCell()
    If !room
        Return False
    EndIf
    Return room.IsAttached()
EndFunction

; --- From the dropped gold to a place

Function Settle(ObjectReference coin, Int n)
    ; It has to come to rest first
    Int i = 0
    While i < 10 && !coin.Is3DLoaded()
        Utility.Wait(0.1)
        i += 1
    EndWhile
    Bool seen = coin.Is3DLoaded() ; Else the player is gone already, and nobody can feel out the ground
    Bool falls = seen
    Float z = coin.GetPositionZ()
    i = 0
    While falls && i < 10
        Utility.Wait(0.25)
        beat += 1
        Float now = coin.GetPositionZ()
        falls = Math.abs(now - z) > 0.5
        z = now
        i += 1
    EndWhile
    Int w = WhereIs(coin)
    Actor player = Game.GetPlayer()
    Int k = 0
    While k < 16 ; To what lies there already, if that does not bury the player
        If Lies[k] > 0 && Where[k] == w
            ObjectReference old = Marks[k].GetReference()
            If old && Near(old)
                If old.GetDistance(coin) < 300.0 && Room(k, old, Reach(Lies[k] + n), player)
                    If Gone(coin)
                        Add(k, n)
                        coin.Delete()
                        Clear(k)
                    EndIf
                    Return
                EndIf
            EndIf
        EndIf
        k += 1
    EndWhile
    k = Unused()
    If k < 0 ; Sixteen places are taken
        Stays(coin, n)
        Return
    EndIf
    Float r = Reach(n)
    Float x = coin.GetPositionX()
    Float y = coin.GetPositionY()
    ObjectReference middle = coin.PlaceAtMe(Mark)
    slopeX[k] = 0.0
    slopeY[k] = 0.0
    free[k] = r
    If seen && r > 40.0 ; Wider than the way to their feet: before them, or beside or behind them if there is no room
        Float d = r + 45.0
        Float turn = player.GetAngleZ()
        Float px = player.GetPositionX()
        Float py = player.GetPositionY()
        ObjectReference[] coins = new ObjectReference[4]
        Float[] ways = new Float[4]
        ways[0] = turn
        ways[1] = turn + 90.0
        ways[2] = turn - 90.0
        ways[3] = turn + 180.0
        Ring(middle, px + Math.sin(turn) * d, py + Math.cos(turn) * d, z, r * 0.7)
        i = 0
        While i < 4
            coins[i] = Feel(middle, px + Math.sin(ways[i]) * d, py + Math.cos(ways[i]) * d, z)
            i += 1
        EndWhile
        Utility.Wait(0.9)
        Bool fits = False
        i = 0
        While i < 4
            Float deep = coins[i].GetPositionZ()
            coins[i].Delete()
            beat += 1
            If !fits && Math.abs(deep - z) < d * 0.35
                Float there = px + Math.sin(ways[i]) * d
                Float beyond = py + Math.cos(ways[i]) * d
                If i > 0
                    Ring(middle, there, beyond, deep, r * 0.7)
                    Utility.Wait(0.9)
                EndIf
                fits = Level(k, r * 0.7, deep, coin)
                If fits
                    x = there
                    y = beyond
                    z = deep
                EndIf
            ElseIf i == 0
                Level(k, r * 0.7, z, coin) ; Those lie around the wrong place
            EndIf
            i += 1
        EndWhile
        If !fits
            free[k] = 0.0
            r = 74.0 ; Forty purses. Nobody is walled in by those, because they can be pushed aside
        EndIf
    EndIf
    If seen && (r <= 40.0 || free[k] == 0.0)
        Ring(middle, x, y, z, r * 0.7)
        Utility.Wait(0.9)
        Level(k, r * 0.7, z, coin)
    EndIf
    beat += 1
    middle.SetPosition(x, y, z)
    If !Gone(coin)
        middle.Delete()
        Return
    EndIf
    Marks[k].ForceRefTo(middle)
    Where[k] = w
    Add(k, n)
    coin.Delete()
EndFunction

; Whether so much more fits to a place: it must not bury the player, and there must be room for a wider heap.
Bool Function Room(Int k, ObjectReference middle, Float r, Actor player)
    If free[k] == 0.0
        r = 74.0
    EndIf
    If r + 30.0 >= middle.GetDistance(player)
        Return False
    ElseIf r <= 74.5 || r <= free[k] ; Forty purses fit everywhere
        Return True
    EndIf
    Ring(middle, middle.X, middle.Y, middle.Z, r * 0.7)
    Utility.Wait(0.9)
    beat += 1
    Float east = slopeX[k]
    Float north = slopeY[k]
    If Level(k, r * 0.7, middle.Z, middle)
        free[k] = r
        Return True
    EndIf
    slopeX[k] = east
    slopeY[k] = north
    Return False
EndFunction

Function Add(Int k, Int n)
    Int w = Where[k]
    Lies[k] = Lies[k] + n
    If w >= 0
        Fresh[w] = Fresh[w] + n
    EndIf
EndFunction

Int Function Unused()
    Int k = 0
    While k < 16
        If Lies[k] == 0
            If !Marks[k].GetReference()
                Return k
            EndIf
        EndIf
        k += 1
    EndWhile
    Return -1
EndFunction

; Takes the coin of the stock game out of the world. False if somebody has picked it up in the meantime.
Bool Function Gone(ObjectReference coin)
    If coin.IsDeleted()
        Return False
    EndIf
    coin.Disable()
    If !coin.IsDisabled() || coin.IsDeleted()
        Return False
    EndIf
    ; Whoever wanted to bring it back or to have it goes on with their day. As in the stock game when the player picks a
    ; thing up again. If not, the script of WIRemoveItem02 would put this very coin into the player's bag all the same
    Int i = Finders.Length
    While i > 0
        i -= 1
        ReferenceAlias found = Finders[i].GetAlias(0) as ReferenceAlias
        If found && Finders[i].IsRunning() && found.GetReference() == coin
            Finders[i].Stop()
        EndIf
    EndWhile
    Return True
EndFunction

; A coin falls to the ground and tells how high that is. Nobody can pick it up
ObjectReference Function Feel(ObjectReference middle, Float x, Float y, Float z)
    ObjectReference coin = middle.PlaceAtMe(Gold)
    coin.BlockActivation()
    coin.SetPosition(x, y, z + 40.0)
    Return coin
EndFunction

; Four coins around a place tell how the ground lies there, and whether it is free
Function Ring(ObjectReference middle, Float x, Float y, Float z, Float far)
    around = new ObjectReference[4]
    around[0] = Feel(middle, x + far, y, z)
    around[1] = Feel(middle, x - far, y, z)
    around[2] = Feel(middle, x, y + far, z)
    around[3] = Feel(middle, x, y - far, z)
EndFunction

; Out in the open one of the four may lie on something. In a room there must be space on all sides
Bool Function Level(Int k, Float far, Float z, ObjectReference it)
    Int odd = 0
    Int i = 0
    While i < 4
        If Math.abs(around[i].GetPositionZ() - z) > far * 0.5 + 10.0
            odd += 1
        EndIf
        i += 1
    EndWhile
    slopeX[k] = Slope(around[0], around[1], far)
    slopeY[k] = Slope(around[2], around[3], far)
    around = new ObjectReference[1]
    Return odd == 0 || (odd == 1 && !it.IsInInterior())
EndFunction

Float Function Slope(ObjectReference one, ObjectReference other, Float far)
    Float rise = (one.GetPositionZ() - other.GetPositionZ()) / (2.0 * far)
    one.Delete()
    other.Delete()
    If Math.abs(rise) > 0.5 ; A wall, a well, a table
        Return 0.0
    EndIf
    Return rise
EndFunction

Int Function WhereIs(ObjectReference it)
    Cell room = it.GetParentCell()
    Location spot = it.GetCurrentLocation()
    If room && Closed.Find(room) >= 0
        Return -1
    ElseIf spot && spot.HasKeyword(Home)
        Return -1
    EndIf
    Int t = 0
    While t < Towns.Length
        If it.IsInLocation(Towns[t])
            Return Rented(it, room, t)
        EndIf
        t += 1
    EndWhile
    If it.IsInInterior() || !Game.FindClosestReferenceOfAnyTypeInListFromRef(Roads, it, 1500.0)
        Return -1
    EndIf
    Int best = 0
    Float least = 1000000000.0
    t = 0
    While t < Towns.Length ; In thousands, or the squares grow too large
        Float x = (it.GetPositionX() - GateX[t]) / 1000.0
        Float y = (it.GetPositionY() - GateY[t]) / 1000.0
        If x * x + y * y < least
            least = x * x + y * y
            best = t
        EndIf
        t += 1
    EndWhile
    Return 16 + best
EndFunction

; The town's market, or the room there that the player has rented, if it lies in that.
Int Function Rented(ObjectReference it, Cell room, Int t)
    ActorBase player = Game.GetPlayer().GetActorBase()
    Int i = Beds.Length
    While i > 0
        i -= 1
        ObjectReference bed = Beds[i]
        If Inns[i] == t && bed.GetParentCell() == room && bed.GetActorOwner() == player
            Float x = it.GetPositionX()
            Float y = it.GetPositionY()
            Bool within = x > Walls[4 * i] && y > Walls[4 * i + 1] && x < Walls[4 * i + 2] && y < Walls[4 * i + 3]
            If within && Math.abs(it.GetPositionZ() - bed.GetPositionZ()) < 100.0 ; Not in the hall below
                Return -2 - i
            EndIf
        EndIf
    EndWhile
    Return t
EndFunction

; --- What one sees

; How far n coins reach from their middle
Float Function Reach(Int n)
    If n > 1200000
        Return Math.pow(1.213 * n, 0.33333)
    EndIf
    Int each = Piece(n, 40)
    Int many = (n + each - 1) / each
    If each <= 3000
        Return 10.5 * Math.sqrt(many) + 8.0
    EndIf
    If many > 18
        many = 18
    EndIf
    If each <= 8000
        Return 14.0 * Math.sqrt(many) + 15.0
    EndIf
    Return 22.0 * Math.sqrt(many) + 22.0
EndFunction

; Purses of 500, and if that makes more than so many, fuller ones, which become sacks
Int Function Piece(Int n, Int many)
    n = (n + many - 1) / many
    If n < 500
        Return 500
    EndIf
    Return n
EndFunction

Function Clear(Int k)
    Int i = at.Find(k)
    While i >= 0
        Remove(i)
        i = Next(k, i)
    EndWhile
    laid[k] = 0.0
EndFunction

Function Remove(Int i)
    ObjectReference one = things[i]
    things[i] = None
    holds[i] = 0
    at[i] = -1
    one.Delete()
    beat += 1
EndFunction

Function Lay(Int k, ObjectReference middle)
    Int n = Lies[k]
    Float r = Reach(n)
    ; Purses if there is no room, or if the player has come back and stands in the middle of it
    Bool tight = free[k] == 0.0 || middle.GetDistance(Game.GetPlayer()) < r + 20.0
    If n > 1200000 && !tight
        Heap(k, middle)
        Return
    EndIf
    midX = middle.X
    midY = middle.Y
    midZ = middle.Z
    Int each = Piece(n, purses)
    Int shape = 0
    Float wide = 10.5
    Float up = 2.0
    Float rise = 0.0
    If tight
        up = 2.0
    ElseIf each > 8000
        shape = 2
        wide = 22.0
        up = 6.0
        rise = 12.5
    ElseIf each > 3000
        shape = 1
        wide = 14.0
        up = 6.0
        rise = 8.5
    EndIf
    Int i = 0
    Int slot = -1
    While n > 0
        Int j = i
        Int layer = 0
        If shape > 0 && i >= 18
            If i < 30
                layer = 1
                j = i - 18
            ElseIf i < 37
                layer = 2
                j = i - 30
            Else
                layer = 3
                j = i - 37
            EndIf
        EndIf
        r = wide * Math.sqrt(j + 0.5)
        Float turn = 137.5 * j + 40.0 * layer
        Int has = each
        If has > n
            has = n
        EndIf
        Int new_ = at.Find(-1)
        If new_ < 0 ; No room for more things: the last one holds the rest
            If slot >= 0
                holds[slot] = holds[slot] + n
            EndIf
            Return
        EndIf
        slot = new_
        Float x = r * Math.sin(turn)
        Float y = r * Math.cos(turn)
        Place(slot, k, middle, shape, x, y, up + rise * layer, 0.0, 0.0, 77.0 * i)
        holds[slot] = has
        n -= has
        i += 1
    EndWhile
EndFunction

; How many pieces a heap of this width needs, ring by ring from the outside. Heap() goes the same way
Int Function Cover(Float r)
    Int n = 0
    Float ring = r - 25.0
    While ring > -1.0
        If ring > 0.0
            n += Math.Ceiling(6.2832 * ring / 46.0)
        Else
            n += 1
        EndIf
        ring = Inner(ring)
    EndWhile
    Return n
EndFunction

Float Function Inner(Float ring)
    If ring <= 0.0
        Return -2.0
    ElseIf ring - 37.0 > 18.0
        Return ring - 37.0
    EndIf
    Return 0.0
EndFunction

; A cone of coins, 0.65 as high as it reaches, covered with piles of coins at their own size. Pieces that lie there
; already move. If it would need more pieces than there may be, one sees a smaller one.
Function Heap(Int k, ObjectReference middle)
    midX = middle.X
    midY = middle.Y
    midZ = middle.Z
    Float r = Reach(Lies[k])
    laid[k] = r
    While Cover(r) > pieces && r > 40.0
        r -= 8.0
    EndWhile
    Float ring = r - 25.0
    Int slot = -1
    Bool fresh_ = False
    Int odd = 0
    While ring > -1.0
        Int many = 1
        Float high = (r - ring) * 0.65 - 7.0
        If ring > 0.0
            many = Math.Ceiling(6.2832 * ring / 46.0)
        Else
            high = (r - 35.0) * 0.65 - 4.0
        EndIf
        Int i = 0
        While i < many
            Float a = 360.0 * (i + 0.5 * odd) / many
            Float leanX = 0.0
            Float leanY = 0.0
            If ring > 0.0 ; It leans outward by 33 degrees
                leanY = 0.0 - Math.asin(0.545 * Math.sin(a))
                leanX = Math.asin(0.545 * Math.cos(a) / Math.cos(leanY))
            EndIf
            If !fresh_
                slot = Next(k, slot)
                If slot < 0
                    fresh_ = True
                EndIf
            EndIf
            If fresh_
                slot = at.Find(-1)
            EndIf
            If slot >= 0
                Float x = ring * Math.sin(a)
                Float y = ring * Math.cos(a)
                Place(slot, k, middle, 3 + (i + odd) % 2, x, y, high, leanX, leanY, 71.0 * i)
            EndIf
            i += 1
        EndWhile
        odd = 1 - odd
        ring = Inner(ring)
    EndWhile
    If !fresh_
        slot = Next(k, slot)
        While slot >= 0
            Remove(slot)
            slot = Next(k, slot)
        EndWhile
    EndIf
EndFunction

; Thing number slot of place k, so far from its middle and turned like this
Function Place(Int slot, Int k, ObjectReference middle, Int shape, Float x, Float y, Float z, Float a, Float b, Float c)
    ObjectReference one = things[slot]
    Bool first = !one
    If first
        one = middle.PlaceAtMe(Shapes[shape], 1, False, True)
        things[slot] = one
        at[slot] = k
    EndIf
    one.SetAngle(a, b, c)
    one.SetPosition(midX + x, midY + y, midZ + z + slopeX[k] * x + slopeY[k] * y)
    If first
        one.EnableNoWait()
    EndIf
    beat += 1
EndFunction

; Purses and sacks that the books no longer know go, the last one first, but only while the player does not see them.
; False if they do.
Bool Function Follow(Int k, ObjectReference middle)
    Actor player = Game.GetPlayer()
    If laid[k] > 0.0
        If Lies[k] > 1200000
            Float less = Math.abs(Reach(Lies[k]) - laid[k]) / laid[k]
            If less < 0.04
                Return True
            ElseIf less > 0.12 && Seen(k, player, True) ; More than the player can have taken since the last time
                Return False
            EndIf
            Heap(k, middle)
            Return True
        ElseIf Seen(k, player, True)
            Return False
        EndIf
        Clear(k)
        If Lies[k] > 0
            Lay(k, middle)
        EndIf
        Return True
    EndIf
    Int more = Held(k) - Lies[k]
    Bool first = True
    While more > 0
        If Seen(k, player, first)
            Return False
        EndIf
        first = False
        Int i = at.RFind(k)
        If holds[i] > more
            holds[i] = holds[i] - more
            more = 0
        Else
            more -= holds[i]
            Remove(i)
        EndIf
    EndWhile
    Return True
EndFunction

; Whether the player sees the uppermost thing of a place. Skyrim sends three rays from the picture to the middle of the
; thing, one above the other, and whoever walks past there stops all three [SkyrimSE.exe 1.7.104: 14074BBE0]. In a session
; that took a sack away before the player's eyes. So what is hidden has to be so a second later as well.
Bool Function Seen(Int k, Actor player, Bool twice)
    Bool sees = player.HasLOS(Thing(k, True))
    If !sees && twice
        Utility.Wait(1.0)
        beat += 1
        sees = player.HasLOS(Thing(k, True))
    EndIf
    Return sees
EndFunction

; --- The player lifts a purse, a sack or a load of the heap: as much of it as they can carry

Function Take(ObjectReference one, Actor who)
    If who != Game.GetPlayer()
        Return
    EndIf
    Int patience = 12
    While (Busy || taking) && patience > 0 ; Somebody is just laying something down
        Utility.Wait(0.25)
        patience -= 1
    EndWhile
    Int i = things.Find(one)
    If taking || Busy || i < 0
        Return
    EndIf
    taking = True
    beat += 1
    Int k = at[i]
    If laid[k] == 0.0
        i = at.RFind(k) ; Sacks lie on each other: the uppermost one
    EndIf
    Int all = holds[i] ; Others may have had a part of it, though one still sees it. Move() knows
    If laid[k] > 0.0
        all = 30000
    EndIf
    Bool any = Lies[k] > 0
    If any && Weight < 0.0 ; One purse tells what coin weighs here
        Float before_ = who.GetActorValue("InventoryWeight")
        Int first = all
        If first > 500
            first = 500
        EndIf
        first = Move(i, k, first, who)
        any = first > 0
        all -= first
        If any
            Weight = Rounded((who.GetActorValue("InventoryWeight") - before_) / first)
        EndIf
    EndIf
    If laid[k] > 0.0 && Weight == 0.0
        all = Lies[k] ; Nothing keeps anybody from taking the whole heap
    EndIf
    If all > Lies[k]
        all = Lies[k]
    EndIf
    If !any
        all = 0
    EndIf
    If all > 0 && Weight > 0.0
        Float room = (who.GetActorValue("CarryWeight") - who.GetActorValue("InventoryWeight")) / Weight
        If room < 1.0
            Debug.Notification("You cannot carry more. " + Lies[k] + " gold lies here.")
            all = 0
        ElseIf room < all
            all = room as Int
        EndIf
    EndIf
    If all > 0
        any = Move(i, k, all, who) > 0
        If any
            Debug.Notification(Lies[k] + " gold is left here.")
        EndIf
    EndIf
    If !any
        Debug.Notification("Others have been here before you.")
    ElseIf laid[k] > 0.0 && Lies[k] == 0
        Clear(k) ; The player has taken the whole heap, so they may see it go
    EndIf
    taking = False
    Wake(0.1)
EndFunction

; n coins of a thing go to the player, or fewer if others have had some of them. Returns how many.
Int Function Move(Int i, Int k, Int n, Actor who)
    If n > Lies[k]
        n = Lies[k]
    EndIf
    Int w = Where[k]
    Lies[k] = Lies[k] - n
    If w >= 0
        Int mine = Fresh[w]
        If mine > n
            mine = n
        EndIf
        Fresh[w] = Fresh[w] - mine
        Int more = n - mine
        If more > 0
            more = Fetch(w, more)
        EndIf
        Lies[k] = Lies[k] + (n - mine - more) ; Those are gone after the next news
        n = mine + more
    EndIf
    If laid[k] == 0.0
        holds[i] = holds[i] - n
        If holds[i] <= 0
            Remove(i)
        EndIf
    EndIf
    If n > 0
        who.AddItem(Gold, n)
    EndIf
    Return n
EndFunction

; What a coin weighs, found out with half of what somebody has. It goes into a box and back at once.
Float Function Weigh(Actor who, ObjectReference box)
    Int n = who.GetItemCount(Gold) / 2
    If n > 0
        Float before_ = who.GetActorValue("InventoryWeight")
        who.RemoveItem(Gold, n, True, box)
        Float after = who.GetActorValue("InventoryWeight")
        box.RemoveItem(Gold, n, True, who)
        Weight = Rounded((before_ - after) / n)
    EndIf
    Return Weight
EndFunction

; To a ten thousandth. Below half of that a coin weighs nothing.
Float Function Rounded(Float w)
    Return Math.Floor(w * 10000.0 + 0.5) / 10000.0
EndFunction
