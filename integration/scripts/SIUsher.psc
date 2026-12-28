Scriptname SIUsher extends Quest
{Carries the guests of the inns over the one gap that nobody can walk: from the closed room where they spend the day to
the door from which they set out, and from there back again. It looks at all of them once an hour, whenever the land has
news, and every quarter of an hour while somebody is on the way home.

All of them decide by themselves whether they go to the inn tonight. At the Bannered Mare their packages ask whether the
coin in their pocket buys a mug, at the Bee and Barb they compare the rank of each with one number of the land. This
script mostly asks what they want to do, and never moves anybody whom the player can see. It says to SIPockets when an
evening begins and when a mug is empty, because nobody may be asked before that is done.

People whom nobody sees take their time to choose. So after anything that can change their minds it looks several times,
asks anew each time, and goes on until everybody is where they want to be. In an ordinary hour it looks once.

Seen in Skyrim on 27 December 2026:
- Hours that go by at once leave yesterday's guests at the inn. For a minute they went on with the evening before,
  whatever they were asked, until the player came in. So for those Meant() asks what their packages would ask.
- Whoever the game has never loaded can be back in the closed room as soon as the player comes in. Nobody who had been
  loaded before was. So in the first seconds after that Enter() lets whoever is missing come in by the door.
- If the player was at that inn the evening before and only in one other room since, those who want a seat do not sit when
  the player comes in. They walk there now, and some never set out or stop halfway: five of 76 in eight such evenings, and
  two more after a load in the full inn. They stood before a free seat for as long as somebody looked. Help() sees to them.
  With it one who had not moved since the player came in had a seat 24 seconds later.
- A lodger who had sold the bed to the player came down the stairs of the Mare and was still 826 units from the bedroll a
  minute and a half later. That is halfway, in the middle of the hall. Three others lay there within 35 seconds. Nobody saw
  what this one did, but it looks like the same fault. So Help() sees to those who lodge there as well.}

Actor[] Property People Auto
ObjectReference[] Property Places Auto
{Where each of them sits or stands at the inn. This and Doors are in the order of People.}
ObjectReference[] Property Doors Auto
{Where each of them comes from and goes to: a mark before the gate of the town, or one behind the door of a house.}
ObjectReference[] Property Gates Auto
{Those of the doors that lie outside the walls.}
ObjectReference[] Property Inns Auto
{The street door of each inn, in the order of People. The battle for Whiterun locks it, and nobody goes out then.}
WorldSpace Property Wilds Auto
{The land outside the walls.}
Package[] Property Evenings Auto
{Those that lead to an inn.}
Package[] Property Homes Auto
{Those that lead home.}
ObjectReference Property Lodge Auto
{A mark in the closed room. The plugin puts everybody there.}
SIPockets Property Pockets Auto Hidden
{What the guests of the first inn have on them. Hidden, because a save of an older release gets it from the plugin.}

Float Property Gap = 7.0 AutoReadOnly Hidden
{Days until somebody else has the place of a dead guest.}
Float Property Late = 4.0 AutoReadOnly Hidden
{Hours after a wait in which the land may still be working off what was missed. After three months it needs that long.}
Int Property Least = 4 AutoReadOnly Hidden
{So many looks at least after something new. Whoever has not chosen yet looks like somebody who wants to stay.}
Int Property Most = 8 AutoReadOnly Hidden
{And so many at most. The rest has to wait for the next hour.}
Float Property Pause = 3.0 AutoReadOnly Hidden
{Seconds between two of them.}
Int Property Rounds = 4 AutoReadOnly Hidden
{So often it looks who is missing after the player has come into an inn, once a second,}
Int Property Seldom = 8 AutoReadOnly Hidden
{and then every so many seconds, as long as the player stays. So often it also looks who stands before a seat.}
Int Property Second = 0x1855 AutoReadOnly Hidden
{The number of the global in our plugin that says how many sit at the second inn tonight. The packages there ask for it.}
Int Property Heard = 0 Auto Hidden
{How often the land has had news. Before the first time nobody goes out.}
Bool Property Settled = False Auto Hidden
{It has looked often enough since the last piece of news or the last full hour.}
Int Property Helped = 0 Auto Hidden
{How often somebody began anew on the spot. For tests.}

Float lookedAt = 0.0 ; In hours, like the next one
Float missedAt = -99.0 ; When hours had gone by at once and the land had not said yet what they brought
Float[] died
Bool[] leaving ; Who wanted to go home at the last look
Bool unsure = False ; Whether there was somebody at the last look who wants to go home and has to be asked again
; Since it was last done:
Bool unseen = False ; Hours went by at once
Bool fresh = False ; There was something new
Int holder = 0 ; The caller who looks now
Bool word = False ; The land has had news, and nobody has worked on it yet
Cell last ; The room in which the player was a second ago
Int stay = 0 ; and for how many seconds, as Enter() counts them
GlobalVariable sign ; The one of Second
Bool[] aside ; Who found no way to a seat and stands with a mug until the next look
Float[] stoodX ; Where each of them was at the last look for such people
Float[] stoodY

