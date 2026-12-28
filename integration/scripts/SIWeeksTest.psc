Scriptname SIWeeksTest extends Quest
{Some weeks in Whiterun and Riften with everything that the land shows: a payday in person and one that is robbed, the
inns, the rooms, a barter window at an inn and at a smith's, journeys, a save with a death and a load, gold by the road, a
rain of gold, and an inn without a bed. Not part of the mod.

It sets no number of the land. It lets the clock go on, goes where the plan of session_weeks.py says, does what a player
could do there, and writes down what comes of it. The masters choose their paydays, so the books say when to be at a farm.
Nobody sits at the keyboard.}

SIFabric Property Books Auto
SIFabricClock Property Clock Auto
SIWares Property Wares Auto
SIRooms Property Rooms Auto
SIUsher Property Usher Auto
SIStreet Property Crier Auto
SIBranch Property Branch Auto
SIPayBag[] Property Bags Auto
{The pay of each farm with a line, in the order of session_weeks.FARMS.}
SIHeap Property Heap Auto
; The plan, stop by stop
Int[] Property Kinds Auto
{0 and 1 an inn, 2 and 3 a street, 4 and 5 a merchant, 6 and 7 a journey to a town, 8 a save, a death and a load, 9 and 10 a
payday that is seen and one that is robbed, 11 gold by the road, 12 what is left of it, 13 a rain of gold, 14 all beds.}
Int[] Property Whens Auto
{How many evenings after the last one the player comes there. Below nought: before the evening on which this farm pays. -999:
on a day after a thin evening on which no farm pays. 999: at once.}
Float[] Property Hours Auto
String[] Property Titles Auto
; The places. Whiterun comes first everywhere
ObjectReference[] Property Inns Auto
{Something that stands in each inn.}
Float[] Property Views Auto
{Where the player stands there: x, y, z and heading.}
ObjectReference[] Property Streets Auto
ObjectReference[] Property Coaches Auto
{Where the carriages stop.}
ObjectReference Property Road Auto
{Between two towns, where carts go by.}
ObjectReference Property Quiet Auto
GlobalVariable[] Property Signs Auto
{How many sit at each inn tonight.}
Int[] Property Ranks Auto
{From which number on each guest of an inn comes.}
ObjectReference[] Property Boards Auto
{The first ones of each room. The same goes for lamps and glow.}
ObjectReference[] Property Lamps Auto
ObjectReference[] Property Glow Auto
Actor[] Property Traders Auto
ObjectReference[] Property Chests Auto
Int[] Property Errands Auto
Int[] Property Buys Auto
{The place of what they buy there in Wares.Plain.}
Actor[] Property Talkers Auto
{They begin to talk to a new player by themselves, and nobody would answer them here.}
MiscObject Property Errand Auto
MiscObject Property Gold Auto
GlobalVariable Property GameHour Auto

String log = "SIWeeksTest"
Actor player
Bool started = False
Int shot = 0
Int inn = 0 ; Where the player was last
Int by = -1 ; Where the gold lies, as a place of the books: 0 to 9 the market of a town, 16 to 25 its road
SIPayer purse ; The pocket of whoever paid at the last farm
Int paid = 0 ; and at which stop that was
; Pictures of the screen: how many, how long altogether, the longest, and when the last one came
Int beats = 0
Float frames = 0.0
Float longest = 0.0
Float mark = 0.0

Event OnInit()
    If !started
        started = True
        RegisterForSingleUpdate(6.0)
    EndIf
EndEvent

Event OnUpdate()
    SIAlone.Settle()
    Debug.OpenUserLog(log)
    Debug.SetGodMode(True)
    Game.ForceFirstPerson()
    player = Game.GetPlayer()
    Int i = 0
    While i < Talkers.Length
        Talkers[i].Disable()
        i += 1
    EndWhile
    player.AddItem(Gold, 1000, True)
    player.MoveTo(Quiet)
    Evening(0)
    Say("land," + Clock.Joined + "," + Books.sSeed + "," + Clock.Version)
    i = 0
    While i < Kinds.Length
        Visit(i)
        i += 1
    EndWhile
    Say("done," + shot)
    Debug.CloseUserLog(log)
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

