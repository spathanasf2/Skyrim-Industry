Scriptname SIGuestsTest extends Quest
{Shows the Bannered Mare and the Bee and Barb with many, some and few guests, counts who sits, stands and is stuck, takes
coin out of pockets and puts some in, lets a mug become empty, lets the inn close, waits at the Mare until people come in by
the door, and gives a dead one's place to somebody else. Not part of the mod.}

SIUsher Property Usher Auto
SIFabric Property Books Auto
MiscObject Property Gold Auto
GlobalVariable[] Property Signs Auto
{How many homes sit at each inn tonight. The guests of the Mare do not ask for it.}
ObjectReference[] Property Rooms Auto
{Something that stands in each inn.}
Actor[] Property Sermon Auto
{People of a stock scene in the Bee and Barb.}
Actor Property Talker Auto
{Would speak to the player there.}
ObjectReference Property Quiet Auto
ObjectReference Property Stage Auto
{In the middle of a bright room.}
WorldSpace Property City Auto
Int Property Each Auto
{So many guests belong to an inn.}
Int[] Property Steps Auto
{The numbers of the three evenings, the largest first.}
GlobalVariable Property GameHour Auto
GlobalVariable Property TimeScale Auto

String log = "SIGuestsTest"
Actor player
Actor victim
Cell closed
Bool started = False
Bool land = False ; Whether it is part of this build,
Bool silent = False ; and whether it has once kept silent when it had to speak
Int shot = 0
Bool[] met ; Who has been seen at the Mare, while the player waits there. Otherwise there is no such list
Bool shown = False ; Whether there is a picture of them
Int purse = 60 ; Coins of each guest whom the test sends to the Mare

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
    closed = Usher.Lodge.GetParentCell()
    victim = Usher.People[Each + 2]
    land = Game.GetFormFromFile(0x1701, "SkyrimIndustry.esp") != None
    TimeScale.SetValue(5.0) ; All visits fit between two full hours
    Talker.Disable()
    Faces()
    player.MoveTo(Quiet)
    Word(0)
    Hour(0, 20.1)
    Say("guests,land," + (land as Int) + "," + Out() + "," + Sign(1) + "," + Inside(0) + "," + Inside(1))
    Say("guests,seats," + Sign(0) + "," + Purses())
    ; Each inn is made ready while the player is in the other one, as if hours had gone by
    Fill(0, Steps[0])
    Fill(1, Steps[0])
    Bee(Steps[0]) ; The first visit of all, so the priest preaches there while the inn is full
    Mare(Steps[0])
    Int i = 1
    While i < Steps.Length
        Fill(1, Steps[i])
        Bee(Steps[i])
        Fill(0, Steps[i])
        Mare(Steps[i])
        i += 1
    EndWhile
    Pockets()
    Fill(1, Steps[0])
    TimeScale.SetValue(20.0)
    Closing()
    Waiting()
    Another()
    Say("guests,silent," + (silent as Int))
    Say("guests,done," + shot)
    Debug.CloseUserLog(log)
    Utility.Wait(1.0)
    Debug.QuitGame()
EndEvent

; All of them in rows, so that somebody can look at faces and clothes.
Function Faces()
    player.MoveTo(Stage)
    Utility.Wait(3.0)
    Int first = 0
    While first < 2 * Each
        Int many = 10
        If first % Each > 0
            many = Each - 10
        EndIf
        Int i = 0
        While i < many
            Actor who = Usher.People[first + i]
            who.MoveTo(Stage, (i - 4.5) * 54.0, 180.0, 0.0, False)
            who.SetAngle(0.0, 0.0, 180.0)
            i += 1
        EndWhile
        Stand(0.0, -130.0, 10.0, 0.0)
        Utility.Wait(1.5)
        Picture("guests " + (first + 1) + " to " + (first + many))
        i = 0
        While i < many
            Usher.People[first + i].MoveToMyEditorLocation()
            i += 1
        EndWhile
        first += many
    EndWhile
EndFunction

Int Function Sign(Int town)
    Return Signs[town].GetValueInt()
EndFunction

; So many guests of the Mare have coin for tonight.
Int Function Out()
    Int many = 0
    Int i = 0
    While i < Each
        many += (Usher.Pockets.Guest(i).Mugs > 0) as Int
        i += 1
    EndWhile
    Return many
EndFunction

; All the coin that the books meant for tonight.
Int Function Purses()
    Int many = 0
    Int i = 0
    While i < Each
        many += Usher.Pockets.Guest(i).Mugs
        i += 1
    EndWhile
    Return many
EndFunction

; And all that is really in their pockets.
Int Function Coins()
    Int many = 0
    Int i = 0
    While i < Each
        many += Usher.People[i].GetItemCount(Gold)
        i += 1
    EndWhile
    Return many
EndFunction

Int Function Inside(Int town)
    Cell inn = Rooms[town].GetParentCell()
    Int many = 0
    Int i = town * Each
    While i < (town + 1) * Each
        If Usher.People[i].GetParentCell() == inn && !Usher.People[i].IsDead()
            many += 1
        EndIf
        i += 1
    EndWhile
    Return many
EndFunction

; Waits for more news than there were. Without the land the test brings it.
Function Word(Int before)
    Float since = Utility.GetCurrentRealTime()
    While land && Usher.Heard <= before && Utility.GetCurrentRealTime() - since < 90.0
        Pass(1.0)
    EndWhile
    If Usher.Heard <= before
        silent = True
        Usher.News()
    EndIf
    since = Utility.GetCurrentRealTime()
    While Usher.Heard <= before && Utility.GetCurrentRealTime() - since < 10.0
        Pass(0.5)
    EndWhile
    While !Usher.Settled && Utility.GetCurrentRealTime() - since < 90.0 ; Half a minute, because it looks several times
        Pass(1.0)
    EndWhile
EndFunction

; Waits. If the player waits for people at the Mare, it says where in the room each of them is first seen. A round takes
; a third of a second, or a second and a half if all come at once. Nobody gets far from a door in that time. The picture
; is for the street door. Some come in through the kitchen.
Function Pass(Float seconds)
    If !met
        Utility.Wait(seconds)
        Return
    EndIf
    Actor[] people = Usher.People
    Cell inn = Rooms[0].GetParentCell()
    Float since = Utility.GetCurrentRealTime()
    While Utility.GetCurrentRealTime() - since < seconds
        Bool enters = False
        Int i = 0
        While i < Each
            If !met[i] && people[i].GetParentCell() == inn
                Say("guests,first," + i + "," + Spot(people[i]))
                met[i] = True
                enters = enters || people[i].GetDistance(Rooms[0]) < 400.0
            EndIf
            i += 1
        EndWhile
        If enters && !shown
            shown = True
            Shoot("people come into the Mare") ; Without a pause, for others may be on their heels
        EndIf
        Utility.Wait(0.1)
    EndWhile
EndFunction

; The clock jumps over an evening, and before that over whole days. It takes only one at a time.
Function Hour(Int days, Float now)
    Int before = Usher.Heard
    If !land
        Signs[1].SetValue(22.0)
    EndIf
    While days > 0
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        days -= 1
        Utility.Wait(0.5)
    EndWhile
    GameHour.SetValue(now)
    Word(before)
EndFunction

; At the Mare as many people get coin as came up to the last release when so many homes sat there.
Function Give(Int many)
    Int i = 0
    While i < Each
        Usher.Pockets.Guest(i).Fill((Usher.Pockets.Ranks[i] <= many) as Int * purse, Usher.Pockets.Shown)
        i += 1
    EndWhile
EndFunction

Function Fill(Int town, Int many)
    Signs[town].SetValue(many as Float)
    If town == 0
        Give(many)
    EndIf
    Float since = Utility.GetCurrentRealTime()
    Int carried = Usher.Ask(True, True)
    Say("guests,fill," + town + "," + many + "," + carried + "," + (Utility.GetCurrentRealTime() - since))
EndFunction

Function Mare(Int many)
    player.MoveTo(Rooms[0])
    Stand(-128.0, -1075.0, 72.0, 0.0)
    Watch(0, many)
    Say("guests,coin," + many + "," + Purses() + "," + Coins())
    Picture("the Mare with " + many + " from the door")
    Stand(150.0, -560.0, 72.0, 300.0)
    Picture("the Mare with " + many + " from the bar")
EndFunction

Function Bee(Int many)
    player.MoveTo(Rooms[1])
    Stand(-205.0, -590.0, 70.0, 40.0)
    Watch(1, many)
    Picture("the Bee with " + many + " from the door")
    Stand(130.0, 300.0, 70.0, 180.0)
    Picture("the Bee with " + many + " from behind")
EndFunction

Function Stand(Float x, Float y, Float z, Float heading)
    player.SetPosition(x, y, z)
    player.SetAngle(0.0, 0.0, heading)
    Utility.Wait(0.5)
EndFunction

Function Watch(Int town, Int many)
    Utility.Wait(3.0)
    Guests(town, many, 0) ; What the player sees on coming in
    Utility.Wait(9.0)
    Guests(town, many, 1)
    Utility.Wait(2.0)
    Sit(town, many)
    Guests(town, many, 2)
    Say("guests,frame," + town + "," + many + "," + Frames(90))
EndFunction

; People near the player choose anew every fifteen seconds or so. On 27 December 2026 somebody got up from their bench,
; stood beside it for three seconds, and then the test had looked away. So it waits until everybody sits who wants to,
; twenty seconds at most.
Function Sit(Int town, Int many)
    Float began = Utility.GetCurrentRealTime()
    Int up = Standing(town)
    While up > 0 && Utility.GetCurrentRealTime() - began < 20.0
        Utility.Wait(1.0)
        up = Standing(town)
    EndWhile
    Say("guests,sit," + town + "," + many + "," + (Utility.GetCurrentRealTime() - began) + "," + up)
EndFunction

; How many are there for a seat and have none. Of the two packages for an inn the first is that of those who sit. The usher
; sends somebody aside for a while who has found no way to a seat, and that person waits for one as well.
Int Function Standing(Int town)
    Cell here = Rooms[town].GetParentCell()
    Int up = 0
    Int i = 0
    While i < Each
        Actor who = Usher.People[town * Each + i]
        If who.GetParentCell() == here && who.GetSitState() != 3
            Int way = Usher.Evenings.Find(who.GetCurrentPackage())
            up += (way >= 0 && (way % 2 == 0 || Aside(who))) as Int
        EndIf
        i += 1
    EndWhile
    Return up
EndFunction

Bool Function Aside(Actor who)
    Return who.GetActorValue("Variable07") as Int == 1
EndFunction

; While a bard sings, a quest of the stock game takes up to five people out of their seats and lets them stand around him. For
; that it has a package for each of the five.
Bool Function Listens(Package wish)
    Return wish && wish.GetFormID() >= 0x108EDC && wish.GetFormID() <= 0x108EE0
EndFunction

; Each guest who is there or wants to be: the place, whether they sit, and what they are about (1 the inn, 3 the inn, but
; they have found no way to a seat and stand aside, 4 the bard, 2 home, 0 something else). Whoever was sent aside and
; still has the package for a seat has not heard it, and that is a 1. Then the people of the scene.
Function Guests(Int town, Int many, Int look)
    Cell here = Rooms[town].GetParentCell()
    Int i = 0
    While i < Each
        Actor who = Usher.People[town * Each + i]
        Package wish = who.GetCurrentPackage()
        Bool inside = who.GetParentCell() == here
        Int about = 0
        Int way = Usher.Evenings.Find(wish)
        If way >= 0
            about = 1
            If way % 2 == 1 && Aside(who)
                about = 3
            EndIf
        ElseIf Usher.Homes.Find(wish) >= 0
            about = 2
        ElseIf Listens(wish)
            about = 4
        EndIf
        If inside || about == 1 || about == 3
            String row = town + "," + many + "," + look + "," + i + "," + (inside as Int) + "," + about
            Say("guests,guest," + row + "," + Spot(who))
        EndIf
        i += 1
    EndWhile
    i = 0
    While i < Sermon.Length
        If Sermon[i].GetParentCell() == here
            Say("guests,scene," + many + "," + look + "," + i + "," + Spot(Sermon[i]))
        EndIf
        i += 1
    EndWhile
EndFunction

String Function Spot(Actor who)
    Return who.GetSitState() + "," + who.GetPositionX() + "," + who.GetPositionY() + "," + who.GetPositionZ()
EndFunction

; The Mare has four guests, all loaded. Somebody takes the coin of the first one, who gets up, and gives it back, so they sit
; down again. Then a mug becomes empty. The second one has only that one, and leaves.
Function Pockets()
    SIPockets all = Usher.Pockets
    Actor first = Usher.People[0]
    Actor second = Usher.People[1]
    Stand(150.0, -560.0, 72.0, 300.0)
    Int held = Sum()
    Int coins = first.GetItemCount(Gold)
    first.RemoveItem(Gold, coins, True, player)
    Float since = Utility.GetCurrentRealTime()
    While Usher.Evenings.Find(first.GetCurrentPackage()) >= 0 && Utility.GetCurrentRealTime() - since < 20.0
        Utility.Wait(0.25)
    EndWhile
    Say("guests,taken," + coins + "," + (Utility.GetCurrentRealTime() - since) + "," + first.GetSitState())
    Utility.Wait(4.0)
    Picture("the first guest has lost their purse")
    player.RemoveItem(Gold, 45, True, first)
    since = Utility.GetCurrentRealTime()
    While Usher.Evenings.Find(first.GetCurrentPackage()) < 0 && Utility.GetCurrentRealTime() - since < 20.0
        Utility.Wait(0.25)
    EndWhile
    Say("guests,given," + 45 + "," + (Utility.GetCurrentRealTime() - since))
    all.Guest(1).Fill(all.Mug.GetValueInt(), all.Shown)
    Int till = all.Till.GetItemCount(Gold)
    Int before = Coins()
    GameHour.SetValue(Math.Ceiling(GameHour.GetValue()) as Float + 0.06) ; A little later than the usher looks
    since = Utility.GetCurrentRealTime()
    Int round = 0
    While round < 12 && Usher.Evenings.Find(second.GetCurrentPackage()) >= 0 || Coins() == before && round < 20
        Utility.Wait(2.0)
        round += 1
    EndWhile
    String row = "guests,mug," + all.Mug.GetValueInt() + "," + before + "," + Coins()
    row += "," + (all.Till.GetItemCount(Gold) - till) + "," + (Utility.GetCurrentRealTime() - since)
    row += "," + (Usher.Evenings.Find(second.GetCurrentPackage()) >= 0) as Int + "," + all.Guest(0).Drunk
    Say(row)
    Utility.Wait(1.0)
    Int went = all.Before()
    row = "guests,books," + held + "," + Sum() + "," + went + "," + all.Guest(0).Stolen + "," + all.Guest(0).Slipped
    Say(row + "," + all.Before())
EndFunction

; All coin of the land. What the player has is not in the books.
Int Function Sum()
    Int[] coin = Books.mCoin
    Int n = 0
    Int i = coin.Length
    While i > 0
        i -= 1
        n += coin[i]
    EndWhile
    Return n
EndFunction

; Midnight in the full Bee and Barb. One dies there. The player stands away from both doors.
Function Closing()
    player.MoveTo(Rooms[1])
    Stand(500.0, -560.0, 70.0, 315.0)
    Utility.Wait(3.0)
    victim.Kill()
    GameHour.SetValue(23.98)
    Float since = Utility.GetCurrentRealTime()
    Int round = 0
    Int left = Each
    While round < 12 && (left > 0 || round < 3) ; Not longer than it takes
        Utility.Wait(6.0)
        left = Inside(1)
        Say("guests,closing," + (Utility.GetCurrentRealTime() - since) + "," + left)
        If round == 2
            Picture("the Bee closes")
        EndIf
        round += 1
    EndWhile
    Fill(0, 0)
    Signs[1].SetValue(0.0)
    player.MoveTo(Quiet)
    Utility.Wait(2.0)
    Usher.Ask(True, True)
    Int home = 0
    Int i = 0
    While i < 2 * Each
        If Usher.People[i].GetParentCell() == closed
            home += 1
        EndIf
        i += 1
    EndWhile
    Say("guests,home," + home)
EndFunction

; The next day the player waits at the Mare until half past eight, with the street door in view. Whoever belongs there
; has to come in by a door. At the Bee and Barb nobody sees it, so all are there. Then the evening becomes a full one,
; and nineteen set out: some from the gate, some from the temple.
Function Waiting()
    player.MoveTo(Rooms[0])
    Stand(150.0, -560.0, 72.0, 207.0)
    met = new Bool[32]
    Hour(0, 20.5)
    Say("guests,came," + Out() + "," + Sign(1) + "," + Inside(0) + "," + Inside(1))
    String meant = ""
    Int k = 0
    While k < Each
        meant += (Usher.Pockets.Guest(k).Mugs > 0) as Int
        k += 1
    EndWhile
    Say("guests,meant," + meant)
    Give(Steps[0])
    Float since = Utility.GetCurrentRealTime()
    Usher.News()
    Cell inn = Rooms[0].GetParentCell()
    Int round = 0
    Int there = 0
    While round < 28 && there < Each - 1 ; From the gate it can take two minutes and a half
        Pass(6.0)
        String row = ""
        there = 0
        Int i = 0
        While i < Each
            Cell now = Usher.People[i].GetParentCell()
            Int place = 3 ; On the way
            If now == inn
                place = 1
                there += 1
            ElseIf now && now == closed
                place = 0
            ElseIf Usher.People[i].GetWorldSpace() == City
                place = 2
            EndIf
            row += place
            i += 1
        EndWhile
        Say("guests,way," + (Utility.GetCurrentRealTime() - since) + "," + row)
        round += 1
    EndWhile
    Pass(1.0) ; Whoever has come in the meantime
    met = None
    If !shown
        Picture("nobody has come in by the street door")
    EndIf
    Stand(-128.0, -1075.0, 72.0, 0.0)
    Picture("the Mare when all have come")
    Body()
EndFunction

; Somebody dies with coin in the pocket, and the player takes it. The books hear of it on the next evening by themselves.
Function Body()
    Actor who = Usher.People[12]
    Int coins = who.GetItemCount(Gold)
    who.Kill()
    Utility.Wait(2.0)
    Int left = who.GetItemCount(Gold)
    who.RemoveItem(Gold, left, True, player)
    Utility.Wait(1.0)
    Say("guests,body," + coins + "," + left + "," + Usher.Pockets.Guest(12).Stolen)
EndFunction

; A day later the body is gone, and after eight days somebody else has the place.
Function Another()
    player.MoveTo(Quiet)
    Utility.Wait(2.0)
    Life("tonight")
    Hour(1, 20.5)
    Life("a day later")
    Say("guests,settled," + Usher.Pockets.Guest(12).Stolen + "," + Usher.Pockets.Told as Int)
    Days(7)
    Life("after eight days")
    player.MoveTo(Stage)
    Utility.Wait(2.0)
    victim.MoveTo(Stage, 0.0, 120.0, 0.0, False)
    victim.SetAngle(0.0, 0.0, 180.0)
    Stand(0.0, -60.0, 10.0, 0.0)
    Utility.Wait(1.5)
    Picture("who has the place of the dead one")
EndFunction

; One evening after the other, with a line for each. From outside a whole week without a word looks like a frozen game.
Function Days(Int many)
    Int k = 0
    While k < many
        Int before = Usher.Heard
        Float since = Utility.GetCurrentRealTime()
        GameHour.SetValue(GameHour.GetValue() + 24.0)
        While land && Usher.Heard <= before && Utility.GetCurrentRealTime() - since < 60.0
            Utility.Wait(1.0)
        EndWhile
        silent = silent || (land && Usher.Heard <= before)
        k += 1
        Say("guests,day," + k + "," + (Utility.GetCurrentRealTime() - since))
    EndWhile
    Word(Usher.Heard - land as Int) ; Until everybody is where they belong that evening
EndFunction

Function Life(String when)
    Say("guests,life," + when + "," + (victim.IsDead() as Int) + "," + (victim.IsDisabled() as Int))
EndFunction

; Seconds of one frame. A call that has to wait for the next one takes exactly that long
Float Function Frames(Int n)
    Float since = Utility.GetCurrentRealTime()
    Int i = 1
    While i < n
        Utility.GetCurrentRealTime()
        i += 1
    EndWhile
    Return (Utility.GetCurrentRealTime() - since) / n
EndFunction

Function Picture(String title)
    Utility.Wait(0.5)
    Shoot(title)
    Utility.Wait(1.5)
EndFunction

Function Shoot(String title)
    Say(shot + "|picture|" + title)
    shot += 1
EndFunction

Function Say(String line)
    Debug.TraceUser(log, line)
EndFunction