Event OnInit()
    RegisterForSingleUpdateGameTime(0.05)
EndEvent

Event OnUpdateGameTime()
    Settled = False
    Float now = Hours()
    NextHour(now)
    Bool jumped = now - lookedAt > 1.5
    If jumped
        missedAt = now
    EndIf
    Watch() ; Not before that is noted, because the land may have news at the same moment
    Int hour = (now as Int) % 24
    Int dry = 0
    If Pockets
        dry = Pockets.Drink(jumped)
    EndIf
    Ask(jumped, jumped || dry > 0 || hour == 20 || hour == 0) ; When the evenings begin, and when some or all go home
EndEvent

; Three minutes after every full hour, because people whom nobody sees choose what to do at full hours.
Function NextHour(Float now)
    RegisterForSingleUpdateGameTime(1.05 - (now - (now as Int)))
EndFunction

; Called after every evening, every absence and every load. Returns at once, so that nobody has to wait for the guests.
Function News()
    word = True
    RegisterForSingleUpdate(0.3)
EndFunction

; Either the land has had news, or another second of the evening is over.
Event OnUpdate()
    If word
        word = False
        Settled = False ; Before anything here can wait
        Watch()
        Begin()
    Else
        Watch()
        Enter()
    EndIf
EndEvent

; From seven in the evening until midnight it looks every second whether the player has come into an inn, and until seven in
; the morning for those who sleep there. The timer for the hours begins it, and the land with its news.
Function Watch()
    Float hour = OfDay()
    If hour >= 19.0 || (!Pockets && hour < 7.0)
        RegisterForSingleUpdate(1.0)
    EndIf
EndFunction

; Sets the hour as well. Or after somebody has turned the calendar back, nobody would look until that day comes again.
Function Begin()
    Heard += 1
    Float now = Hours()
    NextHour(now)
    Bool jumped = now - missedAt < Late
    missedAt = -99.0
    If aside
        Int i = People.Length
        While i > 0
            i -= 1
            If aside[i]
                Turn(i, False) ; Or they would begin the next evening like that
            EndIf
        EndWhile
    EndIf
    If Pockets
        Pockets.Fill()
        Pockets.Drink(True) ; If it is later than nine by now, nobody has seen how they sat there
    EndIf
    Ask(jumped, True)
EndFunction

; The player has just come into an inn. Whoever wants to be there and is in the closed room sets out from the door, and is
; inside a moment later. The game may still be loading people, so one look is not enough. And should it put somebody back
; later on, they are missed for a few seconds and not for an hour.
Function Enter()
    Actor player = Game.GetPlayer()
    Cell room = player.GetParentCell()
    If room != last
        last = room
        stay = 0
    EndIf
    stay += 1
    If !leaving || (stay > Rounds && stay % Seldom != 0)
        Return
    EndIf
    Int each = People.Length / Inns.Length
    Int t = Inns.Length
    While t > 0
        t -= 1
        If Places[t * each].GetParentCell() == room
            If !Inns[t].IsLocked()
                Fetch(t * each, each, player)
            EndIf
            If stay % Rounds == 0
                Help(t * each, each, stay > Rounds)
            EndIf
            Return
        EndIf
    EndWhile
EndFunction

Function Fetch(Int first, Int many, Actor player)
    Cell closed = Lodge.GetParentCell()
    Int i = first + many
    While i > first
        i -= 1
        If People[i].GetParentCell() == closed
            Bring(i, closed, People[i].GetCurrentPackage(), closed, player, False)
        EndIf
    EndWhile
EndFunction

; Whoever came for a seat or a bed, has none and has not moved since the last look has lost the way there. The game looks for
; another way only after it has heard that the first one failed (SkyrimSE.exe 1.7.104: 140486DD0, 14045F920), or when a new
; package begins. So they stand with their mug like others until the next look, and then look for a seat again. That never
; ends, because there are other reasons to stand still. Whoever watches a brawl has got up, does not hear anybody until it
; is over, and still has the same package by name. A moment later all of them have to be free to sit down.
; Those who lodge there have no mug to stand with. They begin anew on the spot: MoveTo ends their package and makes them
; choose again, as a new one would (140677370, 140687080), and nobody sees a jump.
; again: there was a look since the player came in.
Function Help(Int first, Int many, Bool again)
    If !aside
        aside = new Bool[64]
        stoodX = new Float[64]
        stoodY = new Float[64]
    EndIf
    Int i = first + many
    While i > first
        i -= 1
        Actor who = People[i]
        Float x = who.GetPositionX()
        Float y = who.GetPositionY()
        If aside[i] || (again && Math.abs(x - stoodX[i]) + Math.abs(y - stoodY[i]) < 30.0 && Seeks(i))
            If Pockets
                Turn(i, !aside[i])
            Else
                Helped += 1
                who.MoveTo(who)
            EndIf
        EndIf
        stoodX[i] = x
        stoodY[i] = y
    EndWhile