Function Visit(Int i)
    Int kind = Kinds[i]
    Come(Whens[i], Hours[i])
    If purse
        Own()
    EndIf
    If kind < 2
        inn = kind
        Ready(i)
        player.MoveTo(Inns[inn])
        player.SetPosition(Views[inn * 4], Views[inn * 4 + 1], Views[inn * 4 + 2])
        player.SetAngle(0.0, 0.0, Views[inn * 4 + 3])
        Arrive(i)
        Guests(i, 0)
        Utility.Wait(8.0) ; Whoever is there looks for a seat
        Sit(i)
        Guests(i, 2)
        Picture(i)
    ElseIf kind < 4
        Street(i, kind - 2)
    ElseIf kind < 6
        Trade(i, kind - 4)
    ElseIf kind < 8
        Journey(i, kind - 6)
    ElseIf kind == 8
        Again(i)
    ElseIf kind < 11
        Payday(i, kind - 9)
    ElseIf kind < 13
        Gold(i, kind == 11)
    ElseIf kind == 13
        Rain(i)
    Else
        Beds(i)
    EndIf
    Numbers(i)
EndFunction

; --- The days

Float Function Now()
    Return Utility.GetCurrentGameTime() * 24.0
EndFunction

; Waits evening by evening, because a master can change their mind until the evening before.
Function Come(Int when, Float hour)
    If when == 999
        Return
    ElseIf when >= 0
        Until(Books.sDays + when, hour)
        Return
    EndIf
    Int looks = 12
    While looks > 0 && !Fits(when)
        Until(Books.sDays + 1, 20.2)
        looks -= 1
    EndWhile
    Until(Books.sDays, hour)
EndFunction

Bool Function Fits(Int when)
    If when > -999
        Return Books.mPayon[-when] == Books.sDays + 1
    EndIf
    Int f = 16
    While f < 19
        If Books.mPayon[f] == Books.sDays + 1
            Return False
        EndIf
        f += 1
    EndWhile
    Return Signs[0].GetValueInt() < 8
EndFunction

; Waits in a quiet room, at most a whole day at once, as the window for waiting does. After each evening the player lets
; the land work off its day.
Function Until(Int day, Float hour)
    player.MoveTo(Quiet)
    Utility.Wait(1.0)
    If hour >= 19.0 ; Then the next day of the land has begun
        day -= 1
    EndIf
    Float goal = day * 24.0 + hour
    Float left = goal - Now()
    Int before = Clock.Today()
    Int heard = Usher.Heard
    While left > 0.01
        If left > 24.0
            GameHour.SetValue(GameHour.GetValue() + 24.0)
        Else
            GameHour.SetValue(GameHour.GetValue() + left)
        EndIf
        Utility.Wait(0.5)
        left = goal - Now()
        If Clock.Today() > before
            Evening(heard)
            before = Clock.Today()
            heard = Usher.Heard
        EndIf
    EndWhile
EndFunction

; Until the books are on the day of the calendar and everybody has heard of it. heard is how often they had before.
Function Evening(Int heard)
    Float began = Utility.GetCurrentRealTime()
    Rest()
    Bool open = True
    While open && mark - began < 90.0
        Look(20)
        open = Clock.Behind() != 0
    EndWhile
    Float took = mark - began
    While Usher.Heard <= heard && Utility.GetCurrentRealTime() - began < 120.0
        Utility.Wait(0.2)
    EndWhile
    Say("evening," + Books.sDays + "," + took + "," + frames / beats + "," + longest + "," + (Usher.Heard - heard))
    Utility.Wait(1.5) ; Wares and rooms have heard of it at the same moment as the guests
    String row = "books," + Books.sDays
    Int k = 0
    While k < Clock.Shown.Length
        row += "," + Books.mSign[Clock.Shown[k]]
        k += 1
    EndWhile
    Say(row)
    Float since = Utility.GetCurrentRealTime()
    While Usher.Pockets.Ready != Books.sDays && Utility.GetCurrentRealTime() - since < 20.0
        Utility.Wait(0.2)
    EndWhile
    If Usher.Pockets.Now() >= 21
        Return ; Hours went by at once, and they have drunk some of it already
    EndIf
    row = "purse," + Books.sDays
    k = 0
    While k < Ranks.Length
        row += "," + Usher.Pockets.Guest(k).Mugs
        k += 1
    EndWhile
    Say(row)
    row = "tonight," + Books.sDays
    k = 0
    While k < Ranks.Length
        row += "," + Tonight(k)
        k += 1
    EndWhile
    Say(row)
