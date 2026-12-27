Scriptname SIUsher extends Quest
{Carries the guests of the inns over the one gap that nobody can walk: from the closed room where they spend the day to
the door from which they set out, and from there back again. It looks at all of them once an hour, whenever the land has
news, and every quarter of an hour while somebody is on the way home.

All of them decide by themselves whether they go to the inn tonight. At the Bannered Mare their packages ask whether the
coin in their pocket buys a mug, at the Bee and Barb they compare the rank of each with one number of the land. This
script knows neither. It only asks what they want to do, and never moves anybody whom the player can see. But it says to
SIPockets when an evening begins and when a mug is empty, because nobody may be asked before that is done.

People whom nobody sees take their time to choose, and some whom it had just carried to the inn were back in the closed
room a few seconds later. So after anything that can change their minds it looks several times, asks anew each time, and
goes on until everybody is where they want to be. In an ordinary hour it looks once.}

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
Int Property Heard = 0 Auto Hidden
{How often the land has had news. Before the first time nobody goes out.}
Bool Property Settled = False Auto Hidden
{It has looked often enough since the last piece of news or the last full hour.}

Float lookedAt = 0.0 ; In hours, like the next one
Float missedAt = -99.0 ; When hours had gone by at once and the land had not said yet what they brought
Float[] died
Bool[] leaving ; Who wanted to go home at the last look
Bool unsure = False ; Whether there was somebody at the last look who wants to go home and has to be asked again
; Since it was last done:
Bool unseen = False ; Hours went by at once
Bool fresh = False ; There was something new
Int holder = 0 ; The caller who looks now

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
    RegisterForSingleUpdate(0.3)
EndFunction

; Sets the hour as well. Or after somebody has turned the calendar back, nobody would look until that day comes again.
Event OnUpdate()
    Settled = False
    Heard += 1
    Float now = Hours()
    NextHour(now)
    Bool jumped = now - missedAt < Late
    missedAt = -99.0
    If Pockets
        Pockets.Fill()
        Pockets.Drink(True) ; If it is later than nine by now, nobody has seen how they sat there
    EndIf
    Ask(jumped, True)
EndEvent

; Whether this guest is at the inn.
Bool Function Inside(Int i)
    Return People[i].GetParentCell() == Places[i].GetParentCell()
EndFunction

Float Function Hours()
    Return Utility.GetCurrentGameTime() * 24.0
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
    Float hour = Hours() - (Utility.GetCurrentGameTime() as Int) * 24.0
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
    If Evenings.Find(wish) < 0 || Sees(player, who)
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
    leaving[i] = False
    who.MoveTo(goal)
    who.EvaluatePackage()
    Return True
EndFunction

; Whoever goes home vanishes behind that door. If the evening is over, from anywhere. Those with other business stay.
; One answer is not enough, because somebody who has just been carried may not have chosen anew. It takes two looks.
; shut: while the inn is locked everybody is at home, or they would walk through a battle or stand before that door.
Bool Function TakeHome(Int i, Cell here, Package wish, Cell closed, Actor player, Bool over, Bool shut)
    Actor who = People[i]
    Bool before = leaving[i]
    leaving[i] = here != closed && Homes.Find(wish) >= 0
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