EndFunction

; Whether this guest is at the inn for a seat or a bed, has none, and neither fights nor talks to the player just now. Of the
; two packages for an inn the first is that of those who sit. Those of people who lodge there all lead to a seat or a bed.
Bool Function Seeks(Int i)
    Actor who = People[i]
    Int way = Evenings.Find(who.GetCurrentPackage())
    If way < 0 || (Pockets && way % 2 == 1) || who.GetSitState() != 0 || who.GetSleepState() != 0 || !Inside(i)
        Return False
    EndIf
    Return !who.IsDead() && !who.IsInCombat() && !who.IsInDialogueWithPlayer()
EndFunction

; The package for a seat asks for this value, and the one after it lets them stand.
Function Turn(Int i, Bool to)
    aside[i] = to
    People[i].SetActorValue("Variable07", to as Int)
    People[i].EvaluatePackage()
EndFunction

; Whether this guest is at the inn.
Bool Function Inside(Int i)
    Return People[i].GetParentCell() == Places[i].GetParentCell()
EndFunction

Float Function Hours()
    Return Utility.GetCurrentGameTime() * 24.0
EndFunction

Float Function OfDay()
    Float days = Utility.GetCurrentGameTime()
    Return (days - (days as Int)) * 24.0
EndFunction

; Whether the package for the evening is right for this guest at this moment. It asks for the same things as the package.
; Of other people, such as those who sleep at an inn, it knows nothing and believes them.
Bool Function Meant(Int i)
    If !Pockets
        Return True
    ElseIf OfDay() < 20.0
        Return False
    EndIf
    Int rank = i - Pockets.Alone.Length
    If rank < 0
        Return People[i].GetItemCount(Pockets.Gold) >= Pockets.Mug.GetValueInt()
    EndIf
    If !sign
        sign = Game.GetFormFromFile(Second, "SkyrimIndustry.esp") as GlobalVariable
    EndIf
    Return !sign || Pockets.Ranks[rank] <= sign.GetValueInt()
EndFunction

; Only one at a time. Whoever comes later takes over, and the one before stops at the next person. So nobody has to find
; out whether the one before is dead, as after an update of the script. jumped: hours went by at once, so nobody saw who
; came and who went. news: they may think otherwise than before. Returns how many were carried.
Int Function Ask(Bool jumped, Bool news)
    Settled = False
    holder += 1
    Int me = holder
    unseen = unseen || jumped
    fresh = fresh || news
    lookedAt = Hours()
    If !died
        died = new Float[64]
    EndIf
    If !leaving
        leaving = new Bool[64]
    EndIf
    If Heard == 0
        Return 0
    EndIf
    Int i = People.Length
    While i > 0 && holder == me
        i -= 1
        People[i].EvaluatePackage()
    EndWhile
    Utility.Wait(1.0) ; They choose at their next turn
    Int carried = 0
    Int looks = 0
    Bool again = True
    While again && holder == me
        Int now = Look(me)
        carried += now
        looks += 1
        again = looks < Most && (now > 0 || unsure || (fresh && looks < Least))
        If again
            Utility.Wait(Pause)
        EndIf
    EndWhile
    If holder == me
        unseen = False
        fresh = False
        Settled = True
    EndIf
    Return carried
EndFunction