EndFunction

; What the homes of a guest leave at the inn tonight, by the books.
Int Function Tonight(Int f)
    Int n = 0
    Int i = Usher.Pockets.Next(f, -1)
    While i >= 0
        n += Books.mTonight[Usher.Pockets.Home0 + i]
        i = Usher.Pockets.Next(f, i)
    EndWhile
    Return n
EndFunction

; What the street says, and how smoothly the game runs here.
Function Numbers(Int i)
    Rest()
    Look(60)
    Bool answers = Branch.Refresh()
    String row = "stop," + i + "," + Books.sDays + "," + Books.sPhase + "," + Now() + "," + frames / beats
    row += "," + longest + "," + (answers as Int) + "," + Branch.DayNumber + "," + Branch.VaultCoin
    Say(row + "," + Branch.VaultBox.GetItemCount(Branch.Gold))
    row = "street," + i
    Int k = 0
    While k < Clock.Street.Length
        row += "," + Clock.Street[k].GetValueInt()
        k += 1
    EndWhile
    Say(row)
EndFunction

Function Rest()
    beats = 0
    frames = 0.0
    longest = 0.0
    mark = Utility.GetCurrentRealTime()
EndFunction

; Each of these calls waits for the next picture of the screen.
Function Look(Int times)
    mark = Utility.GetCurrentRealTime()
    While times > 0
        Float moment = Utility.GetCurrentRealTime()
        beats += 1
        frames += moment - mark
        If moment - mark > longest
            longest = moment - mark
        EndIf
        mark = moment
        times -= 1
    EndWhile
EndFunction

; --- The inns

Int Function Inside()
    Cell here = Inns[inn].GetParentCell()
    Int many = 0
    Int k = 0
    While k < Ranks.Length
        If Usher.People[inn * Ranks.Length + k].GetParentCell() == here
            many += 1
        EndIf
        k += 1
    EndWhile
    Return many
EndFunction

; How many guests of this inn have a reason to be there tonight.
Int Function Wanted()
    Int want = 0
    Int k = 0
    While k < Ranks.Length
        If inn == 0
            want += (Usher.Pockets.Guest(k).Mugs > 0) as Int
        Else
            want += (Ranks[k] <= Signs[inn].GetValueInt()) as Int
        EndIf
        k += 1
    EndWhile
    Return want
EndFunction

; The player has just come in. How many are there, how long does it take until all are, and where is each first seen who
; comes later? Looks for three seconds at least and twelve at most. A round takes a third of a second.
Function Arrive(Int i)
    Cell here = Inns[inn].GetParentCell()
    Int want = Wanted()
    Bool[] met = new Bool[32]
    Bool first = True
    Int before = -1
    Int there = 0
    Float began = Utility.GetCurrentRealTime()
    Float spent = 0.0
    While spent < 3.0 || (there != want && spent < 12.0)
        there = 0
        Int k = 0
        While k < Ranks.Length
            Actor who = Usher.People[inn * Ranks.Length + k]
            Bool inside = who.GetParentCell() == here
            If inside
                there += 1
                If !met[k] && !first
                    Say("came," + i + "," + k + "," + spent + "," + who.GetPositionX() + "," + who.GetPositionY())
                EndIf
            EndIf
            met[k] = inside
            k += 1
        EndWhile
        spent = Utility.GetCurrentRealTime() - began
        If there != before
            Say("entered," + i + "," + spent + "," + there)
            before = there
        EndIf
        first = False
        Utility.Wait(0.2)
    EndWhile
EndFunction

; People near the player choose anew every fifteen seconds or so, and somebody who stands before a bench may need that long.
; So it waits until everybody sits who wants to, twenty seconds at most.
Function Sit(Int i)
    Float began = Utility.GetCurrentRealTime()
    Int up = Standing()
    While up > 0 && Utility.GetCurrentRealTime() - began < 20.0
        Utility.Wait(1.0)
        up = Standing()
    EndWhile
    Say("sit," + i + "," + (Utility.GetCurrentRealTime() - began) + "," + up)
EndFunction

; How many are there for a seat and have none. Of the two packages for an inn the first is that of those who sit. The usher
; sends somebody aside for a while who has found no way to a seat, and that person waits for one as well.
Int Function Standing()
    Cell here = Inns[inn].GetParentCell()
    Int up = 0
    Int k = 0
    While k < Ranks.Length
        Actor who = Usher.People[inn * Ranks.Length + k]
        If who.GetParentCell() == here && who.GetSitState() != 3
            Int way = Usher.Evenings.Find(who.GetCurrentPackage())
            up += (way >= 0 && (way % 2 == 0 || Aside(who))) as Int
        EndIf
        k += 1
    EndWhile
    Return up
EndFunction

Bool Function Aside(Actor who)
    Return who.GetActorValue("Variable07") as Int == 1
EndFunction

; Somebody who has waited until the evening comes in a little later. How long until as many are there as the land says?
; On 27 December 2026 all of them were there, and four seconds later, when the player came in, two or three were back in
; the closed room. So this waits until the usher is done, and writes down every change until then.
Function Ready(Int i)
    Int want = Wanted()
    Float began = Utility.GetCurrentRealTime()
    Int before = -1
    Int there = Inside()
    Bool waits = True
    While waits
        If there != before
            Say("inside," + i + "," + (Utility.GetCurrentRealTime() - began) + "," + there)
            before = there
        EndIf
        waits = (there != want || !Usher.Settled) && Utility.GetCurrentRealTime() - began < 60.0
        If waits
            Utility.Wait(0.5)
            there = Inside()
        EndIf
    EndWhile
    Say("ready," + i + "," + there + "," + (Utility.GetCurrentRealTime() - began) + "," + (Usher.Settled as Int))
EndFunction

; While a bard sings, a quest of the stock game takes up to five people out of their seats and lets them stand around him. For
; that it has a package for each of the five.
Bool Function Listens(Package wish)
    Return wish && wish.GetFormID() >= 0x108EDC && wish.GetFormID() <= 0x108EE0
EndFunction

; Each guest who is there or wants to be: the place, whether they are there, what they are about (1 the inn, 3 the inn, but
; they have found no way to a seat and stand aside, 4 the bard, 2 home, 0 something else), whether they sit, where, and the
; coin in their pocket. Whoever was sent aside and still has the package for a seat has not heard it, and that is a 1.
; After hours that went by at once somebody in the closed room may still have the package of the evening before. The usher
; leaves them there, so that is no wish.
Function Guests(Int i, Int turn)
    Cell here = Inns[inn].GetParentCell()
    Int k = 0
    While k < Ranks.Length
        Actor who = Usher.People[inn * Ranks.Length + k]
        Package wish = who.GetCurrentPackage()
        Bool inside = who.GetParentCell() == here
        Int about = 0
        Int way = Usher.Evenings.Find(wish)
        If way >= 0
            about = (inside || Usher.Meant(inn * Ranks.Length + k)) as Int
            If about == 1 && way % 2 == 1 && Aside(who)
                about = 3
            EndIf
        ElseIf Usher.Homes.Find(wish) >= 0
            about = 2
        ElseIf Listens(wish)
            about = 4
        EndIf
        If inside || about == 1 || about == 3
            String row = i + "," + turn + "," + k + "," + (inside as Int) + "," + about + "," + who.GetSitState()
            row += "," + who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetPositionZ()
            Say("guest," + row + "," + who.GetItemCount(Gold))
        EndIf
        k += 1
    EndWhile
EndFunction