; Asks everybody once what they want now. Returns how many were carried.
Int Function Look(Int me)
    lookedAt = Hours()
    Actor player = Game.GetPlayer()
    Cell closed = Lodge.GetParentCell()
    Float hour = OfDay()
    Bool jumped = unseen
    Bool over = jumped || (hour >= 4.0 && hour < 19.0) ; By four even those who got stuck on the way are at home
    Int carried = 0
    Int out = 0
    Int home = 0
    Int each = People.Length / Inns.Length
    Bool shut = False
    unsure = False
    Int i = People.Length
    While i > 0 && holder == me
        If i % each == 0
            shut = Inns[i / each - 1].IsLocked()
        EndIf
        i -= 1
        Actor who = People[i]
        If died[i] > 0.0 || who.IsDead()
            Bury(i, player)
        Else
            Cell here = who.GetParentCell()
            Package wish = who.GetCurrentPackage()
            Bool moved = !shut && Bring(i, here, wish, closed, player, jumped)
            If moved || TakeHome(i, here, wish, closed, player, over, shut)
                carried += 1
            ElseIf here != closed
                out += 1
                home += leaving[i] as Int
            EndIf
        EndIf
    EndWhile
    If (home > 0 || (out > 0 && hour < 4.0)) && holder == me
        ; Or half of them would stand behind a stranger's door for an hour, in everybody's way
        RegisterForSingleUpdateGameTime(0.25)
    EndIf
    Return carried
EndFunction

; Everybody who wants to be at the inn sets out from a door and walks. Two sorts are at their places at once: those for
; whom the hours went by unseen, and those who would come through the gate while the player is outside the walls. But
; never before the player's eyes. Then the door has to do, and if the player is there as well, the next hour.
Bool Function Bring(Int i, Cell here, Package wish, Cell closed, Actor player, Bool jumped)
    Actor who = People[i]
    If Evenings.Find(wish) < 0 || Sees(player, who) || (here == closed && !Meant(i))
        Return False
    EndIf
    ObjectReference goal = Doors[i]
    If jumped || (Gates.Find(goal) >= 0 && Sees(player, goal))
        Cell inn = Places[i].GetParentCell()
        If here == inn
            Return False
        ElseIf player.GetParentCell() != inn
            goal = Places[i]
        EndIf
    EndIf
    If goal == Doors[i] && (here != closed || Sees(player, goal)) ; On the way already, or an hour late
        Return False
    EndIf
    If who.GetParentCell() != here ; Another look has just carried them, and they may be in the hall already
        Return False
    EndIf
    leaving[i] = False
    who.MoveTo(goal)
    who.EvaluatePackage()
    Return True
EndFunction

; Whoever goes home vanishes behind that door. If the evening is over, from anywhere. Those with other business stay.
; One answer is not enough, because somebody who has just been carried may not have chosen anew. It takes two looks. But
; whoever still wants to be there although nothing speaks for it any more has not heard that hours went by, and goes at once.
; shut: while the inn is locked everybody is at home, or they would walk through a battle or stand before that door.
Bool Function TakeHome(Int i, Cell here, Package wish, Cell closed, Actor player, Bool over, Bool shut)
    Actor who = People[i]
    Bool before = leaving[i]
    leaving[i] = here != closed && Homes.Find(wish) >= 0
    If over && here != closed && !leaving[i] && Evenings.Find(wish) >= 0 && !Meant(i)
        leaving[i] = True
        before = True
    EndIf
    If here == closed || Sees(player, who)
        Return False
    ElseIf !shut
        If !leaving[i] || (!over && !SIPlace.Near(who, Doors[i], 900.0))
            Return False
        ElseIf !before
            unsure = True
            Return False
        EndIf
    EndIf
    leaving[i] = False
    who.MoveToMyEditorLocation()
    Return True
EndFunction

; Whether the player could see what happens there. Outdoors everybody counts who is loaded, however far away. A thing
; that is not loaded has no world. So for a gate only this counts: is the player outside the walls?
Bool Function Sees(Actor player, ObjectReference thing)
    Cell room = player.GetParentCell()
    If room && thing.GetParentCell() == room
        Return True
    EndIf
    WorldSpace here = player.GetWorldSpace()
    If !here ; Indoors, and that is in another room
        Return False
    ElseIf Gates.Find(thing) >= 0
        Return here == Wilds
    EndIf
    Return thing.GetWorldSpace() == here
EndFunction

; The body lies there for a day. Later somebody else has the number: the game rolls a face from the list of this guest.
Function Bury(Int i, Actor player)
    Actor who = People[i]
    Float now = Utility.GetCurrentGameTime()
    If died[i] == 0.0 || died[i] > now ; The second: somebody has turned the calendar back
        died[i] = now
    ElseIf now - died[i] >= Gap
        If who.IsDisabled() || !Sees(player, who)
            Replace(who)
            If Pockets && i < Pockets.Alone.Length
                Pockets.Born(i)
            EndIf
            died[i] = 0.0 ; Not before. If this thread ends on the way, the next one has to do it again
        EndIf
    ElseIf now - died[i] >= 1.0 && !who.IsDisabled() && !Sees(player, who)
        who.DisableNoWait()
    EndIf
EndFunction

Function Replace(Actor who) Global
    who.Disable()
    who.Reset()
    who.Enable()
    who.MoveToMyEditorLocation()
EndFunction