; Save, death and load in the middle of the evening, in the full inn. After it the land tells everybody once more.
Function Again(Int i)
    Int heard = Usher.Heard
    Bool loaded = SIAlone.Survive(log)
    Debug.SetGodMode(True)
    Float began = Utility.GetCurrentRealTime()
    While Usher.Heard <= heard && Utility.GetCurrentRealTime() - began < 30.0
        Utility.Wait(0.5)
    EndWhile
    Say("loaded," + i + "," + (loaded as Int) + "," + (Usher.Heard - heard))
    Utility.Wait(3.0)
    Guests(i, 0)
    While !Usher.Settled && Utility.GetCurrentRealTime() - began < 60.0
        Utility.Wait(0.5)
    EndWhile
    Utility.Wait(6.0) ; Whoever had to come in by the door looks for a seat
    Sit(i)
    Guests(i, 2)
    Picture(i)
EndFunction

; --- What a player can do for the land and against it

; Stands beside the desk of a farm until everybody has had a turn. The second time the player takes the bag after two of them.
; Whoever pays has coin of their own in the same pocket. That stays there, and what is left of it later says how much it was.
Function Payday(Int i, Int k)
    SIPayBag bag = Bags[k]
    SIPayline line = bag.Line
    Int laid = Books.mLaid[bag.Farm]
    player.MoveTo(line.Desk, 300.0, -300.0, 60.0)
    player.SetAngle(5.0, 0.0, player.GetAngleZ() + player.GetHeadingAngle(line.Desk))
    Float began = Utility.GetCurrentRealTime()
    GameHour.SetValue(17.52)
    While bag.Stage < 4 && Utility.GetCurrentRealTime() - began < 30.0
        Utility.Wait(0.5)
    EndWhile
    Int looks = 0
    While looks < 20 && !(looks > 3 && Near(line)) ; They come from the fields, and whoever pays from their work
        Utility.Wait(8.0)
        looks += 1
        String row = "come," + i + "," + (Utility.GetCurrentRealTime() - began) + "," + bag.Stage + "," + line.Many
        Say(row + "," + bag.Payer.GetDistance(line.Desk) + "," + First(line))
    EndWhile
    Picture(i)
    If GameHour.GetValue() < 18.01
        GameHour.SetValue(18.01)
    EndIf
    began = Utility.GetCurrentRealTime()
    Int taken = 0
    While bag.Stage < 6 && line.Next < 1 && Utility.GetCurrentRealTime() - began < 40.0
        Utility.Wait(0.5)
    EndWhile
    While line.Paying && Utility.GetCurrentRealTime() - began < 100.0
        If k == 1 && taken == 0 && line.Next >= 2
            taken = line.Purse().Lies
            bag.Payer.RemoveItem(Gold, taken, True, player)
        EndIf
        Utility.Wait(0.5)
    EndWhile
    String told = "line," + i + "," + bag.Day + "," + laid + "," + line.Many + "," + line.Next
    Say(told + "," + taken + "," + bag.Payer.GetItemCount(Gold))
    Int n = 0
    While n < line.Many
        Actor who = line.Hands[n]
        String row = Usher.People.Find(who) + "," + line.Due[n] + "," + line.Got[n] + "," + who.GetItemCount(Gold)
        Say("hand," + i + "," + n + "," + row)
        n += 1
    EndWhile
    purse = line.Purse()
    paid = i
EndFunction

; The evening is over, and what was left of the bag goes out of that pocket. The rest is coin of their own.
Function Own()
    Float began = Utility.GetCurrentRealTime()
    While purse.Pays && Utility.GetCurrentRealTime() - began < 10.0
        Utility.Wait(0.5)
    EndWhile
    Say("own," + paid + "," + purse.Who().GetItemCount(Gold) + "," + purse.Lies)
    purse = None
EndFunction

Bool Function Near(SIPayline line)
    Return line.Many > 0 && line.Purse().Who().GetDistance(line.Desk) < line.Reach && First(line) < line.Reach
EndFunction

; How far the first one is from the desk.
Float Function First(SIPayline line)
    If line.Many == 0
        Return 99999.0
    EndIf
    Return line.Hands[line.Next].GetDistance(line.Marks[0])
EndFunction

; Lets a cache of gold fall by the road, or looks some days later what people have left of it.
Function Gold(Int i, Bool drops)
    player.MoveTo(Road, 200.0, 0.0, 20.0)
    Utility.Wait(3.0)
    If drops
        player.AddItem(Gold, 20000, True)
        player.DropObject(Gold, 20000)
    EndIf
    Utility.Wait(8.0)
    Int w = 0
    While drops && w < 26 ; A road belongs to the town that is nearest
        If Heap.Sum(w) > 0
            by = w
        EndIf
        w += 1
    EndWhile
    Int known = 0
    Int lies = 0
    If by >= 0
        known = Books.mLies[by]
        lies = Heap.Sum(by)
    EndIf
    Say("gold," + i + "," + lies + "," + known + "," + by + "," + player.GetItemCount(Gold))
    Picture(i)
EndFunction

; Sixty coins for every home of Whiterun, shortly before the evening.
Function Rain(Int i)
    Int[] coin = Books.mCoin
    Int home = Usher.Pockets.Home0
    Int last = home + Usher.Pockets.Face.Length
    Int homes = 0
    Int gave = 0
    While home < last
        If Books.mTown[home] == 0
            coin[510] = coin[510] + 60
            Int took = Books.Gift(home, 60)
            coin[510] = coin[510] - (60 - took)
            homes += 1
            gave += took
        EndIf
        home += 1
    EndWhile
    Int mugs = 0 ; All the ale that is for sale in town. If there is none, no gold brings a guest to the inn
    Int f = Books.mFirst[1]
    While f >= 0
        mugs += Books.mStock[f]
        f = Books.mAfter[f]
    EndWhile
    Say("rain," + i + "," + homes + "," + gave + "," + Signs[0].GetValueInt() + "," + mugs)
EndFunction

; A rich company takes every bed that is left in Whiterun. Then the player looks around at the Mare.
Function Beds(Int i)
    Int[] coin = Books.mCoin
    Int took = 0
    Int price = 1
    While Books.Asks(0) > 0 && price > 0 && took < 60
        coin[510] = coin[510] + 1000
        price = Books.Room_for(0, 1000)
        coin[510] = coin[510] - (1000 - price)
        took += (price > 0) as Int
    EndWhile
    Say("beds," + i + "," + took + "," + Books.Asks(0) + "," + Books.mSlept[0] + "," + Books.mBeds[0])
    Crier.News()
    Utility.Wait(8.0)
    inn = 0
    player.MoveTo(Inns[0])
    player.SetPosition(Views[0], Views[1], Views[2])
    player.SetAngle(0.0, 0.0, Views[3])
    Utility.Wait(6.0)
    Picture(i)
EndFunction

; --- The streets, and the way from one to the other

Function Street(Int i, Int town)
    player.MoveTo(Streets[town])
    Weather sky = Game.GetFormFromFile(0x10A240, "Skyrim.esm") as Weather ; SkyrimClearTU, for the picture
    If sky
        sky.ForceActive(True)
    EndIf
    Utility.Wait(4.0)
    Int many = Rooms.First[town + 1] - Rooms.First[town]
    String row = i + "," + (many - Shown(Rooms.Marks, town))
    Say("rooms," + row + "," + Shown(Boards, town) + "," + Shown(Lamps, town) + "," + Shown(Glow, town))
    Picture(i)
EndFunction

Int Function Shown(ObjectReference[] things, Int town)
    Int n = 0
    Int k = Rooms.First[town]
    While k < Rooms.First[town + 1]
        If !things[k].IsDisabled()
            n += 1
        EndIf
        k += 1
    EndWhile
    Return n
EndFunction

; From the street of the other town, like somebody who picks the place on the map. The way takes hours.
Function Journey(Int i, Int town)
    Float left = Now()
    Int before = Clock.Today()
    Int heard = Usher.Heard
    Game.EnableFastTravel()
    Game.FastTravel(Coaches[town])
    Float began = Utility.GetCurrentRealTime()
    Utility.Wait(3.0)
    While player.GetDistance(Coaches[town]) > 1000.0 && Utility.GetCurrentRealTime() - began < 30.0
        Utility.Wait(0.5)
    EndWhile
    Say("journey," + i + "," + (Now() - left) + "," + player.GetDistance(Coaches[town]))
    Picture(i)
    If Clock.Today() > before
        Evening(heard)
    EndIf
EndFunction

; --- The shops

; Goes to the merchant, talks to them, lets the window do the errand and ends the talk.
Function Trade(Int i, Int k)
    Actor person = Traders[k]
    ObjectReference chest = Chests[k]
    Form thing = Wares.Plain.GetAt(Buys[k])
    String behind = "behind," + i ; What the shops believe to lie there: pieces, room for more of them, and coin
    Int place = 0
    While place < Wares.Lying.Length
        behind += "," + Wares.Lying[place] + "," + Wares.Room[place] + "," + Wares.Till[place]
        place += 1
    EndWhile
    Say(behind)
    player.AddItem(Errand, Errands[k], True)
    If player.GetParentCell() != person.GetParentCell() || !person.Is3DLoaded()
        person.EvaluatePackage()
        person.MoveToPackageLocation()
        Utility.Wait(0.5)
        player.MoveTo(person, 90.0, 90.0, 10.0)
        Utility.Wait(6.0)
        person.EvaluatePackage()
        person.MoveToPackageLocation()
        Utility.Wait(1.0)
    EndIf
    player.MoveTo(person, 70.0, 70.0, 10.0)
    Utility.Wait(1.5)
    Float speech = player.GetActorValue("Speechcraft")
    Int coin = player.GetItemCount(Gold)
    Int had = player.GetItemCount(thing)
    person.Activate(player)
    Utility.Wait(1.5)
    Bool talking = person.IsInDialogueWithPlayer()
    person.ShowBarterMenu()
    Float began = Utility.GetCurrentRealTime()
    While !Utility.IsInMenuMode() && Utility.GetCurrentRealTime() < began + 4.0
        Utility.WaitMenuMode(0.05)
    EndWhile
    Bool opened = Utility.IsInMenuMode()
    Float waited = Utility.GetCurrentRealTime() - began
    Utility.WaitMenuMode(2.5) ; The goods are there, and the deal comes six seconds later
    String goods = Shelf(chest)
    shot += 1
    Say(shot + "|picture|" + Titles[i])
    Float patience = Utility.GetCurrentRealTime() + 14.0
    While Utility.IsInMenuMode() && Utility.GetCurrentRealTime() < patience
        Utility.WaitMenuMode(0.1)
    EndWhile
    Bool closed = !Utility.IsInMenuMode()
    Utility.Wait(1.0)
    person.Disable() ; A speaker who is gone ends the talk
    Utility.Wait(1.0)
    person.Enable()
    Utility.Wait(3.0)
    String row = i + "," + (talking as Int) + "," + (opened as Int) + "," + (closed as Int) + "," + waited
    row += "," + speech + "," + (player.GetItemCount(Gold) - coin) + "," + (player.GetItemCount(thing) - had)
    row += "," + (chest.GetItemCount(Wares.Copies) + player.GetItemCount(Wares.Copies))
    Say("window," + row + goods)
    player.RemoveItem(Errand, 99, True)
EndFunction

; For each good how many copies lie there, and which one it is. -1: none.
String Function Shelf(ObjectReference chest)
    String row = ""
    Int good = 0
    While good < Wares.Sorts.Length
        Int many = 0
        Int which = -1
        Int k = Wares.First[good]
        While k < Wares.First[good + 1]
            Int n = chest.GetItemCount(Wares.Copies.GetAt(k))
            If n > 0
                many += n
                which = k - Wares.First[good]
            EndIf
            k += 1
        EndWhile
        row += "," + many + "," + which
        good += 1
    EndWhile
    Return row
EndFunction

Function Picture(Int i)
    Utility.Wait(0.5)
    shot += 1
    Say(shot + "|picture|" + Titles[i])
    Utility.Wait(1.5)
EndFunction

Function Say(String line)
    Debug.TraceUser(log, "weeks," + line)
EndFunction
